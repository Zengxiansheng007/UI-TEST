"""Local synthetic project with observable runner, model and write exits."""
import json
import subprocess
from pathlib import Path

import pytest

from test_first_consent import SCOPE, RUNNER, sample, start
from test_selected_workflow import sha, write


def approved(project):
    req = sample(project)
    req["midscene_consent"]["instruction"].update(
        text="Send item-7 once to team-2. Recheck after a technical repair.",
        decisions={**req["midscene_consent"]["instruction"]["decisions"], "send": SCOPE})
    return req


def rerun(project, req, run_id):
    req["explore"]["run_id"] = run_id
    source = json.loads((project / "source.json").read_bytes())
    source["run"]["run_id"] = run_id
    write(project / "source.json", source)
    req["explore"]["files"]["source.json"] = sha(project / "source.json")


def test_unreviewed_runner_must_not_even_start_after_refreshing_all_digests(tmp_path):
    request = approved(tmp_path)
    first, events = start(tmp_path, request, "workflow")
    assert events == ["model", "write Send"], first
    report = Path(first["deliveries"]["explore"]["report"])
    receipt = sha(report)
    again, events = start(tmp_path, request, "workflow")
    assert events == ["model", "write Send"]
    assert again["deliveries"]["explore"] == first["deliveries"]["explore"]
    rerun(tmp_path, request, "second")
    script = tmp_path / "explore.cjs"
    script.write_text("require('node:fs').appendFileSync('events.txt','changed runner\\n');" + RUNNER,
                      encoding="utf8")
    request["explore"]["files"]["explore.cjs"] = sha(script)
    stopped, events = start(tmp_path, request, "workflow")
    assert events == ["model", "write Send"]
    assert stopped["reason"] == "E_ATTEMPT_UNREVIEWED"
    assert sha(report) == receipt


def interactive(project):
    from test_interactive import example
    from test_selected_workflow import ROOT

    plan, packets, scope = example(project, "midscene")
    for packet in packets:
        packet["scope"].update(product="sample", module_path=["notices"])
    grants = {}
    for case in plan["cases"]:
        for s in case["steps"]:
            if s["actions"]:
                effect = "approve" if s["step_id"] == "confirm" else "create"
                s["permission"] = dict(SCOPE, effect=effect)
            else:
                s["permission"] = {k: SCOPE[k] for k in
                                   ("project", "environment", "entry", "account", "role", "module",
                                    "object", "recovery", "delivery")}
                s["permission"]["effect"] = "read"
            grants[s["step_id"]] = s["permission"]
    (project / "host.cjs").write_text("// Offline host version 1.", encoding="utf8")
    req = dict(project=str(project), suite=str(ROOT), scope=scope, plan=dict(kind="packets", file="packets.json"),
               explore=dict(run_id=plan["run_id"], steps="plan.json", runner="host.cjs", mode="interactive",
                            executor="midscene"), midscene_consent=dict(task_id="interactive",
               instruction=dict(source="user", ref="initial", text="Check both cases once.", decisions=grants)))
    return req, plan, packets


def prepare_attempt(project, request, plan, packets, run):
    from ui_test_core.workflow import workflow
    from ui_test_core.suite import selected_suite

    plan["run_id"] = request["explore"]["run_id"] = run
    for case, packet in zip(plan["cases"], packets):
        packet["run"]["run_id"] = run
        case["attempt_ref"] = run
    write(project / "plan.json", plan)
    write(project / "packets.json", packets)
    request["explore"]["files"] = {n: sha(project / n) for n in ("plan.json", "packets.json", "host.cjs")}
    path = project / "request.json"
    write(path, request)
    result = workflow(selected_suite(), path, sha(path))
    print(json.dumps(result, ensure_ascii=False))
    return result


def test_interactive_repaired_plan_receives_separate_authority_and_preserves_previous(tmp_path):
    req, plan, packets = interactive(tmp_path)
    first = prepare_attempt(tmp_path, req, plan, packets, "one")
    handoff = first["exploration_handoff"]
    original = Path(handoff["plan"])
    receipt = sha(original)
    for field, value in (("browser", "fresh-context"), ("login_state", "renewed"), ("layout", "compact"),
                         ("wait_ms", 400), ("locator", "#current")):
        req["explore"].setdefault("technical", {})[field] = value
        second = prepare_attempt(tmp_path, req, plan, packets, field)
        assert second["reason"] == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED", second
        current = second["consent"]["attempt"]
        assert second["consent"]["counts"]["business"] == 0
        assert current["instruction_ref"] == "initial"
        assert current["previous_ref"] == handoff["dispatch_ref"]
        handoff = second["exploration_handoff"]
        assert current["dispatch_ref"] == handoff["dispatch_ref"] != req["scope"]["approval_ref"]
        assert current["technical"][field] == value
        assert current["executor"] == "midscene"
        assert current["versions"][0]["attempt_ref"] == field
        assert current["files"]["plan.json"] == sha(Path(handoff["plan"]))
        assert sha(original) == receipt
    assert "exploration_handoff" not in prepare_attempt(tmp_path, req, plan, packets, "locator")
    script = tmp_path / "host.cjs"
    script.write_text("// Offline host version 2.", encoding="utf8")
    (tmp_path / "reviewed.cjs").write_bytes(script.read_bytes())
    req["explore"]["repair_review"] = dict(ref="review-1", previous_ref=handoff["dispatch_ref"],
        reason="Restore synthetic login wait", executor="midscene", copies={"host.cjs": "reviewed.cjs"})
    updated = prepare_attempt(tmp_path, req, plan, packets, "script")
    assert updated["consent"]["counts"]["business"] == 0
    assert updated["exploration_handoff"]["dispatch_ref"] != handoff["dispatch_ref"]
    assert Path(first["consent"]["attempt"]["snapshot"], "runner").read_text() == "// Offline host version 1."
    assert sha(original) == receipt
    script.write_text("// Replaced after technical review.", encoding="utf8")
    req["explore"]["repair_review"]["previous_ref"] = updated["exploration_handoff"]["dispatch_ref"]
    assert prepare_attempt(tmp_path, req, plan, packets, "swap")["reason"] == "E_ATTEMPT_UNREVIEWED"


def test_standalone_reopens_same_attempt_and_stops_spent_effect_after_renumber(tmp_path):
    request = approved(tmp_path)
    first, events = start(tmp_path, request, "standalone")
    assert events == ["model", "write Send"]
    assert first["consent"]["attempt"]["executor"] == "midscene"
    same, events = start(tmp_path, request, "standalone")
    assert events == ["model", "write Send"]
    assert same["reason"] == "E_ATTEMPT_ALREADY_STARTED"
    rerun(tmp_path, request, "number2")
    again, events = start(tmp_path, request, "standalone")
    assert events == ["model", "write Send"]
    assert again["reason"] == "E_ATTEMPT_WRITE_RESERVED"
    assert again["consent"]["counts"]["business"] == 0


def test_changed_inputs_and_recipients_are_checked_before_dispatch(tmp_path):
    request = approved(tmp_path)
    first, events = start(tmp_path, request, "workflow")
    assert events == ["model", "write Send"]
    assert first["consent"]["attempt"]["dispatch_ref"] == json.loads(
        (tmp_path / "stage-output.json").read_bytes())["consent"]["attempt"]["dispatch_ref"]
    rerun(tmp_path, request, "different")
    step = request["fixture_steps"][0]["steps"][0]
    step["target"] = "Delete"
    changed, events = start(tmp_path, request, "workflow")
    assert changed["reason"] == "E_ATTEMPT_INPUT" and events == ["model", "write Send"]
    step.update(target="Send", permission=dict(SCOPE, recipients="group-3"))
    held, events = start(tmp_path, request, "workflow")
    assert held["reason"] == "E_MIDSCENE_CONSENT"
    assert held["consent"]["question"]["items"][0]["missing"] == ["recipients"]
    assert events == ["model", "write Send"]
    step.update(permission=SCOPE)
    held, events = start(tmp_path, request, "workflow")
    assert held["reason"] == "E_ATTEMPT_WRITE_RESERVED" and events == ["model", "write Send"]


def test_repaired_read_uses_checked_files_and_actual_executor(tmp_path):
    request = approved(tmp_path)
    instruction = request["midscene_consent"]["instruction"]
    instruction["text"] = "Read the local receipt. Restore the view and verify again if needed."
    instruction["decisions"].pop("send")
    source = json.loads((tmp_path / "source.json").read_bytes())
    source["steps"].pop(0)
    source["scope"]["risk_level"] = "r0-read-only"
    source["objective"] = "Read the local receipt"
    write(tmp_path / "source.json", source)
    request["fixture_steps"][0]["steps"].pop(0)
    check = request["fixture_steps"][0]["steps"][0]
    check.update(expect=dict(selector="#missing", text="ready"))
    runner = tmp_path / "explore.cjs"
    runner.write_text(RUNNER.replace("count:async()=>1", "count:async()=>0"), encoding="utf8")
    request["explore"]["files"]["explore.cjs"] = sha(runner)
    rerun(tmp_path, request, "original")
    before, events = start(tmp_path, request, "workflow")
    assert not events
    old = before["consent"]["attempt"]
    report = Path(before["deliveries"]["explore"]["report"])
    report_hash = sha(report)
    check["expect"]["selector"] = "#visible"
    rerun(tmp_path, request, "restored")
    runner.write_text(RUNNER, encoding="utf8")
    (tmp_path / "reviewed.cjs").write_bytes(runner.read_bytes())
    request["explore"].update(repair_review=dict(
        ref="reviewed-host", previous_ref=old["dispatch_ref"], executor="midscene",
        reason="Restore expected locator", copies={"explore.cjs": "reviewed.cjs"}))
    request["explore"]["files"]["explore.cjs"] = sha(runner)
    restored, events = start(tmp_path, request, "workflow")
    assert events == ["read"], restored
    assert restored["consent"]["counts"]["business"] == 0
    current = restored["consent"]["attempt"]
    assert current["dispatch_ref"] != old["dispatch_ref"]
    assert current["previous_ref"] == old["dispatch_ref"]
    assert sha(report) == report_hash
    assert Path(restored["deliveries"]["explore"]["report"]) != report
    for item in (old, current):
        snapshot = Path(item["snapshot"])
        assert sha(snapshot / "runner") == item["files"]["explore.cjs"]
        assert json.loads((snapshot / "started.json").read_bytes())["actor"] == "midscene-substitute"
    packet = Path(restored["deliveries"]["plan"])
    assert "midscene-attempt.json" in json.loads(packet.read_bytes())["artifact_refs"]
    assert json.loads((packet.parent / "midscene-attempt.json").read_bytes()) == current
    rerun(tmp_path, request, "expanded")
    request["scope"]["target_ref"] = "unverified-target"
    stopped, events = start(tmp_path, request, "workflow")
    assert stopped["reason"] == "E_ATTEMPT_INPUT"
    assert events == ["read"]


def test_precondition_change_is_not_a_locator_repair(tmp_path):
    req, plan, packets = interactive(tmp_path)
    submit = plan["cases"][0]["steps"][1]
    submit["effect_guard"] = {"state": "draft"}
    first = prepare_attempt(tmp_path, req, plan, packets, "one")
    assert first["reason"] == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED"
    submit["effect_guard"]["state"] = "already submitted"
    req["explore"]["technical"] = {"locator": "updated form"}
    stopped = prepare_attempt(tmp_path, req, plan, packets, "different")
    assert stopped["reason"] == "E_ATTEMPT_INPUT"
    assert "exploration_handoff" not in stopped


def test_cross_entry_cannot_send_the_same_object_in_a_renamed_task(tmp_path):
    from test_first_consent import project_task

    first, events = start(tmp_path, project_task(tmp_path, "initial", grant=True), "workflow")
    assert events == ["model", "write Send"]
    repeated = project_task(tmp_path, "different")
    result, events = start(tmp_path, repeated, "standalone")
    assert events == ["model", "write Send"]
    assert result["reason"] == "E_ATTEMPT_WRITE_RESERVED"
    assert result["consent"]["counts"]["business"] == 0


@pytest.mark.parametrize("entry,poc", [("workflow", False), ("workflow", True), ("standalone", True)])
def test_workflow_disconnect_then_standalone_read_only(tmp_path, entry, poc):
    from test_first_consent import project_task

    request = project_task(tmp_path, "original", grant=True)
    step = request["fixture_steps"][0]["steps"][0]
    step["recovery_guard"] = {
        "account": {"selector": "#account", "text": "writer"},
        "object": {"selector": "#object", "text": "item-7"},
        "audience": {"selector": "#recipient", "text": "team-2"},
        "state": {"selector": "#state", "after": "sent"},
        "records": {"selector": "#sent-record"},
    }
    script = tmp_path / "explore.cjs"
    runner = RUNNER.replace("event('write '+target)", "event('write '+target);throw Error('lost')")
    if poc:
        source = json.loads((tmp_path / "source.json").read_bytes())
        original_scope = dict(source="confirmed-test-data", **{k: source["scope"][k] for k in
                              ("project_group", "product", "system", "environment")})
        request["scope"]["poc"] = source["scope"]["poc"] = original_scope
        write(tmp_path / "source.json", source)
        request["explore"]["files"]["source.json"] = sha(tmp_path / "source.json")
        runner = runner.replace("{page,PlaywrightAgent", """{page,poc:req.scope.poc,credentialFree:()=>true,
          currentPoc:()=>({surface:'business',poc:req.scope.poc}),PlaywrightAgent""")
    script.write_text(runner, encoding="utf8")
    request["explore"]["files"]["explore.cjs"] = sha(script)
    original, events = start(tmp_path, request, entry)
    assert events == ["model", "write Send"]
    attempt = original["consent"]["attempt"]
    resume = RUNNER.replace("const cases=", """
const values={'#account':'writer','#object':'item-7','#recipient':'team-2','#state':'sent','#sent-record':'item-7'};
page.evaluate=async (fn,arg)=>arg?Object.fromEntries(Object.entries(arg).map(([k,v])=>[k,values[v]])):
  {url:page.url(),timeOrigin:1};
const cases=""").replace("{page,PlaywrightAgent", """{page,poc:req.scope.poc,credentialFree:()=>true,
  currentPoc:()=>({surface:'business',poc:req.scope.poc}),
  authorize:async q=>{event('authorized');return q.operation==='read';},PlaywrightAgent""")
    resume = resume.replace("console.error(e);process.exitCode=1", """
      fs.writeFileSync('stage-output.json',JSON.stringify({error:e.message}))""")
    script.write_text(resume, encoding="utf8")
    rerun(tmp_path, request, "fresh-conversation")
    request["midscene_consent"]["instruction"] = dict(
        source="user", ref="next-turn", text="Read back the original only", mode="reconcile",
        run_id="original", dispatch_ref=attempt["dispatch_ref"], object="item-7", recipients="team-2", account="writer")
    if poc:
        for proposed in [dict(original_scope, system="different"), dict(original_scope, project_group="other"), None]:
            request["scope"]["poc"] = proposed
            stopped, events = start(tmp_path, request, "standalone")
            assert stopped == {"error": "E_RECONCILE_SCOPE"}
            assert events == ["model", "write Send"]
        request["scope"]["poc"] = original_scope
    recovery, events = start(tmp_path, request, "standalone")
    print("recovery", json.dumps(recovery))
    assert recovery["status"] == "reconciled"
    assert recovery["cases"][0]["effects"][0]["remaining"] == 0
    assert events == ["model", "write Send", "authorized"]


@pytest.mark.parametrize("last,pending", [("B02", ["B03", "A10", "A11", "A12", "A13"]), ("A12", ["A13"])])
def test_interactive_reentry_uses_original_order(tmp_path, last, pending):
    """Use a real workflow handoff and immediate pre-dispatch reservations. No browser or SDK."""
    from test_interactive import pack

    req, plan, _ = interactive(tmp_path)
    caller, child = plan["cases"]
    grants = req["midscene_consent"]["instruction"]["decisions"] = {}

    def step(key, effect=None):
        permission = dict(SCOPE, effect=effect or "read")
        grants[key] = permission
        action = dict(id=key + "-click", kind="click", intent="Confirm " + key, write=effect)
        return dict(step_id=key, intent="Check " + key, expected_result="Current item " + key,
                    permission=permission, actions=[action] if effect else [], checks=["seen"], before_checks=["verify"])

    caller["steps"] = [step("A09", "create"), step("A10"), step("A11"), step("A12", "send"), step("A13")]
    child["steps"] = [step("B01"), step("B02", "approve"), step("B03")]
    plan["linked_call"].update(source_step="A09", resume_step="A10")
    plan["order"] = ["A09", "B01", "B02", "B03", "A10", "A11", "A12", "A13"]
    req["scope"]["writes"] = ["create", "approve", "send"]
    packets = [pack("one", c["case_id"], c["steps"]) for c in plan["cases"]]
    for packet in packets:
        packet["scope"].update(product="sample", module_path=["notices"])
    result = prepare_attempt(tmp_path, req, plan, packets, "one")
    handoff = result["exploration_handoff"]
    write(tmp_path / "handoff.json", handoff)
    (tmp_path / "disconnect.cjs").write_text("""
const h=require('./handoff.json'), a=h.attempt;
const {start,claimEffect}=require(h.child_skill+'/scripts/attempt_binding.cjs');
const {runExplorationStage}=require(h.child_skill+'/scripts/exploration_stage.cjs');
start(a,h.project,h.runner,'interactive-midscene');
for(const key of ['A09','B02','A12']){
  claimEffect(a,key,'item-7');
  if(key===process.argv[2]) break;
}
const instruction={source:'user',ref:'resume',text:'Only inspect the original.',mode:'reconcile',
  run_id:a.run_id,dispatch_ref:a.dispatch_ref,object:'item-7',account:'writer',recipients:'team-2'};
runExplorationStage({outputRoot:h.project,runId:'later',consent:{task_id:a.task_id,instruction},
  page:{},authorize:async q=>q.operation==='read'}).then(result=>console.log(JSON.stringify(result)));
""", encoding="utf8")
    result = json.loads(subprocess.check_output(["node", "disconnect.cjs", last], cwd=tmp_path))
    assert result["status"] == "unknown"  # No approved record locators in this packet.
    assert [item["step_id"] for item in result["not_executed"]] == pending
    assert [case["case_id"] for case in result["cases"]] == ["Caller", "Review"]
    for case in result["cases"]:
        assert [e["step_id"] for e in case["effects"]] == ["A09", "B02", "A12"]
        assert [e["remaining"] for e in case["effects"]] == [0, 0, int(last == "B02")]
    assert handoff["attempt"]["order"] == plan["order"]
    assert handoff["attempt"]["linked_call"] == plan["linked_call"]
