"""Only clean, verified, scoped uploads may be attached to a synthetic task."""
import hashlib
from uuid import UUID
from django.db.models import Q
from apps.core.models import Artifact, TaskAttachment
from apps.artifacts.services import artifact_path, bytes_limit, validate, DEFAULT_MAX
from manusasync.provider import AttachmentInput

def normalize_ids(ids):
    if not isinstance(ids,list) or len(ids)>5 or any(not isinstance(x,str) for x in ids):
        raise ValueError("Invalid attachments")
    values=sorted(str(UUID(value)) for value in ids)
    if len(set(values))!=len(values):
        raise ValueError("Duplicate attachments")
    return values

def available(conversation,actor,key,ids):
    if key and not {"files:write","artifacts:read"} <= set(key.scopes):
        raise ValueError("Attachment scope required")
    existing=Q(task__conversation=conversation,task__requester=actor,task__account=conversation.account)
    draft=Q(task__isnull=True,draft_conversation=conversation,draft_requester=actor)
    if key:
        existing &= Q(task__key=key)
        draft &= Q(draft_key=key)
    q=Artifact.objects.select_for_update(of=("self",)).filter(existing|draft,pk__in=ids,origin="input",status="active")
    rows=list(q.order_by("pk"))
    if len(rows)!=len(ids):
        raise ValueError("Attachment unavailable")
    return rows

def load_inputs(task):
    rows=list(TaskAttachment.objects.filter(task=task).select_related("artifact","artifact__task").order_by("artifact_id"))
    result=[]; total=0; limit=bytes_limit(task)
    for ref in rows:
        a=ref.artifact; source=a.task
        if (source is None or a.status!="active" or a.origin!="input" or source.requester_id!=task.requester_id or
            source.conversation_id!=task.conversation_id or source.account_id!=task.account_id or
            (task.key_id and source.key_id!=task.key_id)):
            raise ValueError("Attachment unavailable")
        with artifact_path(a).open("rb") as stream:
            data=stream.read(min(limit,DEFAULT_MAX)+1)
        validate(a.mime,data,limit)
        total+=len(data)
        if total>limit or len(data)!=a.bytes or hashlib.sha256(data).hexdigest()!=a.sha256:
            raise ValueError("Attachment integrity or quota")
        result.append(AttachmentInput(str(a.pk),a.mime,a.sha256,data))
    return tuple(result)
