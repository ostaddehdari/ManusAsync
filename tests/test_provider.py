import asyncio
import hashlib
import io
import unittest
import wave

from manusasync import MockProvider, ProviderError, TaskRequest, TaskStatus


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.p = MockProvider()

    async def test_output_types_and_artifact_integrity(self):
        self.assertTrue(await self.p.check())
        self.assertEqual(await self.p.capabilities(), {"text", "audio", "image", "file"})
        task = await self.p.submit(TaskRequest("سلام", ("text", "audio", "image", "file")))
        events = [e async for e in self.p.events(task.id)]
        self.assertEqual(task.status, TaskStatus.SUCCEEDED)
        self.assertEqual(events[-1].status, TaskStatus.SUCCEEDED)
        self.assertEqual([e.seq for e in events], list(range(1, len(events)+1)))
        self.assertEqual("".join(e.text for e in events if e.kind == "delta"), "پاسخ آزمایشی آفلاین")
        files = await self.p.artifacts(task.id)
        self.assertEqual({a.mime_type for a in files}, {"audio/wav", "image/png", "text/plain"})
        for a in files:
            b = await self.p.download(task.id, a.id)
            self.assertEqual(a.size, len(b))
            self.assertEqual(a.sha256, hashlib.sha256(b).hexdigest())
            if a.mime_type == "audio/wav":
                with wave.open(io.BytesIO(b)) as w:
                    self.assertEqual(w.getframerate(), 8000)
            elif a.mime_type == "image/png":
                self.assertTrue(b.startswith(b"\x89PNG\r\n\x1a\n"))

    async def test_resume_and_followup(self):
        t = await self.p.submit(TaskRequest("one"))
        full = [e async for e in self.p.events(t.id)]
        resumed = [e async for e in self.p.events(t.id, after=2)]
        self.assertEqual(resumed, full[2:])
        t2 = await self.p.submit(TaskRequest("two", conversation_id=t.conversation_id))
        self.assertNotEqual(t.id, t2.id)
        self.assertEqual(t.conversation_id, t2.conversation_id)

    async def test_idempotency_concurrent_and_conflict(self):
        r = TaskRequest("same", idempotency_key="synthetic-1")
        results = await asyncio.gather(*(self.p.submit(r) for _ in range(10)))
        self.assertEqual(len({t.id for t in results}), 1)
        with self.assertRaisesRegex(ProviderError, "different request"):
            await self.p.submit(TaskRequest("changed", idempotency_key="synthetic-1"))

    async def test_negative_cases(self):
        with self.assertRaises(ProviderError):
            TaskRequest(" ")
        with self.assertRaises(ProviderError):
            await self.p.submit(TaskRequest("x", ("video",)))
        with self.assertRaises(ProviderError):
            await self.p.submit(TaskRequest("x", model="real"))
        with self.assertRaises(ProviderError):
            await self.p.submit(TaskRequest("x", conversation_id="unknown"))
        with self.assertRaises(ProviderError):
            await self.p.get_task("unknown")

    async def test_artifact_task_and_instance_isolation(self):
        a = await self.p.submit(TaskRequest("a", ("file",)))
        b = await self.p.submit(TaskRequest("b", ("file",)))
        artifact = (await self.p.artifacts(a.id))[0]
        with self.assertRaises(ProviderError):
            await self.p.download(b.id, artifact.id)
        with self.assertRaises(ProviderError):
            await MockProvider().get_task(a.id)

    async def test_invalid_cursor(self):
        t = await self.p.submit(TaskRequest("x"))
        with self.assertRaises(ProviderError):
            _ = [e async for e in self.p.events(t.id, -1)]
