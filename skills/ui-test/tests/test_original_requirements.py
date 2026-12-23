"""Approved case facts must survive omissions in a generated plan or receipt."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pytest

from test_chrome_progress import chrome, run_prepared, sample
from test_selected_workflow import ROOT, sha, write
from ui_test_core.suite import selected_suite
from ui_test_core.workflow import workflow


def start(project, scenario="pass", *, missing=False):
    plan, receipt = sample(scenario)
    packet = json.loads((ROOT / "assets/fixtures/packet_valid.json").read_bytes())
    packet.update(next_action="explore", case={"case_id": plan["case_id"]})
    packet["run"]["run_id"] = plan["run_id"]
    packet["steps"] = []
    original = dict(version="1.3", source="sample.md", case_id=plan["case_id"], steps=[])
    for step in plan["steps"]:
        sid = step["step_id"]
        packet["steps"].append(dict(step_id=sid, action="assert", intent=step["intent"],
                                    postcondition=step["expected_result"], required=True, risk_level="r0-read-only"))
        checks = [dict(id="page_result", expected=step["expected_result"], selector="#"+sid, source="sample.md#"+sid)]
        if missing and sid == "details":
            checks.append(dict(id="count", expected=0, source="sample.md#count"))
        if sid == "title":
            checks.extend([dict(id="timing", kind="technical", expected=20),
                           dict(id="debug", kind="diagnostic", expected=True)])
        original["steps"].append(dict(step_id=sid, action=step["intent"], operation="read",
                                      expected_result=step["expected_result"], result_checks=checks))
    plan["original_case"] = original
    (project / "sample.md").write_text("\n".join(
        f"### {s['step_id']}\n{s['action']} · {s['expected_result']}\n"
        + "\n".join(f"- {c['id']} ({c.get('kind','business')}) = {c['expected']}" for c in s["result_checks"])
        for s in original["steps"]), encoding="utf8")
    write(project / "plan.json", plan)
    write(project / "packet.json", packet)
    request = dict(suite=str(ROOT), project=str(project), scope=dict(approval_ref="approved", writes=0),
                   plan=dict(kind="packet", file="packet.json"),
                   explore=dict(run_id=plan["run_id"], executor="chrome", steps="plan.json",
                                files={k:sha(project/k) for k in ("packet.json","plan.json")}))
    file = project / "request.json"
    write(file, request)
    suite = selected_suite()
    launch = workflow(suite, file, sha(file))
    assert "exploration_handoff" in launch, launch
    handoff = launch["exploration_handoff"]
    receipt["plan_sha256"] = handoff["plan_sha256"]
    receipt["started_at"] = datetime.now(timezone.utc).isoformat()
    receipt.update(run_prepared(handoff["output"], scenario))
    receipt["ended_at"] = datetime.now(timezone.utc).isoformat()
    proof = project / "receipt.json"
    write(proof, receipt)
    delivery = chrome["seal"](suite, project, proof)
    batch = json.loads(Path(delivery["observations"]).read_bytes())
    assert batch["cases"][0]["original_requirements"] == original
    resumed = workflow(suite, file, sha(file))
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    assert resumed["deliveries"]["explore"]["assessment_summary"] == summary["assessment_summary"]
    reopened = chrome["seal"](suite, project, proof)
    assert reopened["report_html"] == delivery["report_html"]
    assert reopened["assessment_summary"] == delivery["assessment_summary"]
    return delivery


@pytest.mark.parametrize("scenario,missing,result,progress", [
    ("pass",False,"passed","complete"),
    ("pass",True,"undetermined","complete"),
    ("middle",True,"failed","complete"),
    ("lost",False,"failed","interrupted"),
    ("early",False,"not_started","not_started"),
])
def test_original_checks_survive_generated_omission(tmp_path,scenario,missing,result,progress):
    delivery = start(tmp_path,scenario,missing=missing)
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    assessment = summary["cases"][0]["assessment"]
    assert assessment["progress"] == progress
    assert assessment["business"] == result, assessment
    assert summary["assessment_summary"]["passed"] == int(result=="passed")

def bound_observation(project):
    from ui_test_core.case_results import validate_case_results
    keys = dict(run_id="observed", attempt_id="try", case_id="same", step_id="stock", case_plan_sha256="a"*64)
    checks = [dict(id=key, expected=value) for key, value in [("seen",False),("count",1),("message","saved")]]
    plan = dict(step_id="stock", result_checks=checks, case_plan_sha256=keys["case_plan_sha256"],
                case_binding=dict(plan_file="source.json", case_id="same", branch_id="main",object_id="one"))
    file = project / "verified.json"
    write(file, [dict(keys, id="seen",value=False), dict(keys, id="count",value=0)])
    readings = [
        dict(result_id="seen",expected=False,actual=False,ownership="label",status="passed"),
        dict(result_id="count",expected=1,actual=0,ownership="label",status="mismatch")]
    for i, item in enumerate(readings):
        item.update(evidence=dict(file=file.name, pointer=f"/{i}/value", sha256=sha(file)))
    step = dict(step_id="stock", status="passed", results=readings,object_id="one")
    case = dict(case_id="same", branch_id="main", run_id="observed", attempt_ref="try",status="observed",
                planned_steps=[plan],steps=[step])
    case["original_requirements"] = dict(version="1.3",source="source.md",case_id="same",
        steps=[dict(step_id="stock",action="Check stock",operation="read",result_checks=checks)])
    return step, lambda:validate_case_results(case,project)


def test_bound_partial_receipt_keeps_original_mismatch_and_gap(tmp_path):
    step, validate = bound_observation(tmp_path)
    raw = json.dumps(step)
    validate()
    assert json.dumps(step) == raw
    assert step["results"][1]["status"] == "mismatch"
    step["results"].pop()
    validate()
    step.pop("results")
    validate()


@pytest.mark.parametrize("bad", ["wrong-target", "tamper", "invented", "duplicate", "unexpected"])
def test_incomplete_results_never_excuse_wrong_facts(tmp_path,bad):
    step, validate = bound_observation(tmp_path)
    if bad == "wrong-target":
        step["object_id"]="other"
    elif bad == "tamper":
        (tmp_path/"verified.json").write_bytes(b"[]")
    elif bad == "invented":
        step["results"].append(dict(result_id="message",expected="saved",status="unreadable",actual=0))
    elif bad == "duplicate":
        step["results"].append(step["results"][0])
    else:
        step["results"][1]["result_id"]="unknown"
    with pytest.raises(ValueError, match="E_CASE_RESULT"):
        validate()


def test_prepared_plan_may_not_reclassify_a_required_check():
    plan, _ = sample("pass")
    original = [dict(step_id=s["step_id"], operation="read", action=s["intent"],
                     expected_result=s["expected_result"],result_checks=[dict(id="required",expected=0)])
                for s in plan["steps"]]
    plan["original_case"] = dict(version="1.3",source="source.md",case_id=plan["case_id"],steps=original)
    plan["steps"][1]["result_checks"] = [dict(id="required",expected=0,kind="diagnostic")]
    data = json.dumps(plan).encode()
    with pytest.raises(ValueError, match="E_CASE_RESULT"):
        chrome["validate_plan"](data, hashlib.sha256(data).hexdigest())

def test_bound_version_cannot_reserve_with_unavailable_case_source(tmp_path, monkeypatch):
    plan, _ = sample("pass")
    plan["original_case"] = dict(version="1.3", source="source.md", source_branch_id="bound",
                                case_id=plan["case_id"], steps=[])
    for s in plan["steps"]:
        checks = [dict(id="value",expected=False)]
        original = dict(step_id=s["step_id"],action=s["intent"],operation="read",
                        expected_result=s["expected_result"],result_checks=checks)
        plan["original_case"]["steps"].append(original)
        s.update(result_checks=checks,case_plan_sha256="f"*64,
                 case_binding=dict(case_id=plan["case_id"],plan_file="gone.json",branch_id="bound"))
    monkeypatch.delenv("UI_TEST_CASE_ADAPTER",raising=False)
    source = tmp_path / "source.json"
    write(source, plan)
    with pytest.raises(ValueError, match="E_CASE_ADAPTER_REQUIRED"):
        chrome["prepare"](selected_suite(),tmp_path,source,sha(source))
    assert not list(tmp_path.rglob("chrome-plan.json"))


@pytest.mark.parametrize("entry", ["stage", "interactive"])
def test_bound_technical_check_is_distinct_and_cannot_replace_business(entry):
    from copy import deepcopy
    from ui_test_core.interactive_native import check_plan
    from ui_test_core.case_results import original_requirements

    checks = [dict(id="title", expected="A", target="Name", source="C.1"),
              dict(id="count", expected=1, kind="technical", target="Count", source="C.2")]
    source = dict(step_id="read", action="Observe", operation="read", expected_result="A",
                  result_checks=checks + [dict(id="probe", expected=5, kind="diagnostic")])
    step = dict(step_id="read", intent="Observe", operation="read", actions=[], expected_result="A",
                result_checks=deepcopy(checks), checks=["title", "count"], case_plan_sha256="f"*64,
                case_binding=dict(plan_file="plan.json", case_id="c", branch_id="b"))
    plan = dict(case_id="c", steps=[step], original_case=dict(
        version="1.3", source="version.md", case_id="c", source_branch_id="b", steps=[source]))
    validate = check_plan if entry == "interactive" else original_requirements
    validate(plan)
    for invalid in (checks[:1], checks[1:], [checks[0], dict(checks[1], kind="business")],
                    [dict(checks[0], kind="technical"), checks[1]], [checks[0], dict(checks[1], expected=True)],
                    [checks[0], dict(checks[1], source="C.1")], [checks[0], dict(checks[1], target="Other")]):
        step.update(result_checks=invalid, checks=[c["id"] for c in invalid])
        with pytest.raises(ValueError, match="E_CASE_RESULT"):
            validate(plan)
    assert original_requirements(dict(plan, original_case={"version":"1.2"})) == {}
