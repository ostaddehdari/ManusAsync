from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from apps.core.models import User, Workspace, Membership, ProviderAccount, ApiKey
from apps.keys.services import issue, authenticate_key,revoke_key

class KeyTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user("key@example.test","Password123!")
        w=Workspace.objects.create(owner=self.user,name="W")
        Membership.objects.create(workspace=w,user=self.user,role="owner")
        self.a=ProviderAccount.objects.create(workspace=w,created_by=self.user,label="A",provider="mock",state="active")
        self.client.force_login(self.user)

    def test_independent_scope_revoke_expiry(self):
        a,ar=issue(self.a,self.user,"first",["tasks:read"])
        b,br=issue(self.a,self.user,"second",["tasks:write"])
        self.assertEqual(authenticate_key(ar,"tasks:read").id,a.id)
        self.assertIsNone(authenticate_key(ar,"tasks:write"))
        revoke_key(a,self.user)
        self.assertIsNone(authenticate_key(ar,"tasks:read"))
        self.assertEqual(authenticate_key(br,"tasks:write").id,b.id)
        ApiKey.objects.filter(pk=b.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertIsNone(authenticate_key(br,"tasks:write"))
        self.assertNotIn(ar.encode(),bytes(a.digest))

    def test_one_time_display_and_tenant(self):
        r=self.client.post(f"/api/v1/accounts/{self.a.pk}/keys/",{"name":"K","scopes":["tasks:read"]},content_type="application/json")
        self.assertEqual(r.status_code,201);raw=r.json()["key"]
        self.assertEqual(r["Cache-Control"],"no-store")
        self.assertNotIn(raw,self.client.get(f"/api/v1/accounts/{self.a.pk}/keys/").content.decode())
        other=User.objects.create_user("other@example.test","Password123!");self.client.force_login(other)
        self.assertEqual(self.client.get(f"/api/v1/accounts/{self.a.pk}/keys/").status_code,404)
