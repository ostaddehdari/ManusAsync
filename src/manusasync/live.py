"""Opt-in Manus v2 adapter using documented API-key authentication.

No browser-session credentials, raw HAR replay, or automatic POST retries.
Text-only contract; artifact and multi-turn support intentionally deferred.
"""
import asyncio
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from .provider import Event, ProviderError, Task, TaskRequest, TaskStatus

BASE = "https://api.manus.ai/v2/"
STATUS = {
    "running": TaskStatus.RUNNING, "waiting": TaskStatus.NEEDS_INPUT,
    "error": TaskStatus.FAILED, "deleted": TaskStatus.CANCELLED,
}

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def _request(method, endpoint, params, body, key):
    url = BASE + endpoint
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"x-manus-api-key": key, "Content-Type": "application/json",
                 "Accept": "application/json"})
    try:
        with urllib.request.build_opener(_NoRedirect()).open(req, timeout=20) as response:
            raw = response.read(8_000_001)
    except urllib.error.HTTPError as exc:
        # Deliberately exclude upstream body, headers, URL and credentials.
        raise ProviderError(f"HTTP_{exc.code}", "Manus request rejected") from None
    except (OSError, urllib.error.URLError):
        raise ProviderError("NETWORK", "Manus connection failed; POST outcome may be unknown") from None
    if len(raw) > 8_000_000:
        raise ProviderError("RESPONSE_LIMIT", "Manus response too large")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ProviderError("PROTOCOL", "Invalid JSON from Manus") from None
    if not isinstance(data, dict) or data.get("ok") is not True:
        raise ProviderError("UPSTREAM", "Manus did not report success")
    return data

class ManusProvider:
    def __init__(self, *, enabled=False, key=None, transport=None):
        self._enabled = enabled
        self._key = key if key is not None else os.environ.get("MANUS_API_KEY")
        self._transport = transport or _request
        self._tasks = set()
        self._submissions = {}
        self._lock = asyncio.Lock()

    async def _call(self, method, endpoint, params=None, body=None):
        if not self._enabled:
            raise ProviderError("LIVE_DISABLED", "Live Manus requires explicit opt-in")
        if not self._key or not self._key.strip() or any(c in self._key for c in "\r\n"):
            raise ProviderError("AUTH_REQUIRED", "Set MANUS_API_KEY securely")
        result = await asyncio.to_thread(self._transport, method, endpoint, params, body, self._key)
        if not isinstance(result, dict) or result.get("ok") is not True:
            raise ProviderError("PROTOCOL", "Invalid provider response envelope")
        return result

    async def check(self):
        await self._call("GET", "task.list", {"limit": 1})
        return True

    async def capabilities(self):
        return frozenset({"text"})

    def _owned(self, task_id):
        if task_id not in self._tasks:
            raise ProviderError("NOT_TRACKED", "Task not submitted by this adapter instance")

    async def submit(self, request: TaskRequest):
        if request.output_types != ("text",) or request.conversation_id is not None or request.attachments:
            raise ProviderError("UNSUPPORTED", "This stage supports new text tasks only")
        if request.model not in (None, "lite", "standard"):
            raise ProviderError("UNSUPPORTED", "Supported profiles: lite, standard")
        token = request.idempotency_key
        async with self._lock:
            if token and token in self._submissions:
                previous, task = self._submissions[token]
                if previous != request:
                    raise ProviderError("IDEMPOTENCY_CONFLICT", "Key already used for another request")
                if task is None:
                    raise ProviderError("OUTCOME_UNKNOWN", "Do not repeat ambiguous submissions")
                return task
            if token:
                self._submissions[token] = (request, None)
            data = await self._call("POST", "task.create", body={
                "message": {"content": request.prompt},
                "agent_profile": request.model or "lite",
                "share_visibility": "private", "clear_connectors": True,
                "interactive_mode": False,
            })
            task_id = data.get("task_id")
            if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", task_id):
                raise ProviderError("PROTOCOL", "Missing or invalid task ID")
            task = Task(task_id, task_id, TaskStatus.QUEUED)
            self._tasks.add(task_id)
            if token:
                self._submissions[token] = (request, task)
            return task

    async def messages(self, task_id):
        self._owned(task_id)
        result, seen_ids, seen_cursors = [], set(), set()
        cursor = None
        for _ in range(100):
            params = {"task_id": task_id, "limit": 100, "order": "asc"}
            if cursor:
                params["cursor"] = cursor
            data = await self._call("GET", "task.listMessages", params)
            page = data.get("messages")
            if not isinstance(page, list):
                raise ProviderError("PROTOCOL", "Invalid message page")
            if len(page)>100:
                raise ProviderError("PROTOCOL", "Message page exceeds requested limit")
            for event in page:
                if not isinstance(event, dict) or not isinstance(event.get("id"), str) or not event["id"]:
                    raise ProviderError("PROTOCOL", "Invalid message ID")
                if "type" in event and not isinstance(event["type"],str):
                    raise ProviderError("PROTOCOL", "Invalid message type")
                if event.get("type")=="assistant_message" and not isinstance(event.get("assistant_message"),dict):
                    raise ProviderError("PROTOCOL", "Invalid assistant message")
                if event["id"] not in seen_ids:
                    result.append(event)
                    seen_ids.add(event["id"])
            if "has_more" in data and not isinstance(data["has_more"],bool):
                raise ProviderError("PROTOCOL", "Invalid pagination flag")
            if not data.get("has_more"):
                return result
            cursor = data.get("next_cursor")
            if not isinstance(cursor, str) or not cursor or cursor in seen_cursors:
                raise ProviderError("PROTOCOL", "Invalid pagination cursor")
            seen_cursors.add(cursor)
        raise ProviderError("PAGE_LIMIT", "Too many message pages")

    async def get_task(self, task_id):
        self._owned(task_id)
        detail = (await self._call("GET", "task.detail", {"task_id": task_id})).get("task")
        if not isinstance(detail, dict) or detail.get("id") != task_id:
            raise ProviderError("PROTOCOL", "Task detail mismatch")
        label=detail.get("status")
        if not isinstance(label,str):raise ProviderError("PROTOCOL", "Invalid task status")
        status = STATUS.get(label, TaskStatus.UNKNOWN)
        if detail.get("status") == "stopped":
            if detail.get("has_running_background_jobs"):
                status = TaskStatus.RUNNING
            else:
                messages = await self.messages(task_id)
                # A stop alone is not proof of a successful result.
                if any(m.get("type") == "error_message" for m in messages):
                    status = TaskStatus.FAILED
                elif any(m.get("type") == "user_stop" for m in messages):
                    status = TaskStatus.CANCELLED
                elif any(_result(m) for m in messages):
                    status = TaskStatus.SUCCEEDED
        return Task(task_id, task_id, status)

    async def events(self, task_id, after=0):
        if not isinstance(after, int) or after < 0:
            raise ProviderError("INVALID_CURSOR", "Cursor must be nonnegative")
        messages = await self.messages(task_id)
        for seq, message in enumerate(messages, 1):
            if seq <= after:
                continue
            kind = message.get("type", "unknown")
            assistant = message.get("assistant_message") or {}
            text = assistant.get("content") if kind == "assistant_message" else None
            yield Event(seq, kind, text if isinstance(text, str) else None)

    async def artifacts(self, task_id):
        self._owned(task_id)
        raise ProviderError("UNSUPPORTED", "Artifact verification deferred")

    async def download(self, task_id, artifact_id):
        self._owned(task_id)
        raise ProviderError("UNSUPPORTED", "Artifact downloads deferred")

def _result(message):
    payload = message.get("assistant_message") or {}
    return (message.get("type") == "assistant_message" and
            payload.get("delivery_kind") == "result" and
            isinstance(payload.get("content"), str) and bool(payload["content"].strip()))
