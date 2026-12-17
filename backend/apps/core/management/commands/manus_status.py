"""Read-only, aggregate operational snapshot; no external network or user data."""
import json
import shutil
from pathlib import Path
import os
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Count,Sum,Min
from django.utils import timezone
from apps.core.models import Task,Artifact,WebhookDelivery

def counts(query):
    return {row["state"]:row["n"] for row in query.values("state").annotate(n=Count("pk"))}

class Command(BaseCommand):
    help="Print read-only aggregate health counters (operator terminal only)"
    def handle(self,*args,**kwargs):
        now=timezone.now()
        oldest=Task.objects.filter(state="queued").aggregate(t=Min("created_at"))["t"]
        root=Path(os.environ.get("MANUS_ARTIFACT_ROOT",str(settings.BASE_DIR/"private-artifacts")))
        try:free=shutil.disk_usage(root).free
        except OSError:free=None
        artifact={row["status"]:{"count":row["n"],"bytes":row["size"] or 0}
                  for row in Artifact.objects.values("status").annotate(n=Count("pk"),size=Sum("bytes"))}
        self.stdout.write(json.dumps({
            "tasks":counts(Task.objects.all()),
            "oldest_queued_seconds":max(0,int((now-oldest).total_seconds())) if oldest else None,
            "expired_running_leases":Task.objects.filter(state="running",lease_until__lt=now).count(),
            "artifacts":artifact,"artifact_storage_free_bytes":free,
            "webhook_deliveries":counts(WebhookDelivery.objects.all()),
        },sort_keys=True))
