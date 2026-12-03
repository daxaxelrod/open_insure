# Local development + pre-publish checks. Run `make help` for the list.
#
# Env precedence: PIPENV_DONT_LOAD_ENV stops `pipenv run` from loading .env
# (which would override the shell). settings.py still reads .env itself but
# never overrides variables that are already set, so a variable given on the
# command line (e.g. DATABASE_URL=... make test) wins over .env.

SHELL := /bin/bash
.DEFAULT_GOAL := help

PY      := PIPENV_DONT_LOAD_ENV=1 pipenv run python
MANAGE  := $(PY) manage.py
NPM_FE  := npm --prefix frontend
PG_URL  := postgres://postgres:postgres@localhost:5433/open_insure

# Production-like settings for `manage.py check --deploy` (no .env needed).
PROD_ENV := DEBUG=False \
	SECRET_KEY=check-deploy-0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJ \
	ALLOWED_HOSTS=api.example.com \
	CORS_ALLOWED_ORIGINS=https://app.example.com \
	CSRF_TRUSTED_ORIGINS=https://app.example.com \
	ACCESS_TOKEN_LIFETIME_MINUTES=5 REFRESH_TOKEN_LIFETIME_DAYS=14 \
	ESCROW_AGENT=logger IS_MAIN_SCHEDULER=False ADMIN_EMAIL=admin@example.com \
	EMAIL_HOST_USERNAME=postmaster@example.com EMAIL_HOST_PASSWORD=x \
	EMAIL_HOST=smtp.example.com EMAIL_PORT=587 FRONTEND_URL=https://app.example.com

.PHONY: help setup env-files dev seed reset-db test test-backend test-frontend \
	lint check e2e test-pg pg-up pg-down docker-up docker-up-pg docker-down

help: ## Show this help
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: env-files ## Install deps (pipenv + npm), create .env files if missing, migrate, seed
	@pipenv --venv >/dev/null 2>&1 || pipenv --python 3.13
	pipenv sync --dev
	$(NPM_FE) ci --no-audit --no-fund
	@mkdir -p logs
	$(MANAGE) migrate
	$(MANAGE) seed_dev

env-files: ## Create .env and frontend/.env from the examples (never overwrites)
	@if [ ! -f .env ]; then \
		sed -e 's/^DEBUG=.*/DEBUG=True/' -e 's/^IS_MAIN_SCHEDULER=.*/IS_MAIN_SCHEDULER=False/' \
			.env.example > .env && echo "created .env (DEBUG=True, IS_MAIN_SCHEDULER=False)"; \
	else echo ".env exists, leaving it alone"; fi
	@if [ ! -f frontend/.env ]; then cp frontend/.env.example frontend/.env && echo "created frontend/.env"; \
	else echo "frontend/.env exists, leaving it alone"; fi

dev: ## Run Django on :8000 and Vite on :3000 (Ctrl-C stops both)
	@./scripts/dev.sh

seed: ## Create/refresh demo users + data (DEBUG only, idempotent)
	$(MANAGE) seed_dev

reset-db: ## Delete the local SQLite db, then migrate + seed
	@case "$${DATABASE_URL:-sqlite}" in sqlite*) ;; \
		*) echo "reset-db only handles SQLite (DATABASE_URL=$$DATABASE_URL). For the compose Postgres: make pg-down && docker volume rm open_insure_pgdata"; exit 1;; esac
	rm -f db.sqlite3
	@mkdir -p logs
	$(MANAGE) migrate
	$(MANAGE) seed_dev

test: test-backend test-frontend ## Backend + frontend unit tests

test-backend:
	$(MANAGE) test

test-frontend:
	$(NPM_FE) test

lint: ## ESLint + TypeScript typecheck + Django system checks
	$(NPM_FE) run lint
	$(NPM_FE) run typecheck
	$(MANAGE) check

check: test ## Everything CI does + migrations/deploy checks + dependency audits
	$(NPM_FE) run build
	$(MANAGE) makemigrations --check --dry-run
	@echo "--- manage.py check --deploy (production-like env; warnings are listed, errors fail)"
	PIPENV_DONT_LOAD_ENV=1 $(PROD_ENV) pipenv run python manage.py check --deploy
	@echo "--- pip-audit"
	PIPENV_DONT_LOAD_ENV=1 pipenv run pip-audit
	@echo "--- npm audit (runtime deps, high+)"
	$(NPM_FE) audit --omit=dev --audit-level=high

e2e: ## Playwright smoke tests (boots a seeded backend on :8001 + built frontend on :3001)
	cd e2e && npm ci --no-audit --no-fund && npx playwright install chromium && npx playwright test

pg-up: ## Start the compose Postgres (localhost:5433)
	docker compose --profile postgres up -d --wait postgres

pg-down: ## Stop the compose Postgres (data kept in the pgdata volume)
	docker compose --profile postgres stop postgres

test-pg: pg-up ## Backend tests against Postgres (via docker)
	DATABASE_URL=$(PG_URL) $(MANAGE) test --noinput

docker-up: ## Build + start backend (:8000) and frontend (:3000) containers
	docker compose up --build -d --wait backend frontend
	@echo "backend http://localhost:8000  frontend http://localhost:3000  (stop: make docker-down)"

docker-up-pg: ## Same as docker-up, but the backend container uses the compose Postgres
	COMPOSE_DATABASE_URL=postgres://postgres:postgres@postgres:5432/open_insure \
		docker compose --profile postgres up --build -d --wait
	@echo "backend http://localhost:8000  frontend http://localhost:3000  (stop: make docker-down)"

docker-down: ## Stop all compose containers
	docker compose --profile postgres down
