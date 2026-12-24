from types import SimpleNamespace

import pytest

from promptguard.assertions import evaluate
from promptguard.extended import cosine
from promptguard.models import ProviderReply


def test_disabled(monkeypatch):
    monkeypatch.delenv("PROMPTGUARD_EVALUATORS", raising=False)
    with pytest.raises(ValueError):
        evaluate("private", [{"type": "judge", "model": "fake"}])


def test_semantic(monkeypatch):
    monkeypatch.setenv("PROMPTGUARD_EVALUATORS", "vectors")
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    monkeypatch.setattr(
        "promptguard.extended._post_json",
        lambda *a: {"data": [{"embedding": [1, 0]}, {"embedding": [0, 1]}]},
    )
    assert not evaluate("b", [{"type": "semantic", "model": "vectors", "expected": "a"}])[0].passed
    assert cosine([2, 0], [4, 0]) == 1
    for vector in [[1], [0, 0], [float("nan"), 1]]:
        with pytest.raises(ValueError):
            cosine([1, 0], vector)


def test_judge(monkeypatch):
    monkeypatch.setenv("PROMPTGUARD_EVALUATORS", "judge")
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    rule = {"type": "judge", "model": "judge", "rubric": "accurate"}
    monkeypatch.setattr(
        "promptguard.extended.OpenAIProvider.complete", lambda *a: ProviderReply('{"score":0.9}')
    )
    assert evaluate("ok", [rule])[0].passed
    monkeypatch.setattr(
        "promptguard.extended.OpenAIProvider.complete", lambda *a: ProviderReply('{"score":true}')
    )
    with pytest.raises(ValueError):
        evaluate("ok", [rule])


def test_plugin(monkeypatch):
    rule = {"type": "plugin", "name": "small", "options": {"limit": 4}}
    monkeypatch.setenv("PROMPTGUARD_PLUGINS", "other")
    with pytest.raises(ValueError):
        evaluate("ok", [rule])
    monkeypatch.setenv("PROMPTGUARD_PLUGINS", "small")
    plugin = SimpleNamespace(load=lambda: lambda text, opts: len(text) <= opts["limit"])
    monkeypatch.setattr("promptguard.extended.entry_points", lambda **kw: [plugin])
    assert evaluate("ok", [rule])[0].passed
    assert not evaluate("too long", [rule])[0].passed
