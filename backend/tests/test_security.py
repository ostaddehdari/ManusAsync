from django.test import TestCase,override_settings
from django.core import mail
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator
from apps.core.models import User

class SecurityTests(TestCase):
    def setUp(self):self.u=User.objects.create_user("security@example.test","Synthetic-old-123!")
    def test_rate_limit(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/api/v1/auth/login/",{"email":self.u.email,"password":"wrong"},content_type="application/json").status_code,401)
        self.assertEqual(self.client.post("/api/v1/auth/login/",{"email":self.u.email,"password":"wrong"},content_type="application/json").status_code,429)
    def test_password_reset_single_use(self):
        uid=urlsafe_base64_encode(force_bytes(self.u.pk));token=default_token_generator.make_token(self.u)
        request={"uid":uid,"token":token,"password":"Synthetic-new-456!"}
        self.assertEqual(self.client.post("/api/v1/auth/password/reset/confirm/",request,content_type="application/json").status_code,200)
        self.assertEqual(self.client.post("/api/v1/auth/password/reset/confirm/",request,content_type="application/json").status_code,422)
    @override_settings(MANUS_EMAIL_ENABLED=True,MANUS_PUBLIC_BASE_URL="https://example.test/ManusAsync/",EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_reset_generic_and_local_email(self):
        r=self.client.post("/api/v1/auth/password/reset/",{"email":self.u.email},content_type="application/json")
        self.assertEqual(r.json(),{"status":"accepted"});self.assertEqual(len(mail.outbox),1)
        r=self.client.post("/api/v1/auth/password/reset/",{"email":"absent@example.test"},content_type="application/json")
        self.assertEqual(r.json(),{"status":"accepted"});self.assertEqual(len(mail.outbox),1)

    def test_correlation_body_length(self):
        r=self.client.get("/api/v1/me/")
        self.assertEqual(int(r["Content-Length"]),len(r.content))
        self.assertEqual(r.json()["error"]["correlation_id"],r["X-Correlation-ID"])
