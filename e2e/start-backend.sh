#!/usr/bin/env bash
# Boots a throwaway, seeded Django backend for the e2e run (called by
# playwright.config.ts). Uses its own SQLite file so it never touches
# db.sqlite3, and works without a .env (CI) by defaulting every required var.
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p e2e/.tmp logs
DB_FILE="$PWD/e2e/.tmp/e2e.sqlite3"
rm -f "$DB_FILE"

export PIPENV_DONT_LOAD_ENV=1 # don't let .env override what we set here
export DATABASE_URL="sqlite:///$DB_FILE"
export DEBUG=True
export IS_MAIN_SCHEDULER=False
export NOTIFY_ADMINS_OF_EVENTS=False
export SECRET_KEY="${SECRET_KEY:-e2e-insecure-secret-key-0123456789abcdefghijkl}"
# Short-lived access tokens exercise the axios-jwt refresh path. simplejwt
# reads minutes as an int, so 1 is the floor.
export ACCESS_TOKEN_LIFETIME_MINUTES=1
export REFRESH_TOKEN_LIFETIME_DAYS=1
export ESCROW_AGENT=logger
export ADMIN_EMAIL="${ADMIN_EMAIL:-admin@example.com}"
export EMAIL_HOST_USERNAME="${EMAIL_HOST_USERNAME:-postmaster@example.com}"
export EMAIL_HOST_PASSWORD="${EMAIL_HOST_PASSWORD:-x}"
export EMAIL_HOST="${EMAIL_HOST:-smtp.example.com}"
export EMAIL_PORT="${EMAIL_PORT:-587}"
export FRONTEND_URL="http://localhost:${E2E_FRONTEND_PORT:-3001}"
export CORS_ALLOWED_ORIGINS="http://localhost:${E2E_FRONTEND_PORT:-3001}"
export CSRF_TRUSTED_ORIGINS="http://localhost:${E2E_FRONTEND_PORT:-3001}"
export ALLOWED_HOSTS="localhost,127.0.0.1"

pipenv run python manage.py migrate --noinput -v0
pipenv run python manage.py seed_dev
exec pipenv run python manage.py runserver "127.0.0.1:${E2E_BACKEND_PORT:-8001}" --noreload
