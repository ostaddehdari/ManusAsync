from unittest.mock import patch
from django.test import TestCase
from cryptography.fernet import Fernet
from apps.core.models import User, Workspace, Membership, ProviderAccount, CredentialRef

class AccountTests(TestCase):
    def setUp(self):
        self.a=User.objects.create_user("a@example.test","Password123!")
        self.b=User.objects.create_user("b@example.test","Password123!")
        self.w=Workspace.objects.create(owner=self.a,name="A")
        Membership.objects.create(workspace=self.w,user=self.a,role="owner")
        self.client.force_login(self.a)

    def test_mock_and_revoke(self):
        r=self.client.post("/api/v1/accounts/",{"label":"Test","provider":"mock","workspace_id":str(self.w.pk)},content_type="application/json")
        self.assertEqual(r.status_code,201);aid=r.json()["id"]
        self.assertEqual(self.client.post(f"/api/v1/accounts/{aid}/connect/").json()["state"],"active")
        self.client.force_login(self.b)
        self.assertEqual(self.client.post(f"/api/v1/accounts/{aid}/disconnect/").status_code,404)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post(f"/api/v1/accounts/{aid}/disconnect/").json()["status"],"revoked")
        self.assertEqual(self.client.post(f"/api/v1/accounts/{aid}/connect/").status_code,409)

    def test_secret_encrypted_and_redacted(self):
        a=ProviderAccount.objects.create(workspace=self.w,created_by=self.a,label="Real",provider="manus")
        key=Fernet.generate_key().decode()
        with patch.dict("os.environ",{"MANUS_CREDENTIAL_ENCRYPTION_KEY":key}):
            r=self.client.post(f"/api/v1/accounts/{a.pk}/connect/",{"api_key":"synthetic-test-credential"},content_type="application/json")
        self.assertEqual(r.status_code,202);self.assertNotIn("synthetic-test-credential",r.content.decode())
        c=CredentialRef.objects.get(account=a)
        self.assertNotEqual(bytes(c.encrypted_secret),b"synthetic-test-credential")
        self.assertEqual(Fernet(key.encode()).decrypt(bytes(c.encrypted_secret)),b"synthetic-test-credential")
        self.assertEqual(self.client.post(f"/api/v1/accounts/{a.pk}/check/").status_code,409)
        self.client.post(f"/api/v1/accounts/{a.pk}/disconnect/")
        c.refresh_from_db();self.assertEqual(bytes(c.encrypted_secret),b"")

    def test_opt_in_check_via_mock_transport(self):
        from unittest.mock import AsyncMock
        a=ProviderAccount.objects.create(workspace=self.w,created_by=self.a,label="Official",provider="manus")
        key=Fernet.generate_key().decode()
        with patch.dict("os.environ",{"MANUS_CREDENTIAL_ENCRYPTION_KEY":key,"MANUS_LIVE_ENABLED":"1"}):
            self.client.post(f"/api/v1/accounts/{a.pk}/connect/",{"api_key":"synthetic-key"},content_type="application/json")
            with patch("manusasync.live.ManusProvider.check",new_callable=AsyncMock,return_value=True):
                r=self.client.post(f"/api/v1/accounts/{a.pk}/check/")
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["capability"]["outputs"],["text"])
