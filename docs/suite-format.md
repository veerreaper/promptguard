# Suite file format

The YAML root has `version: 1`, a display `name`, at least one provider, and at least one case. Providers execute every case in this release.

```yaml
version: 1
name: Example
regression_threshold: 0.15
providers:
  - id: local
    kind: mock
    model: mock-v1
    response_template: "Answer for {topic}"
cases:
  - id: answer-contract
    prompt: "Answer about {{topic}}."
    variables: { topic: maps }
    repeats: 5
    assertions:
      - type: contains
        expected: maps
```

`kind` is `mock`, `openai`, or `anthropic`. `model`, `temperature`, and `max_tokens` configure the provider. Anthropic requests omit temperature and reject nonzero values in this release. For real providers, `api_key_env` chooses the environment variable name; default names are `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`. Optional pricing contains both `input_usd_per_million` and `output_usd_per_million`.

Each case has a unique ID, a prompt, a mapping of variables, an assertion list, and optional `repeats` from 1 to 100. Prompt variables use `{{name}}`. A dictionary or list variable is inserted as stable JSON. Missing variables fail the case.

Supported assertions:

- `exact` and `contains`: require a string `expected`.
- `regex`: require a Python regular expression in `pattern`.
- `json_schema`: accepts `type`, `enum`, `properties`, `required`, `additionalProperties`, `items`, `minLength`, `maxLength`, `minimum`, `maximum`, and `pattern`. It is a subset, not a complete JSON Schema implementation.
- `rubric`: deterministic weighted `contains` or `regex` criteria with optional `min_score` from 0 to 1.

Unknown assertion types and schema keywords return configuration errors. Semantic embeddings, LLM judge criteria, and arbitrary plugin modules are not implemented yet.
