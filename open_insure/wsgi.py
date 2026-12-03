"""
WSGI config for open_insure project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'open_insure.settings')

application = get_wsgi_application()

# Start the in-process job scheduler only when serving HTTP (gunicorn/runserver),
# never during management commands. No-op unless IS_MAIN_SCHEDULER=True.
from open_insure.scheduler import start_in_process_scheduler  # noqa: E402

start_in_process_scheduler()
