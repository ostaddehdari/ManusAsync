import json
from django.http import JsonResponse,Http404
from django.views.decorators.http import require_http_methods,require_POST
from django.utils.dateparse import parse_datetime
from apps.accounts.services import account_for,accounts_for
from apps.core.models import ApiKey
from apps.keys.services import issue,revoke_key
from apps.identity.views import error

def serialize(k):
    return {"id":str(k.pk),"name":k.name,"prefix":k.prefix,"scopes":k.scopes,"status":k.status,"expires_at":k.expires_at,"last_used_at":k.last_used_at}

@require_http_methods(["GET","POST"])
def collection(request,account_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    account=account_for(request.user,account_id)
    if request.method=="GET":return JsonResponse({"results":[serialize(k) for k in ApiKey.objects.filter(account=account).order_by("-created_at")[:100]]})
    try:
        data=json.loads(request.body);expiry=data.get("expires_at");parsed=parse_datetime(expiry) if expiry else None
        if expiry and parsed is None:raise ValueError
        k,raw=issue(account,request.user,data["name"],data["scopes"],parsed)
    except (ValueError,TypeError,KeyError):return error("INVALID_KEY","مشخصات کلید معتبر نیست",422)
    r=JsonResponse({"key":raw,**serialize(k)},status=201);r["Cache-Control"]="no-store";return r

@require_POST
def revoke(request,key_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    k=ApiKey.objects.filter(pk=key_id,account__in=accounts_for(request.user)).first()
    if not k:raise Http404
    revoke_key(k,request.user)
    return JsonResponse({"status":"revoked"})
