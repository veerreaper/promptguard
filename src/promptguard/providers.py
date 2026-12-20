from __future__ import annotations

import json
import os
import re
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from promptguard.config import ProviderConfig
from promptguard.models import ProviderReply


class ProviderError(RuntimeError):
    """A provider request failed without exposing request credentials."""


class Provider(Protocol):
    def complete(self, prompt: str) -> ProviderReply: ...


class MockProvider:
    def __init__(self, config: ProviderConfig, variables: dict[str, object]) -> None:
        self.config = config
        self.variables = variables

    def complete(self, prompt: str) -> ProviderReply:
        del prompt
        template = self.config.response_template or "Mock response"
        rendered = _substitute(template, self.variables)
        return ProviderReply(
            text=rendered,
            input_tokens=0,
            output_tokens=0,
            usage_measured=True,
        )


class OpenAIProvider:
    def __init__(self, config: ProviderConfig, timeout: float = 60.0) -> None:
        self.config = config
        self.timeout = timeout

    def complete(self, prompt: str) -> ProviderReply:
        key_name = self.config.api_key_env or "OPENAI_API_KEY"
        key = os.environ.get(key_name)
        if not key:
            raise ProviderError(f"Set the {key_name} environment variable to use provider '{self.config.id}'.")
        payload = {
            "model": self.config.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        data = _post_json("https://api.openai.com/v1/chat/completions", payload, {"Authorization": f"Bearer {key}"}, self.timeout)
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ProviderError("OpenAI returned a response with an unexpected shape.")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise ProviderError("OpenAI returned a response with an unexpected shape.")
        choice = message.get("content")
        usage = data.get("usage", {})
        if not isinstance(usage, dict):
            usage = {}
        if not isinstance(choice, str):
            raise ProviderError("OpenAI returned no text content for this choice.")
        return ProviderReply(choice, _optional_int(usage.get("prompt_tokens")), _optional_int(usage.get("completion_tokens")), True)


class AnthropicProvider:
    def __init__(self, config: ProviderConfig, timeout: float = 60.0) -> None:
        self.config = config
        self.timeout = timeout

    def complete(self, prompt: str) -> ProviderReply:
        key_name = self.config.api_key_env or "ANTHROPIC_API_KEY"
        key = os.environ.get(key_name)
        if not key:
            raise ProviderError(f"Set the {key_name} environment variable to use provider '{self.config.id}'.")
        payload = {
            "model": self.config.model,
            "max_tokens": self.config.max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        data = _post_json(
            "https://api.anthropic.com/v1/messages",
            payload,
            {"x-api-key": key, "anthropic-version": "2026-10-21"},
            self.timeout,
        )
        blocks = data.get("content")
        if not isinstance(blocks, list):
            raise ProviderError("Anthropic returned a response with an unexpected shape.")
        text = "".join(block["text"] for block in blocks if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str))
        usage = data.get("usage", {})
        if not isinstance(usage, dict):
            usage = {}
        return ProviderReply(text, _optional_int(usage.get("input_tokens")), _optional_int(usage.get("output_tokens")), True)


def make_provider(config: ProviderConfig, variables: dict[str, object]) -> Provider:
    if config.kind == "mock":
        return MockProvider(config, variables)
    if config.kind == "openai":
        return OpenAIProvider(config)
    if config.kind == "anthropic":
        if config.temperature != 0:
            raise ProviderError("The Anthropic adapter omits temperature for current API compatibility; set it to 0.")
        return AnthropicProvider(config)
    raise ProviderError(f"Unsupported provider kind: {config.kind}")


def render_prompt(template: str, variables: dict[str, object]) -> str:
    missing: set[str] = set()

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in variables:
            missing.add(name)
            return match.group(0)
        value = variables[name]
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False, sort_keys=True)
        return str(value)

    rendered = re.sub(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}", replace, template)
    if missing:
        names = ", ".join(sorted(missing))
        raise ProviderError(f"Prompt variables are missing: {names}.")
    return rendered


def _post_json(url: str, payload: dict[str, object], headers: dict[str, str], timeout: float) -> dict[str, object]:
    request_headers = {"Content-Type": "application/json", **headers}
    request = Request(url, data=json.dumps(payload).encode("utf-8"), headers=request_headers, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            decoded = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise ProviderError(f"Provider request failed with HTTP {exc.code}.") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise ProviderError(f"Provider request failed: {type(exc).__name__}.") from None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProviderError(f"Provider returned invalid JSON ({type(exc).__name__}).") from None
    if not isinstance(decoded, dict):
        raise ProviderError("Provider response was not a JSON object.")
    return decoded


def _optional_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _substitute(template: str, variables: dict[str, object]) -> str:
    def replace(match: re.Match[str]) -> str:
        return str(variables.get(match.group(1), match.group(0)))

    return re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", replace, template)
