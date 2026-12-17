import hashlib,hmac
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.core.models import AuthThrottle

def digest_key(kind,value):
    return hmac.new(settings.SECRET_KEY.encode(),(kind+":"+value).encode(),hashlib.sha256).hexdigest()

@transaction.atomic
def permit(request,email,kind="login"):
    now=timezone.now();cutoff=now-timedelta(minutes=15)
    remote=request.META.get("REMOTE_ADDR","unknown")
    pairs=[(digest_key(kind+"-ip",remote),30),(digest_key(kind+"-email",email.lower()),5)]
    for digest,limit in sorted(pairs):
        row,_=AuthThrottle.objects.select_for_update().get_or_create(digest=digest,defaults={"window_started":now})
        if row.window_started<cutoff:row.window_started=now;row.count=0
        if row.count>=limit:return False
        row.count+=1;row.save(update_fields=["count","window_started"])
    return True

def clear_email(email):
    AuthThrottle.objects.filter(digest=digest_key("login-email",email.lower())).delete()
