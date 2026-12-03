#!/bin/sh
set -e

python manage.py migrate --noinput

# Collect admin/DRF static assets into STATIC_ROOT for WhiteNoise to serve.
python manage.py collectstatic --noinput

# Default to a single worker: if IS_MAIN_SCHEDULER=True, each gunicorn worker
# starts its own APScheduler (via open_insure/wsgi.py), which would send
# duplicate emails. Either keep 1 worker and scale with threads, or set
# IS_MAIN_SCHEDULER=False here and run `python manage.py runapscheduler` as a
# separate single process, then raise GUNICORN_WORKERS freely.
exec gunicorn open_insure.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${GUNICORN_WORKERS:-1}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --access-logfile=- \
    --capture-output \
    --enable-stdio-inheritance
