# Architecture

```mermaid
flowchart LR
  Y[YAML suite] --> V[Safe config validation]
  V --> T[Prompt renderer]
  T --> P{Provider adapter}
  P --> M[Deterministic mock]
  P --> O[OpenAI HTTP API]
  P --> A[Anthropic Messages API]
  M --> E[Assertion evaluator]
  O --> E
  A --> E
  E --> S[Run and sample results]
  S --> C[(SQLite response cache and run history)]
  S --> B[Baseline comparison]
  B --> R[JSON report]
  B --> H[Self-contained HTML report]
  B --> G[Optional GitHub PR comment]
```

## Execution flow

The CLI validates a versioned YAML suite before creating provider clients. Each case renders only simple `{{variable}}` placeholders. Each configured provider runs each case; when a case requests repeated samples, caching is bypassed so repeats can reveal variability. Assertions are evaluated locally. Samples and summary metrics are serialized into a run object and used to generate reports.

SQLite stores deterministic single-sample responses for cache reuse and a local run history. Baseline JSON stores pass rates, sample counts, and up to three outputs per case/provider to support comparisons. Treat cache, history, baseline, and reports as potentially sensitive.

## Report and action boundary

The HTML report contains inline styles, script, and data and can open without a server. The Docker action calls the same CLI; it adds no separate assertion engine. A pull request comment requires an explicit token and workflow permission.
