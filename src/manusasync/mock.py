"""Offline deterministic fixture provider. Never contacts Manus or creates real AI output."""
from __future__ import annotations

import asyncio
import hashlib
import io
import struct
import wave
import zlib
from uuid import uuid4

from .provider import Artifact, Event, ProviderError, Task, TaskRequest, TaskStatus


def _wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 800)
    return buf.getvalue()


def _png() -> bytes:
    def chunk(tag: bytes, content: bytes) -> bytes:
        return struct.pack(">I", len(content)) + tag + content + struct.pack(">I", zlib.crc32(tag + content))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x00\x80\x80"))
            + chunk(b"IEND", b""))


class MockProvider:
    """In-memory test fixture; completion is immediate, event replay is async.

    One instance is one isolated account context. Not suitable for production.
    """
    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._events: dict[str, tuple[Event, ...]] = {}
        self._files: dict[str, dict[str, tuple[Artifact, bytes]]] = {}
        self._keys: dict[str, tuple[TaskRequest, str]] = {}
        self._conversations: set[str] = set()
        self._lock = asyncio.Lock()

    async def check(self) -> bool:
        return True  # offline fixture is available, not a live provider check

    async def capabilities(self) -> frozenset[str]:
        return frozenset({"text", "audio", "image", "file"})

    async def submit(self, request: TaskRequest) -> Task:
        if not set(request.output_types) <= await self.capabilities():
            raise ProviderError("UNSUPPORTED_OUTPUT", "Requested fixture output is unsupported")
        if request.model not in (None, "mock"):
            raise ProviderError("UNSUPPORTED_MODEL", "Only mock model is available")
        async with self._lock:
            key = request.idempotency_key
            if key and key in self._keys:
                old, tid = self._keys[key]
                if old != request:
                    raise ProviderError("IDEMPOTENCY_CONFLICT", "Key is bound to a different request")
                return self._tasks[tid]
            if request.conversation_id is not None and request.conversation_id not in self._conversations:
                raise ProviderError("NOT_FOUND", "Conversation not found")
            cid = request.conversation_id or str(uuid4())
            tid = str(uuid4())
            self._conversations.add(cid)
            events: list[Event] = []
            files: dict[str, tuple[Artifact, bytes]] = {}
            def add(kind: str, **kwargs) -> None:
                events.append(Event(len(events) + 1, kind, **kwargs))
            add("status", status=TaskStatus.QUEUED)
            add("status", status=TaskStatus.RUNNING)
            if request.attachments:
                add("attachments", text=str(len(request.attachments)))
            if "text" in request.output_types:
                add("delta", text="پاسخ ")
                add("delta", text="آزمایشی آفلاین")
                add("text", text="پاسخ آزمایشی آفلاین")
            fixtures = {
                "audio": ("sample.wav", "audio/wav", _wav),
                "image": ("sample.png", "image/png", _png),
                "file": ("sample.txt", "text/plain", lambda: "نمونه فایل آفلاین".encode()),
            }
            for kind in request.output_types:
                if kind == "text":
                    continue
                name, mime, factory = fixtures[kind]
                data = factory()
                a = Artifact(str(uuid4()), name, mime, len(data), hashlib.sha256(data).hexdigest())
                files[a.id] = (a, data)
                add("artifact", artifact=a)
            add("status", status=TaskStatus.SUCCEEDED)
            task = Task(tid, cid, TaskStatus.SUCCEEDED)
            self._tasks[tid] = task
            self._events[tid] = tuple(events)
            self._files[tid] = files
            if key:
                self._keys[key] = (request, tid)
            return task

    async def get_task(self, task_id: str) -> Task:
        if task_id not in self._tasks:
            raise ProviderError("NOT_FOUND", "Task not found")
        return self._tasks[task_id]

    async def events(self, task_id: str, after: int = 0):
        await self.get_task(task_id)
        if after < 0:
            raise ProviderError("INVALID_CURSOR", "Cursor must be nonnegative")
        for event in self._events[task_id]:
            if event.seq > after:
                await asyncio.sleep(0)
                yield event

    async def artifacts(self, task_id: str) -> tuple[Artifact, ...]:
        await self.get_task(task_id)
        return tuple(a for a, _ in self._files[task_id].values())

    async def download(self, task_id: str, artifact_id: str) -> bytes:
        await self.get_task(task_id)
        try:
            return self._files[task_id][artifact_id][1]
        except KeyError:
            raise ProviderError("NOT_FOUND", "Artifact not found") from None

