"""Opt-in integration test with an actual local ClamAV engine and inert fixture signature."""
import os
import tempfile
from unittest import skipUnless
from unittest.mock import patch
from django.test import TestCase
from apps.core.models import User, Workspace, Membership, ProviderAccount, Conversation
from apps.tasks.services import submit
from apps.artifacts.services import save_artifact
from apps.artifacts.scanner import scan_quarantined

@skipUnless(os.environ.get("MANUS_CLAMD_INTEGRATION")=="1","requires real ClamAV fixture engine")
class ClamdIntegration(TestCase):
    def test_real_engine_quarantine(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ",{"MANUS_ARTIFACT_ROOT":tmp}):
            u=User.objects.create_user("clamd@example.test","pass")
            w=Workspace.objects.create(owner=u,name="scanner")
            Membership.objects.create(workspace=w,user=u)
            a=ProviderAccount.objects.create(workspace=w,created_by=u,label="fixture",provider="mock",state="active",capability={"outputs":["text"]})
            c=Conversation.objects.create(workspace=w,account=a,owner=u,title="scanner")
            task,_=submit(c,u,None,"scanner",["text"],"","scanner")
            clean=save_artifact(task,"clean.txt","text/plain",b"ordinary inert fixture",status="quarantined",origin="input")
            flagged=save_artifact(task,"flagged.txt","text/plain",b"MANUSASYNC_INERT_TEST_MARKER_2026",status="quarantined",origin="input")
            self.assertEqual(scan_quarantined(clean.pk),"clean")
            self.assertEqual(scan_quarantined(flagged.pk),"infected")
            clean.refresh_from_db(); flagged.refresh_from_db()
            self.assertEqual(clean.status,"active")
            self.assertEqual(flagged.status,"rejected")
