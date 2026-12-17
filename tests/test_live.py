import unittest
from manusasync.live import ManusProvider
from manusasync.provider import TaskRequest, TaskStatus, ProviderError

class FakeTransport:
    def __init__(self):
        self.calls = []
        self.fail = False
        self.status = "stopped"
        self.result = True
    def __call__(self, method, endpoint, params, body, key):
        self.calls.append((method, endpoint, params, body))
        if endpoint == "task.create":
            if self.fail:
                raise ProviderError("NETWORK", "ambiguous")
            return {"ok": True, "task_id": "test-task"}
        if endpoint == "task.detail":
            return {"ok": True, "task": {"id": "test-task", "status": self.status}}
        if endpoint == "task.listMessages":
            if not params.get("cursor"):
                return {"ok": True, "messages": [{"id":"1","type":"status_update"}],
                        "has_more":True,"next_cursor":"page2"}
            return {"ok": True, "messages": [{"id":"1","type":"status_update"},
                {"id":"2","type":"assistant_message","assistant_message":
                 {"content":"synthetic", "delivery_kind":"result" if self.result else "progress"}}]}
        return {"ok": True}

class LiveTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.transport = FakeTransport()
        self.p = ManusProvider(enabled=True, key="fake-test", transport=self.transport)

    async def test_disabled(self):
        p = ManusProvider(key="fake", transport=self.transport)
        with self.assertRaisesRegex(ProviderError, "opt-in"):
            await p.check()
        self.assertEqual(self.transport.calls, [])

    async def test_missing_credentials(self):
        p = ManusProvider(enabled=True, key="", transport=self.transport)
        with self.assertRaises(ProviderError) as e:
            await p.check()
        self.assertEqual(e.exception.code, "AUTH_REQUIRED")
        self.assertEqual(self.transport.calls, [])

    async def test_check_and_private_submit(self):
        self.assertTrue(await self.p.check())
        task = await self.p.submit(TaskRequest("test", idempotency_key="a"))
        self.assertEqual(task.status, TaskStatus.QUEUED)
        self.assertEqual(self.transport.calls[-1][3]["share_visibility"], "private")
        self.assertTrue(self.transport.calls[-1][3]["clear_connectors"])
        self.assertEqual(task, await self.p.submit(TaskRequest("test", idempotency_key="a")))
        self.assertEqual(len(self.transport.calls), 2)

    async def test_pagination_and_success(self):
        t = await self.p.submit(TaskRequest("test"))
        self.assertEqual((await self.p.get_task(t.id)).status, TaskStatus.SUCCEEDED)
        events = [e async for e in self.p.events(t.id, after=1)]
        self.assertEqual([(e.seq,e.text) for e in events], [(2,"synthetic")])

    async def test_stopped_without_result(self):
        t = await self.p.submit(TaskRequest("test"))
        self.transport.result = False
        self.assertEqual((await self.p.get_task(t.id)).status, TaskStatus.UNKNOWN)

    async def test_waiting(self):
        t = await self.p.submit(TaskRequest("test"))
        self.transport.status = "waiting"
        self.assertEqual((await self.p.get_task(t.id)).status, TaskStatus.NEEDS_INPUT)

    async def test_ambiguous_submit_not_retried(self):
        self.transport.fail = True
        req = TaskRequest("test", idempotency_key="a")
        with self.assertRaises(ProviderError):
            await self.p.submit(req)
        with self.assertRaises(ProviderError) as e:
            await self.p.submit(req)
        self.assertEqual(e.exception.code, "OUTCOME_UNKNOWN")
        self.assertEqual(len(self.transport.calls), 1)

    async def test_scope_and_unsupported(self):
        for req in (TaskRequest("test", output_types=("image",)), TaskRequest("test", conversation_id="x")):
            with self.assertRaises(ProviderError):
                await self.p.submit(req)
        with self.assertRaises(ProviderError):
            await self.p.get_task("unknown")
        self.assertEqual(self.transport.calls, [])

    async def test_idempotency_conflict(self):
        await self.p.submit(TaskRequest("test", idempotency_key="a"))
        with self.assertRaises(ProviderError) as e:
            await self.p.submit(TaskRequest("different", idempotency_key="a"))
        self.assertEqual(e.exception.code, "IDEMPOTENCY_CONFLICT")

    async def test_live_attachment_blocked_before_network(self):
        import hashlib
        from manusasync.provider import AttachmentInput
        data=b"synthetic"
        req=TaskRequest("test",attachments=(AttachmentInput("a","text/plain",hashlib.sha256(data).hexdigest(),data),))
        with self.assertRaises(ProviderError):
            await self.p.submit(req)
        self.assertEqual(self.transport.calls,[])

    async def test_bad_protocol_fails_closed(self):
        for bad in (None,[],{"ok":False}):
            p=ManusProvider(enabled=True,key="synthetic",transport=lambda *args:bad)
            with self.assertRaises(ProviderError) as e:await p.check()
            self.assertEqual(e.exception.code,"PROTOCOL")

    async def test_malformed_message_and_cursor(self):
        for page in ({"ok":True,"messages":[{"id":"1","type":"assistant_message","assistant_message":"not-object"}]},
                     {"ok":True,"messages":[],"has_more":"false"},
                     {"ok":True,"messages":[],"has_more":True,"next_cursor":"repeat"}):
            def transport(method,endpoint,*args):
                if endpoint=="task.create":return {"ok":True,"task_id":"fixture"}
                return page
            p=ManusProvider(enabled=True,key="synthetic",transport=transport)
            task=await p.submit(TaskRequest("synthetic"))
            with self.assertRaises(ProviderError) as e:await p.messages(task.id)
            self.assertEqual(e.exception.code,"PROTOCOL")
