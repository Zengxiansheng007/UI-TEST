"""The approval, generated plan and observed control must identify the same subject."""
import pytest

from ui_test_core.case_results import original_requirements
from ui_test_core.native_results import _owns


@pytest.mark.parametrize("field,want,other", [
    ("row", ["T2"], ["T1"]), ("dialog", "Edit", "Review"), ("role", "textbox", "button"),
    ("attribute", "checked", "text"), ("require_change", True, False), ("write_level", "sent", "delivered"),
    ("area", "Current", "Old"), ("target", "State", "Payment")])
def test_plan_cannot_move_a_check_or_lose_its_identity(field, want, other):
    spec = dict(id="status", expected="done", area="Current", target="State")
    spec[field] = want
    original = dict(step_id="s", operation="read", action="Read", expected_result="done", result_checks=[spec])
    source = dict(case_id="C", source="test.md", version="1.3", steps=[original])
    def validate(check):
        return original_requirements(dict(case_id="C", original_case=source,
                                         steps=[dict(step_id="s", action="read",result_checks=[check])]))
    assert validate(dict(spec))
    with pytest.raises(ValueError):
        validate(dict(spec, **{field: other}))
    with pytest.raises(ValueError):
        validate({k:v for k,v in spec.items() if k!=field})


def test_a_matching_value_from_the_wrong_row_or_dialog_is_not_an_observation():
    spec = dict(target="State", area="List", row=["T2"], dialog="Details", role="textbox")
    fact = dict(ready=True, controls=1, area="List", label="State", row=["T2"], dialog="Details",
                role="textbox", value="done")
    assert _owns(fact, spec, "label")
    for field,other in [("row", ["T1"]), ("dialog", "Summary"), ("role", "status")]:
        assert not _owns(dict(fact, **{field:other}), spec, "label")
        assert not _owns({k:v for k,v in fact.items() if k!=field}, spec, "label")
