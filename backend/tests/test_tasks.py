from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from apps.core.models import User, Workspace, Membership, ProviderAccount, Conversation, Task
from apps.tasks.services import submit,claim,mark_dispatched,transition,recover_expired,Conflict
from apps.events.services import append_event,events_after

class TaskTests(TestCase):
    def setUp(self):
        self.u=User.objects.create_user("q@example.test","pass")
        w=Workspace.objects.create(owner=self.u,name="W");Membership.objects.create(workspace=w,user=self.u)
        a=ProviderAccount.objects.create(workspace=w,created_by=self.u,label="A",provider="mock",state="active")
        self.c=Conversation.objects.create(workspace=w,account=a,owner=self.u,title="C")
    def test_idempotency_and_reconnect(self):
        t,new=submit(self.c,self.u,None,"hi",["text"],"", "one")
        same,new2=submit(self.c,self.u,None,"hi",["text"],"", "one")
        self.assertTrue(new);self.assertFalse(new2);self.assertEqual(t.pk,same.pk)
        with self.assertRaises(Conflict):submit(self.c,self.u,None,"different",["text"],"","one")
        self.assertEqual(claim().pk,t.pk);self.assertIsNone(claim())
        e=append_event(t.pk,"delta",{"text":"hello"},"upstream")
        self.assertEqual(append_event(t.pk,"delta",{"text":"hello"},"upstream").pk,e.pk)
        self.assertEqual([x.seq for x in events_after(t,2)],[3])
        self.assertEqual(transition(t.pk,"succeeded").state,"succeeded")
    def test_no_resubmit_after_ambiguous(self):
        t,_=submit(self.c,self.u,None,"hi",["text"],"","two");claim();mark_dispatched(t.pk)
        with self.assertRaises(Conflict):mark_dispatched(t.pk)
        Task.objects.filter(pk=t.pk).update(lease_until=timezone.now()-timedelta(seconds=1))
        self.assertEqual(recover_expired(),1);t.refresh_from_db();self.assertEqual(t.state,"unknown")
        self.assertIsNone(claim())

from django.test import TransactionTestCase
from django.db import connection,close_old_connections
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

class ConcurrentClaimTests(TransactionTestCase):
    def test_single_claim(self):
        if not connection.features.has_select_for_update_skip_locked:self.skipTest("PostgreSQL concurrency required")
        u=User.objects.create_user("concurrent@example.test","pass")
        w=Workspace.objects.create(owner=u,name="W")
        a=ProviderAccount.objects.create(workspace=w,created_by=u,label="A",provider="mock",state="active")
        c=Conversation.objects.create(workspace=w,account=a,owner=u,title="C")
        t,_=submit(c,u,None,"hi",["text"],"","unique")
        barrier=Barrier(2)
        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                result=claim()
                return result.pk if result else None
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            result=list(pool.map(lambda _:worker(),range(2)))
        self.assertEqual(result.count(t.pk),1)
        self.assertEqual(result.count(None),1)
