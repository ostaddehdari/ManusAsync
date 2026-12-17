from django.core.management.base import BaseCommand
from apps.webhooks.services import deliver_one

class Command(BaseCommand):
    help="Send one opt-in webhook from queue (metadata only)"
    def handle(self,*args,**kwargs):
        item=deliver_one()
        self.stdout.write(item.state if item else "no delivery")
