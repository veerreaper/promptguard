import json
from pathlib import Path

import pytest

from promptguard.config import ConfigError, load_config
from promptguard.models import AssertionResult, CaseResult, SampleResult
from promptguard.providers import ProviderError, render_prompt
from promptguard.reports import write_html
from promptguard.runner import aggregate_providers, classify, run_suite, store_run, write_baseline

ROOT = Path(__file__).parents[1]


def test_examples_run_with_deterministic_provider(tmp_path: Path) -> None:
    suite = load_config(ROOT / "examples/basic/prompts.yml")
    result = run_suite(suite, cache_path=tmp_path / "cache.sqlite3")
    assert not result.failed
    assert len(result.cases) == 2
    assert result.pass_rate == 1
    assert all(case.classification == "new" for case in result.cases)


def test_broken_demo_is_caught_by_assertions(tmp_path: Path) -> None:
    suite = load_config(ROOT / "examples/broken-prompt/prompts.yml")
    result = run_suite(suite, cache_path=tmp_path / "cache.sqlite3")
    assert result.failed
    assert result.cases[0].pass_rate == 0


def test_cache_avoids_repeating_single_sample_provider_work(tmp_path: Path) -> None:
    suite = load_config(ROOT / "examples/basic/prompts.yml")
    cache_path = tmp_path / "cache.sqlite3"
    first = run_suite(suite, cache_path=cache_path)
    second = run_suite(suite, cache_path=cache_path)
    assert not first.cases[0].samples[0].cached
    assert second.cases[0].samples[0].cached
    assert second.cases[0].p95_ms == 0
    assert second.cases[0].samples[0].output == first.cases[0].samples[0].output


def test_repeated_samples_bypass_cache_to_preserve_flakiness_signal(tmp_path: Path) -> None:
    source = (ROOT / "examples/basic/prompts.yml").read_text(encoding="utf-8").replace("id: greeting-name\n", "id: greeting-name\n    repeats: 2\n", 1)
    path = tmp_path / "repeat.yml"
    path.write_text(source, encoding="utf-8")
    suite = load_config(path)
    cache_path = tmp_path / "cache.sqlite3"
    run_suite(suite, cache_path=cache_path)
    second = run_suite(suite, cache_path=cache_path)
    assert len(second.cases[0].samples) == 2
    assert not any(sample.cached for sample in second.cases[0].samples)


def test_prompt_template_json_variables_and_missing_keys() -> None:
    assert render_prompt("Hello {{name}}: {{data}}", {"name": "Ada", "data": {"x": 1}}) == 'Hello Ada: {"x": 1}'
    with pytest.raises(ProviderError, match="missing: location"):
        render_prompt("From {{location}}", {})


def test_config_rejects_duplicate_ids_and_unknown_provider(tmp_path: Path) -> None:
    suite_path = ROOT / "examples/basic/prompts.yml"
    source = suite_path.read_text(encoding="utf-8")
    duplicate = source.replace("id: output-contract", "id: greeting-name")
    path = tmp_path / "duplicate.yml"
    path.write_text(duplicate, encoding="utf-8")
    with pytest.raises(ConfigError, match="must be unique"):
        load_config(path)
    unknown = source.replace("kind: mock", "kind: unknown", 1)
    path.write_text(unknown, encoding="utf-8")
    with pytest.raises(ConfigError, match="unsupported kind"):
        load_config(path)


def test_regression_requires_effect_size_and_statistical_evidence() -> None:
    no_repeats = CaseResult("c", "p", "m", [SampleResult("", False, [AssertionResult("contains", False, "no")], 1)])
    enough_repeats = CaseResult("c", "p", "m", [SampleResult("", False, [AssertionResult("contains", False, "no")], 1) for _ in range(20)])
    assert classify(no_repeats, {"pass_rate": 1.0, "sample_count": 1}, 0.15) == "flaky"
    assert classify(enough_repeats, {"pass_rate": 1.0, "sample_count": 20}, 0.15) == "regressed"


def test_baseline_outputs_report_and_sqlite_history(tmp_path: Path) -> None:
    suite = load_config(ROOT / "examples/basic/prompts.yml")
    run = run_suite(suite, cache_path=None)
    baseline_path = tmp_path / "baseline.json"
    write_baseline(baseline_path, run)
    baseline_data = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert baseline_data["cases"]["greeting-name/local-mock"]["outputs"] == ["Hello, Ada!"]
    report_path = tmp_path / "report.html"
    write_html(report_path, run)
    report = report_path.read_text(encoding="utf-8")
    assert "Cases by provider" in report
    assert "Hello, Ada!" in report
    store_run(tmp_path / "results.sqlite3", run)
    store_run(tmp_path / "results.sqlite3", run)
    import sqlite3
    with sqlite3.connect(tmp_path / "results.sqlite3") as connection:
        count = connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    assert count == 2


def test_baseline_includes_latency_and_cost_fields_when_configured(tmp_path: Path) -> None:
    source = (ROOT / "examples/basic/prompts.yml").read_text(encoding="utf-8")
    source = source.replace("response_template: \"Hello, {name}!\"", "response_template: \"Hello, {name}!\"\n    pricing:\n      input_usd_per_million: 1.0\n      output_usd_per_million: 2.0")
    suite_path = tmp_path / "priced.yml"
    suite_path.write_text(source, encoding="utf-8")
    run = run_suite(load_config(suite_path), cache_path=None)
    baseline_path = tmp_path / "baseline.json"
    write_baseline(baseline_path, run)
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    case = data["cases"]["greeting-name/local-mock"]
    assert case["p50_ms"] >= 0
    assert case["p95_ms"] >= 0
    assert case["cost_usd"] == 0
    current = run_suite(load_config(suite_path), cache_path=None, baseline_path=baseline_path)
    metrics = aggregate_providers(current)["local-mock"]
    assert metrics["cost_delta_usd"] == 0
    assert metrics["p95_delta_ms"] is not None
