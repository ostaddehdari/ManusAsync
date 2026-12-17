from unittest.mock import patch
from django.test import TestCase
from apps.core.models import User,Workspace,ProviderAccount,Conversation,Task,WebhookSubscription,WebhookDelivery
from apps.events.services import append_event
from apps.webhooks.services import validate_destination,sign,deliver_one
from django.utils import timezone

class WebhookTests(TestCase):
    def setUp(self):
        u=User.objects.create_user("webhook@example.test","pass");w=Workspace.objects.create(owner=u,name="W")
        a=ProviderAccount.objects.create(workspace=w,created_by=u,label="A",provider="mock")
        c=Conversation.objects.create(workspace=w,account=a,owner=u,title="C")
        self.t=Task.objects.create(conversation=c,account=a,requester=u,prompt="private prompt")
        self.s=WebhookSubscription.objects.create(workspace=w,target_url="https://example.test/hook",secret_ref="MANUS_WEBHOOK_SECRET_TEST",events=["done"],enabled=True)
    def test_ssrf_and_signature(self):
        private=lambda *a,**k:[(None,None,None,None,("127.0.0.1",443))]
        with self.assertRaises(ValueError):validate_destination("https://example.test/",private)
        with self.assertRaises(ValueError):validate_destination("http://example.test/",private)
        with self.assertRaises(ValueError):validate_destination("https://a:b@example.test/",private)
        public=lambda *a,**k:[(None,None,None,None,("93.184.216.34",443))]
        self.assertEqual(validate_destination("https://example.test/",public)[1],"93.184.216.34")
        self.assertNotEqual(sign("secret",b"abc",1),sign("secret",b"abc",2))
    def test_retry_limit_metadata_only(self):
        event=append_event(self.t.pk,"done",{"state":"succeeded"})
        self.assertIsNone(deliver_one())
        def fake(url,secret,payload,timestamp):
            self.assertNotIn(b"private prompt",payload);self.assertIn(b"task_id",payload);return 503
        with patch.dict("os.environ",{"MANUS_WEBHOOKS_ENABLED":"1","MANUS_WEBHOOK_SECRET_TEST":"synthetic"}):
            for i in range(3):
                WebhookDelivery.objects.filter(state="queued").update(next_at=timezone.now())
                self.assertEqual(deliver_one(fake).state,"failed")
            self.assertEqual(WebhookDelivery.objects.filter(event=event).count(),3)
            self.assertIsNone(deliver_one(fake))
