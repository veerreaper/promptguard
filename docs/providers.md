# Provider setup

The deterministic mock provider needs no credentials and is used by the test suite. Real adapters make one non-streaming request per uncached sample.

## OpenAI

Set `OPENAI_API_KEY` or set `api_key_env` to another environment variable name in the suite. Choose a model available to your account. The adapter currently uses the Chat Completions endpoint and reads usage tokens from the response. OpenAI recommends the newer Responses API for current platform features; this adapter intentionally remains on Chat Completions until a compatible response normalizer is added. [Chat Completions reference](https://developers.openai.com/api/reference/chat-completions/overview/)

## Anthropic

Set `ANTHROPIC_API_KEY` or configure `api_key_env`. Choose a model available to your account. The adapter uses the Messages API, sends `anthropic-version: 2026-10-21`, and omits temperature for compatibility with that API version. [Messages API guide](https://platform.claude.com/docs/en/build-with-claude/working-with-messages)

## Pricing and spend

To calculate costs, set both `pricing.input_usd_per_million` and `pricing.output_usd_per_million` for the configured model. Confirm these values against your provider account at the time of a run. They are user-entered estimates, not fetched pricing. A timeout or provider error is reported without retrying automatically to avoid silently multiplying requests.
