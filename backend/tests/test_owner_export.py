import io
import json
import tempfile
import zipfile
from unittest.mock import patch
from django.test import TestCase
from apps.artifacts.services import save_artifact, artifact_path
from apps.core.models import User,Workspace,Membership,ProviderAccount,Conversation,Message,Task,CredentialRef
from apps.keys.services import issue

class OwnerExportTests(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        env=patch.dict("os.environ",{"MANUS_ARTIFACT_ROOT":tmp.name});env.start();self.addCleanup(env.stop)
        self.u=User.objects.create_user("owner-export@example.test")
        self.other=User.objects.create_user("other-export@example.test")
        w=Workspace.objects.create(owner=self.u,name="shared")
        for u in (self.u,self.other):Membership.objects.create(workspace=w,user=u)
        self.a=ProviderAccount.objects.create(workspace=w,created_by=self.u,label="A",provider="mock",state="active")
        b=ProviderAccount.objects.create(workspace=w,created_by=self.other,label="B",provider="mock",state="active")
        self.c=Conversation.objects.create(workspace=w,owner=self.u,account=self.a,title="mine")
        foreign=Conversation.objects.create(workspace=w,owner=self.other,account=b,title="foreign-only")
        self.archived=Conversation.objects.create(workspace=w,owner=self.u,account=self.a,title="archived",state="archived")
        for c,msg in ((self.c,"own text"),(foreign,"other person's text"),(self.archived,"archived text")):
            Message.objects.create(conversation=c,role="user",content=msg,ordinal=1)
        self.t=Task.objects.create(conversation=self.c,account=self.a,requester=self.u,state="succeeded",prompt="owner prompt")
        archived_task=Task.objects.create(conversation=self.archived,account=self.a,requester=self.u,state="succeeded",prompt="hidden")
        self.file=save_artifact(self.t,"../../private.txt","text/plain",b"own byte fixture")
        save_artifact(self.t,"quarantine.txt","text/plain",b"quarantined bytes",status="quarantined",origin="input")
        save_artifact(self.t,"deleted.txt","text/plain",b"deleted bytes",status="deleted")
        save_artifact(archived_task,"archived.txt","text/plain",b"archived bytes")
        CredentialRef.objects.create(account=self.a,encrypted_secret=b"SECRET_SENTINEL",key_version=1)
        _,self.raw=issue(self.a,self.u,"key",["tasks:read"])
        self.client.force_login(self.u)

    def test_session_export_bounded_and_isolated(self):
        response=self.client.get("/api/v1/me/export/")
        self.assertEqual(response.status_code,200);self.assertEqual(response["Cache-Control"],"no-store")
        raw=b"".join(response.streaming_content)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            m=json.loads(z.read("manifest.json"))
            self.assertEqual(set(c["title"] for c in m["conversations"]),{"mine","archived"})
            self.assertEqual(set(x["content"] for x in m["messages"]),{"own text","archived text"})
            self.assertEqual(set(z.namelist()),{"manifest.json","artifacts/"+str(self.file.pk)})
            self.assertEqual(z.read("artifacts/"+str(self.file.pk)),b"own byte fixture")
            manifest=z.read("manifest.json")
            for value in (b"SECRET_SENTINEL",b"foreign-only",b"deleted.txt",self.raw.encode()):
                self.assertNotIn(value,manifest)
        self.assertTrue(artifact_path(self.file).exists())
        self.assertEqual(self.client.get("/api/v1/me/export/",HTTP_AUTHORIZATION="Bearer "+self.raw).status_code,401)
        self.client.logout()
        self.assertEqual(self.client.get("/api/v1/me/export/").status_code,401)

    def test_export_size_and_integrity_fail_without_partial_archive(self):
        with patch("apps.conversations.owner_export.MAX_ROWS",1):
            self.assertEqual(self.client.get("/api/v1/me/export/").status_code,413)
        artifact_path(self.file).write_bytes(b"bad")
        self.assertEqual(self.client.get("/api/v1/me/export/").status_code,409)
