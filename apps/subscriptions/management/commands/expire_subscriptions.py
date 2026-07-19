from django.core.management.base import BaseCommand
from datetime import date
from apps.subscriptions.models import Subscription

class Command(BaseCommand):
    def handle(self, *args, **kwargs):
        Subscription.objects.filter(
            status="active",
            end_date__lt=date.today()
        ).update(status="expired")
