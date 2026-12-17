import json
import os
import asyncio
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods,require_POST
from django.db import IntegrityError,transaction
from django.utils import timezone
from apps.core.models import ProviderAccount,AuditLog,CredentialRef
from apps.accounts.services import accounts_for,account_for,store_credential,revoke,cipher
from apps.workspaces.access import membership_for
from apps.identity.views import error

def serialize(a):
    return {"id":str(a.pk),"label":a.label,"provider":a.provider,"state":a.state,"capability":a.capability,"workspace_id":str(a.workspace_id),"last_checked_at":a.last_checked_at}

@require_http_methods(["GET","POST"])
def collection(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    if request.method=="GET":
        return JsonResponse({"results":[serialize(a) for a in accounts_for(request.user).order_by("-created_at")[:100]]})
    try:
        data=json.loads(request.body);label=data["label"].strip();provider=data["provider"]
        if not label or len(label)>100 or provider not in ("mock","manus"):raise ValueError
        if provider=="mock" and not settings.MANUS_ALLOW_MOCK: return error("UNSUPPORTED","حساب آفلاین فقط برای آزمون است",422)
        membership=membership_for(request.user,data["workspace_id"])
        a=ProviderAccount.objects.create(workspace=membership.workspace,created_by=request.user,label=label,provider=provider)
    except (ValueError,TypeError,KeyError,AttributeError):return error("INVALID_REQUEST","اطلاعات حساب نامعتبر است",400)
    except IntegrityError:return error("CONFLICT","نام حساب تکراری است",409)
    return JsonResponse(serialize(a),status=201)

@require_POST
def connect(request,account_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    a=account_for(request.user,account_id)
    if a.state=="revoked":return error("REVOKED","حساب لغو شده است",409)
    if a.provider=="mock":
        if not settings.MANUS_ALLOW_MOCK:return error("UNSUPPORTED","حساب آفلاین فقط برای آزمون است",422)
        with transaction.atomic():
            a=ProviderAccount.objects.select_for_update().get(pk=a.pk)
            if a.state=="revoked":return error("REVOKED","حساب لغو شده است",409)
            a.state="active";a.capability={"outputs":["text","audio","image","file"],"synthetic":True};a.last_checked_at=timezone.now()
            a.save(update_fields=["state","capability","last_checked_at"])
    else:
        if not (request.is_secure() or settings.DEBUG or settings.TESTING):return error("HTTPS_REQUIRED","اتصال امن الزامی است",403)
        try:
            data=json.loads(request.body);a=store_credential(a,data["api_key"])
        except (ValueError,TypeError,KeyError,AttributeError):return error("CONNECT_UNAVAILABLE","اتصال امن در دسترس نیست یا اطلاعات نامعتبر است",422)
    AuditLog.objects.create(workspace=a.workspace,actor=request.user,action="account.connect",target_type="account",target_id=a.pk,result="accepted")
    return JsonResponse(serialize(a),status=202)

@require_POST
def check(request,account_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    a=account_for(request.user,account_id)
    if a.provider=="manus":
        if a.state=="revoked" or settings.MANUS_OFFLINE_STAGING or os.environ.get("MANUS_LIVE_ENABLED")!="1":
            return error("LIVE_PENDING","اعتبارسنجی واقعی هنوز انجام نشده",409)
        from manusasync.live import ManusProvider
        try:
            ref=CredentialRef.objects.get(account=a,status="active")
            if ref.expires_at and ref.expires_at<=timezone.now():raise ValueError
            secret=cipher().decrypt(bytes(ref.encrypted_secret)).decode()
            if not asyncio.run(ManusProvider(enabled=True,key=secret).check()):raise ValueError
        except Exception:
            return error("LIVE_CHECK_FAILED","اتصال رسمی تأیید نشد",422)
        # Compare credential version/state under lock so a concurrent revocation cannot revive the account.
        from django.db import transaction
        with transaction.atomic():
            a=ProviderAccount.objects.select_for_update().get(pk=a.pk)
            if a.state=="revoked" or not CredentialRef.objects.filter(pk=ref.pk,status="active").exists():
                return error("ACCOUNT_CHANGED","وضعیت حساب تغییر کرده است",409)
            a.capability={"outputs":["text"],"verified_live":True};a.state="active";a.last_checked_at=timezone.now()
            a.save(update_fields=["capability","state","last_checked_at"])

    return JsonResponse(serialize(a))

@require_POST
def disconnect(request,account_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    revoke(account_for(request.user,account_id),request.user)
    return JsonResponse({"status":"revoked"})
