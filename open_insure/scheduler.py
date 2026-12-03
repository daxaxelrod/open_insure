"""APScheduler setup.

Jobs are stored in the database via django-apscheduler's DjangoJobStore, so the
scheduler must never be started while Django is merely being set up (e.g. inside
AppConfig.ready()), because management commands such as ``migrate`` would then
query the ``django_apscheduler_djangojob`` table before it exists.

The scheduler is started in one of two places only:

* ``open_insure/wsgi.py``: in-process BackgroundScheduler for the web server
  (gunicorn or ``manage.py runserver``), only when ``IS_MAIN_SCHEDULER=True``.
  Management commands (migrate, test, shell, ...) never import wsgi.py.
* ``manage.py runapscheduler``: dedicated BlockingScheduler process, the pattern
  recommended by django-apscheduler. Run it with ``IS_MAIN_SCHEDULER=False`` on
  the web instances so jobs are not scheduled twice.
"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.base import BaseScheduler
from apscheduler.triggers.cron import CronTrigger
from django.conf import settings
from django_apscheduler import util
from django_apscheduler.jobstores import DjangoJobStore
from django_apscheduler.models import DjangoJobExecution

logger = logging.getLogger(__name__)

SCHEDULER_TIMEZONE = "America/New_York"

_in_process_scheduler: BaseScheduler | None = None


@util.close_old_connections
def delete_old_job_executions(max_age: int = 604_800) -> None:
    """Prune job execution history older than ``max_age`` seconds (default 7 days)."""
    DjangoJobExecution.objects.delete_old_job_executions(max_age)


def configure_scheduler(scheduler: BaseScheduler) -> BaseScheduler:
    """Attach the job store and register all jobs (does not start the scheduler)."""
    from policies.risk.email_scheduler import (
        schedule_email_premium_notification_emails,
    )

    scheduler.add_jobstore(DjangoJobStore(), "default")
    schedule_email_premium_notification_emails(scheduler)
    scheduler.add_job(
        delete_old_job_executions,
        CronTrigger(day_of_week="mon", hour="00", minute="00"),
        id="delete_old_job_executions",
        max_instances=1,
        replace_existing=True,
    )
    return scheduler


def create_scheduler() -> BaseScheduler:
    """Create, configure and start an in-process BackgroundScheduler."""
    scheduler = configure_scheduler(BackgroundScheduler(timezone=SCHEDULER_TIMEZONE))
    scheduler.start()
    return scheduler


def start_in_process_scheduler() -> BaseScheduler | None:
    """Start the background scheduler once per process if this is the main scheduler."""
    global _in_process_scheduler
    if not settings.IS_MAIN_SCHEDULER or _in_process_scheduler is not None:
        return _in_process_scheduler
    logger.info("Starting in-process APScheduler (IS_MAIN_SCHEDULER=True)")
    _in_process_scheduler = create_scheduler()
    return _in_process_scheduler
