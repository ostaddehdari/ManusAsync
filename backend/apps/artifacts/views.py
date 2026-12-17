from django.http import Http404,JsonResponse,FileResponse
from django.views.decorators.http import require_GET,require_POST,require_http_methods
from django.db.models import Q
from apps.api.access import principal,task_for,tasks_for,conversation_for,conversations_for
from apps.tasks.views import session_or_bearer
from apps.artifacts.services import artifact_path,delete_artifact,save_artifact,bytes_limit,save_draft,account_bytes_limit
from apps.core.models import Artifact
from apps.identity.views import error

def info(a):return {"id":str(a.pk),"filename":a.filename,"mime":a.mime,"bytes":a.bytes,"sha256":a.sha256,"status":a.status,"origin":a.origin}

@require_GET
def collection(request,task_id):
    user,key=principal(request,"artifacts:read")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    task=task_for(user,key,task_id)
    return JsonResponse({"results":[info(a) for a in Artifact.objects.filter(task=task,status="active")]})

def scoped_artifacts(user,key):
    draft=Q(task__isnull=True,draft_conversation__in=conversations_for(user,key),draft_requester=user)
    if key:draft &= Q(draft_key=key)
    return Artifact.objects.filter(Q(task__in=tasks_for(user,key))|draft)

def visible(user,key,artifact_id):
    a=scoped_artifacts(user,key).filter(pk=artifact_id,status="active").first()
    if not a:raise Http404
    return a

@require_GET
def download(request,artifact_id):
    user,key=principal(request,"artifacts:read")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    a=visible(user,key,artifact_id)
    try:r=FileResponse(artifact_path(a).open("rb"),as_attachment=True,filename=a.filename,content_type=a.mime)
    except (OSError,ValueError):raise Http404
    r["Cache-Control"]="no-store";r["X-Content-Type-Options"]="nosniff";return r

@require_GET
def preview(request,artifact_id):
    user,key=principal(request,"artifacts:read")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    a=visible(user,key,artifact_id)
    # Inline only known passive image/audio output. Never render SVG, PDF, HTML,
    # uploaded input or a quarantined/deleted file as same-origin document.
    if a.origin!="output" or a.mime not in {"image/png","image/jpeg","audio/wav","audio/mpeg"}:raise Http404
    try:r=FileResponse(artifact_path(a).open("rb"),as_attachment=False,filename=a.filename,content_type=a.mime)
    except (OSError,ValueError):raise Http404
    r["Cache-Control"]="no-store";r["X-Content-Type-Options"]="nosniff"
    r["Content-Security-Policy"]="default-src 'none'; sandbox"
    return r

@session_or_bearer
@require_POST
def delete(request,artifact_id):
    user,key=principal(request,"files:write")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    a=scoped_artifacts(user,key).filter(pk=artifact_id,status__in=("active","quarantined","rejected")).first()
    if not a:raise Http404
    delete_artifact(a);return JsonResponse({"status":"deleted"})

@session_or_bearer
@require_http_methods(["GET","POST"])
def upload(request):
    user,key=principal(request,"files:write")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    if request.method=="GET":
        c=conversation_for(user,key,request.GET.get("conversation_id"))
        rows=scoped_artifacts(user,key).filter(task__isnull=True,draft_conversation=c,status__in=("active","quarantined","rejected")).order_by("created_at")[:5]
        return JsonResponse({"results":[info(a) for a in rows]})
    try:
        f=request.FILES["file"]
        task_id=request.POST.get("task_id");conversation_id=request.POST.get("conversation_id")
        if bool(task_id)==bool(conversation_id):raise ValueError("Choose one upload scope")
        if task_id:
            t=task_for(user,key,task_id);limit=bytes_limit(t)
        else:
            c=conversation_for(user,key,conversation_id);limit=account_bytes_limit(c.account,key)
        if f.size>limit:return error("FILE_TOO_LARGE","حجم فایل بیش از حد مجاز است",413)
        data=f.read(limit+1)
        a=save_artifact(t,f.name,f.content_type,data,status="quarantined",origin="input") if task_id else save_draft(c,user,key,f.name,f.content_type,data)
        return JsonResponse(info(a),status=201)
    except (ValueError,UnicodeError,KeyError):return error("INVALID_FILE","فایل نامعتبر است",422)


@require_GET
def upload_status(request,artifact_id):
    user,key=principal(request,"files:write")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    a=scoped_artifacts(user,key).filter(pk=artifact_id,origin="input").first()
    if not a:raise Http404
    return JsonResponse(info(a))
