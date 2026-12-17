"""Optional bounded maintenance loop. Retention reports only, never automatic deletion."""
import time
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

class Command(BaseCommand):
    help="Scan quarantined files periodically and report eligible retention; physical deletion is never enabled here"
    def add_arguments(self,parser):
        parser.add_argument("--once",action="store_true")
        parser.add_argument("--interval",type=int,default=60)
        parser.add_argument("--limit",type=int,default=20)
        parser.add_argument("--days",type=int,default=90)
    def handle(self,*args,**options):
        if not 60<=options["interval"]<=3600 or not 1<=options["limit"]<=100 or options["days"]<1:
            raise CommandError("Invalid maintenance limits")
        while True:
            failed=False
            try:
                call_command("scan_artifacts",limit=options["limit"],stdout=self.stdout)
            except CommandError:
                self.stderr.write("Scan incomplete; unverified files remain quarantined")
                failed=True
            call_command("purge_artifacts",days=options["days"],stdout=self.stdout)
            if options["once"]:
                if failed:raise CommandError("Maintenance scan incomplete")
                return
            time.sleep(options["interval"])
