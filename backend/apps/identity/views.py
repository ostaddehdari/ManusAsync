import json
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.db import transaction
from apps.core.models import AuditLog
from apps.workspaces.access import accessible_workspaces
from apps.identity.throttle import permit,clear_email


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
    if not permit(request,email):return error("RATE_LIMITED","تعداد تلاش‌ها بیش از حد مجاز است",429)
    user=authenticate(request,email=email,password=password)
    if user is None or not user.is_active:
        return error("INVALID_CREDENTIALS","ایمیل یا رمز عبور معتبر نیست",401)
    clear_email(email)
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

@require_POST
@csrf_protect
def change_password(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    from django.contrib.auth import update_session_auth_hash
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    try:
        data=json.loads(request.body);old=data["old_password"];new=data["new_password"]
        if not isinstance(old,str) or not isinstance(new,str) or len(new)>1024 or len(old)>1024:raise ValueError
        if not permit(request,request.user.email,"password-change"):return error("RATE_LIMITED","تعداد تلاش‌ها بیش از حد مجاز است",429)
        if not request.user.check_password(old):return error("INVALID_CREDENTIALS","رمز فعلی معتبر نیست",401)
        validate_password(new,request.user)
        request.user.set_password(new);request.user.save(update_fields=["password"])
        update_session_auth_hash(request,request.user)
        AuditLog.objects.create(actor=request.user,action="password.change",target_type="user",target_id=request.user.pk,result="success")
        return JsonResponse({"status":"ok"})
    except (ValueError,TypeError,KeyError,ValidationError):return error("INVALID_REQUEST","رمز جدید معتبر نیست",422)

@require_POST
@csrf_protect
def reset_request(request):
    from django.conf import settings
    from django.core.mail import send_mail
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode
    from apps.core.models import User
    try:
        email=json.loads(request.body)["email"].strip().lower()
        if len(email)>254:raise ValueError
    except (ValueError,KeyError,TypeError,AttributeError):return error("INVALID_REQUEST","ایمیل نامعتبر است",400)
    if not permit(request,email,"password-reset"):return error("RATE_LIMITED","تعداد تلاش‌ها بیش از حد مجاز است",429)
    user=User.objects.filter(email=email,is_active=True).first()
    base=settings.MANUS_PUBLIC_BASE_URL
    if user and user.has_usable_password() and base and settings.MANUS_EMAIL_ENABLED:
        uid=urlsafe_base64_encode(force_bytes(user.pk));token=default_token_generator.make_token(user)
        link=base.rstrip("/")+"/?reset_uid="+uid+"&reset_token="+token
        try:send_mail("ManusAsync password reset","برای تغییر رمز به این نشانی مراجعه کنید:\n"+link,settings.DEFAULT_FROM_EMAIL,[user.email],fail_silently=False)
        except Exception:pass  # Generic response, no token/recipient in application logs.
    return JsonResponse({"status":"accepted"})

@require_POST
@csrf_protect
def reset_confirm(request):
    from django.contrib.auth.tokens import default_token_generator
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    from django.utils.http import urlsafe_base64_decode
    from apps.core.models import User
    try:
        data=json.loads(request.body);uid=urlsafe_base64_decode(data["uid"]).decode();token=data["token"];password=data["password"]
        if not isinstance(password,str) or len(password)>1024:raise ValueError
        with transaction.atomic():
            u=User.objects.select_for_update().get(pk=uid,is_active=True)
            if not default_token_generator.check_token(u,token):raise ValueError
            validate_password(password,u);u.set_password(password);u.save(update_fields=["password"])
        return JsonResponse({"status":"ok"})
    except (ValueError,KeyError,TypeError,ValidationError,User.DoesNotExist,UnicodeError):return error("INVALID_RESET","پیوند یا رمز نامعتبر است",422)
