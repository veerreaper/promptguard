# Design decisions and trade-offs

- **Python CLI first:** easy to run in local shells and Docker based CI. A web service and result server are not required for the first release.
- **Safe YAML loading:** `yaml.safe_load` is used; suites cannot construct arbitrary Python objects.
- **Direct HTTP adapters:** OpenAI and Anthropic are called with the Python standard library to keep the runtime dependency set small. Provider SDK retry, tracing, and schema features are not inherited.
- **Explicit price input:** the suite supplies input and output USD per million token rates. Pricing changes by model and date, so no mutable model catalog is embedded. A report shows cost as unconfigured when rates are absent.
- **Statistical threshold:** a regression requires both a configured pass-rate drop threshold and a two-sided pooled proportion test at p < 0.05. Small samples often classify a drop as flaky; repeat counts are user configured. This is a simple guard, not a substitute for a power analysis.
- **Cache semantics:** one-repeat cases may use SQLite response caching. Repeated cases always call the provider again. Cache hits are excluded from current-call latency and cost aggregates.
- **Static JSON Schema subset:** common types, properties, required, enum, bounds, length, pattern, and items are supported. Unsupported keywords fail clearly instead of being silently ignored.
- **No generated demo PR:** the repository includes a deliberately broken fixture and CI tests that catch it. No demo PR link is claimed.
- **Deferred features:** semantic embeddings, LLM-as-judge, arbitrary custom assertion plugins, and provider-native JSON Schema validation are not in 0.1.0.
