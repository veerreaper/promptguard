from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from promptguard.assertions import evaluate
from promptguard.config import CaseConfig, ProviderConfig, SuiteConfig
from promptguard.models import AssertionResult, CaseResult, ProviderReply, RunResult, SampleResult
from promptguard.providers import ProviderError, make_provider, render_prompt


def run_suite(
    suite: SuiteConfig,
    *,
    cache_path: Path | None = Path(".promptguard/cache.sqlite3"),
    baseline_path: Path | None = None,
) -> RunResult:
    baseline = read_baseline(baseline_path) if baseline_path else {}
    run = RunResult(suite.name, started_at=datetime.now(UTC).isoformat(), threshold=suite.regression_threshold)
    cache = Cache(cache_path) if cache_path else None
    try:
        for case in suite.cases:
            for provider_config in suite.providers:
                result = _run_case(case, provider_config, cache)
                baseline_item = baseline.get(f"{case.id}/{provider_config.id}")
                if baseline_item:
                    result.baseline_pass_rate = float(baseline_item.get("pass_rate", 0.0))
                    result.baseline_p50_ms = _optional_float(baseline_item.get("p50_ms"))
                    result.baseline_p95_ms = _optional_float(baseline_item.get("p95_ms"))
                    result.baseline_cost_usd = _optional_float(baseline_item.get("cost_usd"))
                    outputs = baseline_item.get("outputs", [])
                    if isinstance(outputs, list) and outputs and isinstance(outputs[0], str):
                        result.baseline_output = outputs[0]
                result.classification = classify(result, baseline_item, suite.regression_threshold)
                run.cases.append(result)
    finally:
        if cache:
            cache.close()
    return run


def _run_case(case: CaseConfig, config: ProviderConfig, cache: Cache | None) -> CaseResult:
    prompt = render_prompt(case.prompt, case.variables)
    provider = make_provider(config, case.variables)
    samples: list[SampleResult] = []
    cache_enabled = cache is not None and case.repeats == 1 and not any(a.get("type") in ("judge", "semantic", "plugin") for a in case.assertions)
    key = _cache_key(prompt, case, config)
    cached = cache.get(key) if cache_enabled and cache is not None else None
    if cached:
        assertions = evaluate(cached["output"], case.assertions)
        samples.append(SampleResult(cached["output"], all(a.passed for a in assertions), assertions, 0.0, cached["input_tokens"], cached["output_tokens"], 0.0, True))
        return CaseResult(case.id, config.id, config.model, samples)

    for _ in range(case.repeats):
        started = time.perf_counter()
        try:
            reply = provider.complete(prompt)
            latency_ms = (time.perf_counter() - started) * 1000
            assertions = evaluate(reply.text, case.assertions)
            cost = _cost(reply, config)
            samples.append(SampleResult(reply.text, all(item.passed for item in assertions), assertions, latency_ms, reply.input_tokens, reply.output_tokens, cost))
            if cache_enabled and cache is not None:
                cache.put(key, reply)
        except (ProviderError, ValueError) as exc:
            latency_ms = (time.perf_counter() - started) * 1000
            assertion = AssertionResult("provider_error", False, str(exc))
            samples.append(SampleResult("", False, [assertion], latency_ms))
    return CaseResult(case.id, config.id, config.model, samples)


def _cost(reply: ProviderReply, config: ProviderConfig) -> float | None:
    if config.kind == "mock":
        return 0.0
    if config.input_usd_per_million is None or config.output_usd_per_million is None:
        return None
    if reply.input_tokens is None or reply.output_tokens is None:
        return None
    return round((reply.input_tokens * config.input_usd_per_million + reply.output_tokens * config.output_usd_per_million) / 1_000_000, 8)


def _cache_key(prompt: str, case: CaseConfig, provider: ProviderConfig) -> str:
    payload = {
        "prompt": prompt,
        "variables": case.variables,
        "provider": provider.id,
        "kind": provider.kind,
        "model": provider.model,
        "temperature": provider.temperature,
        "max_tokens": provider.max_tokens,
        "response_template": provider.response_template,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def classify(case: CaseResult, baseline: dict[str, Any] | None, threshold: float) -> str:
    current = case.pass_rate
    if baseline is None:
        return "flaky" if 0 < current < 1 else "new"
    previous = float(baseline.get("pass_rate", 0.0))
    previous_count = max(1, int(baseline.get("sample_count", 1)))
    current_count = max(1, len(case.samples))
    if 0 < current < 1 or 0 < previous < 1:
        return "flaky"
    delta = current - previous
    if delta >= threshold:
        return "improved"
    if delta <= -threshold and _significant_drop(previous, previous_count, current, current_count):
        return "regressed"
    if delta < -threshold:
        return "flaky"
    return "unchanged"


def _significant_drop(previous: float, previous_n: int, current: float, current_n: int) -> bool:
    previous_successes = round(previous * previous_n)
    current_successes = round(current * current_n)
    pooled = (previous_successes + current_successes) / (previous_n + current_n)
    if pooled in (0.0, 1.0):
        return previous != current and previous_n + current_n >= 10
    standard_error = math.sqrt(pooled * (1 - pooled) * (1 / previous_n + 1 / current_n))
    if standard_error == 0:
        return False
    z_score = abs(previous - current) / standard_error
    two_sided_p = math.erfc(z_score / math.sqrt(2))
    return two_sided_p < 0.05


def read_baseline(path: Path) -> dict[str, dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") != "promptguard-baseline-v1" or not isinstance(data.get("cases"), dict):
        raise ValueError(f"Invalid PromptGuard baseline file: {path}")
    cases = data["cases"]
    if not isinstance(cases, dict):
        raise TypeError(f"Invalid PromptGuard baseline cases map: {path}")
    return cast(dict[str, dict[str, Any]], cases)


def write_baseline(path: Path, run: RunResult) -> None:
    payload = {
        "format": "promptguard-baseline-v1",
        "suite": run.name,
        "created_at": run.started_at,
        "cases": {
            f"{case.case_id}/{case.provider_id}": {
                "pass_rate": case.pass_rate,
                "sample_count": len(case.samples),
                "p50_ms": case.p50_ms,
                "p95_ms": case.p95_ms,
                "cost_usd": case.total_cost_usd,
                "outputs": [sample.output for sample in case.samples[:3]],
            }
            for case in run.cases
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def store_run(path: Path, run: RunResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, suite TEXT NOT NULL, failed INTEGER NOT NULL, payload TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO runs (started_at, suite, failed, payload) VALUES (?, ?, ?, ?)",
            (run.started_at, run.name, int(run.failed), json.dumps(run.to_dict(), ensure_ascii=False)),
        )


def aggregate_providers(run: RunResult) -> dict[str, dict[str, float | int | None]]:
    provider_ids = sorted({case.provider_id for case in run.cases})
    summary: dict[str, dict[str, float | int | None]] = {}
    for provider_id in provider_ids:
        cases = [case for case in run.cases if case.provider_id == provider_id]
        latencies = [sample.latency_ms for case in cases for sample in case.samples if not sample.cached]
        costs = [sample.cost_usd for case in cases for sample in case.samples if sample.cost_usd is not None and not sample.cached]
        baseline_costs = [case.baseline_cost_usd for case in cases]
        total_samples = sum(len(case.samples) for case in cases)
        passed = sum(sum(sample.passed for sample in case.samples) for case in cases)
        baseline_latency_cases = [case.baseline_p95_ms for case in cases if case.baseline_p95_ms is not None and any(not sample.cached for sample in case.samples)]
        current_p95 = _percentile(latencies, 0.95)
        current_cost = round(sum(costs), 8) if costs else None
        summary[provider_id] = {
            "cases": len(cases),
            "pass_rate": passed / total_samples if total_samples else 0,
            "p50_ms": _percentile(latencies, 0.50),
            "p95_ms": current_p95,
            "p95_delta_ms": round(current_p95 - statistics.fmean(baseline_latency_cases), 3) if baseline_latency_cases and latencies else None,
            "latency_variance_ms2": round(statistics.pvariance(latencies), 3) if latencies else 0.0,
            "cost_usd": current_cost,
            "cost_delta_usd": round(current_cost - sum(value for value in baseline_costs if value is not None), 8) if current_cost is not None and all(value is not None for value in baseline_costs) and baseline_costs else None,
            "cached_samples": sum(sample.cached for case in cases for sample in case.samples),
        }
    return summary


def _optional_float(value: object) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


class Cache:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.execute("CREATE TABLE IF NOT EXISTS response_cache (key TEXT PRIMARY KEY, output TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER)")
        self.connection.commit()

    def get(self, key: str) -> dict[str, Any] | None:
        row = self.connection.execute("SELECT output, input_tokens, output_tokens FROM response_cache WHERE key = ?", (key,)).fetchone()
        if row is None:
            return None
        return {"output": row[0], "input_tokens": row[1], "output_tokens": row[2]}

    def put(self, key: str, reply: ProviderReply) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT OR REPLACE INTO response_cache (key, output, input_tokens, output_tokens) VALUES (?, ?, ?, ?)",
                (key, reply.text, reply.input_tokens, reply.output_tokens),
            )

    def close(self) -> None:
        self.connection.close()


def _percentile(values: list[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return round(ordered[max(0, min(len(ordered) - 1, round((len(ordered) - 1) * quantile)))], 3)
