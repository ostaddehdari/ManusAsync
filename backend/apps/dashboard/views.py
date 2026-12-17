from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.db.models import Count,Sum
from apps.accounts.services import accounts_for
from apps.api.access import tasks_for
from apps.core.models import UsageEvent
from apps.identity.views import error
from apps.tasks.views import info

@require_GET
def overview(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    a=accounts_for(request.user)
    t=tasks_for(request.user)
    if request.GET.get("workspace"):
        a=a.filter(workspace_id=request.GET["workspace"]);t=t.filter(account__in=a)
    usage=UsageEvent.objects.filter(account__in=a).values("metric","source").annotate(total=Sum("amount")).order_by("metric","source")
    return JsonResponse({"accounts":a.count(),"active_accounts":a.filter(state="active").count(),"tasks":t.count(),"active_tasks":t.filter(state__in=["queued","running"]).count(),"states":list(t.values("state").annotate(count=Count("id"))),"usage":list(usage),"recent":[info(x) for x in t.order_by("-created_at")[:10]]})
