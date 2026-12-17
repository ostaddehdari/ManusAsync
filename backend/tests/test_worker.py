from django.test import TestCase
from apps.core.models import User,Workspace,Membership,ProviderAccount,Conversation,QuotaPolicy,TaskEvent
from apps.tasks.services import submit
from apps.quota.services import QuotaExceeded
from apps.provider.worker import execute_one

class WorkerTests(TestCase):
    def setUp(self):
        self.u=User.objects.create_user("worker@example.test","pass")
        self.w=Workspace.objects.create(owner=self.u,name="W");Membership.objects.create(workspace=self.w,user=self.u)
        self.a=ProviderAccount.objects.create(workspace=self.w,created_by=self.u,label="A",provider="mock",state="active",capability={"outputs":["text"]})
        self.c=Conversation.objects.create(workspace=self.w,account=self.a,owner=self.u,title="C")
    def test_mock_execution_and_quota(self):
        QuotaPolicy.objects.create(workspace=self.w,daily_limit=1,monthly_limit=3,concurrency=1)
        t,new=submit(self.c,self.u,None,"hello",["text"],"","one")
        with self.assertRaises(QuotaExceeded):submit(self.c,self.u,None,"another",["text"],"","two")
        same,new=submit(self.c,self.u,None,"hello",["text"],"","one");self.assertFalse(new)
        result=execute_one();self.assertEqual(result.state,"succeeded")
        self.assertEqual("".join(e.payload["text"] for e in TaskEvent.objects.filter(task=t,kind="delta")),"پاسخ آزمایشی آفلاین")
        with self.assertRaises(QuotaExceeded):submit(self.c,self.u,None,"another",["text"],"","two")
    def test_revoked_key_cannot_dispatch_queued_task(self):
        from unittest.mock import patch
        from apps.keys.services import issue,revoke_key
        key,_=issue(self.a,self.u,"synthetic",["tasks:write"])
        task,_=submit(self.c,self.u,key,"hello",["text"],"","revoked")
        revoke_key(key,self.u)
        with patch("apps.provider.worker.run_mock") as send:
            result=execute_one()
            send.assert_not_called()
        self.assertEqual(result.state,"failed")
        self.assertEqual(result.error_code,"AUTHORIZATION_REVOKED")
        self.assertIsNone(result.dispatch_started_at)

    def test_membership_user_workspace_account_changes_block_dispatch(self):
        from unittest.mock import patch
        for index,(obj,field,bad,good) in enumerate([
            (self.u,"is_active",False,True),
            (Membership.objects.get(workspace=self.w,user=self.u),"status","suspended","active"),
            (self.w,"status","suspended","active"),
            (self.a,"state","revoked","active"),
            (self.c,"state","archived","active"),
        ]):
            with self.subTest(field=field,bad=bad):
                t,_=submit(self.c,self.u,None,"hello",["text"],"",str(index))
                type(obj).objects.filter(pk=obj.pk).update(**{field:bad})
                with patch("apps.provider.worker.run_mock") as send:
                    result=execute_one()
                    send.assert_not_called()
                self.assertEqual(result.error_code,"AUTHORIZATION_REVOKED")
                self.assertIsNone(result.dispatch_started_at)
                type(obj).objects.filter(pk=obj.pk).update(**{field:good})

    def test_expired_key_blocks_dispatch(self):
        from django.utils import timezone
        from datetime import timedelta
        from unittest.mock import patch
        from apps.keys.services import issue
        from apps.core.models import ApiKey
        key,_=issue(self.a,self.u,"expiring",["tasks:write"])
        t,_=submit(self.c,self.u,key,"hello",["text"],"","expiry")
        ApiKey.objects.filter(pk=key.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        with patch("apps.provider.worker.run_mock") as send:
            result=execute_one()
            send.assert_not_called()
        self.assertEqual(result.error_code,"AUTHORIZATION_REVOKED")
        self.assertIsNone(result.dispatch_started_at)

    def test_unsupported_output(self):
        with self.assertRaises(ValueError):submit(self.c,self.u,None,"hello",["audio"],"","one")

from django.test import TransactionTestCase
from django.db import connection, close_old_connections
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

class ConcurrentQuotaTests(TransactionTestCase):
    def test_concurrent_reservation(self):
        if not connection.features.has_select_for_update_skip_locked:self.skipTest("PostgreSQL concurrency required")
        u=User.objects.create_user("quota@example.test","pass")
        w=Workspace.objects.create(owner=u,name="W")
        a=ProviderAccount.objects.create(workspace=w,created_by=u,label="A",provider="mock",state="active",capability={"outputs":["text"]})
        c=Conversation.objects.create(workspace=w,owner=u,account=a,title="C")
        QuotaPolicy.objects.create(workspace=w,concurrency=1)
        barrier=Barrier(2)
        def reserve(i):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                submit(c,u,None,"hello",["text"],"",str(i))
                return "accepted"
            except QuotaExceeded:return "rejected"
            finally:close_old_connections()
        with ThreadPoolExecutor(2) as pool:res=list(pool.map(reserve,[1,2]))
        self.assertCountEqual(res,["accepted","rejected"])
