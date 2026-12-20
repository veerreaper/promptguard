from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from promptguard.assertions import evaluate
from promptguard.providers import render_prompt


def measure(iterations: int) -> dict[str, object]:
    template = "Summarize {{topic}} in one sentence for {{audience}}."
    variables = {"topic": "reproducible software testing", "audience": "engineers"}
    assertions = [
        {"type": "contains", "expected": "testing"},
        {"type": "regex", "pattern": r"^.{1,200}$"},
    ]
    durations: list[float] = []
    for _ in range(iterations):
        start = time.perf_counter_ns()
        prompt = render_prompt(template, variables)
        output = "Testing checks behavior across repeatable cases."
        evaluate(output, assertions)
        durations.append((time.perf_counter_ns() - start) / 1_000_000)
        if "{{" in prompt:
            raise RuntimeError("Prompt template did not render.")
    ordered = sorted(durations)
    return {
        "schema_version": 1,
        "created_at": datetime.now(UTC).isoformat(),
        "workload": "local prompt rendering plus contains and regex assertions; no network calls",
        "iterations": iterations,
        "python": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or "not reported by operating system",
        "cpu_count": os.cpu_count(),
        "latency_ms": {
            "p50": round(statistics.median(ordered), 6),
            "p95": round(ordered[round((len(ordered) - 1) * 0.95)], 6),
            "mean": round(statistics.fmean(ordered), 6),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be positive")
    result = measure(args.iterations)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
