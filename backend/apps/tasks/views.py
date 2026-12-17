import json
from django.http import JsonResponse,StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt,csrf_protect
from django.views.decorators.http import require_http_methods,require_GET,require_POST
from apps.api.access import principal,conversation_for,task_for,tasks_for
from apps.tasks.services import submit,Conflict,transition
from apps.quota.services import QuotaExceeded
from apps.events.services import events_after
from apps.identity.views import error

def info(task):
    return {"id":str(task.pk),"conversation_id":str(task.conversation_id),"account_id":str(task.account_id),"status":task.state,"error_code":task.error_code,"created_at":task.created_at}

def session_or_bearer(view):
    @csrf_exempt
    def decorated(request,*args,**kwargs):
        if request.headers.get("Authorization"):
            return view(request,*args,**kwargs)
        return csrf_protect(view)(request,*args,**kwargs)
    return decorated

@session_or_bearer
@require_http_methods(["GET","POST"])
def collection(request):
    user,key=principal(request,"tasks:write" if request.method=="POST" else "tasks:read")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    if request.method=="GET":
        return JsonResponse({"results":[info(t) for t in tasks_for(user,key).order_by("-created_at")[:100]]})
    try:
        data=json.loads(request.body);c=conversation_for(user,key,data["conversation_id"])
        if c.account.provider=="manus" and c.task_set.exists():return error("UNSUPPORTED","پیام بعدی اتصال واقعی هنوز تأیید نشده است",422)
        t,_=submit(c,user,key,data["prompt"],data.get("output_types",["text"]),data.get("model",""),request.headers.get("Idempotency-Key"))
        return JsonResponse(info(t),status=202)
    except Conflict:return error("IDEMPOTENCY_CONFLICT","شناسه درخواست قبلاً مصرف شده",409)
    except QuotaExceeded:return error("QUOTA_EXCEEDED","سقف مصرف تکمیل شده است",429)
    except (ValueError,TypeError,KeyError,AttributeError):return error("INVALID_REQUEST","درخواست نامعتبر یا قابلیت ناموجود",422)

@require_GET
def detail(request,task_id):
    user,key=principal(request,"tasks:read")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    t=task_for(user,key,task_id)
    return JsonResponse({**info(t),"events":[{"seq":e.seq,"kind":e.kind,"payload":e.payload} for e in events_after(t)[:1000]]})

@require_GET
def stream(request,task_id):
    user,key=principal(request,"tasks:read")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    t=task_for(user,key,task_id)
    try:
        after=int(request.headers.get("Last-Event-ID",request.GET.get("cursor",0)))
        if after<0:raise ValueError
    except (ValueError,TypeError):return error("INVALID_CURSOR","cursor نامعتبر است",422)
    # Bounded snapshot response; EventSource reconnects using Last-Event-ID.
    events=list(events_after(t,after)[:100])
    def produce():
        yield "retry: 1500\n\n"
        for e in events:yield f"id: {e.seq}\nevent: {e.kind}\ndata: {json.dumps(e.payload,ensure_ascii=False)}\n\n"
        yield ": heartbeat\n\n"
    response=StreamingHttpResponse(produce(),content_type="text/event-stream")
    response["Cache-Control"]="no-store";response["X-Accel-Buffering"]="no";return response

@session_or_bearer
@require_POST
def cancel(request,task_id):
    user,key=principal(request,"tasks:write")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    task=task_for(user,key,task_id)
    if task.state!="queued":return error("UNSUPPORTED","لغو اجرای فعال تأیید نشده",409)
    try:task=transition(task.pk,"cancelled")
    except Conflict:return error("CONFLICT","وضعیت تغییر کرده",409)
    return JsonResponse(info(task),status=202)
