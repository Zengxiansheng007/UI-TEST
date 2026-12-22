"""The same native assertion crosses the interactive boundary without a second browser read."""
import pytest
from ui_test_core.interactive_projection import checks
from ui_test_core.interactive_flow import authorized
from test_interactive import example


def plan_data(tmp_path, executor):
    plan, packets, scope = example(tmp_path, executor)
    case = plan["cases"][0]
    originals = []
    for s in case["steps"]:
        s["operation"] = ("aiTap" if executor=="midscene" else "click") if s["actions"] else "read"
        s["result_checks"] = [dict(id="seen", area="Result", target="Qty", expected=0)]
        originals.append(dict(step_id=s["step_id"], action=s["intent"], operation=s["operation"],
                              expected_result=s["expected_result"], result_checks=[s["result_checks"][0].copy()]))
    case["original_case"] = dict(version="1.3", source="approved.md", case_id=case["case_id"], steps=originals)
    return plan, packets, scope


@pytest.mark.parametrize("executor", ["chrome","midscene"])
def test_interactive_native_cannot_drop_bindings(tmp_path, executor):
    plan, packets, scope = plan_data(tmp_path, executor)
    authorized(plan,packets,scope,executor,plan["run_id"])
    plan["cases"][0]["steps"][0]["result_checks"][0]["expected"]=1
    with pytest.raises(ValueError):
        authorized(plan,packets,scope,executor,plan["run_id"])


def issued(actor):
    step = dict(actions=[],checks=["seen"],step_id="S",operation="read",
                result_checks=[dict(id="seen", target="Qty", area="Result", expected=0)])
    check = dict(actor=actor,phase="after",at="2026-12-01T00:00:01.000Z",id="seen",
                 kind="native",label="Qty",expected=0,actual=0,passed=True,private=False)
    result = dict(verification_actor=actor,result_id="seen",expected=0,actual=0,status="passed")
    row = dict(actions=[],write=None,checks=[check],stop=None,step_id="S",
               stage="explore-chrome" if actor=="codex" else "midscene",
               signals=dict(started_at="2026-12-01T00:00:00.000Z",ended_at="2026-12-01T00:00:03.000Z"),
               native_readback=dict(verification_actor=actor, results=[result],action_receipt_ref=None))
    return row,step


@pytest.mark.parametrize("actor",["midscene","codex"])
def test_check_origin_timing_and_result_link(actor):
    row, step = issued(actor)
    assert checks(row,step)[0] is False
    for change in [dict(actual=False),dict(actor="script"),dict(at="2026-11-01T00:00:00.000Z"),
                   dict(id="other"),dict(passed=False),dict(expected=1)]:
        sample, step = issued(actor)
        sample["checks"][0].update(change)
        with pytest.raises(ValueError):
            checks(sample,step)
    row["native_readback"]["results"][0]["actual"] = 1
    with pytest.raises(ValueError):
        checks(row,step)
