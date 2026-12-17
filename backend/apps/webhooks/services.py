"""Opt-in metadata-only webhooks with DNS pinning, no redirects, bounded retry."""
import ipaddress,socket,ssl,http.client,hashlib,hmac,json,os
from urllib.parse import urlsplit
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from apps.core.models import WebhookSubscription,WebhookDelivery

MAX_ATTEMPTS=3
def validate_destination(url,resolver=socket.getaddrinfo):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.fragment or p.port not in (None,443):
        raise ValueError("HTTPS public destination required")
    try:
        addresses={x[4][0] for x in resolver(p.hostname,443,type=socket.SOCK_STREAM)}
    except OSError:raise ValueError("Resolution failed") from None
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError("Non-public destination rejected")
    return p,sorted(addresses)[0]

def sign(secret,payload,timestamp):
    return hmac.new(secret.encode(),str(timestamp).encode()+b"."+payload,hashlib.sha256).hexdigest()

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,ip):
        super().__init__(host,443,timeout=10,context=ssl.create_default_context())
        self.ip=ip
    def connect(self):
        raw=socket.create_connection((self.ip,443),self.timeout)
        self.sock=self._context.wrap_socket(raw,server_hostname=self.host)

def send(url,secret,payload,timestamp):
    parsed,address=validate_destination(url)
    conn=PinnedHTTPS(parsed.hostname,address)
    path=parsed.path or "/"
    if parsed.query:path+="?"+parsed.query
    try:
        conn.request("POST",path,body=payload,headers={"Content-Type":"application/json","X-Manus-Timestamp":str(timestamp),"X-Manus-Signature":sign(secret,payload,timestamp)})
        response=conn.getresponse()
        return response.status
    finally:conn.close()

def enqueue(event):
    if event.kind not in ("done","status","error"):return 0
    count=0
    for sub in WebhookSubscription.objects.filter(workspace=event.task.account.workspace,enabled=True):
        if event.kind in sub.events:
            _,created=WebhookDelivery.objects.get_or_create(subscription=sub,event=event,attempt=1)
            count+=created
    return count

@transaction.atomic
def claim_delivery():
    from django.db import connection
    q=WebhookDelivery.objects.filter(state="queued",next_at__lte=timezone.now(),subscription__enabled=True).order_by("next_at")
    q=q.select_for_update(skip_locked=True) if connection.features.has_select_for_update_skip_locked else q.select_for_update()
    d=q.first()
    if d:d.state="sending";d.save(update_fields=["state"])
    return d

def deliver_one(transport=send):
    # No automatic outbound traffic unless runner enables it.
    if os.environ.get("MANUS_WEBHOOKS_ENABLED")!="1":return None
    d=claim_delivery()
    if not d:return None
    sub=d.subscription
    if not sub.enabled:d.state="cancelled";d.save(update_fields=["state"]);return d
    secret=os.environ.get(sub.secret_ref,"") if sub.secret_ref.startswith("MANUS_WEBHOOK_SECRET_") else ""
    if not secret:d.state="failed";d.save(update_fields=["state"]);return d
    event=d.event
    payload=json.dumps({"event_id":str(event.pk),"task_id":str(event.task_id),"seq":event.seq,"kind":event.kind},sort_keys=True,separators=(",",":")).encode()
    try:status=transport(sub.target_url,secret,payload,int(timezone.now().timestamp()))
    except ValueError:status=400
    except (OSError,http.client.HTTPException):status=503
    d.response_code=status;d.state="succeeded" if 200<=status<300 else "failed";d.save(update_fields=["response_code","state"])
    if (status==429 or 500<=status<600) and d.attempt<MAX_ATTEMPTS:
        WebhookDelivery.objects.get_or_create(subscription=sub,event=event,attempt=d.attempt+1,defaults={"next_at":timezone.now()+timedelta(seconds=30*2**(d.attempt-1))})
    return d
