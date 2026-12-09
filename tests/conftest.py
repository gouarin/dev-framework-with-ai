import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def agents():
    """The agents.py module of the template."""
    spec = importlib.util.spec_from_file_location(
        "agents", ROOT / "template" / "tools" / "agents" / "agents.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clean_env() -> dict:
    """The environment without the variables of the pixi environment running the tests."""
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("PIXI_", "CONDA_", "INIT_CWD"))
    }
    env.update(
        GIT_AUTHOR_NAME="Ada Lovelace",
        GIT_AUTHOR_EMAIL="ada@example.org",
        GIT_COMMITTER_NAME="Ada Lovelace",
        GIT_COMMITTER_EMAIL="ada@example.org",
    )
    return env


def sh(*cmd, cwd, check=True, env=None):
    result = subprocess.run(
        cmd,
        check=False,
        cwd=cwd,
        env=env or clean_env(),
        text=True,
        capture_output=True,
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"{' '.join(map(str, cmd))} failed:\n{result.stdout}\n{result.stderr}"
        )
    return result


@pytest.fixture
def git_repo(tmp_path):
    """An empty git repository on main, with one commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    sh("git", "init", "-q", "-b", "main", cwd=repo)
    (repo / "readme.md").write_text("hello\n")
    sh("git", "add", ".", cwd=repo)
    sh("git", "commit", "-q", "-m", "chore: start", cwd=repo)
    return repo


def copy_fixture(name: str, dst: Path) -> Path:
    shutil.copytree(FIXTURES / name, dst)
    sh("git", "init", "-q", "-b", "main", cwd=dst)
    sh("git", "add", ".", cwd=dst)
    sh("git", "commit", "-q", "-m", "chore: start", cwd=dst)
    (dst / ".git" / "info" / "exclude").write_text("worktree/\n")
    return dst
