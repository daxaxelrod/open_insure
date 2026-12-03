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

Note: database is all sqlite, proper db settings setup to come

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

## Contributing and releases

1. Branch off `master` and open a pull request. Use a [Conventional Commits](https://www.conventionalcommits.org/) PR title (`feat: ...`, `fix(pods): ...`); PRs are squash-merged and the title becomes the changelog entry.
2. CI, the PR title check and a code owner review are required before merging.
3. Merged changes collect in a release PR opened by release-please. Merging it tags `vX.Y.Z`, publishes images to GHCR and starts an approval-gated production deploy to CapRover.

See [docs/RELEASING.md](docs/RELEASING.md) for the full flow, hotfixes, rollbacks, and one-time setup.

## Deployment

Production runs the GHCR images (`ghcr.io/daxaxelrod/open_insure-backend` and `-frontend`) on CapRover, deployed by the `Deploy` workflow. The backend container runs migrations and `collectstatic` at boot (`boot.sh`). To deploy or roll back by hand, run **Actions > Deploy** with an image tag; see [docs/RELEASING.md](docs/RELEASING.md).
