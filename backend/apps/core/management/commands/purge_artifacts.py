"""Bounded, operator-reviewed purge; never deletes active artifacts or database rows."""
from datetime import timedelta
import hashlib
import json
import os
import stat
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from apps.core.models import Artifact
from apps.artifacts.services import artifact_path

UNRESOLVED = ("queued", "running", "needs_input", "cancel_requested", "unknown")


def eligible(cutoff):
    return (Artifact.objects.filter(status="deleted", deleted_at__lt=cutoff)
            .exclude(task__state__in=UNRESOLVED)
            .exclude(taskattachment__task__state__in=UNRESOLVED))


def fingerprint(rows, days, limit):
    # Hash only, no artifact IDs, paths, filenames or private data in output.
    fields = [[str(a.pk), a.deleted_at.isoformat(), a.storage_key, a.sha256, a.bytes] for a in rows]
    return hashlib.sha256(json.dumps([days, limit, fields], separators=(",", ":")).encode()).hexdigest()


class Command(BaseCommand):
    help = "Plan a bounded purge; apply only after policy, verified restore and matching dry-run plan"
    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--days", type=int, default=90)
        parser.add_argument("--limit", type=int, default=100)
        parser.add_argument("--expected-plan")
    def handle(self, *args, **options):
        days, limit, apply = options["days"], options["limit"], options["apply"]
        if not 1 <= days <= 36500 or not 1 <= limit <= 1000:
            raise CommandError("Invalid retention days or batch limit")
        if apply and (os.environ.get("MANUS_RETENTION_APPLY") != "1" or
                      os.environ.get("MANUS_RETENTION_RESTORE_VERIFIED") != "1" or
                      not options["expected_plan"]):
            raise CommandError("Purge denied: policy, verified restore and reviewed plan required")
        cutoff = timezone.now() - timedelta(days=days)
        failed = missing = applied = 0
        with transaction.atomic():
            q = eligible(cutoff)
            total = q.count()
            batch = q.order_by("deleted_at", "pk")
            if apply:
                batch = batch.select_for_update(of=("self",))
            rows = list(batch[:limit])
            plan = fingerprint(rows, days, limit)
            self.stdout.write(f"eligible={total}; batch={len(rows)}; bytes={sum(a.bytes for a in rows)}; plan={plan}")
            if not apply:
                return
            if plan != options["expected_plan"]:
                raise CommandError("Purge denied: dry-run plan changed")
            # Validate every path before unlinking any file. Never follow symlinks.
            paths = []
            for a in rows:
                try:
                    path = artifact_path(a)
                    try:
                        if not stat.S_ISREG(path.lstat().st_mode):
                            raise ValueError("Not a regular file")
                    except FileNotFoundError:
                        pass
                    paths.append(path)
                except (OSError, ValueError):
                    raise CommandError("Purge denied: invalid storage reference") from None
            for a, path in zip(rows, paths):
                try:
                    path.unlink()
                except FileNotFoundError:
                    # A retry after interrupted filesystem/DB update can reconcile missing bytes.
                    missing += 1
                except OSError:
                    failed += 1
                    continue
                a.status = "purged"
                a.save(update_fields=["status"])
                applied += 1
        self.stdout.write(f"applied={applied}; missing={missing}; failed={failed}")
        if failed:
            raise CommandError("Purge incomplete; inspect private storage and review a fresh dry-run")
