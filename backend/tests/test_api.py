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
