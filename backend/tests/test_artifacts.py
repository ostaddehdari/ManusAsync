import tempfile
from unittest.mock import patch
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from apps.core.models import User,Workspace,Membership,ProviderAccount,Conversation,Artifact
from apps.tasks.services import submit
from apps.provider.worker import execute_one

class ArtifactTests(TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict("os.environ",{"MANUS_ARTIFACT_ROOT":self.tmp.name});self.env.start();self.addCleanup(self.env.stop)
        self.u=User.objects.create_user("file@example.test","pass")
        w=Workspace.objects.create(owner=self.u,name="W");Membership.objects.create(workspace=w,user=self.u)
        a=ProviderAccount.objects.create(workspace=w,created_by=self.u,label="A",provider="mock",state="active",capability={"outputs":["text","audio","image","file"]})
        self.c=Conversation.objects.create(workspace=w,account=a,owner=self.u,title="C")
        self.client.force_login(self.u)
    def test_offline_artifacts_and_tenant(self):
        t,_=submit(self.c,self.u,None,"outputs",["audio","image","file"],"","files")
        self.assertEqual(execute_one().state,"succeeded")
        self.assertEqual(Artifact.objects.filter(task=t).count(),3)
        a=Artifact.objects.filter(task=t,mime="image/png").get()
        r=self.client.get(f"/api/v1/artifacts/{a.pk}/download/")
        self.assertEqual(r.status_code,200);self.assertTrue(b"".join(r.streaming_content).startswith(b"\x89PNG"))
        other=User.objects.create_user("no@example.test","pass");self.client.force_login(other)
        self.assertEqual(self.client.get(f"/api/v1/artifacts/{a.pk}/download/").status_code,404)
        self.client.force_login(self.u)
        self.client.post(f"/api/v1/artifacts/{a.pk}/delete/")
        self.assertEqual(self.client.get(f"/api/v1/artifacts/{a.pk}/download/").status_code,404)
    def test_invalid_and_quarantine(self):
        t,_=submit(self.c,self.u,None,"upload",["text"],"","upload")
        invalid=SimpleUploadedFile("bad.png",b"bad",content_type="image/png")
        self.assertEqual(self.client.post("/api/v1/uploads/",{"task_id":str(t.pk),"file":invalid}).status_code,422)
        f=SimpleUploadedFile("note.txt",b"synthetic",content_type="text/plain")
        r=self.client.post("/api/v1/uploads/",{"task_id":str(t.pk),"file":f})
        self.assertEqual(r.json()["status"],"quarantined")
        self.assertEqual(self.client.get(f"/api/v1/artifacts/{r.json()['id']}/download/").status_code,404)

    def test_scan_fail_closed_and_release(self):
        from apps.artifacts.scanner import scan_quarantined
        from apps.artifacts.services import save_artifact
        t,_=submit(self.c,self.u,None,"scan",["text"],"","scan")
        a=save_artifact(t,"note.txt","text/plain",b"synthetic",status="quarantined")
        with patch("apps.artifacts.scanner.scan_bytes",return_value="unavailable"):
            self.assertEqual(scan_quarantined(a.pk),"unavailable")
        a.refresh_from_db();self.assertEqual(a.status,"quarantined")
        with patch("apps.artifacts.scanner.scan_bytes",return_value="clean"):
            self.assertEqual(scan_quarantined(a.pk),"clean")
        a.refresh_from_db();self.assertEqual(a.status,"active")
        self.assertEqual(self.client.get(f"/api/v1/artifacts/{a.pk}/download/").status_code,200)

    def test_infected_and_tampered_remain_hidden(self):
        from apps.artifacts.scanner import scan_quarantined
        from apps.artifacts.services import save_artifact,artifact_path
        t,_=submit(self.c,self.u,None,"scan",["text"],"","scan2")
        a=save_artifact(t,"note.txt","text/plain",b"synthetic",status="quarantined")
        with patch("apps.artifacts.scanner.scan_bytes",return_value="infected"):
            self.assertEqual(scan_quarantined(a.pk),"infected")
        a.refresh_from_db();self.assertEqual(a.status,"rejected")
        self.assertEqual(self.client.get(f"/api/v1/artifacts/{a.pk}/download/").status_code,404)
        self.assertEqual(self.client.post(f"/api/v1/artifacts/{a.pk}/delete/").status_code,200)
        b=save_artifact(t,"bad.txt","text/plain",b"original",status="quarantined")
        artifact_path(b).write_bytes(b"tampered")
        with patch("apps.artifacts.scanner.scan_bytes") as scanner:
            self.assertEqual(scan_quarantined(b.pk),"invalid")
            scanner.assert_not_called()
