"""The Pi extension and the OpenCode plugin, loaded by Node with a fake host API.

A fake `pixi` on PATH runs the real agents.py, so these tests check the
translation from each host's events to the checks, and back.
"""

import json
import shutil
import stat
import sys

import pytest
from conftest import ROOT, clean_env, sh
from test_hooks import CONFIG

TEMPLATE = ROOT / "template"
PI = TEMPLATE / "{% if 'pi' in agents %}.pi{% endif %}" / "extensions" / "agents.ts"
OPENCODE = (
    TEMPLATE
    / "{% if 'opencode' in agents %}.opencode{% endif %}"
    / "plugins"
    / "agents.ts"
)
HARNESS = ROOT / "tests" / "bridges" / "harness.mjs"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


@pytest.fixture
def repo(git_repo, tmp_path):
    """A repository on main whose pre-commit refuses TODO, and a fake pixi."""
    (git_repo / ".pre-commit-config.yaml").write_text(CONFIG)
    sh("git", "add", ".", cwd=git_repo)
    sh("git", "commit", "-q", "-m", "chore: add pre-commit", cwd=git_repo)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pixi = bin_dir / "pixi"
    agents = TEMPLATE / "tools" / "agents" / "agents.py"
    # called as: pixi run --quiet hook <agent> <event>
    pixi.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{agents}" hook "$4" "$5"\n')
    pixi.chmod(pixi.stat().st_mode | stat.S_IEXEC)
    return git_repo, bin_dir


def play(repo, kind, bridge, steps):
    folder, bin_dir = repo
    scenario = folder.parent / "scenario.json"
    scenario.write_text(json.dumps(steps))
    env = clean_env()
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    result = sh("node", HARNESS, kind, bridge, scenario, cwd=folder, env=env)
    return json.loads(result.stdout)


def test_pi(repo):
    folder = repo[0]
    (folder / "note.txt").write_text("TODO\n")
    out = play(
        repo,
        "pi",
        PI,
        [
            [
                "tool_call",
                {"toolName": "bash", "input": {"command": "git commit -m x"}},
            ],
            ["tool_call", {"toolName": "bash", "input": {"command": "git status"}}],
            ["tool_call", {"toolName": "write", "input": {"path": "pixi.lock"}}],
            [
                "tool_result",
                {"toolName": "edit", "input": {"path": "note.txt"}, "content": []},
            ],
            ["agent_before_settle", {"entries": []}],
            ["agent_before_settle", {"entries": []}],
        ],
    )
    assert out[0]["value"]["block"] is True and "pr-start" in out[0]["value"]["reason"]
    assert out[1]["value"] is None
    assert "pixi add" in out[2]["value"]["reason"]
    assert "no TODO left" in out[3]["value"]["content"][0]["text"]
    assert out[4]["value"]["continue"] is True
    assert out[5]["value"] is None  # sent back once only


def test_opencode_v2(repo):
    folder = repo[0]
    (folder / "note.txt").write_text("TODO\n")
    out = play(
        repo,
        "opencode-v2",
        OPENCODE,
        [
            [
                "execute.before",
                {"tool": "shell", "input": {"command": "git commit -m x"}},
            ],
            ["execute.before", {"tool": "edit", "input": {"path": ".env"}}],
            ["execute.before", {"tool": "read", "input": {"path": ".env"}}],
            [
                "execute.after",
                {
                    "tool": "write",
                    "status": "completed",
                    "input": {"path": "note.txt"},
                    "result": {"content": []},
                },
            ],
            ["end", {}],
            ["end", {}],
            ["end", {}],
        ],
    )
    assert "pr-start" in out[0]["error"]
    assert "secrets" in out[1]["error"]
    assert out[2] == {"value": None}
    assert "no TODO left" in out[4]["value"]["content"][0]["text"]
    synthetic = out[-1]["synthetic"]
    assert len(synthetic) == 2  # turns 1 and 3; turn 2 lets the agent stop
    assert "no TODO left" in synthetic[0]["text"]


def test_opencode_v1(repo):
    folder = repo[0]
    (folder / "note.txt").write_text("TODO\n")
    out = play(
        repo,
        "opencode-v1",
        OPENCODE,
        [
            [
                "tool.execute.before",
                {"tool": "bash"},
                {"args": {"command": "git push"}},
            ],
            ["tool.execute.before", {"tool": "bash"}, {"args": {"command": "ls"}}],
            [
                "tool.execute.after",
                {"tool": "edit", "args": {"filePath": "note.txt"}},
                {"output": "Edited"},
            ],
        ],
    )
    assert "No push" in out[0]["error"]
    assert out[2] == {"value": None}
    assert "no TODO left" in out[5]["value"]["output"]
