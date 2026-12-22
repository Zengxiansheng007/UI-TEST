"""Only actor-confirmed inputs belong on a business step."""
import hashlib
import json

import pytest

from ui_test_core.native_inputs import chrome_data, midscene_data


def test_chrome_field_has_to_match_dispatched_argument_and_receipt():
    step = dict(action="select", target={"name": "Source"}, value="Site B", step_id="field")
    row = dict(action_tool="fill", dispatch_count=1, action_receipt_ref="r", locator={"uid":"1_2"})
    assert chrome_data(step, row) is None
    raw = json.dumps(["r", "1_2", "Site B"], separators=(",", ":")).encode()
    row["input_fingerprint"] = hashlib.sha256(raw).hexdigest()
    assert chrome_data(step, row) == {"Source":"Site B"}
    assert chrome_data(dict(step, value="planned-only"), row) is None
    for delta in ({"dispatch_count":0}, {"action_receipt_ref":"old"}, {"locator":{"uid":"1_3"}},
                  {"deviation":{"actor":"script"}}, {"dispatch_outcome":"not-dispatched"}):
        assert chrome_data(step, dict(row, **delta)) is None
    assert chrome_data(dict(step, target={"name":"password"}), row) is None
    assert chrome_data(dict(step, credential_entry=True), row) is None
    assert chrome_data(dict(step, action="click"), dict(row, action_tool="click")) == {}


@pytest.mark.parametrize("value", ["", "A**", "synthetic 输入"])
def test_midscene_uses_only_verified_call(value):
    plan = dict(operation="aiInput", target="Key", value=value, step_id="input")
    trace = dict(actor="midscene", verified=True, tool="aiInput", target="Key", input=value, action_receipt_ref="ref")
    step = dict(dispatched=True, dispatch_count=1, action_actor="midscene", action_receipt_ref="ref",
                dispatch_outcome="returned", native_actions=[trace])
    assert midscene_data(plan, step) == {"Key": value}
    for delta in ({"verified":False}, {"input":"other"}, {"action_receipt_ref":"old"},
                  {"actor":"script"}, {"target":"other"}):
        assert midscene_data(plan, dict(step,native_actions=[dict(trace, **delta)])) is None
    assert midscene_data(plan, dict(step, dispatched=False)) is None
    assert midscene_data(dict(plan, secret=True), step) is None
    assert midscene_data(dict(plan, step_id="AUTH"), step) is None
    assert midscene_data(plan, dict(step, native_actions=[trace,trace])) is None
