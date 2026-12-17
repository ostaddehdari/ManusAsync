from django.test import TestCase
from apps.core.models import User,Workspace,Membership,ProviderAccount,Task
from apps.keys.services import issue
from apps.api.schema import build_schema

class ApiTests(TestCase):
    def setUp(self):
        self.u=User.objects.create_user("api@example.test","pass")
        w=Workspace.objects.create(owner=self.u,name="W");Membership.objects.create(workspace=w,user=self.u)
        self.a=ProviderAccount.objects.create(workspace=w,created_by=self.u,label="A",provider="mock",state="active",capability={"outputs":["text"]})
        _,self.raw=issue(self.a,self.u,"write",["tasks:write","tasks:read"])
        _,self.read=issue(self.a,self.u,"read",["tasks:read"])
    def test_bearer_idempotency_scope(self):
        body={"prompt":"test"}
        kwargs={"content_type":"application/json","HTTP_IDEMPOTENCY_KEY":"test-key","HTTP_AUTHORIZATION":"Bearer "+self.raw}
        r=self.client.post("/api/v1/tasks/",body,**kwargs)
        self.assertEqual(r.status_code,202)
        same=self.client.post("/api/v1/tasks/",body,**kwargs)
        self.assertEqual(same.json()["id"],r.json()["id"]);self.assertEqual(Task.objects.count(),1)
        self.assertEqual(self.client.post("/api/v1/tasks/",{"prompt":"different"},**kwargs).status_code,409)
        kwargs["HTTP_AUTHORIZATION"]="Bearer "+self.read
        self.assertEqual(self.client.post("/api/v1/tasks/",body,**kwargs).status_code,403)
    def test_schema_auth_and_validation(self):
        self.assertEqual(self.client.get("/api/schema/").status_code,401)
        self.client.force_login(self.u)
        self.assertEqual(self.client.get("/api/schema/").json()["openapi"],"3.0.3")
        self.assertEqual(self.client.get("/api/docs/").status_code,200)
        from openapi_spec_validator import validate
        validate(build_schema())

    def test_all_versioned_routes_in_schema(self):
        import re
        from config.urls import urlpatterns
        documented=build_schema()["paths"]
        routed={re.sub(r"<uuid:([^>]+)>",r"{\1}",p.pattern._route.removeprefix("api/v1")) for p in urlpatterns if p.pattern._route.startswith("api/v1/")}
        self.assertEqual(set(documented),routed)
        for path,method in (("/auth/password/change/","post"),("/auth/password/reset/","post"),("/projects/","post"),("/admin/users/","post"),("/admin/users/{user_id}/","patch"),("/admin/quotas/","post"),("/webhooks/","post")):
            self.assertIn("requestBody",documented[path][method])

    def test_live_idempotency_and_model_rejection_without_network(self):
        from apps.core.models import Conversation
        self.a.provider="manus";self.a.save(update_fields=["provider"])
        c=Conversation.objects.create(workspace=self.a.workspace,owner=self.u,account=self.a,title="Synthetic")
        self.client.force_login(self.u)
        data={"conversation_id":str(c.pk),"prompt":"synthetic","model":"invalid"}
        def send(token):
            return self.client.post("/api/v1/tasks/",data,content_type="application/json",HTTP_IDEMPOTENCY_KEY=token)
        self.assertEqual(send("x").status_code,422)
        data["model"]="lite"
        r=send("x");self.assertEqual(r.status_code,202)
        self.assertEqual(send("x").json()["id"],r.json()["id"])
        self.assertEqual(send("y").status_code,422)
        self.assertEqual(Task.objects.count(),1)
