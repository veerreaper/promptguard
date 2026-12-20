import json
from typing import Any, Self

from promptguard.config import ProviderConfig
from promptguard.providers import AnthropicProvider, OpenAIProvider


class FakeResponse:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = json.dumps(data).encode("utf-8")

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        del args

    def read(self) -> bytes:
        return self.data


def test_openai_adapter_sends_configured_request_and_reads_usage(monkeypatch: Any) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-secret")
    captured: dict[str, Any] = {}

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        captured["url"] = request.full_url
        captured["auth"] = request.get_header("Authorization")
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return FakeResponse({"choices": [{"message": {"content": "answer"}}], "usage": {"prompt_tokens": 6, "completion_tokens": 2}})

    monkeypatch.setattr("promptguard.providers.urlopen", fake_urlopen)
    reply = OpenAIProvider(ProviderConfig("openai-test", "openai", "mock-model", max_tokens=20)).complete("Question")
    assert reply.text == "answer"
    assert (reply.input_tokens, reply.output_tokens) == (6, 2)
    assert captured["auth"] == "Bearer test-secret"
    assert captured["body"]["max_tokens"] == 20
    assert captured["url"].endswith("/v1/chat/completions")


def test_anthropic_adapter_uses_messages_version_and_does_not_log_key(monkeypatch: Any) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key")
    captured: dict[str, Any] = {}

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        captured["version"] = request.get_header("Anthropic-version")
        captured["key"] = request.get_header("X-api-key")
        captured["body"] = json.loads(request.data)
        return FakeResponse({"content": [{"type": "text", "text": "safe output"}], "usage": {"input_tokens": 9, "output_tokens": 4}})

    monkeypatch.setattr("promptguard.providers.urlopen", fake_urlopen)
    reply = AnthropicProvider(ProviderConfig("anthropic-test", "anthropic", "mock-model")).complete("Question")
    assert reply.text == "safe output"
    assert (reply.input_tokens, reply.output_tokens) == (9, 4)
    assert captured["version"] == "2026-10-21"
    assert captured["key"] == "test-anthropic-key"
    assert "temperature" not in captured["body"]
