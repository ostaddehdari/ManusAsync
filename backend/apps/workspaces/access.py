from django.http import Http404
from django.core.exceptions import ValidationError
from apps.core.models import Membership, Workspace

def accessible_workspaces(user):
    if not user.is_authenticated or not user.is_active:
        return Workspace.objects.none()
    return Workspace.objects.filter(status="active",membership__user=user,membership__status="active").distinct()

def membership_for(user, workspace_id, roles=None):
    query=Membership.objects.filter(user=user,user__is_active=True,workspace_id=workspace_id,workspace__status="active",status="active")
    if roles:
        query=query.filter(role__in=roles)
    try:
        return query.get()
    except (Membership.DoesNotExist,ValidationError):
        raise Http404
