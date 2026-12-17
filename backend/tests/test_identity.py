import json
from django.test import TestCase, Client
from apps.core.models import User, Workspace, Membership, AuditLog

class IdentityTests(TestCase):
    def setUp(self):
        self.a=User.objects.create_user("a@example.test","Strong-password-123")
        self.b=User.objects.create_user("b@example.test","Strong-password-123")
        self.wa=Workspace.objects.create(owner=self.a,name="A")
        self.wb=Workspace.objects.create(owner=self.b,name="B")
        Membership.objects.create(workspace=self.wa,user=self.a,role="owner")
        Membership.objects.create(workspace=self.wb,user=self.b,role="owner")

    def test_csrf_login_logout(self):
        c=Client(enforce_csrf_checks=True)
        body=json.dumps({"email":"A@example.test","password":"Strong-password-123"})
        self.assertEqual(c.post("/api/v1/auth/login/",body,content_type="application/json").status_code,403)
        token=c.get("/api/v1/auth/csrf/").json()["csrfToken"]
        r=c.post("/api/v1/auth/login/",body,content_type="application/json",HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code,200)
        self.assertEqual(c.get("/api/v1/me/").json()["user"]["email"],"a@example.test")
        self.assertEqual(c.post("/api/v1/auth/logout/",HTTP_X_CSRFTOKEN=r.json()["csrfToken"]).status_code,200)
        self.assertEqual(c.get("/api/v1/me/").status_code,401)
        self.assertEqual(AuditLog.objects.filter(actor=self.a).count(),2)

    def test_cross_tenant(self):
        self.client.force_login(self.a)
        self.assertEqual(self.client.get(f"/api/v1/workspaces/{self.wa.pk}/").status_code,200)
        self.assertEqual(self.client.get(f"/api/v1/workspaces/{self.wb.pk}/").status_code,404)
        self.assertEqual(len(self.client.get("/api/v1/workspaces/").json()["results"]),1)

    def test_suspension(self):
        self.client.force_login(self.a)
        self.a.is_active=False
        self.a.save(update_fields=["is_active"])
        self.assertEqual(self.client.get("/api/v1/me/").status_code,401)
        r=self.client.post("/api/v1/auth/login/",{"email":self.a.email,"password":"Strong-password-123"},content_type="application/json")
        self.assertEqual(r.status_code,401)

    def test_membership_revoked(self):
        self.client.force_login(self.a)
        Membership.objects.filter(workspace=self.wa,user=self.a).update(status="suspended")
        self.assertEqual(self.client.get(f"/api/v1/workspaces/{self.wa.pk}/").status_code,404)
