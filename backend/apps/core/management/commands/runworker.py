import time
from django.core.management.base import BaseCommand
from apps.provider.worker import execute_one
from apps.tasks.services import recover_expired

class Command(BaseCommand):
    help="Execute queued jobs; run independently of the web process"
    def add_arguments(self,parser):parser.add_argument("--once",action="store_true")
    def handle(self,*args,**options):
        while True:
            recover_expired()
            result=execute_one()
            if options["once"]:
                if result:self.stdout.write(result.state)
                return
            if result is None:time.sleep(1)
