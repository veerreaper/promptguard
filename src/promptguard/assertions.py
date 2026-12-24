from __future__ import annotations

import json
import re
from typing import Any

from promptguard.models import AssertionResult


class AssertionConfigError(ValueError):
    """Raised when an assertion is malformed or uses an unsupported rule."""


def evaluate(output: str, assertions: list[dict[str, Any]]) -> list[AssertionResult]:
    results: list[AssertionResult] = []
    for index, assertion in enumerate(assertions):
        kind = assertion.get("type")
        if not isinstance(kind, str):
            raise AssertionConfigError(f"assertions[{index}].type must be a string.")
        if kind == "exact":
            expected = _text(assertion, "expected", index)
            passed = output == expected
            detail = "Output matches exactly." if passed else _diff_summary(expected, output)
        elif kind == "contains":
            expected = _text(assertion, "expected", index)
            passed = expected in output
            detail = f"Output {'contains' if passed else 'does not contain'} {expected!r}."
        elif kind == "regex":
            pattern = _text(assertion, "pattern", index)
            try:
                matched = re.search(pattern, output, re.MULTILINE) is not None
            except re.error as exc:
                raise AssertionConfigError(f"assertions[{index}] has an invalid regex: {exc}") from exc
            passed = matched
            detail = f"Pattern {'matched' if passed else 'did not match'}: {pattern!r}."
        elif kind == "json_schema":
            schema = assertion.get("schema")
            if not isinstance(schema, dict):
                raise AssertionConfigError(f"assertions[{index}].schema must be a mapping.")
            try:
                value = json.loads(output)
            except json.JSONDecodeError as exc:
                passed, detail = False, f"Output is not valid JSON (line {exc.lineno}, column {exc.colno})."
            else:
                errors = _validate_schema(value, schema, "$", index)
                passed = not errors
                detail = "JSON matches the supported schema." if passed else "; ".join(errors[:4])
        elif kind in ("plugin", "semantic", "judge"):
            from promptguard.extended import extended
            results.append(extended(output, assertion))
            continue
        elif kind == "rubric":
            result = _rubric(output, assertion, index)
            results.append(result)
            continue
        else:
            raise AssertionConfigError(f"Unsupported assertion type '{kind}'.")
        results.append(AssertionResult(kind, passed, detail))
    return results


def _rubric(output: str, assertion: dict[str, Any], index: int) -> AssertionResult:
    criteria = assertion.get("criteria")
    threshold = assertion.get("min_score", 1.0)
    if not isinstance(criteria, list) or not criteria:
        raise AssertionConfigError(f"assertions[{index}].criteria must be a non-empty list.")
    if not isinstance(threshold, (float, int)) or not 0 <= threshold <= 1:
        raise AssertionConfigError(f"assertions[{index}].min_score must be between 0 and 1.")
    weights: list[float] = []
    earned = 0.0
    notes: list[str] = []
    for criterion_index, criterion in enumerate(criteria):
        if not isinstance(criterion, dict):
            raise AssertionConfigError(f"assertions[{index}].criteria[{criterion_index}] must be a mapping.")
        weight = criterion.get("weight", 1.0)
        if not isinstance(weight, (float, int)) or weight <= 0:
            raise AssertionConfigError("Rubric weights must be positive numbers.")
        if "contains" in criterion:
            matched = str(criterion["contains"]) in output
            label = f"contains {criterion['contains']!r}"
        elif "regex" in criterion:
            pattern = str(criterion["regex"])
            try:
                matched = re.search(pattern, output, re.MULTILINE) is not None
            except re.error as exc:
                raise AssertionConfigError(f"Rubric criterion has an invalid regex: {exc}") from exc
            label = f"matches {pattern!r}"
        else:
            raise AssertionConfigError("Each rubric criterion needs 'contains' or 'regex'.")
        weights.append(float(weight))
        if matched:
            earned += float(weight)
        notes.append(f"{label}: {'yes' if matched else 'no'}")
    score = earned / sum(weights)
    passed = score >= threshold
    return AssertionResult("rubric", passed, f"Score {score:.2f} (required {threshold:.2f}); " + ", ".join(notes))


def _validate_schema(value: Any, schema: dict[str, Any], path: str, assertion_index: int) -> list[str]:
    supported = {"type", "enum", "properties", "required", "additionalProperties", "items", "minLength", "maxLength", "minimum", "maximum", "pattern"}
    unknown = set(schema) - supported
    if unknown:
        names = ", ".join(sorted(unknown))
        raise AssertionConfigError(f"assertions[{assertion_index}] uses unsupported schema keywords: {names}.")
    errors: list[str] = []
    expected_type = schema.get("type")
    types = {
        "object": lambda item: isinstance(item, dict),
        "array": lambda item: isinstance(item, list),
        "string": lambda item: isinstance(item, str),
        "number": lambda item: isinstance(item, (int, float)) and not isinstance(item, bool),
        "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
        "boolean": lambda item: isinstance(item, bool),
        "null": lambda item: item is None,
    }
    if expected_type is not None:
        if expected_type not in types:
            raise AssertionConfigError(f"Unsupported JSON schema type '{expected_type}'.")
        if not types[expected_type](value):
            return [f"{path} must be {expected_type}."]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path} is not one of the allowed values.")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        if not isinstance(properties, dict) or not isinstance(required, list):
            raise AssertionConfigError("JSON schema properties must be a mapping and required a list.")
        for name in required:
            if name not in value:
                errors.append(f"{path}.{name} is required.")
        for name, child_schema in properties.items():
            if name in value:
                if not isinstance(child_schema, dict):
                    raise AssertionConfigError(f"Schema for {path}.{name} must be a mapping.")
                errors.extend(_validate_schema(value[name], child_schema, f"{path}.{name}", assertion_index))
        if schema.get("additionalProperties") is False and isinstance(properties, dict):
            for name in value.keys() - properties.keys():
                errors.append(f"{path}.{name} is not allowed.")
    if isinstance(value, list) and "items" in schema:
        item_schema = schema["items"]
        if not isinstance(item_schema, dict):
            raise AssertionConfigError("JSON schema 'items' must be a mapping.")
        for item_index, item in enumerate(value):
            errors.extend(_validate_schema(item, item_schema, f"{path}[{item_index}]", assertion_index))
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path} is shorter than minLength.")
        if len(value) > schema.get("maxLength", float("inf")):
            errors.append(f"{path} is longer than maxLength.")
        if "pattern" in schema and re.search(str(schema["pattern"]), value) is None:
            errors.append(f"{path} does not match pattern.")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value < schema.get("minimum", float("-inf")):
            errors.append(f"{path} is below minimum.")
        if value > schema.get("maximum", float("inf")):
            errors.append(f"{path} is above maximum.")
    return errors


def _text(assertion: dict[str, Any], key: str, index: int) -> str:
    value = assertion.get(key)
    if not isinstance(value, str):
        raise AssertionConfigError(f"assertions[{index}].{key} must be a string.")
    return value


def _diff_summary(expected: str, actual: str) -> str:
    if expected == actual:
        return "Output matches exactly."
    common = 0
    for left, right in zip(expected, actual):
        if left != right:
            break
        common += 1
    start = max(0, common - 16)
    expected_part = expected[start : start + 48].replace("\n", " ")
    actual_part = actual[start : start + 48].replace("\n", " ")
    return f"First difference near character {common}: expected {expected_part!r}, got {actual_part!r}."
