# demo-agent-layer

A throwaway project for the demo video of
[dev-framework-with-ai](https://github.com/gouarin/dev-framework-with-ai). It
follows the framework of the course: pixi, pre-commit, a CI on pull requests,
and a protected `main`.

```bash
pixi run -e test test
pixi run -e lint pre-commit install
```
