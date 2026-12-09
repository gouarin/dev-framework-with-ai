#!/usr/bin/env bash
# Build the set of the demo video: a small Python project that follows the
# framework of the course, published as a throwaway public repository whose
# main branch requires the CI checks, administrators included.
#
#   demo/setup.sh                     # creates gouarin/demo-agent-layer
#   demo/setup.sh OWNER/NAME          # another repository
#   demo/setup.sh --local DIR         # only builds the project in DIR
#
# Run it on your machine, outside the sandbox: creating a repository and
# setting its protection needs administration rights. It needs git, gh (logged
# in) and pixi.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
root="$(dirname "$here")"
repo="gouarin/demo-agent-layer"
local_dir=""

case "${1:-}" in
  --local) local_dir="${2:?usage: demo/setup.sh --local DIR}" ;;
  -h | --help) sed -n '2,13p' "$0"; exit 0 ;;
  "") ;;
  *) repo="$1" ;;
esac

# Checks required on main: the CI job, the title check, the signature check.
# The last one appears with the pull request that adds the agent layer.
required_checks='["check", "Validate PR title", "no-agent-signature"]'

need() { command -v "$1" >/dev/null || { echo "error: $1 is needed" >&2; exit 1; }; }
need git
need pixi

if [[ -z "$local_dir" ]]; then
  need gh
  if gh repo view "$repo" >/dev/null 2>&1; then
    echo "error: $repo already exists; delete it first: gh repo delete $repo" >&2
    exit 1
  fi
fi

# --- the project -------------------------------------------------------------

project="${local_dir:-$(mktemp -d)/$(basename "$repo")}"
mkdir -p "$project"
if [[ -n "$(ls -A "$project")" ]]; then
  echo "error: $project is not empty" >&2
  exit 1
fi
cp -R "$root/tests/fixtures/python/." "$project/"
cp -R "$here/project/." "$project/"
printf 'worktree/\n' >> "$project/.gitignore"

(
  cd "$project"
  pixi lock --quiet
  git init --quiet --initial-branch main
  git add .
  git commit --quiet -m "chore: start the project"
)
echo "Project built in $project"
[[ -n "$local_dir" ]] && exit 0

# --- the repository ----------------------------------------------------------

gh repo create "$repo" --public --source "$project" --push \
  --description "Throwaway project for the demo video of dev-framework-with-ai"

# Squash merges only, with the title and the description of the pull request,
# as in the course.
gh api --silent -X PATCH "repos/$repo" \
  -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false \
  -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY \
  -F delete_branch_on_merge=true

# A pull request before any merge, the checks above, for administrators too.
# No approval is required: with one account, the author cannot approve.
gh api --silent -X PUT "repos/$repo/branches/main/protection" --input - <<EOF
{
  "required_status_checks": { "strict": false, "contexts": $required_checks },
  "enforce_admins": true,
  "required_pull_request_reviews": { "required_approving_review_count": 0 },
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
EOF

echo
echo "Protection of main:"
gh api "repos/$repo/branches/main/protection" --jq '
  "  required checks: \(.required_status_checks.contexts | join(", "))",
  "  administrators included: \(.enforce_admins.enabled)",
  "  approvals required: \(.required_pull_request_reviews.required_approving_review_count)"'

cat <<EOF

Done: https://github.com/$repo

Next, for the sandbox:
1. Create a fine-grained token limited to $repo, with Contents, Issues,
   Pull requests and Workflows in read and write, Actions in read. Workflows:
   the pull request that adds the agent layer adds two workflows.
   https://github.com/settings/personal-access-tokens/new
2. Give it to the sandbox:
   sbx secret set github --sandbox <sandbox name> -t <token>
3. When the video is done: gh repo delete $repo  (or archive it)
EOF
