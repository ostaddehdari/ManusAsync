"""Persistent domain schema; all relationships are tenant-scoped by service queries."""
import uuid
from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.core.exceptions import ValidationError
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Email required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if not extra["is_staff"] or not extra["is_superuser"]:
            raise ValueError("Superuser flags required")
        return self.create_user(email, password, **extra)


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=120, blank=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="unique_email_ci")]


class Base(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        abstract = True


class Workspace(Base):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    name = models.CharField(max_length=120)
    status = models.CharField(max_length=16, default="active", choices=[("active","Active"),("suspended","Suspended")])
    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner","name"], name="unique_owner_workspace")]
        indexes = [models.Index(fields=["status"])]


class Membership(Base):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=16, default="member", choices=[("owner","Owner"),("admin","Admin"),("member","Member")])
    status = models.CharField(max_length=16, default="active", choices=[("active","Active"),("suspended","Suspended")])
    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace","user"], name="unique_workspace_member")]
        indexes = [models.Index(fields=["user","status"])]


class ProviderAccount(Base):
    workspace = models.ForeignKey(Workspace, on_delete=models.PROTECT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    label = models.CharField(max_length=100)
    provider = models.CharField(max_length=20, choices=[("manus","Manus"),("mock","Offline mock")])
    state = models.CharField(max_length=20, default="disconnected", choices=[(x,x) for x in ("disconnected","pending","active","revoked","error")])
    external_ref = models.CharField(max_length=255, blank=True)
    capability = models.JSONField(default=dict)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace","label"], name="unique_account_label")]
        indexes = [models.Index(fields=["workspace","state"])]


class CredentialRef(Base):
    account = models.ForeignKey(ProviderAccount, on_delete=models.CASCADE)
    encrypted_secret = models.BinaryField(editable=False)
    key_version = models.PositiveIntegerField()
    status = models.CharField(max_length=16, default="active", choices=[("active","Active"),("revoked","Revoked")])
    expires_at = models.DateTimeField(null=True, blank=True)
    rotated_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account","key_version"],name="unique_credential_version"),
            models.UniqueConstraint(fields=["account"],condition=Q(status="active"),name="one_active_credential"),
        ]


class ApiKey(Base):
    account = models.ForeignKey(ProviderAccount, on_delete=models.CASCADE)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    prefix = models.CharField(max_length=16, unique=True)
    digest = models.BinaryField(unique=True, editable=False)
    name = models.CharField(max_length=100)
    scopes = models.JSONField(default=list)
    status = models.CharField(max_length=16, default="active", choices=[("active","Active"),("revoked","Revoked")])
    expires_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        indexes = [models.Index(fields=["account","status"])]


class QuotaPolicy(Base):
    workspace = models.OneToOneField(Workspace, on_delete=models.CASCADE, null=True, blank=True)
    account = models.OneToOneField(ProviderAccount, on_delete=models.CASCADE, null=True, blank=True)
    key = models.OneToOneField(ApiKey, on_delete=models.CASCADE, null=True, blank=True)
    daily_limit = models.PositiveIntegerField(default=100)
    monthly_limit = models.PositiveIntegerField(default=1000)
    concurrency = models.PositiveIntegerField(default=2)
    max_bytes = models.PositiveBigIntegerField(default=10485760)
    class Meta:
        constraints = [models.CheckConstraint(condition=(
            Q(workspace__isnull=False,account__isnull=True,key__isnull=True) |
            Q(workspace__isnull=True,account__isnull=False,key__isnull=True) |
            Q(workspace__isnull=True,account__isnull=True,key__isnull=False)
        ), name="quota_exactly_one_target")]


class Project(Base):
    workspace = models.ForeignKey(Workspace, on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    archived_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        indexes = [models.Index(fields=["workspace","created_at"])]


class Conversation(Base):
    workspace = models.ForeignKey(Workspace, on_delete=models.PROTECT)
    project = models.ForeignKey(Project, on_delete=models.PROTECT, null=True, blank=True)
    account = models.ForeignKey(ProviderAccount, on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    provider_ref = models.CharField(max_length=255, null=True, blank=True)
    title = models.CharField(max_length=200)
    state = models.CharField(max_length=16, default="active")
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["account","provider_ref"],condition=Q(provider_ref__isnull=False),name="unique_provider_conversation")]
        indexes = [models.Index(fields=["workspace","updated_at"])]
    def clean(self):
        if self.account_id and self.account.workspace_id != self.workspace_id:
            raise ValidationError("Account workspace mismatch")
        if self.project_id and self.project.workspace_id != self.workspace_id:
            raise ValidationError("Project workspace mismatch")


class Message(Base):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE)
    role = models.CharField(max_length=16, choices=[(x,x) for x in ("user","assistant","system")])
    content = models.TextField()
    ordinal = models.PositiveBigIntegerField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["conversation","ordinal"],name="unique_message_ordinal")]
        ordering = ["ordinal"]


TASK_STATES = ("queued","running","succeeded","failed","cancelled","needs_input","unknown","cancel_requested")
class Task(Base):
    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT)
    account = models.ForeignKey(ProviderAccount, on_delete=models.PROTECT)
    key = models.ForeignKey(ApiKey, on_delete=models.PROTECT, null=True, blank=True)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    state = models.CharField(max_length=20, default="queued", choices=[(x,x) for x in TASK_STATES])
    idempotency_key = models.CharField(max_length=100, null=True, blank=True)
    fingerprint = models.CharField(max_length=64, blank=True)
    prompt = models.TextField()
    output_types = models.JSONField(default=list)
    model = models.CharField(max_length=100, blank=True)
    provider_ref = models.CharField(max_length=255, blank=True)
    error_code = models.CharField(max_length=80, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    lease_until = models.DateTimeField(null=True, blank=True)
    dispatch_started_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(state__in=TASK_STATES),name="valid_task_state"),
            models.UniqueConstraint(fields=["account","key","idempotency_key"],condition=Q(key__isnull=False,idempotency_key__isnull=False),name="unique_key_task_idempotency"),
            models.UniqueConstraint(fields=["account","requester","idempotency_key"],condition=Q(key__isnull=True,requester__isnull=False,idempotency_key__isnull=False),name="unique_user_task_idempotency"),
        ]
        indexes = [models.Index(fields=["state","created_at"])]
    def clean(self):
        if self.conversation_id and self.conversation.account_id != self.account_id:
            raise ValidationError("Conversation account mismatch")
        if self.key_id and self.key.account_id != self.account_id:
            raise ValidationError("Key account mismatch")


class TaskEvent(Base):
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    seq = models.PositiveBigIntegerField()
    kind = models.CharField(max_length=30)
    payload = models.JSONField(default=dict)
    upstream_event_ref = models.CharField(max_length=255, null=True, blank=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["task","seq"],name="unique_task_seq"),
            models.UniqueConstraint(fields=["task","upstream_event_ref"],condition=Q(upstream_event_ref__isnull=False),name="unique_upstream_event"),
        ]
        ordering = ["seq"]


class Artifact(Base):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, null=True, blank=True)
    draft_conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT, null=True, blank=True)
    draft_requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    draft_key = models.ForeignKey(ApiKey, on_delete=models.PROTECT, null=True, blank=True)
    filename = models.CharField(max_length=255)
    mime = models.CharField(max_length=100)
    bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_key = models.CharField(max_length=300, unique=True)
    origin = models.CharField(max_length=10, default="output", db_default="output")
    status = models.CharField(max_length=16, default="active")
    deleted_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        indexes = [models.Index(fields=["task","status"]),models.Index(fields=["draft_conversation","status"])]
        constraints = [models.CheckConstraint(condition=(
            Q(task__isnull=False,draft_conversation__isnull=True,draft_requester__isnull=True,draft_key__isnull=True)
            | Q(task__isnull=True,draft_conversation__isnull=False,draft_requester__isnull=False,origin="input")
        ),name="artifact_task_or_draft_scope")]


class TaskAttachment(Base):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="attachments")
    artifact = models.ForeignKey(Artifact, on_delete=models.PROTECT)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["task","artifact"], name="unique_task_attachment")]


class UsageEvent(Base):
    workspace = models.ForeignKey(Workspace, on_delete=models.PROTECT)
    account = models.ForeignKey(ProviderAccount, on_delete=models.PROTECT)
    key = models.ForeignKey(ApiKey, on_delete=models.PROTECT, null=True, blank=True)
    task = models.ForeignKey(Task, on_delete=models.PROTECT)
    metric = models.CharField(max_length=32)
    amount = models.DecimalField(max_digits=20, decimal_places=4)
    source = models.CharField(max_length=16, choices=[("observed","Observed"),("estimated","Estimated")])
    occurred_at = models.DateTimeField(default=timezone.now)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gte=0),name="nonnegative_usage"),models.UniqueConstraint(fields=["task","metric","source"],name="unique_task_metric")]
        indexes = [models.Index(fields=["account","occurred_at"])]


class AuditLog(Base):
    workspace = models.ForeignKey(Workspace, on_delete=models.PROTECT, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    action = models.CharField(max_length=60)
    target_type = models.CharField(max_length=40)
    target_id = models.UUIDField(null=True, blank=True)
    result = models.CharField(max_length=24)
    correlation_id = models.UUIDField(default=uuid.uuid4)
    class Meta:
        indexes = [models.Index(fields=["workspace","created_at"])]


class WebhookSubscription(Base):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE)
    target_url = models.URLField(max_length=500)
    secret_ref = models.CharField(max_length=255)
    events = models.JSONField(default=list)
    enabled = models.BooleanField(default=False)
    class Meta:
        indexes = [models.Index(fields=["workspace","enabled"])]


class WebhookDelivery(Base):
    subscription = models.ForeignKey(WebhookSubscription, on_delete=models.CASCADE)
    event = models.ForeignKey(TaskEvent, on_delete=models.CASCADE)
    attempt = models.PositiveIntegerField(default=1)
    state = models.CharField(max_length=20, default="queued")
    next_at = models.DateTimeField(default=timezone.now)
    response_code = models.PositiveSmallIntegerField(null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["subscription","event","attempt"],name="unique_webhook_delivery")]
        indexes = [models.Index(fields=["state","next_at"])]

class AuthThrottle(models.Model):
    digest = models.CharField(max_length=64,primary_key=True)
    count = models.PositiveIntegerField(default=0)
    window_started = models.DateTimeField(default=timezone.now)
