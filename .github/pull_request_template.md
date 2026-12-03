<!--
PR title = squash commit = changelog entry. Use Conventional Commits:
  feat(pods): add claim voting deadline   -> minor release
  fix: handle empty premium schedule      -> patch release
  feat!: ...  or a "BREAKING CHANGE:" note -> major release
  chore/ci/docs/refactor/test/build/style -> no release on their own
-->

## What and why

## Checklist

- [ ] Tests added or updated, and CI is green
- [ ] Migrations: none, or included and **backward compatible** with the previous release (they run automatically at deploy; see docs/RELEASING.md)
- [ ] New env vars / settings: none, or added to `.env.example` and noted below for production (CapRover app config or repo `vars`)
- [ ] UI changes: screenshots or a short clip below

## Deploy notes

<!-- Anything the person approving the production deploy should know. Delete if none. -->
