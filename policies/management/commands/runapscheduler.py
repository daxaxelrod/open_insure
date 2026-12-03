import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from django.core.management.base import BaseCommand

from open_insure.scheduler import SCHEDULER_TIMEZONE, configure_scheduler

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Run the APScheduler job scheduler in a dedicated, blocking process "
        "(django-apscheduler's recommended deployment). Run web instances with "
        "IS_MAIN_SCHEDULER=False when using this, so jobs are not run twice."
    )

    def handle(self, *args, **options):
        scheduler = configure_scheduler(BlockingScheduler(timezone=SCHEDULER_TIMEZONE))
        try:
            self.stdout.write("Starting scheduler...")
            scheduler.start()
        except KeyboardInterrupt:
            self.stdout.write("Stopping scheduler...")
            scheduler.shutdown()
            self.stdout.write("Scheduler shut down successfully.")
