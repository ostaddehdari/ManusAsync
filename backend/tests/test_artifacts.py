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

    def test_scanned_input_followup_and_scope(self):
        from apps.artifacts.scanner import scan_quarantined
        from apps.core.models import Task,TaskAttachment
        original,_=submit(self.c,self.u,None,"anchor",["text"],"","anchor")
        self.assertEqual(execute_one().state,"succeeded")
        f=SimpleUploadedFile("note.txt",b"private synthetic input",content_type="text/plain")
        uploaded=self.client.post("/api/v1/uploads/",{"task_id":str(original.pk),"file":f}).json()
        aid=uploaded["id"]
        body={"conversation_id":str(self.c.pk),"prompt":"next","attachment_ids":[aid]}
        def send(token):
            return self.client.post("/api/v1/tasks/",body,content_type="application/json",HTTP_IDEMPOTENCY_KEY=token)
        self.assertEqual(send("next").status_code,422)
        with patch("apps.artifacts.scanner.scan_bytes",return_value="clean"):
            self.assertEqual(scan_quarantined(aid),"clean")
        self.assertEqual(self.client.get(f"/api/v1/uploads/{aid}/").json()["status"],"active")
        r=send("next");self.assertEqual(r.status_code,202)
        self.assertEqual(send("next").json()["id"],r.json()["id"])
        target=Task.objects.get(pk=r.json()["id"])
        self.assertEqual(TaskAttachment.objects.get(task=target).artifact_id.hex,aid.replace("-",""))
        self.assertEqual(execute_one().state,"succeeded")
        self.assertEqual(target.taskevent_set.get(kind="attachments").payload,{"count":1})
        self.assertNotIn("private synthetic input",str(list(target.taskevent_set.values("payload"))))
        # No other conversation may reuse the upload.
        other=Conversation.objects.create(workspace=self.c.workspace,account=self.c.account,owner=self.u,title="other")
        body["conversation_id"]=str(other.pk)
        self.assertEqual(send("other").status_code,422)
        stranger=User.objects.create_user("unrelated@example.test","pass")
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(f"/api/v1/uploads/{aid}/").status_code,404)

    def test_tampered_or_deleted_input_blocks_dispatch(self):
        from apps.artifacts.services import save_artifact,artifact_path
        from apps.core.models import TaskAttachment
        t,_=submit(self.c,self.u,None,"anchor2",["text"],"","anchor2")
        execute_one()
        a=save_artifact(t,"note.txt","text/plain",b"safe synthetic",status="active",origin="input")
        child,_=submit(self.c,self.u,None,"follow",["text"],"","follow",[str(a.pk)])
        artifact_path(a).write_bytes(b"modified")
        result=execute_one()
        self.assertEqual(result.pk,child.pk);self.assertEqual(result.state,"failed")
        self.assertEqual(result.error_code,"ATTACHMENT_UNAVAILABLE")
        self.assertIsNone(result.dispatch_started_at)

    def test_retention_dry_run_and_apply_only_deleted(self):
        from datetime import timedelta
        from django.core.management import call_command
        from django.utils import timezone
        from io import StringIO
        from apps.artifacts.services import save_artifact,artifact_path
        t,_=submit(self.c,self.u,None,"anchor3",["text"],"","anchor3")
        old=save_artifact(t,"old.txt","text/plain",b"synthetic old")
        keep=save_artifact(t,"keep.txt","text/plain",b"synthetic keep")
        Artifact.objects.filter(pk=old.pk).update(status="deleted",deleted_at=timezone.now()-timedelta(days=91))
        call_command("purge_artifacts",days=90,stdout=StringIO())
        self.assertTrue(artifact_path(old).exists())
        call_command("purge_artifacts",days=90,apply=True,stdout=StringIO())
        self.assertFalse(artifact_path(old).exists());self.assertTrue(artifact_path(keep).exists())
        old.refresh_from_db();self.assertEqual(old.status,"purged")

    def test_bearer_attachment_scope_and_account_rejection(self):
        from apps.artifacts.services import save_artifact
        from apps.keys.services import issue
        from apps.core.models import Task
        key1,raw1=issue(self.c.account,self.u,"one",["tasks:write","tasks:read","files:write","artifacts:read"])
        key2,raw2=issue(self.c.account,self.u,"two",["tasks:write","tasks:read","files:write","artifacts:read"])
        anchor,_=submit(self.c,self.u,key1,"anchor",["text"],"","bearer1")
        a=save_artifact(anchor,"note.txt","text/plain",b"synthetic",origin="input")
        payload={"conversation_id":str(self.c.pk),"prompt":"follow","attachment_ids":[str(a.pk)]}
        r=self.client.post("/api/v1/tasks/",payload,content_type="application/json",HTTP_IDEMPOTENCY_KEY="otherkey",HTTP_AUTHORIZATION="Bearer "+raw2)
        self.assertEqual(r.status_code,422)
        self.assertEqual(self.client.get(f"/api/v1/uploads/{a.pk}/",HTTP_AUTHORIZATION="Bearer "+raw2).status_code,404)
        r=self.client.post("/api/v1/tasks/",payload,content_type="application/json",HTTP_IDEMPOTENCY_KEY="samekey",HTTP_AUTHORIZATION="Bearer "+raw1)
        self.assertEqual(r.status_code,202)
        self.assertEqual(Task.objects.get(pk=r.json()["id"]).attachments.count(),1)

    def test_draft_before_first_task_and_restored_list(self):
        from apps.artifacts.scanner import scan_quarantined
        from apps.core.models import Task,TaskAttachment
        cid=str(self.c.pk)
        f=SimpleUploadedFile("first.txt",b"first message fixture",content_type="text/plain")
        r=self.client.post("/api/v1/uploads/",{"conversation_id":cid,"file":f})
        self.assertEqual(r.status_code,201)
        aid=r.json()["id"];self.assertIsNone(Artifact.objects.get(pk=aid).task_id)
        self.assertEqual(Task.objects.count(),0)
        self.assertEqual(self.client.get("/api/v1/uploads/",{"conversation_id":cid}).json()["results"][0]["id"],aid)
        body={"conversation_id":cid,"prompt":"first","attachment_ids":[aid]}
        def send():
            return self.client.post("/api/v1/tasks/",body,content_type="application/json",HTTP_IDEMPOTENCY_KEY="first")
        self.assertEqual(send().status_code,422)
        with patch("apps.artifacts.scanner.scan_bytes",return_value="clean"):
            self.assertEqual(scan_quarantined(aid),"clean")
        r=send();self.assertEqual(r.status_code,202)
        task=Task.objects.get(pk=r.json()["id"])
        a=Artifact.objects.get(pk=aid)
        self.assertEqual(a.task_id,task.pk);self.assertIsNone(a.draft_conversation_id)
        self.assertEqual(TaskAttachment.objects.get(task=task).artifact_id,a.pk)
        self.assertEqual(self.client.get("/api/v1/uploads/",{"conversation_id":cid}).json()["results"],[])
        self.assertEqual(execute_one().state,"succeeded")
        self.assertEqual(task.taskevent_set.get(kind="attachments").payload,{"count":1})
        self.assertEqual(send().json()["id"],r.json()["id"])

    def test_draft_scoping_and_limits(self):
        from apps.artifacts.scanner import scan_quarantined
        from apps.keys.services import issue
        _,raw1=issue(self.c.account,self.u,"draft-one",["tasks:write","tasks:read","files:write","artifacts:read"])
        _,raw2=issue(self.c.account,self.u,"draft-two",["tasks:write","tasks:read","files:write","artifacts:read"])
        cid=str(self.c.pk)
        for i in range(5):
            f=SimpleUploadedFile("file.txt",b"fixture",content_type="text/plain")
            r=self.client.post("/api/v1/uploads/",{"conversation_id":cid,"file":f},HTTP_AUTHORIZATION="Bearer "+raw1)
            self.assertEqual(r.status_code,201)
        aid=r.json()["id"]
        f=SimpleUploadedFile("six.txt",b"fixture",content_type="text/plain")
        self.assertEqual(self.client.post("/api/v1/uploads/",{"conversation_id":cid,"file":f},HTTP_AUTHORIZATION="Bearer "+raw1).status_code,422)
        self.assertEqual(self.client.get(f"/api/v1/uploads/{aid}/",HTTP_AUTHORIZATION="Bearer "+raw2).status_code,404)
        self.assertEqual(self.client.get("/api/v1/uploads/",{"conversation_id":cid},HTTP_AUTHORIZATION="Bearer "+raw2).json()["results"],[])
        with patch("apps.artifacts.scanner.scan_bytes",return_value="clean"):
            self.assertEqual(scan_quarantined(aid),"clean")
        body={"conversation_id":cid,"prompt":"foreign","attachment_ids":[aid]}
        self.assertEqual(self.client.post("/api/v1/tasks/",body,content_type="application/json",HTTP_IDEMPOTENCY_KEY="foreign",HTTP_AUTHORIZATION="Bearer "+raw2).status_code,422)
        self.assertEqual(self.client.post(f"/api/v1/artifacts/{aid}/delete/",HTTP_AUTHORIZATION="Bearer "+raw1).status_code,200)

    def test_passive_preview_only_and_authorized(self):
        t,_=submit(self.c,self.u,None,"preview",["audio","image","file"],"","preview")
        self.assertEqual(execute_one().state,"succeeded")
        image=Artifact.objects.get(task=t,mime="image/png")
        audio=Artifact.objects.get(task=t,mime="audio/wav")
        text=Artifact.objects.get(task=t,mime="text/plain")
        def preview(a):return self.client.get(f"/api/v1/artifacts/{a.pk}/preview/")
        for a in (image,audio):
            r=preview(a);self.assertEqual(r.status_code,200);self.assertEqual(r["Content-Type"],a.mime)
            self.assertEqual(r["Cache-Control"],"no-store");self.assertEqual(r["X-Content-Type-Options"],"nosniff");self.assertTrue(b"".join(r.streaming_content))
        self.assertEqual(preview(text).status_code,404)
        user2=User.objects.create_user("preview-other@example.test","pass")
        self.client.force_login(user2);self.assertEqual(preview(image).status_code,404)
        self.client.force_login(self.u)
        self.assertEqual(self.client.post(f"/api/v1/artifacts/{image.pk}/delete/").status_code,200)
        self.assertEqual(preview(image).status_code,404)
        self.assertTrue(Artifact.objects.filter(pk=image.pk,status="deleted").exists())
