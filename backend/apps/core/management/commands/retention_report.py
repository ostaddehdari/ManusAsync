"""Read-only age inventory for policy review. Counts are not permission to delete."""
from datetime import timedelta
import json
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Sum
from django.utils import timezone
from apps.core.models import Artifact, AuditLog, Message, Task, TaskEvent, UsageEvent
from .purge_artifacts import eligible

class Command(BaseCommand):
    help = "Aggregate retention planning counts; never mutate records or send data"
    def add_arguments(self, parser):
        for flag, value in (("prompt",90), ("artifact",90), ("event",30), ("audit",180), ("usage",365)):
            parser.add_argument(f"--{flag}-days", type=int, default=value)
    def handle(self, *args, **options):
        policies = {k:options[k+"_days"] for k in ("prompt","artifact","event","audit","usage")}
        if any(not 1 <= v <= 36500 for v in policies.values()):
            raise CommandError("Invalid retention age")
        now = timezone.now()
        cutoff = {k:now-timedelta(days=v) for k,v in policies.items()}
        deleted = Artifact.objects.filter(status="deleted", deleted_at__lt=cutoff["artifact"])
        candidates = eligible(cutoff["artifact"])
        older = Artifact.objects.filter(created_at__lt=cutoff["artifact"])
        self.stdout.write(json.dumps({
            "mode":"report_only", "proposed_days":policies,
            "old_records":{
                "messages":Message.objects.filter(created_at__lt=cutoff["prompt"]).count(),
                "tasks":Task.objects.filter(created_at__lt=cutoff["prompt"]).count(),
                "artifacts":older.count(),
                "events":TaskEvent.objects.filter(created_at__lt=cutoff["event"]).count(),
                "audit":AuditLog.objects.filter(created_at__lt=cutoff["audit"]).count(),
                "usage":UsageEvent.objects.filter(occurred_at__lt=cutoff["usage"]).count(),
            },
            "artifact_purge":{
                "eligible":candidates.count(),
                "bytes":candidates.aggregate(n=Sum("bytes"))["n"] or 0,
                "held_unresolved":deleted.count()-candidates.count(),
                "apply_enabled":False,
            }
        },sort_keys=True))
