from django.test import TestCase
from django.db import IntegrityError, transaction
from django.core.exceptions import ValidationError
from apps.core.models import User, Workspace, Membership, ProviderAccount, QuotaPolicy, Conversation, Task, TaskEvent

class ModelTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user("a@example.test","Password123!")
        self.workspace=Workspace.objects.create(owner=self.user,name="A")
        self.account=ProviderAccount.objects.create(workspace=self.workspace,created_by=self.user,label="mock",provider="mock")

    def test_user_email_and_workspace_unique(self):
        self.assertTrue(self.user.check_password("Password123!"))
        with self.assertRaises(IntegrityError),transaction.atomic():
            User.objects.create_user("A@example.test","password")
        with self.assertRaises(IntegrityError),transaction.atomic():
            Workspace.objects.create(owner=self.user,name="A")

    def test_membership_and_quota(self):
        Membership.objects.create(workspace=self.workspace,user=self.user)
        with self.assertRaises(IntegrityError),transaction.atomic():
            Membership.objects.create(workspace=self.workspace,user=self.user)
        with self.assertRaises(IntegrityError),transaction.atomic():
            QuotaPolicy.objects.create()
        with self.assertRaises(IntegrityError),transaction.atomic():
            QuotaPolicy.objects.create(workspace=self.workspace,account=self.account)

    def test_tenant_mismatch(self):
        other=Workspace.objects.create(owner=self.user,name="B")
        conv=Conversation(workspace=other,owner=self.user,account=self.account,title="bad")
        with self.assertRaises(ValidationError):
            conv.clean()

    def test_task_and_event_idempotency(self):
        conv=Conversation.objects.create(workspace=self.workspace,owner=self.user,account=self.account,title="A")
        task=Task.objects.create(conversation=conv,account=self.account,requester=self.user,prompt="hi",idempotency_key="x")
        with self.assertRaises(IntegrityError),transaction.atomic():
            Task.objects.create(conversation=conv,account=self.account,requester=self.user,prompt="hi",idempotency_key="x")
        TaskEvent.objects.create(task=task,seq=1,kind="status")
        with self.assertRaises(IntegrityError),transaction.atomic():
            TaskEvent.objects.create(task=task,seq=1,kind="status")
