import hashlib
import hmac
import secrets
from django.db import transaction
from django.utils import timezone
from apps.core.models import ApiKey, ProviderAccount, AuditLog, Membership

SCOPES=frozenset({"tasks:read","tasks:write","artifacts:read","files:write"})

@transaction.atomic
def issue(account,user,name,scopes,expires_at=None):
    account=ProviderAccount.objects.select_for_update().get(pk=account.pk)
    if account.state!="active":raise ValueError("Account not active")
    if not isinstance(name,str) or not name.strip() or len(name)>100:raise ValueError("Invalid name")
    if not isinstance(scopes,list) or not scopes or any(not isinstance(x,str) or x not in SCOPES for x in scopes):raise ValueError("Invalid scopes")
    if expires_at is not None and (timezone.is_naive(expires_at) or expires_at<=timezone.now()):raise ValueError("Invalid expiry")
    prefix="ma_"+secrets.token_hex(6)
    raw=prefix+"."+secrets.token_urlsafe(32)
    key=ApiKey.objects.create(account=account,created_by=user,prefix=prefix,digest=hashlib.sha256(raw.encode()).digest(),name=name,scopes=sorted(set(scopes)),expires_at=expires_at)
    AuditLog.objects.create(workspace=account.workspace,actor=user,action="key.issue",target_type="key",target_id=key.pk,result="success")
    return key,raw

def authenticate_key(raw,scope):
    if not isinstance(raw,str) or len(raw)>200 or "." not in raw:return None
    prefix=raw.split(".",1)[0]
    key=ApiKey.objects.select_related("account","account__workspace","created_by").filter(prefix=prefix,status="active",account__state="active",created_by__is_active=True,account__workspace__status="active").first()
    if key is None or not hmac.compare_digest(bytes(key.digest),hashlib.sha256(raw.encode()).digest()):return None
    if key.expires_at and key.expires_at<=timezone.now():return None
    if scope is not None and scope not in key.scopes:return None
    if not Membership.objects.filter(workspace=key.account.workspace,user=key.created_by,status="active").exists():return None
    ApiKey.objects.filter(pk=key.pk).update(last_used_at=timezone.now())
    return key

@transaction.atomic
def revoke_key(key,user):
    key=ApiKey.objects.select_for_update().get(pk=key.pk)
    key.status="revoked";key.save(update_fields=["status"])
    AuditLog.objects.create(workspace=key.account.workspace,actor=user,action="key.revoke",target_type="key",target_id=key.pk,result="success")
