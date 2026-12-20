from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """Raised when a prompt test file is invalid."""


@dataclass(frozen=True)
class ProviderConfig:
    id: str
    kind: str
    model: str
    temperature: float = 0.0
    max_tokens: int = 512
    response_template: str = ""
    api_key_env: str = ""
    input_usd_per_million: float | None = None
    output_usd_per_million: float | None = None


@dataclass(frozen=True)
class CaseConfig:
    id: str
    prompt: str
    variables: dict[str, Any]
    assertions: list[dict[str, Any]]
    repeats: int = 1


@dataclass(frozen=True)
class SuiteConfig:
    name: str
    providers: list[ProviderConfig]
    cases: list[CaseConfig]
    regression_threshold: float = 0.15


def load_config(path: Path) -> SuiteConfig:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"Could not read suite file: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("Suite root must be a YAML mapping.")
    if raw.get("version") != 1:
        raise ConfigError("Suite 'version' must be 1.")
    name = _string(raw.get("name"), "name")
    raw_providers = raw.get("providers")
    raw_cases = raw.get("cases")
    if not isinstance(raw_providers, list) or not raw_providers:
        raise ConfigError("'providers' must be a non-empty list.")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ConfigError("'cases' must be a non-empty list.")
    providers = [_provider(item, index) for index, item in enumerate(raw_providers)]
    cases = [_case(item, index) for index, item in enumerate(raw_cases)]
    _unique([provider.id for provider in providers], "provider id")
    _unique([case.id for case in cases], "case id")
    threshold = raw.get("regression_threshold", 0.15)
    if not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ConfigError("'regression_threshold' must be between 0 and 1.")
    return SuiteConfig(name, providers, cases, float(threshold))


def _provider(value: Any, index: int) -> ProviderConfig:
    if not isinstance(value, dict):
        raise ConfigError(f"providers[{index}] must be a mapping.")
    provider_id = _string(value.get("id"), f"providers[{index}].id")
    kind = _string(value.get("kind"), f"provider '{provider_id}'.kind")
    if kind not in {"mock", "openai", "anthropic"}:
        raise ConfigError(f"Provider '{provider_id}' has unsupported kind '{kind}'.")
    model = _string(value.get("model", "mock-v1" if kind == "mock" else ""), f"provider '{provider_id}'.model")
    temperature = value.get("temperature", 0.0)
    max_tokens = value.get("max_tokens", 512)
    if not isinstance(temperature, (int, float)) or not 0 <= temperature <= 2:
        raise ConfigError(f"Provider '{provider_id}'.temperature must be between 0 and 2.")
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens < 1:
        raise ConfigError(f"Provider '{provider_id}'.max_tokens must be a positive integer.")
    pricing = value.get("pricing", {})
    if not isinstance(pricing, dict):
        raise ConfigError(f"Provider '{provider_id}'.pricing must be a mapping.")
    input_price = _price(pricing.get("input_usd_per_million"), provider_id)
    output_price = _price(pricing.get("output_usd_per_million"), provider_id)
    if (input_price is None) != (output_price is None):
        raise ConfigError(f"Provider '{provider_id}' must provide both input and output prices.")
    return ProviderConfig(
        id=provider_id,
        kind=kind,
        model=model,
        temperature=float(temperature),
        max_tokens=max_tokens,
        response_template=str(value.get("response_template", "")),
        api_key_env=str(value.get("api_key_env", "")),
        input_usd_per_million=input_price,
        output_usd_per_million=output_price,
    )


def _case(value: Any, index: int) -> CaseConfig:
    if not isinstance(value, dict):
        raise ConfigError(f"cases[{index}] must be a mapping.")
    case_id = _string(value.get("id"), f"cases[{index}].id")
    prompt = _string(value.get("prompt"), f"case '{case_id}'.prompt")
    variables = value.get("variables", {})
    assertions = value.get("assertions")
    repeats = value.get("repeats", 1)
    if not isinstance(variables, dict):
        raise ConfigError(f"Case '{case_id}'.variables must be a mapping.")
    if not isinstance(assertions, list) or not assertions:
        raise ConfigError(f"Case '{case_id}' needs at least one assertion.")
    if not isinstance(repeats, int) or isinstance(repeats, bool) or not 1 <= repeats <= 100:
        raise ConfigError(f"Case '{case_id}'.repeats must be an integer from 1 to 100.")
    if any(not isinstance(assertion, dict) for assertion in assertions):
        raise ConfigError(f"Every assertion in case '{case_id}' must be a mapping.")
    return CaseConfig(case_id, prompt, variables, assertions, repeats)


def _price(value: Any, provider_id: str) -> float | None:
    if value is None:
        return None
    if not isinstance(value, (int, float)) or value < 0:
        raise ConfigError(f"Provider '{provider_id}' prices must be non-negative numbers.")
    return float(value)


def _string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"'{field}' must be a non-empty string.")
    return value.strip()


def _unique(values: list[str], label: str) -> None:
    if len(set(values)) != len(values):
        raise ConfigError(f"Every {label} must be unique.")
