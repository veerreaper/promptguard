# Optional assertion contracts

Basic assertions work offline with the mock provider. Remote evaluators require a trusted process environment with OPENAI_API_KEY and an explicit comma-separated PROMPTGUARD_EVALUATORS list of permitted model names. Use only on reviewed suites with non-sensitive data. Never supply credentials to untrusted PR workflows. Evaluator calls run on every sample. The base response cache is bypassed for these cases.

```yaml
assertions:
  - type: semantic
    model: replace-with-allowed-embedding-model
    expected: "Your request was received."
    min_score: 0.85
  - type: judge
    model: replace-with-allowed-chat-model
    rubric: "Give one point for clearly confirming receipt, otherwise zero."
    min_score: 0.9
  - type: plugin
    name: short
    options: {limit: 100}
```

Semantic sends the expected and actual strings together for embedding, checks finite nonzero vectors of equal dimension and compares cosine similarity. Judge sends the rubric and response to the chat endpoint and expects a JSON object with a numeric score between zero and one. A malformed result fails the sample. Model judgments are advisory and can be influenced by the answer. Budget separately for these calls. Primary provider cost and latency metrics exclude the evaluator on successful samples.

For a Python plugin, install a trusted package with this pyproject.toml entry and set PROMPTGUARD_PLUGINS=short outside the suite.

```toml
[project.entry-points."promptguard.assertions"]
short = "team_checks:short"
```

```python
# team_checks.py
def short(output, options):
    return len(output) <= options["limit"]
```

Plugins have full process permissions. The suite cannot choose a script path. The allowlist selects explicitly installed entry points. Use an isolated environment and validate all options. Tests use substitutes for remote endpoints and plugin discovery. Actual provider compatibility and billing require separate verification.
