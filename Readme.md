## Open insure

A platform that enables you to organize and manage your own self insurance policies and manage claims against them.

-   Set up group insurance for you and your friends
-   Browse and pick group insurance policies that are right for you
-   100% of unused premiums get returned to you at the end of the period
-   Manage claims against your policies with a direct democracy, opt for "jury duty" or elect representatives to manage on your behalf

#### Apps overview

Pods

-   User profile
-   Groups of users
-   Permissions/Roles
-   User authentication

Policies

-   Coverage types (e.g. property, renters, etc.)
-   Policy types (Capped Pool, Perpetual Pool, Capital Call)
-   Claims
    -   Settlement type (Commitee or direct democracy)
    -   Claim evidence (Pictures, statements)
    -   Claim Approvals (Votes from policy holders)

# Development

## Local development

Needs Python 3.13 + pipenv, Node 20.19+ and (for Postgres/Docker targets) Docker with Compose v2. Run `make help` for every target.

```bash
make setup   # pipenv sync --dev, npm ci, create .env / frontend/.env if missing, migrate, seed
make dev     # Django on :8000 + Vite on :3000; Ctrl-C stops both
```

`make setup` never overwrites existing `.env` files; a new `.env` is copied from `.env.example` with `DEBUG=True` and `IS_MAIN_SCHEDULER=False`. Variables set on the command line win over `.env` in all make targets (e.g. `DATABASE_URL=... make test`).

**Seed logins** (`make seed` / `python manage.py seed_dev`; dev only, refuses to run unless `DEBUG=True`, safe to re-run):

| Login (username = email) | Password | What they have |
| --- | --- | --- |
| `admin@example.com` | `openinsure-admin` | superuser (`/admin`) |
| `alice@example.com` | `openinsure-demo` | creator + escrow manager of "Demo Phone Pod" (3 members, risks, a year of premiums, a paid claim, an open claim with votes/comment/evidence) |
| `bob@example.com` | `openinsure-demo` | member; has the open claim |
| `carol@example.com` | `openinsure-demo` | member (vote pending); creator of "Demo Audio Pod" (public, starts in 2 weeks) |
| `dave@example.com` | `openinsure-demo` | no policies, use him to try joining |

`make reset-db` deletes `db.sqlite3`, migrates and re-seeds.

**Database.** `DATABASE_URL` (django-environ syntax) picks the database; unset means SQLite at `db.sqlite3`. For Postgres, `make pg-up` starts the compose `postgres` service on `localhost:5433` (named volume `pgdata`), then set `DATABASE_URL=postgres://postgres:postgres@localhost:5433/open_insure`.

**Tests.**

```bash
make test      # Django tests + vitest
make lint      # eslint + tsc + manage.py check
make test-pg   # Django tests against the compose Postgres
make e2e       # Playwright smoke tests (see below)
make check     # what CI runs + makemigrations --check, check --deploy, pip-audit, npm audit
```

**E2E** (`e2e/`, its own `package.json`): Playwright boots a fresh, seeded backend on :8001 (its own SQLite file in `e2e/.tmp`, 1-minute access tokens) and a production build of the frontend via `vite preview` on :3001, so it can run next to `make dev`. Covers: home page with no console errors, register, logout, login as a seeded user, dashboard/policy search, my policies (policies/premiums/claims tabs), policy detail (members, premiums, claims), claim detail, policy settings, profile, an expired access token being refreshed and the session surviving a reload, and logout clearing tokens plus persisted redux state. Failures leave traces in `e2e/test-results` (`npx playwright show-trace ...`).

**Docker.** `make docker-up` builds and starts the backend (:8000, SQLite inside the container) and the nginx frontend (:3000); `make docker-up-pg` does the same with the backend on the compose Postgres. `make docker-down` stops everything. The `postgres` service sits behind a compose profile, so plain `docker compose up` is unchanged.

### Pre-publish checklist

1. `make check`: backend tests, frontend tests + production build (incl. `tsc`), no missing migrations, `check --deploy` with production-like settings (it currently warns about HSTS / SSL redirect / secure cookies; fine if TLS is terminated and enforced by the proxy, otherwise set them), and no known-vulnerable Python or runtime npm deps.
2. `make e2e`: the logged-in flows work against a real backend and a production bundle, including JWT refresh.
3. `make test-pg` if production runs on Postgres.
4. `make docker-up`: the images build, migrations run at boot, and both containers serve. Click through http://localhost:3000 once.
5. Still manual: the 3D scenes on the home page / quote flow (the e2e only checks the page loads without errors, not that the scene renders or animates), real email delivery and the APScheduler jobs, image uploads (claim evidence, risk photos), and the Expo app in `mobile-app/` on a real device.

CI (`.github/workflows/django.yml`) runs the SQLite and Postgres backend tests, the frontend tests + build, and the Playwright e2e job.

## Environment Setup

### VS Code

VS code settings for formatting code with prettier are set for this package, if you choose to use another code editor please run prettier before committing with
Front End: `npx prettier --write src/**/*.tsx`

1. Install VS code
2. Use VS code

### API Setup

1. Copy .env.example and rename the copy to .env
2. Run the following commands:

```bash
  pipenv install

  pipenv shell

  pipenv run python manage.py migrate

  pipenv run python manage.py createsuperuser

  pipenv run python manage.py runserver
```

Note: SQLite by default; set `DATABASE_URL` to use Postgres (see Local development above).

For development notes see: [roadmap.md](./roadmap.md)

### Frontend Setup

In frontend directory: Copy .env.example and rename the copy to .env

In a separate terminal window, run the frontend

```bash
  cd frontend

  npm install

  npm run start
```

### setup help

If you're running on a mac you might need to set up postgres for psycopg2, pythons postgresql driver:

```
brew install libpq --build-from-source
brew install openssl

export LDFLAGS="-L/opt/homebrew/opt/openssl@1.1/lib -L/opt/homebrew/opt/libpq/lib"
export CPPFLAGS="-I/opt/homebrew/opt/openssl@1.1/include -I/opt/homebrew/opt/libpq/include"

pipenv install
```

### Docker

Requires Docker with Compose v2. Create `.env` and `frontend/.env` from their `.env.example` files first.

```bash
  docker compose up --build
```

-   Backend (Python 3.13, gunicorn) on http://localhost:8000. `boot.sh` runs migrations on start. The SQLite database lives inside the container, so it is lost when the container is recreated.
-   Frontend (static build served by nginx) on http://localhost:3000. `REACT_APP_*` values are baked in at build time from `frontend/.env`, or from build args (`docker build --build-arg REACT_APP_BACKEND_URL=... ./frontend`).
-   gunicorn defaults to 1 worker / 4 threads (`GUNICORN_WORKERS`, `GUNICORN_THREADS`). Keep 1 worker when `IS_MAIN_SCHEDULER=True`, because every worker starts its own scheduler.

To build a single image: `docker build -t insure .` (backend) or `docker build -t insure-frontend ./frontend`.

## Code Review Process

1. Create and push a new branch
2. Create new Pull Request in Github

## Deployment

Backend
`python manage.py migrate`

`gunicorn open_insure.wsgi:application --access-logfile=- --bind 0.0.0.0:8000 --capture-output --enable-stdio-inheritance`

Frontend
`npm run build` (I often build on a seperate machine that has more RAM than the typical prod server and copy the build folder over)
`serve -s build`
