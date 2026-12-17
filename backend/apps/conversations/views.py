import json
from django.http import JsonResponse,Http404
from django.db import transaction
from django.views.decorators.http import require_http_methods
from apps.api.access import conversations_for,conversation_for
from apps.accounts.services import account_for
from apps.core.models import Conversation,Message,Project
from apps.identity.views import error
from apps.workspaces.access import accessible_workspaces

def serialize(c):return {"id":str(c.pk),"title":c.title,"account_id":str(c.account_id),"updated_at":c.updated_at}

@require_http_methods(["GET","POST"])
def collection(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    if request.method=="GET":return JsonResponse({"results":[serialize(c) for c in conversations_for(request.user).order_by("-updated_at")[:100]]})
    try:
        data=json.loads(request.body);title=data.get("title","گفتگوی جدید").strip()
        if not title or len(title)>200:raise ValueError
        account=account_for(request.user,data["account_id"])
        if account.state!="active":return error("ACCOUNT_INACTIVE","حساب فعال نیست",409)
        c=Conversation.objects.create(workspace=account.workspace,owner=request.user,account=account,title=title)
        return JsonResponse(serialize(c),status=201)
    except (ValueError,TypeError,KeyError,AttributeError):return error("INVALID_REQUEST","اطلاعات نامعتبر است",400)

@require_http_methods(["GET"])
def detail(request,conversation_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    c=conversation_for(request.user,None,conversation_id)
    return JsonResponse({**serialize(c),"messages":[{"id":str(m.pk),"role":m.role,"content":m.content,"ordinal":m.ordinal} for m in Message.objects.filter(conversation=c).order_by("ordinal")[:500]]})

@require_http_methods(["GET","POST"])
def projects(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    if request.method=="GET":return JsonResponse({"results":[{"id":str(p.pk),"title":p.title} for p in Project.objects.filter(workspace__in=accessible_workspaces(request.user),owner=request.user,archived_at__isnull=True)[:100]]})
    try:
        data=json.loads(request.body);title=data["title"].strip();workspace=accessible_workspaces(request.user).get(pk=data["workspace_id"])
        if not title or len(title)>200:raise ValueError
        p=Project.objects.create(workspace=workspace,owner=request.user,title=title)
        return JsonResponse({"id":str(p.pk),"title":p.title},status=201)
    except (ValueError,TypeError,KeyError,AttributeError):return error("INVALID_REQUEST","اطلاعات نامعتبر است",400)
    except Exception as exc:
        from apps.core.models import Workspace
        if isinstance(exc,Workspace.DoesNotExist):raise Http404
        raise
