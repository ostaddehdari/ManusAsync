from django.http import JsonResponse
from django.views.decorators.http import require_GET
from apps.workspaces.access import accessible_workspaces, membership_for
from apps.identity.views import error

@require_GET
def list_workspaces(request):
    if not request.user.is_authenticated:
        return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    return JsonResponse({"results":[{"id":str(w.pk),"name":w.name} for w in accessible_workspaces(request.user)]})

@require_GET
def workspace_detail(request,workspace_id):
    if not request.user.is_authenticated:
        return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    membership=membership_for(request.user,workspace_id)
    return JsonResponse({"id":str(workspace_id),"name":membership.workspace.name,"role":membership.role})
