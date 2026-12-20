from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ProviderReply:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    usage_measured: bool = True


@dataclass(frozen=True)
class AssertionResult:
    kind: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class SampleResult:
    output: str
    passed: bool
    assertions: list[AssertionResult]
    latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    cached: bool = False


@dataclass
class CaseResult:
    case_id: str
    provider_id: str
    model: str
    samples: list[SampleResult]
    baseline_pass_rate: float | None = None
    baseline_p50_ms: float | None = None
    baseline_p95_ms: float | None = None
    baseline_cost_usd: float | None = None
    baseline_output: str | None = None
    classification: str = "new"

    @property
    def pass_rate(self) -> float:
        return sum(sample.passed for sample in self.samples) / len(self.samples) if self.samples else 0.0

    @property
    def passed(self) -> bool:
        return self.pass_rate == 1.0

    @property
    def p50_ms(self) -> float:
        return percentile([sample.latency_ms for sample in self.samples if not sample.cached], 0.50)

    @property
    def p95_ms(self) -> float:
        return percentile([sample.latency_ms for sample in self.samples if not sample.cached], 0.95)

    @property
    def total_cost_usd(self) -> float | None:
        costs = [sample.cost_usd for sample in self.samples if not sample.cached]
        return sum(cost for cost in costs if cost is not None) if all(cost is not None for cost in costs) else None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.update(
            pass_rate=self.pass_rate,
            passed=self.passed,
            p50_ms=self.p50_ms,
            p95_ms=self.p95_ms,
            total_cost_usd=self.total_cost_usd,
        )
        return data


@dataclass
class RunResult:
    name: str
    cases: list[CaseResult] = field(default_factory=list)
    started_at: str = ""
    threshold: float = 0.15

    @property
    def failed(self) -> bool:
        return any(case.classification == "regressed" or (case.baseline_pass_rate is None and not case.passed) for case in self.cases)

    @property
    def pass_rate(self) -> float:
        return sum(case.pass_rate for case in self.cases) / len(self.cases) if self.cases else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "started_at": self.started_at,
            "threshold": self.threshold,
            "failed": self.failed,
            "pass_rate": self.pass_rate,
            "cases": [case.to_dict() for case in self.cases],
        }


def percentile(values: list[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round((len(ordered) - 1) * quantile)))
    return round(ordered[index], 3)
