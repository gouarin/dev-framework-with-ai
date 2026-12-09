#!/usr/bin/env bash
# Record one scene of the demo video with vhs, after checking that the demo
# repository is in the state the scene starts from.
#
#   demo/record.sh SCENE PROJECT [TAKE]
#
# SCENE is 1 to 6 (scene 7 is a still), PROJECT the clone of the demo
# repository, TAKE a label for the output (default: 1). The video goes to
# demo/out/NN-name-TAKE.mp4. Scenes run in order on a repository fresh from
# demo/setup.sh; scene 3 is played by a human, outside the agent's sandbox.
# Needs pixi (vhs, ttyd and ffmpeg come from conda-forge), gh and claude.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
root="$(dirname "$here")"
scene="${1:?usage: demo/record.sh SCENE PROJECT [TAKE]}"
project="$(cd "${2:?usage: demo/record.sh SCENE PROJECT [TAKE]}" && pwd)"
take="${3:-1}"

tapes=("$here"/tapes/0"$scene"-*.tape)
tape="${tapes[0]}"
[[ -f "$tape" ]] || { echo "error: no tape for scene $scene" >&2; exit 1; }

die() { echo "error: $*" >&2; exit 1; }
in_project() { git -C "$project" "$@"; }
repo="$(cd "$project" && gh repo view --json nameWithOwner --jq .nameWithOwner)"
# Issues and pull requests share their numbers.
numbered() { gh api "repos/$repo/issues?state=all&per_page=100" --jq length; }
pr_state() { gh pr view "$1" --repo "$repo" --json state --jq .state 2>/dev/null || echo NONE; }

[[ "$(in_project branch --show-current)" == main ]] || die "$project is not on main"
[[ -z "$(in_project status --porcelain)" ]] || die "$project has uncommitted changes"
in_project pull -q

case "$scene" in
  1) [[ "$(in_project rev-list --count HEAD)" == 1 && "$(numbered)" == 0 ]] \
       || die "scene 1 starts from a repository fresh from demo/setup.sh" ;;
  2) [[ -f "$project/AGENTS.md" ]] || die "scene 2 needs the agent layer on main (scene 1)" ;;
  3) [[ "$(numbered)" == 1 ]] || die "scene 3 starts after pull request #1 (scene 1)" ;;
  4) [[ "$(numbered)" == 2 ]] || die "the issue must be #3: pull requests #1 and #2 first (scenes 1 and 3)" ;;
  5) [[ -d "$project/worktree/3-bug-greet-returns-hello" ]] || die "scene 5 continues scene 4" ;;
  6) [[ "$(pr_state 3-bug-greet-returns-hello)" == OPEN ]] || die "scene 6 needs the pull request of scene 5 open" ;;
esac

mkdir -p "$here/out"
output="$here/out/$(basename "$tape" .tape)-$take.mp4"
cd "$root"

# Claude Code ends each answer with a line such as "Baked for 9s · done 1:22 PM".
# `claude -c` shows the earlier answers again, so a tape waits for a "done"
# stamped after the scene started: start on a fresh minute, then accept the
# next hour of minutes.
done_after_start="$(python3 - <<'PYEOF'
import datetime
import time

now = datetime.datetime.now()
start = (now + datetime.timedelta(minutes=1)).replace(second=0, microsecond=0)
time.sleep((start - now).total_seconds())


def stamp(t):
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


# Claude Code may show UTC while the shell shows local time: accept both.
offset = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - now
stamps = {
    stamp(start + datetime.timedelta(minutes=i) + shift)
    for i in range(60)
    for shift in (datetime.timedelta(0), offset)
}
print("done (" + "|".join(sorted(stamps)) + ")")
PYEOF
)"
scene_dir="$(mktemp -d)"
trap 'rm -rf "$scene_dir"' EXIT
scene_tape="$scene_dir/$(basename "$tape")"
sed "s/DONE_AFTER_START/$done_after_start/" "$tape" > "$scene_tape"

# The agent runs as a fresh Claude Code: its own configuration folder holds
# only the login and the permission mode, so that no personal skill, plugin,
# hook or memory shows up in the video. The sessions stay there, so that
# scene 5 continues the session of scene 4.
claude_config="${DEMO_CLAUDE_CONFIG:-$HOME/.cache/demo-claude-config}"
if [[ ! -f "$claude_config/settings.json" ]]; then
  mkdir -p "$claude_config"
  chmod 700 "$claude_config"
  [[ -f "$HOME/.claude/.credentials.json" ]] && cp "$HOME/.claude/.credentials.json" "$claude_config/"
  python3 - "$claude_config" <<'PYEOF'
import json
import sys
from pathlib import Path

home, config = Path.home(), Path(sys.argv[1])


def subset(path, keys):
    data = json.loads(path.read_text()) if path.exists() else {}
    return {key: data[key] for key in keys if key in data}


settings = subset(
    home / ".claude" / "settings.json",
    ["permissions", "apiKeyHelper", "skipDangerousModePermissionPrompt",
     "bypassPermissionsModeAccepted", "themeId"],
)
(config / "settings.json").write_text(json.dumps(settings, indent=1))
state = subset(
    home / ".claude.json",
    ["hasCompletedOnboarding", "oauthAccount", "userID", "machineID",
     "lastReleaseNotesSeen", "hasSeenAutoDefaultNudge"],
)
(config / ".claude.json").write_text(json.dumps(state))
PYEOF
fi

CLAUDE_CONFIG_DIR="$claude_config" DEMO_PROJECT="$project" DEMO_TEMPLATE="$root" \
  pixi exec -s vhs -s ttyd -s ffmpeg -- vhs -o "$output" "$scene_tape"
if [[ "$scene" == 3 ]]; then
  # The signed pull request is never merged: close it, back to main.
  gh pr close docs/readme-tests --repo "$repo" --delete-branch
  in_project switch -q main
  in_project branch -D -q docs/readme-tests 2>/dev/null || true
fi
echo "Recorded $output"
