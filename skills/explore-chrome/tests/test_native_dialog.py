"""Approved plan and immutable receipt checks at the public publisher boundary."""
import copy
from pathlib import Path
import runpy

import pytest

chrome = runpy.run_path(str(Path(__file__).parents[1] / "scripts/publish.py"))
binding = dict(pageId=5, targetId="tab", timeOrigin=1, url="http://127.0.0.1:8073/review")
step = dict(step_id="inspect", action="click", intent="Review T-02", max_actions=1,
            target=dict(strategy="snapshot", selector="#go", role="button", name="Review T-02"),
            verify=dict(visible=dict(selector="#result", text="T-02 done", before_text="T-02 ready", require_change=True)),
            expected_result="T-02 done", native_dialog=dict(type="confirm", choice="observe", message="Review T-02", object="T-02"))
plan = dict(case_id="case", run_id="run", approval_ref="trial", branch_id="B", attempt_ref="1",
            target_url=binding["url"], steps=[step])
event = dict(type="confirm", matched=True, frame_id="frame", binding=binding, trigger=dict(
    step_id="inspect", sequence=1, tool="click", receipt="ref"), handler=None, count=0,
    opened_at="2026-12-13T00:01:00.000Z", image_missing_reason="browser chrome")
row = dict(step_id="inspect", status="blocked", reason="confirmation not approved", action_tool="click",
           action_receipt_ref="ref", locator=dict(strategy="snapshot", selector="#go", uid="1", pageId=5,
           snapshot_excerpt="uid=1 button", snapshot_receipt_ref="snap"), image_missing_reason="browser chrome",
           native_dialog=event, dialog_claim="0"*64)


def test_authorization_cannot_be_laundered_through_the_dialog_plan():
    chrome["validate_case"](plan)
    for change in (dict(choice="other"), dict(message="T-99"), dict(object="T-99"), dict(prompt_text="T-02")):
        modified = copy.deepcopy(plan)
        modified["steps"][0]["native_dialog"].update(change)
        with pytest.raises(ValueError, match="E_CHROME_NATIVE_DIALOG"):
            chrome["validate_case"](modified)


def test_publish_rejects_unapproved_mcp_and_unrelated_trigger(tmp_path):
    def record(current):
        return chrome["recorded_step"](step, current, binding, tmp_path, plan, require_origin=True)

    assert record(row)["native_dialog"] == event
    for patch in (dict(count=1, choice="accept", handler="chrome-devtools-mcp", receipt="other"),
                  dict(trigger={**event["trigger"], "receipt": "other"}),
                  dict(binding={**binding, "pageId": 7}), dict(handler="playwright"),
                  dict(closed_at="2026-12-13T00:00:00.000Z", result="dismiss")):
        with pytest.raises(ValueError, match="E_CHROME_NATIVE_DIALOG"):
            record({**row, "native_dialog": {**event, **patch}})
