"""`push`: the branch goes to GitHub through the API, with the same SHAs.

A fake GitHub answers the Git Data API calls by building the objects in a bare
repository, so a wrong tree or commit shows up as another SHA.
"""

import base64
import os
import re
import subprocess

import pytest
from conftest import clean_env, sh


class FakeGitHub:
    def __init__(self, remote):
        self.remote = remote
        self.calls = []

    def git(self, *args, input=None, env=None):
        result = subprocess.run(
            ["git", *args],
            cwd=self.remote,
            input=input,
            capture_output=True,
            check=True,
            env={**clean_env(), **(env or {})},
        )
        return result.stdout.decode().strip()

    def __call__(self, path, payload=None, method="GET"):
        self.calls.append((method, path))
        path = path.removeprefix("repos/me/demo/")
        if method == "GET" and (m := re.fullmatch(r"branches/(.+)", path)):
            ref = subprocess.run(
                ["git", "rev-parse", "--verify", "-q", f"refs/heads/{m[1]}"],
                cwd=self.remote,
                capture_output=True,
                text=True,
                check=False,
            )
            if ref.returncode:
                raise subprocess.CalledProcessError(1, "gh api")
            return {"commit": {"sha": ref.stdout.strip()}}
        if path == "git/blobs":
            data = base64.b64decode(payload["content"])
            return {"sha": self.git("hash-object", "-w", "--stdin", input=data)}
        if path == "git/trees":
            index = {"GIT_INDEX_FILE": str(self.remote / "fake-index")}
            if "base_tree" in payload:
                self.git("read-tree", payload["base_tree"], env=index)
            else:
                self.git("read-tree", "--empty", env=index)
            lines = "".join(
                f"0 {'0' * 40}\t{e['path']}\n"
                if e["sha"] is None
                else f"{e['mode']} {e['sha']}\t{e['path']}\n"
                for e in payload["tree"]
            )
            self.git("update-index", "--index-info", input=lines.encode(), env=index)
            sha = self.git("write-tree", env=index)
            os.remove(index["GIT_INDEX_FILE"])
            return {"sha": sha}
        if path == "git/commits":
            a, c = payload["author"], payload["committer"]
            env = {
                "GIT_AUTHOR_NAME": a["name"],
                "GIT_AUTHOR_EMAIL": a["email"],
                "GIT_AUTHOR_DATE": a["date"],
                "GIT_COMMITTER_NAME": c["name"],
                "GIT_COMMITTER_EMAIL": c["email"],
                "GIT_COMMITTER_DATE": c["date"],
            }
            parents = [x for p in payload["parents"] for x in ("-p", p)]
            msg = payload["message"].encode()
            sha = self.git("commit-tree", payload["tree"], *parents, input=msg, env=env)
            return {"sha": sha}
        if path == "git/refs":
            self.git("update-ref", payload["ref"], payload["sha"])
            return {}
        if m := re.fullmatch(r"git/refs/heads/(.+)", path):
            self.git("update-ref", f"refs/heads/{m[1]}", payload["sha"])
            return {}
        raise AssertionError(f"unexpected call {method} {path}")


@pytest.fixture
def github(agents, git_repo, tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    sh("git", "init", "-q", "--bare", str(remote), cwd=tmp_path)
    sh("git", "push", "-q", str(remote), "main", cwd=git_repo)
    fake = FakeGitHub(remote)
    monkeypatch.setattr(agents, "gh_api", fake)
    monkeypatch.setattr(agents, "github_repo", lambda: "me/demo")
    monkeypatch.chdir(git_repo)
    for key, value in clean_env().items():
        if key.startswith("GIT_"):
            monkeypatch.setenv(key, value)
    return fake


def remote_sha(github, branch):
    return github.git("rev-parse", f"refs/heads/{branch}")


def commit(repo, files, message):
    for name, text in files.items():
        path = repo / name
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    sh("git", "add", "-A", cwd=repo)
    sh("git", "commit", "-q", "-m", message, cwd=repo)


def test_push_new_branch(agents, git_repo, github, capsys):
    sh("git", "checkout", "-q", "-b", "fix-name", cwd=git_repo)
    commit(git_repo, {"src/a.py": "x = 1\n", "run.sh": "echo hi\n"}, "feat: add a")
    sh("chmod", "+x", "run.sh", cwd=git_repo)
    commit(git_repo, {"readme.md": None}, "fix: drop the readme\n\nWith a body.")
    head = sh("git", "rev-parse", "HEAD", cwd=git_repo).stdout.strip()

    assert agents.main(["push"]) == 0
    assert remote_sha(github, "fix-name") == head
    assert "Pushed 2 commit(s) to me/demo:fix-name" in capsys.readouterr().out
    upstream = sh("git", "rev-parse", "origin/fix-name", cwd=git_repo).stdout.strip()
    assert upstream == head

    # again: nothing to do; then one more commit goes as an update
    assert agents.main(["push"]) == 0
    assert "up to date" in capsys.readouterr().out
    commit(git_repo, {"src/a.py": "x = 2\n"}, "fix: change a")
    assert agents.main(["push"]) == 0
    assert ("PATCH", "repos/me/demo/git/refs/heads/fix-name") in github.calls
    assert (
        remote_sha(github, "fix-name")
        == sh("git", "rev-parse", "HEAD", cwd=git_repo).stdout.strip()
    )


def test_push_refuses_default_branch(agents, git_repo, github, capsys):
    commit(git_repo, {"a.txt": "a\n"}, "feat: a")
    assert agents.main(["push"]) == 1
    assert "push a branch" in capsys.readouterr().err
    assert github.calls == []


def test_push_refuses_diverged_branch(agents, git_repo, github, capsys):
    sh("git", "checkout", "-q", "-b", "fix-name", cwd=git_repo)
    commit(git_repo, {"a.txt": "a\n"}, "feat: a")
    assert agents.main(["push"]) == 0
    sh("git", "commit", "-q", "--amend", "-m", "feat: a, amended", cwd=git_repo)
    assert agents.main(["push"]) == 1
    assert "--force" in capsys.readouterr().err
    assert agents.main(["push", "--force"]) == 0
    assert (
        remote_sha(github, "fix-name")
        == sh("git", "rev-parse", "HEAD", cwd=git_repo).stdout.strip()
    )


def test_push_reports_github_errors(agents, git_repo, github, monkeypatch, capsys):
    sh("git", "checkout", "-q", "-b", "fix-name", cwd=git_repo)
    commit(git_repo, {".github/workflows/ci.yml": "on: push\n"}, "ci: add a workflow")

    def refuse(path, payload=None, method="GET"):
        if method == "GET":
            return github(path, payload, method)
        raise subprocess.CalledProcessError(
            1, ["gh", "api", "-X", method, path], stderr="gh: Forbidden (HTTP 403)\n"
        )

    monkeypatch.setattr(agents, "gh_api", refuse)
    assert agents.main(["push"]) == 1
    err = capsys.readouterr().err
    assert "HTTP 403" in err and "Workflows permission" in err
