from django.test import TestCase
from apps.core.models import User,Workspace,Membership,ProviderAccount,Conversation,Task
class DashboardTests(TestCase):
    def test_owner_only(self):
        a=User.objects.create_user("dash@example.test","pass");b=User.objects.create_user("dash2@example.test","pass")
        for u in (a,b):
            w=Workspace.objects.create(owner=u,name="W");Membership.objects.create(workspace=w,user=u)
            account=ProviderAccount.objects.create(workspace=w,created_by=u,label="A",provider="mock",state="active")
            c=Conversation.objects.create(workspace=w,account=account,owner=u,title="C")
            Task.objects.create(account=account,conversation=c,requester=u,prompt="private")
        self.client.force_login(a)
        r=self.client.get("/api/v1/dashboard/")
        self.assertEqual(r.json()["accounts"],1);self.assertEqual(r.json()["tasks"],1)
        self.assertNotIn("private",r.content.decode())
