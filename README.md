# PromptGuard

**Prompt regression checks for CI: version a YAML suite, run providers, and review a case-by-case report.**

![Illustrative PromptGuard report animation generated from the deterministic demo layout](docs/assets/promptguard-demo.gif)

[![CI](https://github.com/veerreaper/promptguard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/veerreaper/promptguard/actions/workflows/ci.yml) · Python 3.11+ · MIT

## The problem

Prompt and model edits can change behavior without changing application code. Exact snapshots alone can be brittle when outputs vary. PromptGuard runs explicit cases against a deterministic mock or configured model providers and reports the checks and measurements it can observe.

## Quickstart

```bash
python -m venv .venv
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
python -m promptguard run examples/basic/prompts.yml --html .promptguard/report.html --json .promptguard/report.json
```

The example uses a deterministic mock provider and needs no API key. `make test` runs the test suite; `make dev` installs development tools and generates the demo report.

## Regression demonstration

[Draft PR 1](https://github.com/veerreaper/promptguard/pull/1) changes the synthetic greeting from Hello to Welcome. [The Docker Action run](https://github.com/veerreaper/promptguard/actions/runs/51544981306) classified both greeting checks as regressed and exited with a failure. The main branch keeps the passing response. The repeated suite exercises ten deterministic samples per case. Those copies test the decision rule and carry no evidence about independent model variability. A one-sample baseline and one failed response alone can be classified as flaky and leave CI green.

## GitHub Action

Add the following step after checking out your repository. Set `baseline` to a baseline JSON file in your repository. Enable a pull request comment only for suites whose prompts and outputs are safe to show to repository readers.

```yaml
permissions:
  contents: read
  issues: write

steps:
  - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  - uses: veerreaper/promptguard@v0.1.0
    with:
      suite: prompts.yml
      baseline: promptguard-baseline.json
      post_comment: "true"
      github_token: ${{ secrets.GITHUB_TOKEN }}
  - if: always()
    uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
    with:
      name: promptguard-report
      path: .promptguard/report.html
```

Create or refresh a baseline deliberately with `python -m promptguard run prompts.yml --save-baseline promptguard-baseline.json`. Review generated outputs before committing a baseline. The action reads existing GitHub context and posts or updates one comment when `post_comment` is enabled; it does not create a PR or change source files.

## Architecture

```mermaid
flowchart LR
  Y[YAML suite] --> V[Validate and render]
  V --> P{Provider}
  P --> M[Deterministic mock]
  P --> O[OpenAI]
  P --> A[Anthropic]
  M --> E[Assertions]
  O --> E
  A --> E
  E --> B[Baseline comparison]
  B --> S[(SQLite cache and run history)]
  B --> J[JSON]
  B --> H[Self-contained HTML]
  B --> C[Optional PR comment]
```

The longer architecture notes are in [docs/architecture.md](docs/architecture.md).

## Assertions and measurements

The first release supports exact text, substring, regular expression, a documented JSON Schema subset, and weighted static rubric criteria. Cases can run multiple times; those runs bypass cache so a deterministic cache cannot hide variability. The baseline gate requires the configured pass-rate drop and a two-sided pooled proportion test at p < 0.05. Small samples can be classified as flaky, so choose repeat counts that fit the cost and confidence you need.

Reports include per-case/provider pass rate, p50/p95 latency, latency variance, response token usage when the provider returns it, cache status, and cost when both model prices are explicitly configured. PromptGuard does not embed a model pricing catalog. It does not claim a performance win; run the benchmark script with `python benchmarks/run_benchmark.py --iterations 1000 --output benchmarks/results/local.json` to record local prompt-rendering/assertion timings with machine and Python details.

## Design decisions and trade-offs

- The CLI and Docker Action share the same runner, so local mock tests and CI use one assertion implementation.
- YAML is loaded with `safe_load`; prompts support simple named `{{variables}}` only.
- Provider adapters use standard-library HTTP calls to keep runtime dependencies small. Automatic retries and SDK-specific features are not included.
- OpenAI uses Chat Completions and Anthropic uses Messages. Provider calls need keys in environment variables; example suites use the mock adapter.
- SQLite keeps cache and run history local. Repeated cases bypass cache. Reports and baselines can contain model output.
- More details, including rejected alternatives, are in [docs/design-decisions.md](docs/design-decisions.md).

## Demo and test evidence

`examples/basic/prompts.yml` gives a passing deterministic suite. `examples/broken-prompt/prompts.yml` deliberately returns the wrong greeting and is asserted to fail in an integration test. Run `make test`, `make lint`, `make type-check`, and `make build`. GitHub Actions repeats those checks and uploads the deterministic HTML report as an artifact.

The GIF above is an illustrative layout with demo values, not a captured provider benchmark. The benchmark script measures only local template rendering and assertion evaluation; it does not measure network model latency or cost.

## Limitations and roadmap

This release does not include semantic embedding assertions, LLM-as-judge, arbitrary Python/TypeScript assertion plugins, provider-native JSON Schema enforcement, a hosted results database. The JSON Schema implementation supports a limited set of keywords and errors on unsupported ones. API price rates are user-entered. Provider availability, usage fields, and model names depend on the configured accounts.

Planned work: semantic and judge assertions with explicit provider calls; safer plugin isolation; baseline cost/latency deltas; then expanded provider compatibility. No external user count or provider performance claim is made here.

## Security and privacy

Prompt text and variables go to whichever provider is selected. Model output is stored in local SQLite cache/history and included in requested reports; GitHub PR comments are visible to repository readers. Do not send personal or confidential content unless approved for that provider, and do not commit API keys. See [SECURITY.md](SECURITY.md) for the data flow and reporting guidance.

## License

MIT. See [LICENSE](LICENSE).
