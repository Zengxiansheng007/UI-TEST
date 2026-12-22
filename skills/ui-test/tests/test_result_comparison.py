"""Regression checks for typed, evidence-backed native comparisons."""
import pytest
from ui_test_core.case_results import validate_results


@pytest.mark.parametrize("op, actual, expected, verdict", [
    ("contains", "记录甲", "甲", "passed"),
    ("contains", [[1]], [1], "passed"),
    ("contains", {}, [], "mismatch"),
    ("at-most", [10], [2], "mismatch"),
    ("at-least", 2.5, 2, "mismatch"),
    ("equal", True, 1, "mismatch"),
    ("equal", {"id": True}, {"id": 1}, None),
    ("contains", [[True]], [1], None),
    ("at-least", [True], [1], None),
    ("at-most", {"id": "x"}, {"id": "y"}, None),
    ("contains", 3, 3, None),
])
def test_comparison(op, actual, expected, verdict):
    plan = dict(step_id="read", result_checks=[dict(id="field", expected=expected, compare=op)])
    for claim in ("passed", "mismatch"):
        result = dict(result_id="field", expected=expected, actual=actual, status=claim, evidence="ref")
        observation = dict(status="observed", results=[result])
        if verdict == claim:
            validate_results(plan, observation)
        else:
            with pytest.raises(ValueError, match="E_CASE_RESULT"):
                validate_results(plan, observation)
