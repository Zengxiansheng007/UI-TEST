"""Offline publication checks for the same-page observation contract."""
from pathlib import Path
import runpy

import pytest


publisher = runpy.run_path(str(Path(__file__).parents[1] / "scripts/publish.py"))
frame = dict(selector="#frame", title="Task panel", url="http://127.0.0.1:8442/panel")
binding = dict(pageId=3, targetId="bound-tab", timeOrigin=42, url="http://127.0.0.1:8442/")
step = dict(step_id="query", action="click", intent="Query", expected_result="T-02",
            target=dict(strategy="snapshot", selector="#query", role="button", name="Query"),
            verify=dict(frame=frame, visible=dict(selector="#result", text="T-02", require_change=True)))
plan = dict(case_id="case", branch_id="main", attempt_ref="1", target_url=binding["url"], steps=[step])


def record(tmp_path, observed, baseline):
    target = dict(frame, timeOrigin=88)
    page = dict(selector="#result", status="passed", actual="T-02", baseline=baseline)
    row = dict(step_id="query", status="passed", action_tool="click", action_receipt_ref="click",
               locator=dict(pageId=3, uid="1_4", snapshot_excerpt="uid=1_4 button", frame=target,
                            selector="#query", snapshot_receipt_ref="snapshot"),
               readback=dict(binding=binding, verification_actor="playwright", status="passed", actual_result="T-02",
                             frame=observed, page_result=page, timing=dict(action_return_ms=8, ui_checked_ms=36)))
    return publisher["recorded_step"](step, row, binding, tmp_path, plan, require_origin=True)


def test_approved_frame_and_fresh_result_are_published_together(tmp_path):
    publisher["validate_case"](plan)
    result = record(tmp_path, dict(frame, timeOrigin=88), dict(state="visible", actual="T-01"))
    assert result["frame"] == result["locator"]["frame"]
    assert result["timing"]["ui_checked_ms"] == 36
    assert result["page_result"]["baseline"]["actual"] == "T-01"


@pytest.mark.parametrize("observed,baseline", [
    (dict(frame, timeOrigin=89), dict(state="absent")),
    (dict(frame, timeOrigin=88), None),
    (dict(frame, timeOrigin=88), dict(state="visible", actual="T-02")),
])
def test_wrong_frame_or_stale_result_cannot_pass(tmp_path, observed, baseline):
    with pytest.raises(ValueError, match="E_CHROME_STEP_VERIFICATION"):
        record(tmp_path, observed, baseline)
