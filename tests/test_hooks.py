"""The agent hooks: `agents.py hook <agent> <event>` with the agent's JSON on stdin."""

import io
import json

import pytest
from conftest import sh

CONFIG = """\
repos:
  - repo: local
    hooks:
      - id: no-todo
        name: no TODO left
        entry: TODO
        language: pygrep
        files: \\.txt$
"""


@pytest.fixture
def repo(git_repo):
    """A git repository on main whose pre-commit refuses 'TODO' in .txt files."""
    (git_repo / ".pre-commit-config.yaml").write_text(CONFIG)
    sh("git", "add", ".", cwd=git_repo)
    sh("git", "commit", "-q", "-m", "chore: add pre-commit", cwd=git_repo)
    return git_repo


def hook(agents, monkeypatch, capsys, agent, event, payload):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    code = agents.main(["hook", agent, event])
    out, err = capsys.readouterr()
    return code, out, err


def claude_shell(repo, command):
    return {"cwd": str(repo), "tool_name": "Bash", "tool_input": {"command": command}}


@pytest.mark.parametrize(
    "command, on_main, blocked",
    [
        ("git status", True, False),
        ("git commit -m 'feat: x'", True, True),
        ("git commit -m 'feat: x'", False, False),
        ("git -C . commit -am 'feat: x'", True, True),
        ("git commit --no-verify -m 'feat: x'", False, True),
        ("git commit -nm 'feat: x'", False, True),
        ("git -c core.hooksPath=/dev/null commit -m x", False, True),
        ("git push origin main", False, True),
        ("git push origin HEAD:main", False, True),
        ("git push", True, True),
        ("git push -u origin feature", False, False),
        ("git push -n origin feature", False, False),
    ],
)
def test_shell(agents, repo, monkeypatch, capsys, command, on_main, blocked):
    if not on_main:
        sh("git", "checkout", "-q", "-b", "feature", cwd=repo)
    code, _, err = hook(
        agents, monkeypatch, capsys, "claude", "PreToolUse", claude_shell(repo, command)
    )
    assert code == (2 if blocked else 0), err


@pytest.mark.parametrize(
    "command, blocked",
    [
        ("cd worktree/feature && git commit -m 'feat: x'", False),
        ("cd worktree/feature; git add -A; git commit -m 'feat: x'", False),
        ("cd 'worktree/feature' && git push -u origin feature", False),
        ("git -C worktree/feature commit -m 'feat: x'", False),
        ("cd worktree/feature && cd ../.. && git commit -m 'feat: x'", True),
        ("git commit -m 'feat: x' && cd worktree/feature", True),
        ("cd worktree/feature && git push origin main", True),
    ],
)
def test_shell_follows_cd(agents, repo, monkeypatch, capsys, command, blocked):
    """From the main checkout on main, a command may cd into a worktree first."""
    sh("git", "worktree", "add", "-q", "-b", "feature", "worktree/feature", cwd=repo)
    code, _, err = hook(
        agents, monkeypatch, capsys, "claude", "PreToolUse", claude_shell(repo, command)
    )
    assert code == (2 if blocked else 0), err


@pytest.mark.parametrize(
    "path, blocked",
    [
        ("pixi.lock", True),
        (".env", True),
        ("certs/server.pem", True),
        ("src/a.py", False),
    ],
)
def test_edit(agents, repo, monkeypatch, capsys, path, blocked):
    payload = {
        "cwd": str(repo),
        "tool_name": "Write",
        "tool_input": {"file_path": str(repo / path), "content": "x"},
    }
    code, _, _ = hook(agents, monkeypatch, capsys, "claude", "PreToolUse", payload)
    assert code == (2 if blocked else 0)


def test_copilot_denies_with_json(agents, repo, monkeypatch, capsys):
    payload = {
        "cwd": str(repo),
        "toolName": "bash",
        "toolArgs": json.dumps({"command": "git commit -m 'feat: x'"}),
    }
    code, out, _ = hook(agents, monkeypatch, capsys, "copilot", "preToolUse", payload)
    assert code == 0
    answer = json.loads(out)
    assert answer["permissionDecision"] == "deny"
    assert "pr-start" in answer["permissionDecisionReason"]


def test_edited_runs_precommit(agents, repo, monkeypatch, capsys):
    note = repo / "note.txt"
    payload = {
        "cwd": str(repo),
        "tool_name": "Edit",
        "tool_input": {"file_path": str(note)},
    }
    note.write_text("done\n")
    assert hook(agents, monkeypatch, capsys, "claude", "PostToolUse", payload)[0] == 0
    note.write_text("TODO: finish\n")
    code, _, err = hook(agents, monkeypatch, capsys, "claude", "PostToolUse", payload)
    assert code == 2
    assert "no TODO left" in err


def test_stop(agents, repo, monkeypatch, capsys):
    payload = {"cwd": str(repo), "stop_hook_active": False}
    assert hook(agents, monkeypatch, capsys, "claude", "Stop", payload)[0] == 0
    (repo / "new.txt").write_text("TODO\n")
    code, _, err = hook(agents, monkeypatch, capsys, "claude", "Stop", payload)
    assert code == 2
    assert "no TODO left" in err

    payload["stop_hook_active"] = True  # sent back once already: let it stop
    assert hook(agents, monkeypatch, capsys, "claude", "Stop", payload)[0] == 0

    code, out, _ = hook(
        agents, monkeypatch, capsys, "copilot", "agentStop", {"cwd": str(repo)}
    )
    assert code == 0
    assert json.loads(out)["decision"] == "block"


def test_cursor_payloads(agents, repo, monkeypatch, capsys):
    """Cursor runs the hooks of .claude/settings.json with its own tool names."""
    payload = claude_shell(repo, "git commit -m 'feat: x'")
    payload["tool_name"] = "Shell"
    assert hook(agents, monkeypatch, capsys, "claude", "PreToolUse", payload)[0] == 2

    (repo / "new.txt").write_text("TODO\n")
    stop = {"cwd": str(repo), "status": "completed", "loop_count": 0}
    assert hook(agents, monkeypatch, capsys, "claude", "Stop", stop)[0] == 2
    stop["loop_count"] = 1  # Cursor sets no loop limit on Claude hooks
    assert hook(agents, monkeypatch, capsys, "claude", "Stop", stop)[0] == 0
