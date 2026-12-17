from django.test import TestCase
from unittest.mock import patch

class HealthTests(TestCase):
    def test_health(self):
        self.assertEqual(self.client.get("/api/health/").json()["status"], "ok")
        self.assertEqual(self.client.post("/api/health/").status_code, 405)

    def test_ready(self):
        self.assertEqual(self.client.get("/api/ready/").json()["status"], "ready")

    def test_ready_failure_is_generic(self):
        with patch("apps.core.views.connection.cursor", side_effect=RuntimeError("private")):
            response = self.client.get("/api/ready/")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.content.decode())
