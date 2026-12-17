from django.http import Http404,JsonResponse,FileResponse
from django.views.decorators.http import require_GET,require_POST
from apps.api.access import principal,task_for,tasks_for
from apps.tasks.views import session_or_bearer
from apps.artifacts.services import artifact_path,delete_artifact,save_artifact,bytes_limit
from apps.core.models import Artifact
from apps.identity.views import error

def info(a):return {"id":str(a.pk),"filename":a.filename,"mime":a.mime,"bytes":a.bytes,"sha256":a.sha256,"status":a.status,"origin":a.origin}

@require_GET
def collection(request,task_id):
    user,key=principal(request,"artifacts:read")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    task=task_for(user,key,task_id)
    return JsonResponse({"results":[info(a) for a in Artifact.objects.filter(task=task,status="active")]})

def visible(user,key,artifact_id):
    a=Artifact.objects.filter(pk=artifact_id,task__in=tasks_for(user,key),status="active").first()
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

@session_or_bearer
@require_POST
def delete(request,artifact_id):
    user,key=principal(request,"files:write")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    a=Artifact.objects.filter(pk=artifact_id,task__in=tasks_for(user,key),status__in=("active","quarantined","rejected")).first()
    if not a:raise Http404
    delete_artifact(a);return JsonResponse({"status":"deleted"})

@session_or_bearer
@require_POST
def upload(request):
    user,key=principal(request,"files:write")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    try:
        t=task_for(user,key,request.POST["task_id"]);f=request.FILES["file"]
        limit=bytes_limit(t)
        if f.size>limit:return error("FILE_TOO_LARGE","حجم فایل بیش از حد مجاز است",413)
        a=save_artifact(t,f.name,f.content_type,f.read(limit+1),status="quarantined",origin="input")
        return JsonResponse(info(a),status=201)
    except (ValueError,UnicodeError,KeyError):return error("INVALID_FILE","فایل نامعتبر است",422)


@require_GET
def upload_status(request,artifact_id):
    user,key=principal(request,"files:write")
    if not user:return error("UNAUTHORIZED","مجوز کافی نیست",401)
    a=Artifact.objects.filter(pk=artifact_id,task__in=tasks_for(user,key),origin="input").first()
    if not a:raise Http404
    return JsonResponse(info(a))
