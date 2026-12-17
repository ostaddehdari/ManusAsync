import hashlib,json
from datetime import timedelta
from django.db import transaction,connection
from django.utils import timezone
from apps.core.models import Task,ProviderAccount,Workspace,TaskAttachment,User,Membership,ApiKey,Conversation
from apps.quota.services import enforce
from apps.events.services import append_event

TERMINAL={"succeeded","failed","cancelled","unknown"}
_TRANSITIONS={"queued":{"running","cancelled"},"running":{"succeeded","failed","needs_input","unknown","cancel_requested"},"needs_input":{"queued","cancelled"},"cancel_requested":{"cancelled","unknown","failed"}}
class Conflict(ValueError):pass
class DispatchDenied(ValueError):pass

@transaction.atomic
def submit(conversation,actor,key,prompt,output_types,model,idempotency,attachment_ids=None):
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>20000:raise ValueError("Invalid prompt")
    if not isinstance(output_types,list) or not output_types or any(x not in ("text","audio","image","file") for x in output_types):raise ValueError("Invalid output")
    if model is not None and (not isinstance(model,str) or len(model)>100):raise ValueError("Invalid model")
    if not isinstance(idempotency,str) or not idempotency.strip() or len(idempotency)>100:raise ValueError("Idempotency required")
    Workspace.objects.select_for_update().get(pk=conversation.workspace_id)
    account=ProviderAccount.objects.select_for_update().get(pk=conversation.account_id)
    conversation=Conversation.objects.select_for_update().get(pk=conversation.pk)
    if account.state!="active" or account.workspace_id!=conversation.workspace_id or conversation.state!="active":raise ValueError("Invalid account or conversation")
    if key is not None and key.account_id!=account.id:raise ValueError("Key mismatch")
    from apps.artifacts.attachments import normalize_ids,available
    ids=normalize_ids([] if attachment_ids is None else attachment_ids)
    if ids and account.provider!="mock":raise ValueError("Live attachments unsupported")
    payload={"conversation":str(conversation.pk),"prompt":prompt,"output_types":output_types,"model":model}
    # Keep old idempotency fingerprints compatible for requests without attachments.
    if ids:payload["attachment_ids"]=ids
    fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    filt={"account":account,"idempotency_key":idempotency,"key":key}
    if key is None:filt["requester"]=actor
    old=Task.objects.filter(**filt).first()
    if old:
        if old.fingerprint!=fingerprint:raise Conflict("Idempotency conflict")
        return old,False
    declared=account.capability.get("outputs",[])
    if account.provider=="mock" and not declared:declared=["text","audio","image","file"]
    if not set(output_types)<=set(declared):raise ValueError("Unsupported output")
    if account.provider=="mock" and model not in (None,"","mock"):raise ValueError("Unsupported model")
    if account.provider=="manus" and model not in (None,"","lite","standard"):raise ValueError("Unsupported model")
    attachments=available(conversation,actor,key,ids) if ids else []
    enforce(account,key)
    task=Task.objects.create(conversation=conversation,account=account,key=key,requester=actor,prompt=prompt,output_types=output_types,model=model or "",idempotency_key=idempotency,fingerprint=fingerprint)
    if attachments:
        from apps.artifacts.services import bytes_limit
        if sum(a.bytes for a in attachments)>bytes_limit(task):raise ValueError("Attachment quota")
        for a in attachments:
            if a.task_id is None:
                a.task=task
                a.draft_conversation=None;a.draft_requester=None;a.draft_key=None
                a.save(update_fields=["task","draft_conversation","draft_requester","draft_key"])
        TaskAttachment.objects.bulk_create([TaskAttachment(task=task,artifact=a) for a in attachments])
    append_event(task.pk,"status",{"state":"queued"})
    return task,True

@transaction.atomic
def claim(lease_seconds=60):
    q=Task.objects.filter(state="queued").order_by("created_at")
    q=q.select_for_update(skip_locked=True) if connection.features.has_select_for_update_skip_locked else q.select_for_update()
    task=q.first()
    if task is None:return None
    task.state="running";task.attempts+=1;task.started_at=timezone.now();task.lease_until=timezone.now()+timedelta(seconds=lease_seconds)
    task.save(update_fields=["state","attempts","started_at","lease_until"])
    append_event(task.pk,"status",{"state":"running"})
    return task

@transaction.atomic
def mark_dispatched(task_id):
    task=Task.objects.select_for_update().get(pk=task_id)
    if task.state!="running" or task.dispatch_started_at:raise Conflict("Unsafe repeated dispatch")
    # Lock and re-read authorization at the last pre-dispatch boundary. Revocation
    # committed before this boundary prevents network dispatch; an already-dispatched
    # upstream task cannot be promised cancelled.
    account_id=task.account_id
    workspace_id=ProviderAccount.objects.values_list("workspace_id",flat=True).get(pk=account_id)
    workspace=Workspace.objects.select_for_update().get(pk=workspace_id)
    account=ProviderAccount.objects.select_for_update().get(pk=account_id)
    actor=User.objects.select_for_update().filter(pk=task.requester_id,is_active=True).first()
    membership=Membership.objects.select_for_update().filter(workspace=workspace,user_id=task.requester_id,status="active").first()
    conv=Conversation.objects.select_for_update().get(pk=task.conversation_id)
    if not actor or not membership or workspace.status!="active" or account.workspace_id!=workspace.pk or account.state!="active" or account.created_by_id!=actor.pk or conv.owner_id!=actor.pk or conv.workspace_id!=workspace.pk or conv.account_id!=account.pk or conv.state!="active":
        raise DispatchDenied("AUTHORIZATION_REVOKED")
    if task.key_id:
        key=ApiKey.objects.select_for_update().filter(pk=task.key_id,account=account,created_by=actor,status="active").first()
        if not key or "tasks:write" not in key.scopes or (key.expires_at and key.expires_at<=timezone.now()):
            raise DispatchDenied("AUTHORIZATION_REVOKED")
        if TaskAttachment.objects.filter(task=task).exists() and not {"files:write","artifacts:read"}<=set(key.scopes):
            raise DispatchDenied("AUTHORIZATION_REVOKED")
    task.account=account
    task.dispatch_started_at=timezone.now();task.save(update_fields=["dispatch_started_at"])
    return task

@transaction.atomic
def transition(task_id,new_state,error_code=""):
    task=Task.objects.select_for_update().get(pk=task_id)
    if new_state not in _TRANSITIONS.get(task.state,set()):raise Conflict("Invalid transition")
    task.state=new_state;task.error_code=error_code
    if new_state in TERMINAL:task.finished_at=timezone.now();task.lease_until=None
    task.save(update_fields=["state","error_code","finished_at","lease_until"])
    if error_code:append_event(task.pk,"error",{"code":error_code})
    append_event(task.pk,"done" if new_state in TERMINAL else "status",{"state":new_state})
    return task

@transaction.atomic
def recover_expired(max_attempts=3):
    q=Task.objects.select_for_update().filter(state="running",lease_until__lt=timezone.now())
    changed=0
    for task in q:
        if task.dispatch_started_at:
            transition(task.pk,"unknown","AMBIGUOUS_DISPATCH")
        elif task.attempts>=max_attempts:
            transition(task.pk,"failed","RETRY_LIMIT")
        else:
            task.state="queued";task.lease_until=None;task.save(update_fields=["state","lease_until"])
            append_event(task.pk,"status",{"state":"queued"})
        changed+=1
    return changed
