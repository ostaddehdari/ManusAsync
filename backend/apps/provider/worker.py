import asyncio
import os
from asgiref.sync import sync_to_async
from django.conf import settings
from apps.core.models import Task,UsageEvent,Message,Conversation
from django.db import transaction
from django.db.models import Max
from apps.tasks.services import claim,mark_dispatched,transition,DispatchDenied
from apps.events.services import append_event
from manusasync import MockProvider,TaskRequest,ProviderError
from manusasync.live import ManusProvider
from apps.accounts.services import cipher
from apps.core.models import CredentialRef
from django.utils import timezone

async def run_mock(task,attachments=()):
    provider=MockProvider()
    upstream=await provider.submit(TaskRequest(task.prompt,tuple(task.output_types),model=task.model or None,idempotency_key=str(task.pk),attachments=attachments))
    events=[e async for e in provider.events(upstream.id)]
    files=[]
    for a in await provider.artifacts(upstream.id):
        files.append((a,await provider.download(upstream.id,a.id)))
    return upstream,events,files

async def run_live(task,secret):
    provider=ManusProvider(enabled=True,key=secret)
    upstream=await provider.submit(TaskRequest(task.prompt,tuple(task.output_types),model=task.model or None,idempotency_key=str(task.pk)))
    await sync_to_async(Task.objects.filter(pk=task.pk).update)(provider_ref=upstream.id)
    # Bounded polling. Never re-submit a timed-out or ambiguous create.
    for _ in range(8):
        status=await provider.get_task(upstream.id)
        if str(status.status) not in ("queued","running"):
            events=[e async for e in provider.events(upstream.id)]
            return status,events,[]
        await asyncio.sleep(2)
    raise ProviderError("POLL_PENDING","Provider result still pending")

def record_message(task,role,content):
    with transaction.atomic():
        conv=Conversation.objects.select_for_update().get(pk=task.conversation_id)
        ordinal=(Message.objects.filter(conversation=conv).aggregate(n=Max("ordinal"))["n"] or 0)+1
        Message.objects.create(conversation=conv,role=role,content=content,ordinal=ordinal)

def execute_one():
    task=claim(lease_seconds=600)
    if task is None:return None
    is_mock=task.account.provider=="mock" and settings.MANUS_ALLOW_MOCK
    live_allowed=(task.account.provider=="manus" and not settings.MANUS_OFFLINE_STAGING and os.environ.get("MANUS_LIVE_ENABLED")=="1" and task.account.capability.get("verified_live") is True)
    if not (is_mock or live_allowed):
        return transition(task.pk,"failed","LIVE_GATE_PENDING")
    try:
        from apps.artifacts.attachments import load_inputs
        try:
            attachments=load_inputs(task)
        except (ValueError,OSError,ProviderError):
            return transition(task.pk,"failed","ATTACHMENT_UNAVAILABLE")
        if attachments and not is_mock:
            return transition(task.pk,"failed","LIVE_ATTACHMENTS_UNSUPPORTED")
        try:
            task=mark_dispatched(task.pk)
        except DispatchDenied:
            return transition(task.pk,"failed","AUTHORIZATION_REVOKED")
        # A credential/account change between claim and dispatch must not revive
        # a previously valid live gate.
        if not is_mock and task.account.capability.get("verified_live") is not True:
            return transition(task.pk,"failed","LIVE_GATE_PENDING")
        if is_mock:
            upstream,events,files=asyncio.run(run_mock(task,attachments))
        else:
            ref=CredentialRef.objects.get(account=task.account,status="active")
            if ref.expires_at and ref.expires_at<=timezone.now():
                return transition(task.pk,"failed","CREDENTIAL_EXPIRED")
            secret=cipher().decrypt(bytes(ref.encrypted_secret)).decode()
            upstream,events,files=asyncio.run(run_live(task,secret))
        Task.objects.filter(pk=task.pk).update(provider_ref=upstream.id)
        text=[]
        for event in events:
            if event.kind=="attachments":
                append_event(task.pk,"attachments",{"count":len(attachments)},str(event.seq))
            if event.kind in ("delta","assistant_message") and event.text:
                append_event(task.pk,"delta",{"text":event.text},str(event.seq));text.append(event.text)
        if files:
            from apps.artifacts.services import save_artifact
            for meta,data in files:
                artifact=save_artifact(task,meta.filename,meta.mime_type,data,meta.sha256)
                append_event(task.pk,"artifact",{"artifact_id":str(artifact.pk),"mime":artifact.mime,"filename":artifact.filename})
        if str(upstream.status)!="succeeded":
            state=str(upstream.status)
            return transition(task.pk,state if state in ("failed","needs_input","unknown") else "unknown","UPSTREAM_NOT_COMPLETE")
        record_message(task,"user",task.prompt)
        if text:record_message(task,"assistant","".join(text))
        UsageEvent.objects.get_or_create(task=task,metric="requests",source="observed",defaults={"workspace":task.account.workspace,"account":task.account,"key":task.key,"amount":1})
        return transition(task.pk,"succeeded")
    except ProviderError as e:
        return transition(task.pk,"unknown",e.code)
    except Exception:
        return transition(task.pk,"unknown","WORKER_FAILURE")
