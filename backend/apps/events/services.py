from django.db import transaction
from django.db.models import Max
from apps.core.models import Task, TaskEvent
ALLOWED={"delta":{"text"},"status":{"state"},"error":{"code"},"artifact":{"artifact_id","mime","filename"},"done":{"state"},"attachments":{"count"}}
@transaction.atomic
def append_event(task_id,kind,payload,upstream_ref=None):
    if kind not in ALLOWED or not isinstance(payload,dict) or set(payload)-ALLOWED[kind]:
        raise ValueError("Invalid event")
    task=Task.objects.select_for_update().get(pk=task_id)
    if upstream_ref:
        existing=TaskEvent.objects.filter(task=task,upstream_event_ref=upstream_ref).first()
        if existing:return existing
    seq=(TaskEvent.objects.filter(task=task).aggregate(n=Max("seq"))["n"] or 0)+1
    event=TaskEvent.objects.create(task=task,seq=seq,kind=kind,payload=payload,upstream_event_ref=upstream_ref)
    from apps.webhooks.services import enqueue
    enqueue(event)
    return event

def events_after(task,after=0):
    if not isinstance(after,int) or after<0:raise ValueError("Invalid cursor")
    return TaskEvent.objects.filter(task=task,seq__gt=after).order_by("seq")
