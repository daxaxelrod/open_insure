#!/usr/bin/env bash
# One-time (re-runnable) repository setup for the release pipeline.
# Must be run by a repository ADMIN (rulesets, environments and Actions
# settings are admin-only). Safe to run repeatedly: everything is upserted.
#
#   scripts/apply-branch-protection.sh                 # everything below
#   scripts/apply-branch-protection.sh --ruleset-only  # only step 1
#
# Steps:
#   1. Create or update the "master" ruleset from .github/rulesets/master.json.
#   2. Merge settings: squash only, squash commit title = PR title, delete
#      head branches after merge.
#   3. Actions: default GITHUB_TOKEN read-only, allow Actions to create and
#      approve pull requests (release-please opens the release PR).
#   4. Create/update the "production" environment: required reviewers and
#      deployments only from master.
#
# Env overrides:
#   REPO                 owner/name (default daxaxelrod/open_insure)
#   PRODUCTION_REVIEWERS space-separated GitHub logins (default "daxaxelrod jgiunta1")
#
# Secrets and variables are NOT set here (values are yours); see
# docs/RELEASING.md "One-time setup".
set -euo pipefail

REPO="${REPO:-daxaxelrod/open_insure}"
PRODUCTION_REVIEWERS="${PRODUCTION_REVIEWERS:-daxaxelrod jgiunta1}"
RULESET_FILE="$(cd "$(dirname "$0")/.." && pwd)/.github/rulesets/master.json"

ruleset_only=false
case "${1:-}" in
    "") ;;
    --ruleset-only) ruleset_only=true ;;
    -h | --help)
        sed -n '2,25p' "$0"
        exit 0
        ;;
    *)
        echo "unknown argument: $1" >&2
        exit 2
        ;;
esac

command -v gh > /dev/null || { echo "gh (GitHub CLI) is required" >&2; exit 1; }
command -v jq > /dev/null || { echo "jq is required" >&2; exit 1; }

is_admin="$(gh api "repos/${REPO}" --jq '.permissions.admin')"
if [ "$is_admin" != "true" ]; then
    echo "You need admin access to ${REPO} to run this (current user: $(gh api user --jq .login))." >&2
    exit 1
fi

# --- 1. Ruleset ---------------------------------------------------------------
name="$(jq -r .name "$RULESET_FILE")"
existing_id="$(gh api "repos/${REPO}/rulesets" --paginate \
    --jq ".[] | select(.name == \"${name}\" and .source_type == \"Repository\") | .id" | head -n1)"

if [ -n "$existing_id" ]; then
    echo "==> Updating ruleset '${name}' (id ${existing_id})"
    gh api -X PUT "repos/${REPO}/rulesets/${existing_id}" --input "$RULESET_FILE" \
        --jq '"    enforcement=\(.enforcement) rules=\([.rules[].type] | join(","))"'
else
    echo "==> Creating ruleset '${name}'"
    gh api -X POST "repos/${REPO}/rulesets" --input "$RULESET_FILE" \
        --jq '"    id=\(.id) enforcement=\(.enforcement) rules=\([.rules[].type] | join(","))"'
fi

if [ "$ruleset_only" = true ]; then
    exit 0
fi

# --- 2. Merge settings --------------------------------------------------------
echo "==> Merge settings: squash only, PR title as commit title"
gh api -X PATCH "repos/${REPO}" \
    -F allow_squash_merge=true \
    -F allow_merge_commit=false \
    -F allow_rebase_merge=false \
    -f squash_merge_commit_title=PR_TITLE \
    -f squash_merge_commit_message=PR_BODY \
    -F delete_branch_on_merge=true \
    --jq '"    squash=\(.allow_squash_merge) merge=\(.allow_merge_commit) rebase=\(.allow_rebase_merge) title=\(.squash_merge_commit_title)"'

# --- 3. Actions token permissions ---------------------------------------------
echo "==> Actions: read-only default token, allow Actions to create/approve PRs"
gh api -X PUT "repos/${REPO}/actions/permissions/workflow" \
    -f default_workflow_permissions=read \
    -F can_approve_pull_request_reviews=true

# --- 4. production environment ------------------------------------------------
reviewers_json="[]"
for login in $PRODUCTION_REVIEWERS; do
    id="$(gh api "users/${login}" --jq .id)"
    reviewers_json="$(jq -c --argjson id "$id" '. + [{type: "User", id: $id}]' <<< "$reviewers_json")"
done

echo "==> Environment 'production' (reviewers: ${PRODUCTION_REVIEWERS})"
jq -n --argjson reviewers "$reviewers_json" '{
    wait_timer: 0,
    prevent_self_review: false,
    reviewers: $reviewers,
    deployment_branch_policy: {protected_branches: false, custom_branch_policies: true}
}' | gh api -X PUT "repos/${REPO}/environments/production" --input - \
    --jq '"    protection_rules=\([.protection_rules[].type] | join(","))"'

has_master_policy="$(gh api "repos/${REPO}/environments/production/deployment-branch-policies" \
    --jq '[.branch_policies[] | select(.name == "master" and .type == "branch")] | length')"
if [ "$has_master_policy" = "0" ]; then
    gh api -X POST "repos/${REPO}/environments/production/deployment-branch-policies" \
        -f name=master -f type=branch --jq '"    deployment branch policy: \(.name)"'
else
    echo "    deployment branch policy: master (already present)"
fi

cat << EOF

Done. Remaining manual steps (see docs/RELEASING.md, "One-time setup"):
  - Add production secrets: gh secret set CAPROVER_SERVER --env production -R ${REPO}
                            gh secret set CAPROVER_APP_TOKEN_BACKEND --env production -R ${REPO}
                            gh secret set CAPROVER_APP_TOKEN_FRONTEND --env production -R ${REPO}
  - Add production vars:    gh variable set CAPROVER_APP_BACKEND --env production -R ${REPO} --body <app>
                            (also CAPROVER_APP_FRONTEND, BACKEND_URL, FRONTEND_URL)
  - Add repo vars:          REACT_APP_BACKEND_URL, REACT_APP_G_TAG_ID, REACT_APP_CDN_URL
  - After the first image push, make the GHCR packages public (or give CapRover registry creds).
EOF
