from io import StringIO
import json
from django.core.management import call_command
from django.test import TestCase
from apps.core.models import User,Workspace,Membership,ProviderAccount,Conversation
from apps.tasks.services import submit

class OperationTests(TestCase):
    def test_status_is_read_only_and_aggregate(self):
        u=User.objects.create_user("ops-fixture@example.test")
        w=Workspace.objects.create(owner=u,name="fixture")
        Membership.objects.create(workspace=w,user=u)
        a=ProviderAccount.objects.create(workspace=w,created_by=u,label="fixture",provider="mock",state="active")
        c=Conversation.objects.create(workspace=w,account=a,owner=u,title="fixture")
        t,_=submit(c,u,None,"private fixture message",["text"],"","synthetic")
        out=StringIO()
        call_command("manus_status",stdout=out)
        data=json.loads(out.getvalue())
        self.assertEqual(data["tasks"],{"queued":1})
        self.assertGreaterEqual(data["oldest_queued_seconds"],0)
        self.assertNotIn("private fixture message",out.getvalue())
        self.assertNotIn(str(t.pk),out.getvalue())
        t.refresh_from_db();self.assertEqual(t.state,"queued")
