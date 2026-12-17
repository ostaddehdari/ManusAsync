from collections import Counter
from django.core.management.base import BaseCommand, CommandError
from apps.artifacts.scanner import scan_quarantined
from apps.core.models import Artifact

class Command(BaseCommand):
    help = "Scan quarantined inputs using configured private clamd socket or clamscan command; never release on failure"
    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=20)
    def handle(self, *args, **options):
        limit = options["limit"]
        if not 1 <= limit <= 100:
            raise CommandError("limit must be 1..100")
        ids = list(Artifact.objects.filter(status="quarantined").order_by("created_at").values_list("id", flat=True)[:limit])
        result = Counter(scan_quarantined(pk) for pk in ids)
        self.stdout.write(" ".join(f"{k}={v}" for k,v in sorted(result.items())) or "eligible=0")
        if result["unavailable"] or result["invalid"]:
            raise CommandError("Some files remain quarantined")
