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

    def test_project_search_history_pagination_and_tenant_isolation(self):
        from apps.core.models import Project,Message
        p=self.client.post("/api/v1/projects/",{"workspace_id":str(self.a.workspace_id),"title":"Fixture"},content_type="application/json")
        self.assertEqual(p.status_code,201)
        project=p.json()["id"]
        r=self.client.post("/api/v1/conversations/",{"account_id":str(self.a.pk),"project_id":project,"title":"Quarterly fixture"},content_type="application/json")
        self.assertEqual(r.status_code,201);cid=r.json()["id"]
        self.assertEqual(self.client.get("/api/v1/conversations/",{"q":"Quarterly","project_id":project}).json()["results"][0]["id"],cid)
        self.assertEqual(self.client.get("/api/v1/conversations/",{"q":"absent"}).json()["results"],[])
        Message.objects.bulk_create([Message(conversation_id=cid,role="user",content="content-only needle",ordinal=i) for i in range(1,102)])
        self.assertEqual(self.client.get("/api/v1/conversations/",{"q":"content-only needle"}).json()["results"][0]["id"],cid)
        h=self.client.get(f"/api/v1/conversations/{cid}/").json()
        self.assertEqual(len(h["messages"]),100);self.assertEqual(h["next_after"],100)
        self.assertEqual(len(self.client.get(f"/api/v1/conversations/{cid}/",{"after":100}).json()["messages"]),1)
        other=User.objects.create_user("project-other@example.test","pass")
        w=Workspace.objects.create(owner=other,name="Other")
        foreign=Project.objects.create(workspace=w,owner=other,title="Foreign")
        self.assertEqual(self.client.post("/api/v1/conversations/",{"account_id":str(self.a.pk),"project_id":str(foreign.pk)},content_type="application/json").status_code,404)
        self.assertEqual(self.client.get("/api/v1/conversations/",{"account_id":"not-a-uuid"}).status_code,422)

    def test_archive_and_export_are_owner_scoped_and_non_destructive(self):
        from apps.core.models import Message,Task
        c=self.client.post("/api/v1/conversations/",{"account_id":str(self.a.pk)},content_type="application/json").json()["id"]
        r=self.client.post("/api/v1/tasks/",{"conversation_id":c,"prompt":"fixture"},content_type="application/json",HTTP_IDEMPOTENCY_KEY="archive")
        self.assertEqual(r.status_code,202)
        self.assertEqual(self.client.post(f"/api/v1/conversations/{c}/archive/").status_code,409)
        self.assertEqual(execute_one().state,"succeeded")
        exported=self.client.get(f"/api/v1/conversations/{c}/export/")
        self.assertEqual(exported.status_code,200)
        self.assertEqual(len(exported.json()["messages"]),2)
        self.assertIn("attachment",exported["Content-Disposition"])
        self.assertEqual(self.client.post(f"/api/v1/conversations/{c}/archive/").status_code,200)
        self.assertEqual(self.client.get(f"/api/v1/conversations/{c}/").status_code,404)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{r.json()['id']}/").status_code,404)
        self.assertEqual(Message.objects.filter(conversation_id=c).count(),2)
        self.assertTrue(Task.objects.filter(pk=r.json()["id"]).exists())
