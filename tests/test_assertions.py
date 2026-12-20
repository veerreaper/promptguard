import pytest

from promptguard.assertions import AssertionConfigError, evaluate


def test_exact_contains_and_regex_assertions() -> None:
    results = evaluate("Hello, Ada!", [
        {"type": "exact", "expected": "Hello, Ada!"},
        {"type": "contains", "expected": "Ada"},
        {"type": "regex", "pattern": r"^Hello, [A-Z][a-z]+!$"},
    ])
    assert all(result.passed for result in results)


def test_exact_assertion_reports_first_difference_without_dumping_whole_output() -> None:
    result = evaluate("Hello, Eve!", [{"type": "exact", "expected": "Hello, Ada!"}])[0]
    assert not result.passed
    assert "First difference near character" in result.detail


def test_json_schema_checks_nested_required_types_and_enum() -> None:
    result = evaluate(
        '{"kind":"note","score":2,"tags":["safe"]}',
        [{"type": "json_schema", "schema": {"type": "object", "required": ["kind", "score"], "properties": {
            "kind": {"type": "string", "enum": ["note", "task"]},
            "score": {"type": "integer", "minimum": 0, "maximum": 3},
            "tags": {"type": "array", "items": {"type": "string"}},
        }}}],
    )[0]
    assert result.passed


def test_json_schema_rejects_invalid_shape_and_unsupported_keyword() -> None:
    bad_shape = evaluate('{"score":"high"}', [{"type": "json_schema", "schema": {"type": "object", "properties": {"score": {"type": "integer"}}}}])[0]
    assert not bad_shape.passed
    with pytest.raises(AssertionConfigError, match="unsupported schema keywords"):
        evaluate("{}", [{"type": "json_schema", "schema": {"type": "object", "minimumProperties": 1}}])


def test_rubric_uses_weighted_static_criteria() -> None:
    result = evaluate("Helpful and clear.", [{"type": "rubric", "min_score": 0.75, "criteria": [
        {"contains": "Helpful", "weight": 2}, {"regex": r"clear", "weight": 1}, {"contains": "concise"},
    ]}])[0]
    assert result.passed
    assert "0.75" in result.detail


def test_invalid_regex_is_a_configuration_error() -> None:
    with pytest.raises(AssertionConfigError, match="invalid regex"):
        evaluate("hello", [{"type": "regex", "pattern": "["}])
