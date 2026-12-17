import json
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods,require_POST
from django.db import IntegrityError
from django.utils import timezone
from apps.core.models import ProviderAccount,AuditLog
from apps.accounts.services import accounts_for,account_for,store_credential,revoke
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
        if provider=="mock" and not (settings.DEBUG or settings.TESTING): return error("UNSUPPORTED","حساب آفلاین فقط برای آزمون است",422)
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
        a.state="active";a.capability={"outputs":["text","audio","image","file"],"synthetic":True};a.last_checked_at=timezone.now()
        a.save(update_fields=["state","capability","last_checked_at"])
    else:
        try:
            data=json.loads(request.body);a=store_credential(a,data["api_key"])
        except (ValueError,TypeError,KeyError,AttributeError):return error("CONNECT_UNAVAILABLE","اتصال امن در دسترس نیست یا اطلاعات نامعتبر است",422)
    AuditLog.objects.create(workspace=a.workspace,actor=request.user,action="account.connect",target_type="account",target_id=a.pk,result="accepted")
    return JsonResponse(serialize(a),status=202)

@require_POST
def check(request,account_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    a=account_for(request.user,account_id)
    if a.provider=="manus":return error("LIVE_PENDING","اعتبارسنجی واقعی هنوز انجام نشده",409)
    return JsonResponse(serialize(a))

@require_POST
def disconnect(request,account_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    revoke(account_for(request.user,account_id),request.user)
    return JsonResponse({"status":"revoked"})
