from django.http import Http404
from django.core.exceptions import PermissionDenied,ValidationError
from apps.core.models import Task,Conversation
from apps.accounts.services import accounts_for
from apps.keys.services import authenticate_key

def principal(request,scope):
    header=request.headers.get("Authorization","")
    if header:
        if not header.startswith("Bearer "):return None,None
        key=authenticate_key(header[7:],None)
        if key and scope not in key.scopes:raise PermissionDenied
        return (key.created_by,key) if key else (None,None)
    if request.user.is_authenticated and request.user.is_active:return request.user,None
    return None,None

def conversations_for(user,key=None):
    accounts=accounts_for(user)
    if key:accounts=accounts.filter(pk=key.account_id)
    return Conversation.objects.filter(owner=user,account__in=accounts,state="active")

def conversation_for(user,key,cid):
    try:return conversations_for(user,key).get(pk=cid)
    except (Conversation.DoesNotExist,ValueError,ValidationError):raise Http404

def tasks_for(user,key=None):
    q=Task.objects.filter(conversation__in=conversations_for(user,key))
    if key:q=q.filter(key=key)
    return q

def task_for(user,key,tid):
    try:return tasks_for(user,key).get(pk=tid)
    except (Task.DoesNotExist,ValueError,ValidationError):raise Http404
