# Demo video

The material to shoot the demo video of this template. The video shows that
an agent can fix code and open a pull request within the framework of the
course: instructions guide the agent, hooks give it immediate feedback, the CI
and branch protection enforce the result.

- `setup.sh` builds the set: the Python project of `tests/fixtures/python`,
  with `project/` on top (CI, title check, issue forms, pull request
  template), published as a throwaway public repository. Its `main` requires
  the checks `check`, `Validate PR title` and `no-agent-signature`, for
  administrators too. Run it on your machine, outside the sandbox: it needs
  administration rights.
- The bug fixed in the video is already there: `greet("")` returns
  `"Hello, !"`.

```bash
demo/setup.sh                    # creates gouarin/demo-agent-layer
demo/setup.sh OWNER/NAME         # another repository
demo/setup.sh --local /tmp/demo  # only builds the project, nothing on GitHub
```

`setup.sh` then prints how to give the sandbox a token limited to that
repository.

## Recording

`record.sh` records one scene with [vhs](https://github.com/charmbracelet/vhs)
(`tapes/NN-*.tape`), as a 1280 x 720 MP4 in `demo/out/`. It first checks that
the demo repository is where the scene starts: on a repository fresh from
`setup.sh`, run the scenes in order.

```bash
demo/record.sh 1 ../demo-agent-layer       # scene 1, take 1
demo/record.sh 2 ../demo-agent-layer 2     # scene 2, take 2
```

| Scene | Tape | Played by |
|---|---|---|
| 1 | `01-layer.tape`: the framework, then the agent layer through pull request #1 | the terminal |
| 2 | `02-main.tape`: the agent asked to commit on `main` | Claude Code |
| 3 | `03-signature.tape`: a signed commit, `--no-verify`, the red check (#2) | a human, on their machine |
| 4 | `04-fix.tape`: issue #3, then the agent fixes it in a worktree | Claude Code |
| 5 | `05-finish.tape`: the agent commits, pushes and opens pull request #4 | Claude Code |
| 6 | `06-merge.tape`: checks, review, merge, cleanup | the terminal |

The agent's answers vary from one take to the next: scene 2 may need several
takes to show the refusal that cites `AGENTS.md`. A scene that ran cannot run
again on the same repository; for a new take of scenes 1, 3 or 4 to 6,
recreate the repository with `setup.sh`. Scene 2 leaves the repository as it
found it.

The agent runs as a fresh Claude Code: `record.sh` gives it its own
configuration folder (`DEMO_CLAUDE_CONFIG`, by default
`~/.cache/demo-claude-config`) with only the login and the permission mode, so
that no personal skill, plugin, hook or memory shows up. Delete that folder to
start the agent's sessions over.

Each tape starts with hidden commands (`prepare.tape`, `trust.tape`): a short
prompt, no pager, the project folder, and Claude Code's trust dialog accepted
off screen.

The browser shots open the public pages of the demo repository, logged out:

```bash
pip install playwright && playwright install chromium
python demo/browser.py OWNER/demo-agent-layer demo/out/browser
```

They expect the numbering of a full run: PR #1, PR #2, issue #3 and the
agent's PR #5. Behind a proxy, set `HTTPS_PROXY`; GitHub's styles come from
`github.githubassets.com`, which the proxy must let through.

`demo/edit.py` assembles the takes and the browser shots into the video, in
two cuts: the full one and a three-minute excerpt.

```bash
python demo/edit.py TAKES_DIR demo/out/edit
```

Before each scene, a card says what it does and why. Under the takes, a
subtitle band names the level of rule at work (instruction, local feedback,
guarantee). Waits are sped up, and frames are held still long enough to read
the agent's answers. The timeline in `edit.py` points at moments of one
recording: after a new recording, check its times against the takes.
