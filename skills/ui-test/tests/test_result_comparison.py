"""Regression checks for typed, evidence-backed native comparisons."""
from copy import deepcopy
import hashlib
import json

import pytest

from ui_test_core.case_results import original_requirements, validate_results
from ui_test_core.native_results import qualified_ids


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


@pytest.mark.parametrize("field", ["expected", "source", "wait", "row"])
def test_approved_nested_value_cannot_be_replaced_by_number(field):
    spec = dict(id="field", expected="ok")
    spec[field] = [{"id": True}]
    original = dict(step_id="s", operation="read", action="Read", expected_result="ok", result_checks=[spec])
    source = dict(case_id="C", source="test.md", version="1.3", steps=[original])
    generated = deepcopy(original)
    plan = dict(case_id="C", original_case=source, steps=[generated])
    assert original_requirements(plan)
    generated["result_checks"][0][field][0]["id"] = 1
    with pytest.raises(ValueError, match="changed " + field):
        original_requirements(plan)


@pytest.mark.parametrize("field", ["expected", "source", "wait"])
def test_receipt_keeps_typed_criteria(field):
    spec = dict(id="field", expected={"n": [0]}, source={"n": [0]}, wait={"n": [0]})
    plan = dict(step_id="read", result_checks=[spec])
    row = dict(result_id="field", expected=spec["expected"], actual=spec["expected"],
               source=spec["source"], wait=spec["wait"], status="passed", evidence="ref")
    validate_results(plan, dict(status="passed", results=[row]))
    row[field] = {"n": [False]}
    with pytest.raises(ValueError, match="E_CASE_RESULT"):
        validate_results(plan, dict(status="passed", results=[row]))


@pytest.mark.parametrize("field", ["value", "object_id", "row", "assertion", "expected", "wait", "plan"])
def test_native_recheck_requires_typed_identity_and_fact(tmp_path, field):
    nested = {"n": [1]}
    different = {"n": [True]}
    spec = dict(id="field", expected=nested, row=nested, area="List", target="State", wait=nested)
    req = dict(step_id="s", result_checks=[spec])
    plan = deepcopy(req)
    proof = dict(tool="take_snapshot", execution_ref="r", passed=True, details=nested)
    fact = dict(id="field", case_id="c", branch_id="b", step_id="s", attempt_id="a", run_id="run",
                object_id=nested, verification_actor="codex", strategy="explore-chrome",
                ready=True, controls=1, area="List", row=nested, label="State", value=nested, assertion=proof)
    result = dict(result_id="field", verification_actor="codex", ownership="label", status="passed",
                  assertion=proof, expected=nested, actual=nested, wait=nested)
    step = dict(step_id="s", verification_actor="codex", object_id=nested, results=[result])
    case = dict(case_id="c", branch_id="b", attempt_ref="a", run_id="run", planned_steps=[plan])

    def verified():
        raw = json.dumps([fact]).encode()
        (tmp_path / "raw.json").write_bytes(raw)
        result["evidence"] = dict(file="raw.json", sha256=hashlib.sha256(raw).hexdigest(), pointer="/0/value")
        return qualified_ids("explore-chrome", case, step, req, tmp_path)

    assert verified() == {"field"}
    if field == "assertion":
        fact[field] = dict(proof, details=different)
    elif field in ("expected", "wait"):
        result[field] = different
    elif field == "plan":
        plan["result_checks"][0]["expected"] = different
    else:
        fact[field] = different
    assert not verified()


@pytest.mark.parametrize("actor", ["midscene", "codex"])
@pytest.mark.parametrize("kind", ["technical", "diagnostic"])
@pytest.mark.parametrize("status", ["mismatch", "not-ready", "unreadable", "not-run"])
def test_only_explicit_native_auxiliary_gaps_can_coexist_with_pass(actor, kind, status):
    spec = dict(id="field", expected="ok", kind=kind)
    plan = dict(step_id="read", verify={"native": True}, result_checks=[spec])
    row = dict(result_id="field", expected="ok", status=status)
    if status == "mismatch":
        row.update(actual="no", evidence="ref")
    observation = dict(status="passed", verification_actor=actor, results=[row])
    validate_results(plan, observation)
    for other_plan, other_step in (
            (dict(plan, verify={}), observation),
            (dict(plan, verify={"native": 1}), observation),
            (plan, dict(status="passed", results=[row])),
            (plan, dict(observation, verification_actor="playwright")),
            (dict(plan, result_checks=[dict(id="field", expected="ok")]), observation),
            (dict(plan, result_checks=[dict(spec, kind="business")]), observation),
            (plan, dict(observation, results=[dict(row, actual="ok")])),
            (plan, dict(observation, results=[dict(row, status="mismatch", actual="no", evidence=None)]))):
        with pytest.raises(ValueError, match="E_CASE_RESULT"):
            validate_results(other_plan, other_step)
