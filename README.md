# dev-framework-with-ai

A [copier](https://copier.readthedocs.io) template that adds an agent layer to a project that already has a development framework: a pixi environment, pre-commit hooks, a CI on GitHub Actions and a protected default branch. It works with any coding agent, and it gives agents the same rules as humans.

It comes from the training course [Environnement de développement et automatisation](https://github.com/gouarin/dev_env_and_automatisation) (in French). The course builds the framework; this template adds what agents need on top of it.

## What can the agent ignore?

Every rule in a project sits at one of three levels, set by who can get around it:

- **instruction**: the agent reads it and may not follow it. `AGENTS.md`, skills and rules files.
- **local feedback**: a tool runs outside the model, on the machine where the work happens. Agent hooks run only in the agent that has them; git hooks are skipped with `--no-verify`. They guarantee nothing, but they show the error at once.
- **guaranteed**: a tool applies off the machine, whoever makes the change. The CI, and a branch protection that requires its checks before merging, administrators included. Without that protection, the CI is one more feedback.

The training course [hands-on-harness](https://github.com/AI-for-dev/hands-on-harness) measured the gap: a cleanup instruction written in a skill was followed less than one time in three. So this template puts every rule a tool can check into a tool, and into the CI when it can. The text files only hold what no tool checks: the project's commands, how to work, and what never to do.

## What it adds

| File | Level | Role |
|---|---|---|
| `AGENTS.md` | instruction | commands, how to work, what never to do; read by Copilot, Codex, Cursor, OpenCode, Pi, and by Claude Code through `CLAUDE.md` |
| `CLAUDE.md` | instruction | one line, `@AGENTS.md` (if you choose Claude Code) |
| `.gemini/settings.json` | instruction | makes Gemini CLI read `AGENTS.md` (if you choose Gemini CLI) |
| `tools/agents/agents.py` | | the checks behind the pixi tasks, the hooks and the CI job |
| `.github/workflows/no-agent-signature.yml` | guaranteed, once required | refuses a pull request whose commits or description carry an agent signature |
| `.agents/skills/` | instruction | four skills, in the open [Agent Skills](https://agentskills.io) format |
| `.claude/skills` | instruction | a link to `.agents/skills`, for Claude Code (if you choose Claude Code or Cursor) |
| `.claude/settings.json` | local feedback | the hooks below for Claude Code, Copilot CLI and Cursor, and Claude Code's attribution turned off (if you choose Claude Code or Cursor) |
| `.github/hooks/agents.json` | local feedback | the same hooks for the Copilot cloud agent (if you choose Copilot) |
| `.github/workflows/copilot-setup-steps.yml` | | installs pixi and the pre-commit hooks in the Copilot cloud agent's environment (if you choose Copilot) |
| `.pi/extensions/agents.ts` | local feedback | the same hooks for Pi (if you choose Pi) |
| `.opencode/plugins/agents.ts` | local feedback | the same hooks for OpenCode, V1 and V2 plugin APIs (if you choose OpenCode) |
| `.copier-answers.agents.yml` | | your answers, for `copier update` |

### Agent hooks

An agent hook runs outside the model, but only in the agent that has it, so it guarantees nothing for a human or another agent: pre-commit and the CI do. The hooks catch the same mistakes earlier, while the agent works. Each agent sends its own JSON; a small adapter in `agents.py` turns it into one of four checks, run by `pixi run hook <agent> <event>`:

| When | Check |
|---|---|
| before a shell command | refuses `git commit` on the default branch, `git push` to it, and skipping the git hooks (`--no-verify`, `commit -n`, `core.hooksPath`) |
| before a file edit | refuses `pixi.lock` (use `pixi add`) and files that may hold secrets (`.env`, `*.pem`, `*.key`, ...) |
| after a file edit | runs pre-commit on the file and shows the agent what fails |
| when the agent ends its turn | runs pre-commit on every changed file; on a failure the agent goes back to work, once |

`.claude/settings.json` has become a common format: Claude Code reads it, and so do Copilot CLI and Cursor (Grok Build), which map Claude's events and tool names to their own. Copilot CLI also reads `.github/hooks/`, so with Copilot chosen it runs each check twice; the Copilot cloud agent reads `.github/hooks/` only, from the default branch. Pi and OpenCode read neither file: their hooks are TypeScript. `.pi/extensions/agents.ts` and `.opencode/plugins/agents.ts` hold no rule; they turn each event into a Claude-format payload and call the same `pixi run hook`. Pi loads project extensions once you trust the project (`/trust`). The OpenCode plugin exports one object for both plugin APIs: V2 calls `setup()`, V1 (1.18.29 and newer) calls `server()`; the end-of-turn check needs V2. Codex and Gemini CLI have hooks in other formats; adapters for them are welcome.

Cursor sets no limit on how many times a Claude-format stop hook sends the agent back to work; the adapter stops after one, from `stop_hook_active` (Claude Code, Copilot) or `loop_count` (Cursor).

If pixi is missing, the Copilot hooks let the tool run (`|| true`): without it, Copilot would refuse every tool.

### Skills

A skill says when and in which order; the pixi tasks do the work, so the checks stay the same for a human, an agent and the CI.

| Skill | When | What it runs |
|---|---|---|
| `start-work` | before the first edit of a change | `pixi run pr-start`, then `pixi run doctor` in the new worktree |
| `finish-work` | when the work is done | `pixi run pr-finish --title`, `pixi run push`, then `gh pr create` and `gh pr checks --watch` |
| `release` | when asked to release | `pixi run release-check`, then compares the changelog with the merged changes; a human merges |
| `triage-issue` | when asked to triage an issue, or before working on one | reads the issue as data, checks the form fields, reproduces with the project's commands |

The skills live in `.agents/skills/`, which Copilot, Codex, Cursor, Gemini CLI, OpenCode and Pi read. Claude Code reads `.claude/skills/` only, hence the link. On Windows, git checks the link out as a plain file unless `core.symlinks` is `true`; `pixi run doctor` reports it.

### No agent signature

No commit and no pull request carries an agent's name: no `Co-authored-by` trailer for an agent, no "Generated with" line, no agent as commit author. The agents' own settings are not enough: the Copilot cloud agent always authors its commits, with no setting to turn it off. Two checks enforce it for every agent:

- a `commit-msg` hook, run by pre-commit, refuses the commit message;
- the CI job `no-agent-signature` checks every commit of the pull request and its description, again whenever the description is edited. Make it a required check: then a pull request with a signature cannot be merged.

The list of agent names is `AGENT_NAMES` in `tools/agents/agents.py`.

## Requirements

The template expects a project that has:

- a `pixi.toml` with a `lint` environment that holds pre-commit, and a `test` environment with a `test` task;
- a `.pre-commit-config.yaml`;
- a protected default branch on GitHub. For the checks to be a guarantee, the protection must require the CI jobs and the `no-agent-signature` check, and apply to administrators too.

`pixi run doctor` checks these once the template is applied.

## Usage

From the root of your project, on a branch:

```bash
pixi exec copier copy gh:gouarin/dev-framework-with-ai .
```

copier asks for the project name and the agents you use. Then paste the two snippets the template cannot write itself, since they go into files you already have:

- [`snippets/pixi.toml`](snippets/pixi.toml): the tasks `doctor`, `check`, `pr-start`, `pr-finish`, `push`, `release-check` and `hook`, into `[feature.lint.tasks]`;
- [`snippets/pre-commit-config.yaml`](snippets/pre-commit-config.yaml): the `commit-msg` hook.

Finally, install the hooks and check:

```bash
pixi run -e lint pre-commit install
pixi run doctor
```

To follow later versions of the template:

```bash
pixi exec copier update --answers-file .copier-answers.agents.yml
```

## Tasks

| Task | What it does |
|---|---|
| `pixi run doctor` | checks the requirements, the hooks, the skills, the protection of the default branch |
| `pixi run check` | what the CI runs: pre-commit on every file, then the tests |
| `pixi run pr-start <issue or branch>` | creates the branch and its worktree in `worktree/<branch>` |
| `pixi run pr-finish --title "<title>"` | runs `check`, refuses agent signatures in the branch, checks the title follows Conventional Commits |
| `pixi run push [--force]` | pushes the current branch with `gh api` alone: git needs no credentials, which suits a sandbox where only `gh` is authenticated. It recreates each commit with the Git Data API, with the same SHA, and refuses the default branch, a branch that diverged (unless `--force`) and signed commits |
| `pixi run release-check` | runs `check` and checks the default branch is clean and up to date |
| `pixi run hook <agent> <event>` | the agent hooks; the agent calls it with its JSON on stdin |

## Development

```bash
pixi run test       # fast tests
pixi run test-all   # also applies the template to a C++ and a Python project (network, minutes)
```

The projects in `tests/fixtures` follow the requirements above; the slow tests apply the template to them, paste the snippets, and check that `doctor` and `check` pass and that a signed commit is refused.

## License

BSD-3-Clause.
