# Releasing and deploying

Everything ships through pull requests to `master`. Releases are cut by
[release-please](https://github.com/googleapis/release-please), images are
published to GHCR, and deploys go to CapRover through GitHub Environments.

```mermaid
flowchart TD
    A[Feature branch] -->|PR with Conventional Commit title| B{CI + PR title check<br/>+ code owner review}
    B -->|squash merge| C[master]
    C --> D[Images: sha-abc1234 + edge]
    D -.->|STAGING_ENABLED| S[Deploy staging]
    C --> E[release-please updates<br/>release PR + CHANGELOG.md]
    E -->|merge release PR| F[Tag vX.Y.Z + GitHub Release]
    F --> G[Images: vX.Y.Z, X.Y, latest]
    G --> H{production environment<br/>reviewer approval}
    H --> I[CapRover deploy backend<br/>migrations run at boot]
    I --> J[Smoke check backend]
    J --> K[CapRover deploy frontend]
    K --> L[Smoke check frontend]
```

## Day to day

1. Open a PR against `master`. **The PR title is the commit message** (PRs
   are squash-merged), so it must follow
   [Conventional Commits](https://www.conventionalcommits.org/):

    | Title                                    | Release effect |
    | ---------------------------------------- | -------------- |
    | `feat(pods): add claim voting deadline`  | minor (1.**3**.0) |
    | `fix: handle empty premium schedule`     | patch (1.2.**1**) |
    | `perf: ...`, `revert: ...`               | patch          |
    | `feat!: ...` or body `BREAKING CHANGE: ...` | major (**2**.0.0) |
    | `chore`, `ci`, `docs`, `refactor`, `test`, `build`, `style` | none on their own |

    The `PR title` workflow fails until the title is valid (edit the title; no
    new push needed).

2. Required checks must pass, the branch must be up to date with `master`,
   all review threads resolved, and one code owner must approve. Pushing new
   commits dismisses earlier approvals.
3. Squash merge. On every push to `master` the `Release` workflow:
    - pushes `ghcr.io/daxaxelrod/open_insure-backend:sha-<short>` and
      `...-frontend:sha-<short>`, and moves the `edge` tag to them;
    - deploys that `sha-<short>` to staging if staging is enabled;
    - opens or updates the release PR, `chore(master): release X.Y.Z`, which
      collects the unreleased changes into `CHANGELOG.md` and `version.txt`.
4. When you want to ship, review and merge the release PR. release-please
   tags `vX.Y.Z`, publishes the GitHub Release, and the same workflow run then
   builds `vX.Y.Z` / `X.Y` / `latest` images and starts the **production**
   deploy.
5. A production reviewer approves the deploy (Actions run > Review
   deployments). The backend deploys first, then a smoke check on
   `BACKEND_URL/admin/login/`, then the frontend, then a smoke check on
   `FRONTEND_URL/`. Deploys to one environment never overlap: a second one
   queues until the first finishes.

To force a specific version, add a `Release-As: 2.0.0` line to the body of a
squash commit (or an empty commit) on `master`.

### The release PR and CI

PRs opened with the default `GITHUB_TOKEN` don't trigger workflows, so the
release PR won't get its required checks automatically. Either:

- **Recommended:** create a GitHub App (or fine-grained PAT with Contents,
  Pull requests and Issues read/write on this repo) and save its token as the
  repository secret `RELEASE_PLEASE_TOKEN`. The workflow already uses it when
  present.
- **Without it:** close and reopen the release PR (a human event triggers CI),
  or an admin merges it using the ruleset bypass.

## Versioning

The first release is **1.0.0** (`initial-version` in
`release-please-config.json`). open_insure has been running in production at
openinsure.app for a long time; this is a deployed application, not a library,
and starting at 0.x would only add release-please's pre-1.0 rule that turns
breaking changes into minor bumps. From 1.0.0 on a major bump is a clear
"read the deploy notes" signal: breaking API changes for the mobile app or
risky migrations.

`bootstrap-sha` points at the last commit before this pipeline existed, so the
first changelog starts from here. The first release PR appears with the first
`feat:` or `fix:` merge.

## Hotfixes

`master` is the only release branch.

1. Open a `fix: ...` PR, get it reviewed and merged.
2. Merge the release PR right away. If `master` has unreleased changes you
   don't want to ship yet, revert them first (`revert: ...` PRs) or ship them
   along with the fix if they're safe.
3. Emergency fast path: every `master` commit already has a `sha-<short>`
   image. Run **Actions > Deploy > Run workflow** (from `master`) with
   `environment: production` and `version: sha-<short>` to deploy the fix
   before the release is cut. Cut the release afterwards so the tag matches
   what is running.

## Rollback

Run **Actions > Deploy > Run workflow** from `master` with the environment and
a previous tag, e.g. `v1.4.2`. Only immutable tags (`vX.Y.Z`, `sha-<7 hex>`)
are accepted; the workflow checks both images exist before asking for
approval.

### Migrations run at boot

`boot.sh` runs `python manage.py migrate` every time the backend container
starts. That makes deploys hands-off but has consequences:

- **Migrations are forward-only during a deploy.** Rolling back the *code*
  does not roll back the *schema*: the old image starts against the newer
  schema, and `migrate` finds nothing to do (it never unapplies).
- **Write migrations that the previous release can live with**
  (expand/contract): add nullable columns or columns with defaults; drop or
  rename columns only in a later release, after the code stops using them.
  Then a code rollback is always safe.
- **If you really must undo a migration**, do it *before* deploying the old
  image, from the currently running container (CapRover web terminal or
  `docker exec`):
  `python manage.py migrate <app> <previous_migration_name>`, then redeploy
  the old tag. Only works if the migration is reversible. Back up the
  database first.
- Data note: `settings.py` currently uses SQLite at `/var/app/db.sqlite3`
  inside the container. Unless that path is on a CapRover persistent
  directory, every deploy starts with an empty database. Check the CapRover
  app's persistent directories before the first automated deploy.

## Images

| Tag            | When                         | Mutable |
| -------------- | ---------------------------- | ------- |
| `sha-<short>`  | every push to `master`, and each release | no |
| `edge`         | latest `master`              | yes     |
| `vX.Y.Z`       | release                      | no      |
| `X.Y`          | latest patch of a minor      | yes     |
| `latest`       | latest release               | yes     |

Images carry BuildKit provenance and SBOM attestations, plus a GitHub
artifact attestation:
`gh attestation verify oci://ghcr.io/daxaxelrod/open_insure-backend:v1.0.0 -R daxaxelrod/open_insure`.

The frontend's `REACT_APP_*` values are baked in at build time from the
repository variables, so one frontend image targets one backend. A staging
frontend built this way talks to the production backend's URL; to give
staging its own backend URL, staging needs its own frontend build.

## Workflows

| File | Trigger | Does |
| ---- | ------- | ---- |
| `.github/workflows/django.yml` | PR, push | CI: `Django tests (Python 3.13)`, `Frontend build` |
| `.github/workflows/pr-title.yml` | PR opened/edited | `Validate PR title` |
| `.github/workflows/release.yml` | push to `master` | release-please, images, staging + production deploys |
| `.github/workflows/images.yml` | called | build + push both images to GHCR |
| `.github/workflows/deploy.yml` | called, or manual | deploy a tag to CapRover + smoke checks |

## Branch protection

`.github/rulesets/master.json` is a repository ruleset on the default branch:

- pull request required, 1 approval, code owner review
  (`.github/CODEOWNERS`), stale approvals dismissed, conversations resolved,
  squash merge only;
- required status checks, branch must be up to date: `Django tests (Python
  3.13)`, `Frontend build`, `Validate PR title` (pinned to the GitHub Actions
  app, id 15368, so other integrations can't spoof them);
- no force pushes, no deletion, linear history.

**Apply the ruleset only after PR #9 (and this PR) are merged.** The required
check names (`Django tests (Python 3.13)`, `Django tests (Postgres)`,
`Frontend build`, `E2E smoke (Playwright)`) come from #9's `django.yml`. A
required check that never reports blocks every PR, so when CI jobs are added
or renamed, update `required_status_checks` to match and rerun the script.

**Bypass:** repository admins can bypass *in pull requests only*
(`bypass_mode: pull_request`). David can merge his own PR without a second
reviewer (or with failing checks) when nobody else is around, and the bypass is
recorded on the PR, but even admins can't push directly to `master` or force
push. The cost is that an admin can still merge unreviewed code through a PR,
so use it sparingly. Removing the bypass entirely would make every PR from the
only active admin wait on Jack, and vice versa.

## One-time setup (repo admin)

Most of this needs admin rights on the repository.

1. **Rulesets, merge settings, Actions permissions, production environment.**
   From a checkout, logged in with `gh` as an admin:

    ```bash
    scripts/apply-branch-protection.sh
    ```

    It upserts the `master` ruleset, sets squash-only merges with the PR title
    as the commit title and auto-deletes merged branches, sets the default
    `GITHUB_TOKEN` to read-only and turns on **Allow GitHub Actions to create
    and approve pull requests** (release-please needs it), and creates the
    `production` environment with required reviewers `daxaxelrod` and
    `jgiunta1` (override with `PRODUCTION_REVIEWERS="..."`) and deployments
    allowed only from `master`. Safe to rerun. `--ruleset-only` does step one
    only.

2. **Production environment secrets** (Settings > Environments >
   production), from CapRover:

    | Secret | Value |
    | ------ | ----- |
    | `CAPROVER_SERVER` | `https://captain.<your CapRover root domain>` |
    | `CAPROVER_APP_TOKEN_BACKEND` | backend app > Deployment > Method 1: App token > Enable |
    | `CAPROVER_APP_TOKEN_FRONTEND` | same for the frontend app |

3. **Production environment variables**:

    | Variable | Example |
    | -------- | ------- |
    | `CAPROVER_APP_BACKEND` | CapRover app name of the backend |
    | `CAPROVER_APP_FRONTEND` | CapRover app name of the frontend |
    | `BACKEND_URL` | `https://api.openinsure.app` |
    | `FRONTEND_URL` | `https://openinsure.app` |

4. **Repository variables** (Settings > Secrets and variables > Actions >
   Variables), baked into the frontend image: `REACT_APP_BACKEND_URL`,
   `REACT_APP_G_TAG_ID`, `REACT_APP_CDN_URL`.

5. **CapRover apps:** the frontend image serves on port **3000** and the
   backend on **8000**; set each app's container HTTP port to match. Backend
   runtime settings (`SECRET_KEY`, email, etc.) stay in the CapRover app's
   environment variables as today. Check the persistent directory for the
   SQLite database (see above).

6. **GHCR visibility:** after the first `master` push, open the two packages
   (your profile > Packages > `open_insure-backend` / `open_insure-frontend`)
   > Package settings, and set visibility to **Public** so CapRover can pull
   without credentials. If you keep them private, add `ghcr.io` in CapRover >
   Cluster > Docker Registries with a PAT that has `read:packages`.

7. **Optional:** `RELEASE_PLEASE_TOKEN` repository secret (see "The release
   PR and CI").

8. **Optional staging:** create a `staging` environment with the same secrets
   and variables pointing at staging apps, then set the repository variable
   `STAGING_ENABLED=true`. Until then the staging job is skipped.
