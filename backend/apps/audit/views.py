import json,csv
from django.http import JsonResponse,Http404,HttpResponse
from django.views.decorators.http import require_http_methods,require_GET,require_POST
from django.db import transaction,IntegrityError
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.conf import settings
from apps.core.models import User,Workspace,Membership,ProviderAccount,Task,AuditLog,QuotaPolicy,ApiKey
from apps.identity.views import error

def permitted(request):return request.user.is_authenticated and request.user.is_active and request.user.is_superuser
def deny(request):return error("FORBIDDEN","دسترسی مدیرکل لازم است",403)
def user_info(u):return {"id":str(u.pk),"email":u.email,"display_name":u.display_name,"is_active":u.is_active,"is_admin":u.is_superuser}

@require_http_methods(["GET","POST"])
def users(request):
    if not permitted(request):return deny(request)
    if request.method=="GET":return JsonResponse({"results":[user_info(u) for u in User.objects.order_by("-date_joined")[:100]]})
    if not (request.is_secure() or settings.DEBUG or settings.TESTING):return error("HTTPS_REQUIRED","اتصال امن الزامی است",403)
    try:
        data=json.loads(request.body);email=data["email"].strip();password=data["password"];name=data.get("display_name","").strip()
        if not email or len(email)>254 or "@" not in email or len(name)>120 or not isinstance(password,str):raise ValueError
        with transaction.atomic():
            candidate=User(email=email.lower(),display_name=name)
            validate_password(password,candidate)
            u=User.objects.create_user(email,password,display_name=name)
            w=Workspace.objects.create(owner=u,name="فضای کاری شخصی")
            Membership.objects.create(workspace=w,user=u,role="owner")
            AuditLog.objects.create(actor=request.user,action="user.create",target_type="user",target_id=u.pk,result="success")
        return JsonResponse(user_info(u),status=201)
    except (ValueError,TypeError,KeyError,AttributeError,ValidationError):return error("INVALID_REQUEST","مشخصات کاربر یا رمز معتبر نیست",422)
    except IntegrityError:return error("CONFLICT","ایمیل تکراری است",409)

@require_http_methods(["PATCH"])
def user_detail(request,user_id):
    if not permitted(request):return deny(request)
    try:u=User.objects.get(pk=user_id,is_superuser=False)
    except User.DoesNotExist:raise Http404
    try:
        data=json.loads(request.body);active=data["is_active"]
        if not isinstance(active,bool):raise ValueError
    except (ValueError,TypeError,KeyError):return error("INVALID_REQUEST","وضعیت کاربر نامعتبر است",422)
    with transaction.atomic():
        u=User.objects.select_for_update().get(pk=u.pk)
        u.is_active=active;u.save(update_fields=["is_active"])
        AuditLog.objects.create(actor=request.user,action="user.activate" if active else "user.suspend",target_type="user",target_id=u.pk,result="success")
    return JsonResponse(user_info(u))

@require_GET
def overview(request):
    if not permitted(request):return deny(request)
    return JsonResponse({"users":User.objects.count(),"active_users":User.objects.filter(is_active=True).count(),"accounts":ProviderAccount.objects.count(),"tasks":Task.objects.count(),
        "recent_accounts":[{"id":str(a.pk),"label":a.label,"provider":a.provider,"state":a.state} for a in ProviderAccount.objects.order_by("-created_at")[:30]],
        "recent_tasks":[{"id":str(t.pk),"state":t.state,"account_id":str(t.account_id),"created_at":t.created_at} for t in Task.objects.order_by("-created_at")[:30]]})

@require_GET
def audit(request):
    if not permitted(request):return deny(request)
    rows=[{"id":str(a.pk),"action":a.action,"target_type":a.target_type,"target_id":str(a.target_id) if a.target_id else None,"result":a.result,"created_at":a.created_at,"correlation_id":str(a.correlation_id)} for a in AuditLog.objects.order_by("-created_at")[:100]]
    if request.GET.get("format")=="csv":
        response=HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"]="attachment; filename=manusasync-audit.csv"
        response["Cache-Control"]="no-store"
        writer=csv.writer(response)
        fields=["id","action","target_type","target_id","result","created_at","correlation_id"];writer.writerow(fields)
        def safe(value):
            value="" if value is None else str(value)
            return "'"+value if value.lstrip().startswith(("=","+","-","@")) or value.startswith(("\t","\r","\n")) else value
        for row in rows:writer.writerow([safe(row[field]) for field in fields])
        return response
    return JsonResponse({"results":rows})

@require_GET
def keys(request):
    if not permitted(request):return deny(request)
    return JsonResponse({"results":[{"id":str(k.pk),"name":k.name,"prefix":k.prefix,"status":k.status,"account_id":str(k.account_id),"expires_at":k.expires_at} for k in ApiKey.objects.order_by("-created_at")[:100]]})

@require_POST
def revoke(request,key_id):
    if not permitted(request):return deny(request)
    from apps.keys.services import revoke_key
    key=ApiKey.objects.filter(pk=key_id).first()
    if not key:raise Http404
    revoke_key(key,request.user)
    return JsonResponse({"status":"revoked"})

@require_http_methods(["GET","POST"])
def quotas(request):
    if not permitted(request):return deny(request)
    if request.method=="GET":
        return JsonResponse({"results":[{"id":str(w.pk),"name":w.name,"quota":{"daily_limit":w.quotapolicy.daily_limit,"monthly_limit":w.quotapolicy.monthly_limit,"concurrency":w.quotapolicy.concurrency,"max_bytes":w.quotapolicy.max_bytes} if hasattr(w,"quotapolicy") else None} for w in Workspace.objects.all()[:100]]})
    try:
        data=json.loads(request.body);limits={n:data[n] for n in ("daily_limit","monthly_limit","concurrency","max_bytes")}
        if any(not isinstance(v,int) or isinstance(v,bool) or v<0 or v>10**9 for v in limits.values()):raise ValueError
        with transaction.atomic():
            w=Workspace.objects.select_for_update().get(pk=data["workspace_id"])
            q,_=QuotaPolicy.objects.update_or_create(workspace=w,defaults=limits)
            AuditLog.objects.create(workspace=w,actor=request.user,action="quota.update",target_type="quota",target_id=q.pk,result="success")
        return JsonResponse({"status":"ok"})
    except Workspace.DoesNotExist:raise Http404
    except (ValueError,TypeError,KeyError):return error("INVALID_QUOTA","سهمیه نامعتبر است",422)
