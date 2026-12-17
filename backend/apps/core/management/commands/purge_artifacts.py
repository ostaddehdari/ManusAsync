from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.core.models import Artifact
from apps.artifacts.services import artifact_path

class Command(BaseCommand):
    help="Purge already logically deleted artifacts after the configured retention window; dry run default"
    def add_arguments(self,parser):
        parser.add_argument("--apply",action="store_true")
        parser.add_argument("--days",type=int,default=90)
    def handle(self,*args,**options):
        if options["days"]<1:raise ValueError("days must be positive")
        q=Artifact.objects.filter(status="deleted",deleted_at__lt=timezone.now()-timedelta(days=options["days"]))
        count=0
        for a in q.iterator():
            if options["apply"]:
                artifact_path(a).unlink(missing_ok=True)
                a.status="purged";a.save(update_fields=["status"])
            count+=1
        self.stdout.write(f"eligible={count}; applied={options['apply']}")
