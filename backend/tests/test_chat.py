from django.test import TestCase
from apps.core.models import User,Workspace,Membership,ProviderAccount,Conversation
from apps.provider.worker import execute_one

class ChatTests(TestCase):
    def setUp(self):
        self.u=User.objects.create_user("chat@example.test","pass")
        w=Workspace.objects.create(owner=self.u,name="W");Membership.objects.create(workspace=w,user=self.u)
        self.a=ProviderAccount.objects.create(workspace=w,created_by=self.u,label="A",provider="mock",state="active",capability={"outputs":["text"]})
        self.client.force_login(self.u)
    def test_conversation_followup_and_events(self):
        c=self.client.post("/api/v1/conversations/",{"account_id":str(self.a.pk)},content_type="application/json").json()["id"]
        for i in ("first","second"):
            r=self.client.post("/api/v1/tasks/",{"conversation_id":c,"prompt":i},content_type="application/json",HTTP_IDEMPOTENCY_KEY=i)
            self.assertEqual(r.status_code,202)
            tid=r.json()["id"];self.assertEqual(execute_one().state,"succeeded")
            detail=self.client.get(f"/api/v1/tasks/{tid}/")
            self.assertEqual(detail.json()["status"],"succeeded")
            response=self.client.get(f"/api/v1/tasks/{tid}/events/?cursor=2")
            data=b"".join(response.streaming_content).decode()
            self.assertIn("event: delta",data);self.assertNotIn("id: 1\n",data)
        self.assertEqual(len(self.client.get(f"/api/v1/conversations/{c}/").json()["messages"]),4)
        other=User.objects.create_user("another@example.test","pass");self.client.force_login(other)
        self.assertEqual(self.client.get(f"/api/v1/conversations/{c}/").status_code,404)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{tid}/").status_code,404)
