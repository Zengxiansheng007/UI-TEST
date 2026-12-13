from pathlib import Path
import json
import subprocess
import runpy
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ui_test_core.routing import select_exploration
from test_selected_workflow import ROOT, SKILLS, call, prepare, sha, write


def test_the_exploration_route_is_selected_for_each_round():
    assert select_exploration() == ("explore", "explore-midscene")
    assert select_exploration("chrome") == ("explore-chrome", "explore-chrome")
    assert select_exploration() == ("explore", "explore-midscene")
    assert select_exploration(entry="explore") == ("explore", "explore-midscene")
    assert select_exploration(entry="explore-chrome") == ("explore-chrome", "explore-chrome")


def test_an_explicit_child_cannot_silently_switch_executors():
    with pytest.raises(ValueError, match="E_EXPLORATION_EXECUTOR"):
        select_exploration("chrome", entry="explore")
    with pytest.raises(ValueError, match="E_EXPLORATION_EXECUTOR"):
        select_exploration("other")


@pytest.mark.parametrize("has_readback", [False, True], ids=["missing-tool", "controlled-readback"])
def test_chrome_handoff_returns_originals_and_preserves_stop(tmp_path, has_readback):
    request, _ = prepare(tmp_path)
    chrome_steps = tmp_path / "chrome.json"
    write(chrome_steps, dict(run_id="probe72", case_id="CASE-STAGES", branch_id="main", attempt_ref="1",
                            target_url="http://127.0.0.1:8442/", approval_ref=request["scope"]["approval_ref"],
                            steps=[dict(step_id="check", action="read", intent="Read the synthetic title",
                                        expected_result="Read back fixture title",
                                        verify={"visible": {"selector": "#title", "text": "fixture title"}})]))
    request["explore"] = dict(run_id="probe72", executor="chrome", steps=chrome_steps.name,
                              files={p.name: sha(p) for p in (chrome_steps, tmp_path / "source.json")})
    start = call(tmp_path, request)
    assert start["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", start
    handoff = start["exploration_handoff"]
    assert handoff["execution_method"] == "explore-chrome"
    interrupted = call(tmp_path, request)
    assert "E_WORKFLOW_EXPLORATION_EXIT_UNCONFIRMED" in interrupted["reason"]
    receipt = tmp_path / "receipt.json"
    payload = dict(run_id="probe72", plan_sha256=handoff["plan_sha256"], steps=[],
                   started_at="2026-12-09T10:00:00+00:00", ended_at="2026-12-09T10:00:01+00:00")
    if has_readback:
        binding = dict(pageId=1, targetId="controlled-tab-id", timeOrigin=1000, url="http://127.0.0.1:8442/")
        payload["binding"] = binding
        payload["steps"] = [dict(step_id="check", status="passed", action_tool="take_snapshot",
                                 locator=dict(pageId=1, uid="1_1", snapshot_excerpt="controlled fixture title"),
                                 readback=dict(binding=binding, verification_actor="playwright", status="passed",
                                               actual_result="fixture title",
                                               page_result=dict(selector="#title", actual="fixture title", status="passed")))]
    else:
        payload["reason"] = "Official Chrome DevTools MCP tool unavailable"
    write(receipt, payload)
    command = [sys.executable, "-B", str(SKILLS / "explore-chrome/scripts/publish.py"),
               "--project", str(tmp_path), "--suite", str(ROOT), "publish", str(receipt)]
    process = subprocess.run(command, capture_output=True, timeout=30)
    assert process.returncode == 0, process.stderr.decode(errors="replace")
    result = call(tmp_path, request)
    assert result["reason"] == ("E_WORKFLOW_FORMAL_MISSING" if has_readback else "E_WORKFLOW_EXPLORATION_REVIEW"), result
    delivery = result["deliveries"]["explore"]
    assert delivery["execution_method"] == "explore-chrome"
    record = json.loads(Path(delivery["stage"]).read_bytes())
    assert (record["stage_type"], record["status"]) == ("explore-chrome", "observed" if has_readback else "blocked")
    observations = json.loads(Path(delivery["observations"]).read_bytes())
    assert observations["cases"][0]["stopped_before"] == (None if has_readback else "check")
    steps = json.loads(Path(delivery["evidence"]).read_bytes())["steps"]
    html = Path(delivery["report"]).read_text(encoding="utf8")
    assert "Chrome DevTools MCP" in html
    if has_readback:
        assert steps[0]["step_id"] == "check"
        assert "chrome-devtools-mcp" in html and "playwright" in html
    else:
        assert steps == []
        assert "未执行" in html
        assert record["cases"][0]["attempts"] == []
        assert result["exploration_blockers"][0]["reason"] == payload["reason"]
    assert len(list(tmp_path.glob("report/*/*.html"))) == 1


@pytest.mark.parametrize("change", ["action", "risk", "intent", "postcondition", "verify"])
def test_same_id_cannot_change_the_authorized_chrome_step(tmp_path, change):
    request, _ = prepare(tmp_path)
    source_file = tmp_path / "source.json"
    source = json.loads(source_file.read_bytes())
    verify = {"visible": {"selector": "#title", "text": "fixture title"}}
    postcondition = json.dumps(verify)
    source["steps"][0].update(intent="Read the synthetic title", postcondition=postcondition)
    write(source_file, source)
    step = dict(step_id="check", action="read", intent="Read the synthetic title",
                expected_result=postcondition, verify=verify)
    if change == "action":
        step["action"] = "click"
    elif change == "risk":
        step["risk_level"] = "r2-ui-write-test"
    elif change == "intent":
        step["intent"] = "Read a different business value"
    elif change == "postcondition":
        step["expected_result"] = "A different approved result"
    else:
        step["verify"] = {"visible": {"selector": "#other", "text": "fixture title"}}
    chrome_steps = tmp_path / "chrome.json"
    write(chrome_steps, dict(run_id="probe72", case_id="CASE-STAGES", branch_id="main", attempt_ref="1",
                            target_url="http://127.0.0.1:8442/", approval_ref=request["scope"]["approval_ref"],
                            steps=[step]))
    request["explore"] = dict(run_id="probe72", executor="chrome", steps=chrome_steps.name,
                              files={p.name: sha(p) for p in (chrome_steps, source_file)})
    result = call(tmp_path, request)
    assert result["reason"] == "E_WORKFLOW_CHROME_STEP_SCOPE: check"
    assert "exploration_handoff" not in result
    assert not list(tmp_path.rglob("explore-claim.json"))
    assert not list(tmp_path.rglob("chrome-plan.json"))


def test_approved_select_uses_the_native_option_name_and_separate_business_value(tmp_path):
    request, _ = prepare(tmp_path)
    source_file = tmp_path / "source.json"
    source = json.loads(source_file.read_bytes())
    source["scope"]["risk_level"] = "r2-ui-write-test"
    verify = {"control": {"selector": "#range", "label": "Delivery range", "value": "local"}}
    postcondition = json.dumps(verify)
    intent = "Choose the Local delivery range"
    source["steps"].insert(0, dict(step_id="choose", action="select", required=True,
                                  risk_level="r2-ui-write-test", intent=intent, postcondition=postcondition))
    source["steps"][1].update(intent="Read back the selected range", postcondition=postcondition)
    write(source_file, source)
    steps = [dict(step_id="choose", action="fill", intent=intent, expected_result=postcondition, verify=verify,
                  target=dict(strategy="snapshot", selector="#range", role="combobox", name="Delivery range"),
                  value="Local"),
             dict(step_id="check", action="read", intent="Read back the selected range",
                  expected_result=postcondition, verify=verify)]
    chrome_steps = tmp_path / "chrome.json"
    write(chrome_steps, dict(run_id="probe72", case_id="CASE-STAGES", branch_id="main", attempt_ref="1",
                            target_url="http://127.0.0.1:8442/", approval_ref=request["scope"]["approval_ref"],
                            steps=steps))
    request["explore"] = dict(run_id="probe72", executor="chrome", steps=chrome_steps.name,
                              files={p.name: sha(p) for p in (chrome_steps, source_file)})
    result = call(tmp_path, request)
    assert result["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", result
    assert json.loads(Path(result["exploration_handoff"]["plan"]).read_bytes())["steps"] == steps


def test_legacy_packet_without_inline_click_expectation_uses_the_approved_chrome_plan(tmp_path):
    request, _ = prepare(tmp_path)
    source_file = tmp_path / "source.json"
    source = json.loads(source_file.read_bytes())
    source["steps"].insert(0, dict(step_id="open", action="click", required=True,
                                  risk_level="r0-read-only", intent="Open the fixture details"))
    write(source_file, source)
    verify = {"visible": {"selector": "#title", "text": "fixture title"}}
    steps = [dict(step_id="open", action="click", intent="Open the fixture details",
                  expected_result="Show the fixture details", verify=verify,
                  target=dict(strategy="snapshot", selector="#open", role="button", name="Open details")),
             dict(step_id="check", action="read", intent="Read the synthetic title",
                  expected_result="Read back fixture title", verify=verify)]
    chrome_steps = tmp_path / "chrome.json"
    write(chrome_steps, dict(run_id="probe72", case_id="CASE-STAGES", branch_id="main", attempt_ref="1",
                            target_url="http://127.0.0.1:8442/", approval_ref=request["scope"]["approval_ref"],
                            steps=steps))
    request["explore"] = dict(run_id="probe72", executor="chrome", steps=chrome_steps.name,
                              files={p.name: sha(p) for p in (chrome_steps, source_file)})
    result = call(tmp_path, request)
    assert result["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", result
    assert json.loads(Path(result["exploration_handoff"]["plan"]).read_bytes())["steps"] == steps



def test_native_selection_keeps_packet_action_risk_and_reserved_run(tmp_path):
    request, _ = prepare(tmp_path)
    source_file = tmp_path / "source.json"
    source = json.loads(source_file.read_bytes())
    source, missing = runpy.run_path(str(SKILLS / "plan/scripts/build_plan.py"))["build"](source)
    assert not missing
    request["plan"]["kind"] = "packet"
    step = dict(step_id="choose", action="select", risk_level="r0-read-only",
                intent="Choose under Dropdown", target={"heading": "Dropdown"}, value="Option 2",
                expected_result="Option 2 with value 2", verify={"control": {"value": "2"}})
    source["steps"] = [dict(step_id="choose", action="select", required=True, risk_level="r0-read-only",
                            intent=step["intent"], postcondition=step["expected_result"])]
    write(source_file, source)
    plan_file = tmp_path / "chrome.json"
    plan = dict(run_id="probe72", case_id="CASE-STAGES", branch_id="main", attempt_ref="1",
                target_url="http://127.0.0.1:8442/", approval_ref=request["scope"]["approval_ref"], steps=[step])

    def start():
        write(plan_file, plan)
        request["explore"] = dict(run_id="probe72", executor="chrome", steps=plan_file.name,
                                  files={p.name: sha(p) for p in (plan_file, source_file)})
        return call(tmp_path, request)

    for change in ({"intent": "Choose elsewhere"}, {"risk_level": "r2-ui-write-test"}):
        plan["steps"] = [{**step, **change}]
        assert start()["reason"] == "E_WORKFLOW_CHROME_STEP_SCOPE: choose"
    plan["steps"] = [step]
    result = start()
    assert result["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", result
    handoff = result["exploration_handoff"]
    assert json.loads(Path(handoff["plan"]).read_bytes()) == plan
    assert handoff["run_id"] == "probe72"
    assert "exploration_handoff" not in start()
    assert len(list(tmp_path.rglob("chrome-plan.json"))) == 1
