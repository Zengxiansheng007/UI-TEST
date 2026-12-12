import runpy
from pathlib import Path

import pytest

publisher = runpy.run_path(str(Path(__file__).parents[1] / "scripts/publish.py"))


def action():
    return dict(step_id="send", intent="Send this invoice", action="click", expected_result="Accepted",
                target=dict(strategy="row", role="button", name="Send", source="New invoice", scope="Approved",
                            fields=[dict(column="No.", optional=True), dict(column="Title"),
                                    dict(column="State", expected="Approved")]),
                verify={"visible": {"selector": "output", "text": "Accepted"}})


def test_preparation_requires_a_single_action_and_sufficient_object_identity():
    step = action()
    case = dict(target_url="http://127.0.0.1:8222/", steps=[step],
                case_id="row", branch_id="main", attempt_ref="1")
    publisher["validate_case"](case)
    for patch in (dict(max_actions=2), dict(action="read"),
                  dict(target={**step["target"], "selector": "button"}),
                  dict(target={**step["target"], "fields": [dict(column="State", expected="Approved")]})):
        with pytest.raises(ValueError, match="E_CHROME_PLAN_TARGET_SCOPE"):
            publisher["validate_case"]({**case, "steps": [{**step, **patch}]})


def test_publish_preserves_rejection_and_refuses_an_unrelated_locator(tmp_path):
    step = action()
    evidence = dict(target=step["target"], attempts=[{"reason": "ambiguous"}])
    row = dict(status="blocked", target_evidence=evidence, reason="ambiguous", image_missing_reason="No permission")
    record = publisher["recorded_step"]
    result = record(step, row, {}, tmp_path, {}, require_origin=True)
    assert result["target_evidence"] == evidence
    assert result["action_count"] == 0
    row.update(action_tool="click", locator=dict(strategy="row", pageId=1, uid="1_5", snapshot_excerpt="Send"))
    with pytest.raises(ValueError, match="E_CHROME_STEP_TARGET"):
        record(step, row, {"pageId": 1}, tmp_path, {}, require_origin=True)
