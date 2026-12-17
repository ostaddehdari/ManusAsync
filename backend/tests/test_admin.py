from django.test import TestCase
from apps.core.models import User,AuditLog,Workspace
class AdminTests(TestCase):
    def setUp(self):
        self.a=User.objects.create_superuser("admin@example.test","Secure-password-123!")
        self.u=User.objects.create_user("user@example.test","Secure-password-123!")
    def test_admin_only_suspend_and_audit(self):
        self.client.force_login(self.u)
        self.assertEqual(self.client.get("/api/v1/admin/users/").status_code,403)
        self.client.force_login(self.a)
        r=self.client.patch(f"/api/v1/admin/users/{self.u.pk}/",{"is_active":False},content_type="application/json")
        self.assertEqual(r.status_code,200);self.assertFalse(r.json()["is_active"])
        self.assertTrue(AuditLog.objects.filter(action="user.suspend").exists())
        self.assertNotIn("password",self.client.get("/api/v1/admin/users/").content.decode())
        self.assertEqual(self.client.patch(f"/api/v1/admin/users/{self.a.pk}/",{"is_active":False},content_type="application/json").status_code,404)
    def test_create_user_and_quota(self):
        self.client.force_login(self.a)
        r=self.client.post("/api/v1/admin/users/",{"email":"new@example.test","password":"Synthetic-strong-1234!","display_name":"New"},content_type="application/json")
        self.assertEqual(r.status_code,201);w=Workspace.objects.get(owner_id=r.json()["id"])
        pre={"workspace_id":str(w.pk),"daily_limit":5,"monthly_limit":20,"concurrency":1,"max_bytes":1000}
        self.assertEqual(self.client.post("/api/v1/admin/quotas/",pre,content_type="application/json").status_code,200)
        self.assertEqual(self.client.get("/api/v1/admin/quotas/").json()["results"][0]["quota"]["daily_limit"],5)

    def test_admin_revocation_and_csv_export(self):
        from apps.core.models import Membership,ProviderAccount
        from apps.keys.services import issue
        w=Workspace.objects.create(owner=self.u,name="fixture")
        Membership.objects.create(workspace=w,user=self.u)
        a=ProviderAccount.objects.create(workspace=w,created_by=self.u,label="fixture",provider="mock",state="active")
        k,raw=issue(a,self.u,"fixture",["tasks:read"])
        self.client.force_login(self.u)
        self.assertEqual(self.client.get("/api/v1/admin/keys/").status_code,403)
        self.assertEqual(self.client.post(f"/api/v1/admin/keys/{k.pk}/revoke/").status_code,403)
        self.assertEqual(self.client.get("/api/v1/admin/audit/?format=csv").status_code,403)
        self.client.force_login(self.a)
        self.assertNotIn(raw,self.client.get("/api/v1/admin/keys/").content.decode())
        self.assertEqual(self.client.post(f"/api/v1/admin/keys/{k.pk}/revoke/").status_code,200)
        k.refresh_from_db();self.assertEqual(k.status,"revoked")
        r=self.client.get("/api/v1/admin/audit/?format=csv")
        self.assertEqual(r.status_code,200);self.assertIn("key.revoke",r.content.decode())
        self.assertNotIn(raw,r.content.decode());self.assertNotIn(self.u.email,r.content.decode())
