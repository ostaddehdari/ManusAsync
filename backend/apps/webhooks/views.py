import json,re
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from apps.core.models import WebhookSubscription
from apps.workspaces.access import accessible_workspaces,membership_for
from apps.webhooks.services import validate_destination
from apps.identity.views import error

@require_http_methods(["GET","POST"])
def collection(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    if request.method=="GET":
        return JsonResponse({"results":[{"id":str(s.pk),"events":s.events,"enabled":s.enabled} for s in WebhookSubscription.objects.filter(workspace__in=accessible_workspaces(request.user),workspace__membership__user=request.user,workspace__membership__role__in=["owner","admin"])[:100]]})
    try:
        data=json.loads(request.body);m=membership_for(request.user,data["workspace_id"],["owner","admin"])
        url=data["url"];validate_destination(url)
        ref=data["secret_ref"]
        if not re.fullmatch(r"MANUS_WEBHOOK_SECRET_"+m.workspace.pk.hex.upper()+r"_[A-Z0-9_]{1,40}",ref):raise ValueError
        events=data["events"]
        if not isinstance(events,list) or not events or any(x not in ("done","status","error") for x in events):raise ValueError
        s=WebhookSubscription.objects.create(workspace=m.workspace,target_url=url,secret_ref=ref,events=events,enabled=data.get("enabled") is True)
        return JsonResponse({"id":str(s.pk),"events":s.events,"enabled":s.enabled},status=201)
    except (ValueError,TypeError,KeyError):return error("INVALID_WEBHOOK","مقصد یا تنظیمات معتبر نیست",422)
