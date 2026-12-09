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
