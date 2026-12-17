"""All smoke and HTTP boundary tests use fakes: no network or billable task."""
import argparse
import asyncio
import io
import unittest
import urllib.error
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch,Mock,AsyncMock
from types import SimpleNamespace
from manusasync import smoke,live
from manusasync.provider import Task,TaskStatus,ProviderError

class SmokeTest(unittest.IsolatedAsyncioTestCase):
    async def test_exact_nonce_and_mismatch(self):
        for content,result in (("MANUSASYNC-0123456789ab",0),("not nonce",None)):
            with self.subTest(content=content):
                fake=Mock()
                fake.check=AsyncMock(return_value=True)
                fake.submit=AsyncMock(return_value=Task("fixture","fixture",TaskStatus.QUEUED))
                fake.get_task=AsyncMock(return_value=Task("fixture","fixture",TaskStatus.SUCCEEDED))
                fake.messages=AsyncMock(return_value=[{"type":"assistant_message","assistant_message":{"delivery_kind":"result","content":content}}])
                with patch.dict("os.environ",{},clear=True),patch("manusasync.smoke.ManusProvider",return_value=fake),patch("manusasync.smoke.uuid.uuid4",return_value=SimpleNamespace(hex="0123456789abcdef")),redirect_stdout(io.StringIO()):
                    args=argparse.Namespace(prompt_key=False,live=True,timeout=30)
                    if result is None:
                        with self.assertRaises(ProviderError) as e:await smoke.smoke(args)
                        self.assertEqual(e.exception.code,"RESULT_MISMATCH")
                    else:self.assertEqual(await smoke.smoke(args),0)
                    fake.submit.assert_awaited_once()
                    request=fake.submit.await_args.args[0]
                    self.assertIn("MANUSASYNC-0123456789ab",request.prompt)
    async def test_read_only_mode_never_submits(self):
        provider=Mock(check=AsyncMock(return_value=True),submit=AsyncMock())
        out=io.StringIO()
        with patch.dict("os.environ",{},clear=True),patch("manusasync.smoke.ManusProvider",return_value=provider),redirect_stdout(out):
            result=await smoke.smoke(argparse.Namespace(prompt_key=False,live=False,check_only=True,timeout=30))
        self.assertEqual(result,0)
        provider.check.assert_awaited_once()
        provider.submit.assert_not_awaited()
        self.assertIn("capabilities not verified",out.getvalue())

    async def test_read_only_error_never_submits(self):
        provider=Mock(check=AsyncMock(side_effect=ProviderError("HTTP_401","fixture")),submit=AsyncMock())
        with patch.dict("os.environ",{},clear=True),patch("manusasync.smoke.ManusProvider",return_value=provider):
            with self.assertRaises(ProviderError):
                await smoke.smoke(argparse.Namespace(prompt_key=False,live=False,check_only=True,timeout=30))
        provider.submit.assert_not_awaited()

    async def test_failed_status_never_resubmits(self):
        p=Mock(check=AsyncMock(return_value=True),submit=AsyncMock(return_value=Task("fixture","fixture",TaskStatus.QUEUED)),get_task=AsyncMock(return_value=Task("fixture","fixture",TaskStatus.NEEDS_INPUT)))
        with patch.dict("os.environ",{},clear=True),patch("manusasync.smoke.ManusProvider",return_value=p),redirect_stdout(io.StringIO()):
            with self.assertRaises(ProviderError) as e:await smoke.smoke(argparse.Namespace(prompt_key=False,live=True,timeout=30))
        self.assertEqual(e.exception.code,"TASK_NEEDS_INPUT")
        p.submit.assert_awaited_once()

class BoundaryTest(unittest.TestCase):
    def test_default_cli_never_calls_provider(self):
        with patch("sys.argv",["smoke"]),patch("manusasync.smoke.ManusProvider") as provider,redirect_stdout(io.StringIO()):
            self.assertEqual(smoke.main(),2);provider.assert_not_called()
    def test_transport_json_and_errors_are_redacted(self):
        for raw,expected in [(b'{"ok":true}',None),(b'not-json',"PROTOCOL"),(b'{"ok":false}',"UPSTREAM"),(b'x'*8000001,"RESPONSE_LIMIT")]:
            opener=Mock();opener.open.return_value=io.BytesIO(raw)
            with patch("manusasync.live.urllib.request.build_opener",return_value=opener):
                if expected:
                    with self.assertRaises(ProviderError) as e:live._request("GET","task.list",{"limit":1},None,"fixture-only")
                    self.assertEqual(e.exception.code,expected)
                    self.assertNotIn("fixture-only",str(e.exception))
                else:self.assertEqual(live._request("GET","task.list",{"limit":1},None,"fixture-only"),{"ok":True})
            opener.open.assert_called_once()
        for error,code in [(urllib.error.HTTPError("https://example.test",401,"fixture-only",{},None),"HTTP_401"),(OSError("fixture-only"),"NETWORK")]:
            opener=Mock();opener.open.side_effect=error
            with patch("manusasync.live.urllib.request.build_opener",return_value=opener):
                with self.assertRaises(ProviderError) as e:live._request("POST","task.create",None,{"message":"fixture"},"fixture-only")
                self.assertEqual(e.exception.code,code);self.assertNotIn("fixture-only",str(e.exception))
                opener.open.assert_called_once()
