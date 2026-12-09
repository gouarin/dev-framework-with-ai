"""Apply the template to a C++ and a Python project that follow the course framework.

These tests install pixi environments and pre-commit hooks: they need the
network and take a few minutes.
"""

import json
import re
from pathlib import Path

import pytest
from conftest import ROOT, copy_fixture, sh
from copier import run_copy

SNIPPETS = ROOT / "snippets"
SKILLS = ["finish-work", "release", "start-work", "triage-issue"]


def paste_snippets(project: Path) -> None:
    """Do what the readme asks: paste the two snippets."""
    with open(project / "pixi.toml", "a") as manifest:
        manifest.write("\n" + (SNIPPETS / "pixi.toml").read_text())

    snippet = (SNIPPETS / "pre-commit-config.yaml").read_text()
    install_types = "\n".join(re.findall(r"^default_.*$", snippet, re.MULTILINE))
    local_repo = snippet.split("repos:\n", 1)[1]
    config = project / ".pre-commit-config.yaml"
    config.write_text(f"{install_types}\n{config.read_text()}{local_repo}")


def apply_template(project: Path, agents: list[str]) -> None:
    run_copy(
        str(ROOT),
        project,
        data={"project_name": "hello", "agents": agents},
        defaults=True,
        vcs_ref="HEAD",
        quiet=True,
    )


@pytest.mark.parametrize(
    "agents",
    [["claude", "copilot"], ["codex", "gemini", "pi"], ["cursor"], ["opencode"]],
)
def test_generated_files(tmp_path, agents):
    project = copy_fixture("python", tmp_path / "project")
    apply_template(project, agents)
    assert (project / "AGENTS.md").read_text().startswith("# hello\n")
    assert (project / "tools" / "agents" / "agents.py").exists()
    assert (project / ".github" / "workflows" / "no-agent-signature.yml").exists()
    assert (project / "CLAUDE.md").exists() is ("claude" in agents)
    skills = project / ".agents" / "skills"
    assert sorted(p.name for p in skills.iterdir()) == SKILLS
    link = project / ".claude" / "skills"
    reads_claude_files = "claude" in agents or "cursor" in agents
    assert link.is_symlink() is reads_claude_files
    if reads_claude_files:
        assert link.resolve() == skills.resolve()
    assert (project / ".gemini" / "settings.json").exists() is ("gemini" in agents)
    claude = project / ".claude" / "settings.json"
    assert claude.exists() is reads_claude_files
    copilot = project / ".github" / "hooks" / "agents.json"
    assert copilot.exists() is ("copilot" in agents)
    pi = project / ".pi" / "extensions" / "agents.ts"
    assert pi.exists() is ("pi" in agents)
    opencode = project / ".opencode" / "plugins" / "agents.ts"
    assert opencode.exists() is ("opencode" in agents)
    setup = project / ".github" / "workflows" / "copilot-setup-steps.yml"
    assert setup.exists() is ("copilot" in agents)
    for adapter in (claude, copilot):
        if adapter.exists():
            commands = json.dumps(json.loads(adapter.read_text()))
            assert "pixi run --quiet" in commands and " hook " in commands
    assert "agents:" in (project / ".copier-answers.agents.yml").read_text()


@pytest.mark.slow
@pytest.mark.parametrize("language", ["cpp", "python"])
def test_project(tmp_path, language):
    project = copy_fixture(language, tmp_path / "project")
    apply_template(project, ["claude", "copilot"])
    paste_snippets(project)
    sh("git", "add", ".", cwd=project)
    sh("git", "commit", "-q", "-m", "chore: add the agent layer", cwd=project)

    sh("pixi", "run", "-e", "lint", "pre-commit", "install", cwd=project)
    doctor = sh("pixi", "run", "doctor", cwd=project)
    assert "The agent layer is ready." in doctor.stdout
    assert "4 skills follow the Agent Skills spec" in doctor.stdout
    sh("pixi", "run", "check", cwd=project)

    # the commit-msg hook refuses an agent signature, and only that
    sh("git", "checkout", "-q", "-b", "feature", cwd=project)
    (project / "notes.md").write_text("notes\n")
    sh("git", "add", "notes.md", cwd=project)
    signed = "docs: add notes\n\nCo-Authored-By: Claude <noreply@anthropic.com>"
    refused = sh("git", "commit", "-q", "-m", signed, cwd=project, check=False)
    assert refused.returncode != 0
    assert "signs the commit as an agent's" in refused.stdout + refused.stderr
    clean = sh("git", "commit", "-m", "docs: add notes", cwd=project)
    assert (clean.stdout + clean.stderr).count("check yaml") == 1

    # the default branch stays closed to commits
    sh("git", "checkout", "-q", "main", cwd=project)
    (project / "more.md").write_text("more\n")
    sh("git", "add", "more.md", cwd=project)
    assert (
        sh(
            "git", "commit", "-q", "-m", "docs: more", cwd=project, check=False
        ).returncode
        != 0
    )
