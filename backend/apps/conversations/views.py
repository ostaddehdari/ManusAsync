import json
from django.http import JsonResponse,Http404
from django.db import transaction
from django.db.models import Exists,OuterRef,Q
from django.core.exceptions import ValidationError
from django.views.decorators.http import require_http_methods
from apps.api.access import conversations_for,conversation_for
from apps.accounts.services import account_for
from apps.core.models import Conversation,Message,Project,Workspace,Task,ProviderAccount
from apps.identity.views import error
from apps.workspaces.access import accessible_workspaces

def serialize(c):return {"id":str(c.pk),"title":c.title,"account_id":str(c.account_id),"project_id":str(c.project_id) if c.project_id else None,"updated_at":c.updated_at}

@require_http_methods(["GET","POST"])
def collection(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    if request.method=="GET":
        q=conversations_for(request.user)
        try:
            if request.GET.get("account_id"):q=q.filter(account_id=request.GET["account_id"])
            if request.GET.get("project_id"):q=q.filter(project_id=request.GET["project_id"])
            needle=request.GET.get("q","").strip()
            if len(needle)>200:raise ValueError
            if needle:q=q.annotate(matched_message=Exists(Message.objects.filter(conversation_id=OuterRef("pk"),content__icontains=needle))).filter(Q(title__icontains=needle)|Q(matched_message=True))
            return JsonResponse({"results":[serialize(c) for c in q.order_by("-updated_at")[:100]]})
        except (ValidationError,ValueError):return error("INVALID_REQUEST","فیلتر نامعتبر است",422)
    try:
        data=json.loads(request.body);title=data.get("title","گفتگوی جدید").strip()
        if not title or len(title)>200:raise ValueError
        account=account_for(request.user,data["account_id"])
        if account.state!="active":return error("ACCOUNT_INACTIVE","حساب فعال نیست",409)
        project=None
        if data.get("project_id"):
            project=Project.objects.filter(pk=data["project_id"],workspace=account.workspace,owner=request.user,archived_at__isnull=True).first()
            if not project:raise Http404
        c=Conversation.objects.create(workspace=account.workspace,owner=request.user,account=account,title=title,project=project)
        return JsonResponse(serialize(c),status=201)
    except (ValueError,TypeError,KeyError,AttributeError,ValidationError):return error("INVALID_REQUEST","اطلاعات نامعتبر است",400)

@require_http_methods(["GET"])
def detail(request,conversation_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    c=conversation_for(request.user,None,conversation_id)
    try:
        after=int(request.GET.get("after",0))
        if after<0:raise ValueError
    except (ValueError,TypeError):return error("INVALID_REQUEST","cursor نامعتبر است",422)
    rows=list(Message.objects.filter(conversation=c,ordinal__gt=after).order_by("ordinal")[:101])
    messages=rows[:100]
    tasks=Task.objects.filter(conversation=c,state="succeeded").order_by("-created_at")[:100]
    return JsonResponse({**serialize(c),"messages":[{"id":str(m.pk),"role":m.role,"content":m.content,"ordinal":m.ordinal} for m in messages],
        "next_after":messages[-1].ordinal if len(rows)>100 else None,
        "completed_tasks":[{"id":str(t.pk)} for t in tasks]})

@require_http_methods(["GET","POST"])
def projects(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    if request.method=="GET":return JsonResponse({"results":[{"id":str(p.pk),"title":p.title,"workspace_id":str(p.workspace_id)} for p in Project.objects.filter(workspace__in=accessible_workspaces(request.user),owner=request.user,archived_at__isnull=True)[:100]]})
    try:
        data=json.loads(request.body);title=data["title"].strip();workspace=accessible_workspaces(request.user).get(pk=data["workspace_id"])
        if not title or len(title)>200:raise ValueError
        p=Project.objects.create(workspace=workspace,owner=request.user,title=title)
        return JsonResponse({"id":str(p.pk),"title":p.title,"workspace_id":str(p.workspace_id)},status=201)
    except (ValueError,TypeError,KeyError,AttributeError,ValidationError):return error("INVALID_REQUEST","اطلاعات نامعتبر است",400)
    except Workspace.DoesNotExist:raise Http404


@require_http_methods(["GET"])
def export_history(request,conversation_id):
    """Owner-only paginated portable history; private file downloads remain separate."""
    response=detail(request,conversation_id)
    if response.status_code==200:
        response["Content-Disposition"]="attachment; filename=conversation-history.json"
        response["Cache-Control"]="no-store"
    return response

@require_http_methods(["POST"])
def archive(request,conversation_id):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    c=conversation_for(request.user,None,conversation_id)
    with transaction.atomic():
        Workspace.objects.select_for_update().get(pk=c.workspace_id)
        ProviderAccount.objects.select_for_update().get(pk=c.account_id)
        c=Conversation.objects.select_for_update().get(pk=c.pk)
        if c.state!="active":raise Http404
        if Task.objects.filter(conversation=c,state__in=("queued","running","needs_input","cancel_requested")).exists():
            return error("CONFLICT","ابتدا وظایف فعال گفتگو را تعیین تکلیف کنید",409)
        c.state="archived";c.save(update_fields=["state","updated_at"])
    return JsonResponse({"status":"archived"})
