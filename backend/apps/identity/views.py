import json
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.db import transaction
from apps.core.models import AuditLog
from apps.workspaces.access import accessible_workspaces


def error(code, message, status):
    return JsonResponse({"error":{"code":code,"message":message}},status=status)

def profile(user):
    return {"id":str(user.pk),"email":user.email,"display_name":user.display_name,"is_staff":user.is_staff,"is_admin":user.is_superuser}

@require_GET
@ensure_csrf_cookie
def csrf(request):
    return JsonResponse({"csrfToken":get_token(request)})

@require_POST
@csrf_protect
def sign_in(request):
    try:
        data=json.loads(request.body)
        email=data["email"].strip().lower()
        password=data["password"]
        if not isinstance(password,str) or len(password)>1024 or len(email)>254:
            raise ValueError
    except (ValueError,TypeError,KeyError,AttributeError):
        return error("INVALID_REQUEST","ورودی نامعتبر است",400)
    user=authenticate(request,email=email,password=password)
    if user is None or not user.is_active:
        return error("INVALID_CREDENTIALS","ایمیل یا رمز عبور معتبر نیست",401)
    with transaction.atomic():
        login(request,user)
        AuditLog.objects.create(actor=user,action="login",target_type="user",target_id=user.pk,result="success")
    return JsonResponse({"user":profile(user),"csrfToken":get_token(request)})

@require_POST
@csrf_protect
def sign_out(request):
    if not request.user.is_authenticated:
        return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    user=request.user
    AuditLog.objects.create(actor=user,action="logout",target_type="user",target_id=user.pk,result="success")
    logout(request)
    return JsonResponse({"status":"ok"})

@require_GET
def me(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    workspaces=[{"id":str(w.pk),"name":w.name} for w in accessible_workspaces(request.user)]
    return JsonResponse({"user":profile(request.user),"workspaces":workspaces})
