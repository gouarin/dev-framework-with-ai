"""demo/setup.sh, in --local mode: the set of the demo video."""

import os

import pytest
from conftest import ROOT, clean_env, sh
from test_template import apply_template, paste_snippets


@pytest.mark.slow
def test_setup_local(tmp_path):
    project = tmp_path / "demo-agent-layer"
    env = clean_env()
    sh(str(ROOT / "demo" / "setup.sh"), "--local", str(project), cwd=tmp_path, env=env)

    workflows = project / ".github" / "workflows"
    assert sorted(p.name for p in workflows.iterdir()) == [
        "check-pr-title.yml",
        "ci.yml",
    ]
    assert (project / "pixi.lock").exists()
    assert sh("git", "status", "--porcelain", cwd=project).stdout == ""
    assert "worktree/" in (project / ".gitignore").read_text()

    # the bug of the video: an empty name gives "Hello, !"
    check = 'import sys; sys.path.insert(0, "src"); from hello import greet; print(greet(""))'
    out = sh("pixi", "run", "python", "-c", check, cwd=project).stdout
    assert out.strip() == "Hello, !"

    # scene 1: the agent layer goes in, and the project still passes its checks
    sh("git", "checkout", "-q", "-b", "add-agent-layer", cwd=project)
    apply_template(project, ["claude", "copilot"])
    paste_snippets(project)
    sh("git", "add", ".", cwd=project)
    sh("pixi", "run", "-e", "lint", "pre-commit", "install", cwd=project)
    sh("git", "commit", "-q", "-m", "chore: add the agent layer", cwd=project)
    assert (
        "The agent layer is ready." in sh("pixi", "run", "doctor", cwd=project).stdout
    )
    sh("pixi", "run", "check", cwd=project)
    assert os.access(ROOT / "demo" / "setup.sh", os.X_OK)
