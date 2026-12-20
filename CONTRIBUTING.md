# Contributing

## Setup

Use Python 3.11 or newer. Create a virtual environment, then install the pinned development tools:

```bash
python -m venv .venv
python -m pip install -r requirements-dev.txt
```

## Checks

Run `make lint`, `make type-check`, and `make test` before opening a pull request. Use `make build` to build the wheel. Keep provider tests deterministic by using the mock adapter or a mocked HTTP transport; do not add live API keys to tests.

## Changes

Use conventional commit messages such as `feat: add baseline comparison` or `fix: redact provider errors`. Add or update tests and docs with behavior changes. Include a changelog entry for user visible changes. Open a small pull request when collaborating; for solo work, keep commits focused and link the related issue.
