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


def linked_handoff(tmp_path, navigation=False):
    from test_interactive import pack

    req, plan, _ = interactive(tmp_path)
    caller, child = plan["cases"]
    grants = req["midscene_consent"]["instruction"]["decisions"] = {}

    def step(key, effect=None):
        permission = dict(SCOPE, effect=effect or "read")
        grants[key] = permission
        action = dict(id=key + "-click", kind="click", intent="Confirm " + key, write=effect)
        return dict(step_id=key, intent="Check " + key, expected_result="Current item " + key,
                    **({"effect_guard": {"state": "ready"}} if effect else {}),
                    permission=permission, actions=[action] if effect else [], checks=["seen"], before_checks=["verify"])

    caller["steps"] = [step("A09", "create"), step("A10"), step("A11"), step("A12", "send"), step("A13")]
    if navigation:
        caller["steps"][2]["actions"] = [dict(id="open-list",kind="click",intent="Open list")]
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
    return handoff, plan


@pytest.mark.parametrize("last,pending", [("B02", ["B03", "A10", "A11", "A12", "A13"]), ("A12", ["A13"])])
def test_interactive_reentry_uses_original_order(tmp_path, last, pending):
    handoff, plan = linked_handoff(tmp_path)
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


def evidence_file(name):
    # The two SHA-256 ledger names can exceed the legacy Windows path limit.
    return Path("\\\\?\\" + name if Path(name).drive.endswith(":") else name)


def test_readback_survives_interrupted_publication(tmp_path):
    """One substitute send, one read, then a local delivery conflict before the terminal journal."""
    request = approved(tmp_path)
    script = tmp_path / "explore.cjs"
    runner = RUNNER.replace("event('read');", """
      event('read');
      const dir=require('node:path').join('运行',fs.readdirSync('运行').find(s=>s.startsWith('m')));
      fs.mkdirSync(require('node:path').join(dir,'.midscene-observation.sha256'));
    """).replace("console.error(e);process.exitCode=1", """
      const files=fs.readdirSync('临时/workflow/midscene-consent').filter(f=>f.endsWith('.jsonl'));
      const journal='临时/workflow/midscene-consent/'+files[0];
      const events=fs.readFileSync(journal,'utf8').trim().split('\\n').map(JSON.parse);
      fs.writeFileSync('stage-output.json',JSON.stringify({error:e.code, events, journal}))""")
    script.write_text(runner,encoding="utf8")
    request["explore"]["files"]["explore.cjs"] = sha(script)
    read = request["fixture_steps"][0]["steps"][1]
    read["expect"] = dict(selector="#status", text="ready")
    result, events = start(tmp_path, request, "standalone")
    assert events == ["model","write Send","read"]
    assert result["error"] in {"EEXIST", "EPERM", "EISDIR"}
    assert not any("outcomes" in e for e in result["events"])
    receipt = next(e for e in result["events"] if "dispatch_ref" in e)
    script.write_text(RUNNER.replace("{page,PlaywrightAgent","{page,authorize:async()=>true,PlaywrightAgent"),
                      encoding="utf8")
    request["midscene_consent"]["instruction"] = dict(
        source="user", ref="later", text="Only reconcile.", mode="reconcile", run_id=receipt["run_id"],
        dispatch_ref=receipt["dispatch_ref"], object="item-7", recipients="team-2", account="writer")
    request["explore"]["run_id"] = "reopened"
    recovery, after = start(tmp_path, request, "standalone")
    assert after == events
    assert recovery["status"] == "unknown"
    assert recovery["not_executed"] == []
    proof = evidence_file(json.loads(evidence_file(receipt["file"]).read_bytes())["snapshot"]) / "step-02.json"
    assert "ready" not in proof.read_text(encoding="utf8")
    proof.write_bytes((proof.parent / "step-01.json").read_bytes())
    script.write_text(script.read_text(encoding="utf8").replace("console.error(e);process.exitCode=1",
        "fs.writeFileSync('stage-output.json',JSON.stringify({error:e.message}))"), encoding="utf8")
    stopped, unchanged = start(tmp_path, request, "standalone")
    assert unchanged == events and stopped == {"error":"E_RECONCILE_STEP"}


@pytest.mark.parametrize("stop", ["disconnect", "unreached", "uncertain", "returned", "terminal"])
def test_interactive_read_receipts_before_disconnect(tmp_path, stop):
    """Run the normal workflow and step loop with a substitute SDK boundary, then reconcile."""
    navigating = stop in {"uncertain", "returned"}
    handoff, _ = linked_handoff(tmp_path,navigating)
    output = Path(handoff["output"])
    (tmp_path / "run.cjs").write_text(r"""
const fs=require('node:fs'), {join}=require('node:path'), h=require('./handoff.json');
const {runInteractive}=require(h.entry);
const actor=require(h.child_skill+'/scripts/interactive.cjs');
const {png}=require(h.child_skill+'/../explore-chrome/tests/page_sample.cjs');
const page=new (require('node:events').EventEmitter)(),url='https://sample.invalid/';
const frame={page:()=>page,evaluate:()=>({width:120,height:120,origin:1})};
Object.assign(page,{url:()=>url,frames:()=>[],mainFrame:()=>frame,isClosed:()=>false,screenshot:()=>png});
const subject='item-7', writes=[];
function field(id,expected) {
  const locator={page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>expected};
  return {id,label:id,source:'fixture',ref:expected,kind:'text',expected,locator};
}
actor.createInteractiveAgent=()=>null;
actor.createInteractiveActor=({beforeDispatch})=>({
  ready(){},close(){},async act(action) {
    await beforeDispatch(action);
    if(action.id==='open-list') {
      const at=new Date().toISOString();
      throw Object.assign(Error('E_MIDSCENE_UNCONFIRMED'),{
        receipt:{ref:action.id,tool:'aiTap',started_at:at,ended_at:at,verified:false,returned:process.argv[2]==='returned'}});
    }
    writes.push(action.write);
    const ms=Date.now(), at=new Date(ms).toISOString();
    const req={frame:()=>frame,method:()=>'POST',postData:()=>action.write,url:()=>url};
    page.emit('request',req);
    page.emit('response',{request:()=>req,status:()=>200,json:async()=>({accepted:true})});
    page.emit('requestfinished',req);
    return {actor:'midscene',tool:'aiTap',started_at:at,ended_at:at,
      receipt:{verified:true,returned:true,ref:action.id,locate:{end_ms:ms},execution:{start_ms:ms,end_ms:ms}}};
  }
});
runInteractive({handoff:h,runner:h.runner,approvedSha256:h.request_sha256,page,
  subject:()=>subject,validatePage:()=>true,guard:()=>true,matchTraffic:({body})=>body,
  read:(_,phase)=>[field(phase==='before'?'verify':'seen','ready')],
  effectFields:()=>Object.fromEntries(Object.entries({object:subject,account:'writer',state:'ready',
    identity:'7',recipients:'team-2'}).map(([id,value])=>[id,field(id,value)])),
  writeProof:()=>({outcome:'accepted',actual:'Ready',transition:'seen'}),
  reviewPage:({image})=>({...image,readable:true,context:'sample'}),
  prepareStep:key=>{if(key==='A11' && ['terminal','unreached'].includes(process.argv[2])) throw Error('step unavailable');},
  progress:({step_id,stop})=>{
    if(stop && step_id!=='A11') throw Error(step_id+': '+stop);
    if(process.argv[2]!=='terminal' && step_id===(process.argv[2]==='disconnect'?'A10':'A11')) throw Error('disconnect');
  }
}).then(()=>console.log(JSON.stringify(writes))).catch(error=>{
  if(error.message!=='disconnect') throw error;
  console.log(JSON.stringify(writes));
});
""",encoding="utf8")
    assert json.loads(subprocess.check_output(["node","run.cjs",stop],cwd=tmp_path)) == ["create","approve"]
    assert (output/"interactive-end.json").exists() == (stop=="terminal")
    for i, key in enumerate(["A09","B01","B02","B03","A10"], 1):
        row = json.loads((output/f"interactive-{i:02}.json").read_bytes())
        assert row["step_id"] == key and row["checks"][-1]["actual"] == "ready"
    if stop == "unreached":
        row = json.loads((output/"interactive-06.json").read_bytes())
        assert row["stop"] and not row["actions"] and not row["checks"]
    (tmp_path / "resume.cjs").write_text(r"""
const h=require('./handoff.json'), a=h.attempt;
const {runExplorationStage}=require(h.child_skill+'/scripts/exploration_stage.cjs');
const instruction={source:'user',ref:'resume',text:'Only inspect the original.',mode:'reconcile',
  run_id:a.run_id,dispatch_ref:a.dispatch_ref,object:'item-7',account:'writer',recipients:'team-2'};
runExplorationStage({outputRoot:h.project,runId:'later',consent:{task_id:a.task_id,instruction},
  page:{},authorize:async q=>q.operation==='read'})
  .then(result=>console.log(JSON.stringify(result)),error=>console.log(JSON.stringify({error:error.message})));
""",encoding="utf8")

    def reconcile():
        return json.loads(subprocess.check_output(["node","resume.cjs"],cwd=tmp_path))

    recovery = reconcile()
    assert recovery["status"] == "unknown"
    pending = [s["step_id"] for s in recovery["not_executed"]]
    if navigating:
        row = json.loads((output/"interactive-06.json").read_bytes())
        assert row["actions"][0]["disposition"] == "unknown" and not row["checks"]
        assert pending == ["A12","A13"]
        assert recovery["unconfirmed_steps"] == [
            {"step_id":"A11","dispatch":"dispatched" if stop=="returned" else "unknown"}]
    else:
        assert pending == ["A11","A12","A13"]
    assert [e["remaining"] for e in recovery["cases"][0]["effects"]] == [0,0,1]
    assert not (output/"interactive-write-03.json").exists()
    # A real step file from another position cannot serve as this step's proof.
    target = output / "interactive-05.json"
    original = target.read_bytes()
    target.write_bytes((output / "interactive-04.json").read_bytes())
    assert reconcile() == {"error":"E_RECONCILE_STEP"}
    target.write_bytes(original)
    assert reconcile()["not_executed"] == recovery["not_executed"]
    # Isolated legacy fixture. Preserve the actual step files, but use the
    # prior receipt format, which had no per-step witnesses.
    import hashlib
    journal = Path(handoff["model_decision"]["journal"])
    entries = list(map(json.loads, journal.read_text(encoding="utf8").splitlines()))
    if stop=="terminal":
        target.rename(target.with_suffix(".lost"))
        journal.write_text("".join(json.dumps(e)+"\n" for e in entries if not
            ("step_record" in e and e["step_id"]=="A10")),encoding="utf8")
        assert reconcile() == {"error":"E_RECONCILE_STEP"}
        return
    claim = next(e for e in entries if e.get("dispatch_ref") == handoff["attempt"]["dispatch_ref"])
    file = evidence_file(claim["file"])
    legacy = json.loads(file.read_bytes())
    del legacy["step_records"]
    raw = json.dumps(legacy, ensure_ascii=False, separators=(",", ":")).encode()
    file.write_bytes(raw)
    claim["receipt_sha256"] = hashlib.sha256(raw).hexdigest()
    journal.write_text("".join(json.dumps(e)+"\n" for e in entries if "step_record" not in e),encoding="utf8")
    assert reconcile() == {"error":"E_RECONCILE_STEP"}


@pytest.mark.parametrize("landing", ["redirect","lost"])
def test_navigation_dispatch_is_not_a_success_or_an_unreached_step(tmp_path,landing):
    request = approved(tmp_path)
    send, read = request["fixture_steps"][0]["steps"]
    navigation = dict(read,step_id="navigate",operation="goto",phase="preparation",target=SCOPE["entry"])
    request["fixture_steps"][0]["steps"] = [send,navigation,read]
    grants = request["midscene_consent"]["instruction"]["decisions"]
    grants["navigate"] = navigation["permission"]
    # Consent can withhold an entire case at a later, unapproved step.
    grants["ready"] = read["permission"]
    request["fixture_steps"].append(dict(id="withheld", usesStagePage=True, dependsOn=[],
        steps=[dict(read,step_id="ready"),dict(read,step_id="denied")]))
    script = tmp_path / "explore.cjs"
    script.write_text(RUNNER.replace("const cases=", """
const screen=page.screenshot;
page.screenshot=async options=>{if(page.url().endsWith('other')) event('wrong screenshot');return screen(options);};
page.goto=async to=>{
  event("goto");
  page.url=()=>to+'other';
  if('%s'==='lost') throw Error('navigation timeout');
};
const cases=""" % landing),encoding="utf8")
    request["explore"]["files"]["explore.cjs"] = sha(script)
    result, events = start(tmp_path,request,"standalone")
    assert events == ["model","write Send","goto"]
    row = json.loads(Path(result["observations"]).read_bytes())["cases"][0]["steps"][-1]
    assert row["status"] == "blocked" and row["step_id"] == "navigate"
    assert row["images"][0]["missing_reason"] and "path" not in row["images"][0]
    assert row["action_actor"] == "playwright" and row["action_receipt_ref"]
    receipt = result["consent"]["attempt"]
    script.write_text(RUNNER.replace("{page,PlaywrightAgent","{page,authorize:async()=>true,PlaywrightAgent"),
                      encoding="utf8")
    request["midscene_consent"]["instruction"] = dict(
        source="user", ref="later", text="Only reconcile.", mode="reconcile", run_id=receipt["run_id"],
        dispatch_ref=receipt["dispatch_ref"], object="item-7", recipients="team-2", account="writer")
    request["explore"]["run_id"] = "reopened"
    recovery, after = start(tmp_path,request,"standalone")
    assert after == events
    assert [s["step_id"] for s in recovery["not_executed"]] == ["check","ready","denied"]
    assert row["dispatch_outcome"] == ("returned" if landing=="redirect" else "unconfirmed")
    assert recovery["unconfirmed_steps"] == [{"step_id":"navigate","dispatch":"dispatched"}]
    journal = Path(result["consent"]["journal"])
    entries = list(map(json.loads,journal.read_text(encoding="utf8").splitlines()))
    primary, withheld = next(r["outcomes"] for r in entries if "outcomes" in r)
    assert primary["stopped_before"] == "check" and withheld["stopped_before"] == "denied"
    script.write_text(RUNNER.replace("{page,PlaywrightAgent",
        "{page,authorize:async()=>{event('authorize');return true},PlaywrightAgent").replace(
        "console.error(e);process.exitCode=1",
        "fs.writeFileSync('stage-output.json',JSON.stringify({error:e.message}))"),encoding="utf8")
    for case, wrong in [(primary,"navigate"),(primary,"denied"),(withheld,"check"),(withheld,"ready")]:
        before = case["stopped_before"]
        case["stopped_before"] = wrong
        journal.write_text("".join(json.dumps(e)+"\n" for e in entries),encoding="utf8")
        assert start(tmp_path,request,"standalone") == ({"error":"E_RECONCILE_STEP"},events)
        case["stopped_before"] = before


@pytest.mark.parametrize("damage", ["status","lost"])
def test_terminal_rejects_conflict_and_loss_of_both_read_witnesses(tmp_path,damage):
    result, events = start(tmp_path,approved(tmp_path),"standalone")
    assert events == ["model","write Send"]
    decision = result["consent"]
    receipt = decision["attempt"]
    journal = Path(decision["journal"])
    entries = list(map(json.loads,journal.read_text(encoding="utf8").splitlines()))
    terminal = next(r for r in entries if "outcomes" in r)
    summary = terminal["outcomes"][0]["steps"][1]
    assert summary["step_id"] == "check" and summary["status"] == "passed"
    read = evidence_file(receipt["snapshot"]) / "step-02.json"
    request = json.loads((tmp_path/"workflow-request.json").read_bytes())
    request["fixture_steps"] = json.loads((tmp_path/"steps.json").read_bytes())
    request["midscene_consent"]["instruction"] = dict(
        source="user", ref="later", text="Only reconcile.", mode="reconcile", run_id=receipt["run_id"],
        dispatch_ref=receipt["dispatch_ref"], object="item-7", recipients="team-2", account="writer")
    request["explore"]["run_id"] = "reopened"
    (tmp_path/"explore.cjs").write_text(RUNNER.replace("{page,PlaywrightAgent",
        "{page,authorize:async()=>{event('authorize');return true},PlaywrightAgent").replace(
        "console.error(e);process.exitCode=1",
        "fs.writeFileSync('stage-output.json',JSON.stringify({error:e.message}))"),encoding="utf8")
    def recover():
        journal.write_text("".join(json.dumps(e)+"\n" for e in entries),encoding="utf8")
        return start(tmp_path,request,"standalone")
    allowed, after = recover()
    assert allowed["not_executed"] == [] and after == events + ["authorize"]
    if damage=="status":
        case = terminal["outcomes"][0]
        for stop in ("check","send","another-case",None):
            case["stopped_before"] = stop
            assert recover() == ({"error":"E_RECONCILE_STEP"},after)
        del case["stopped_before"]
        summary["status"] = "failed"
    else:
        entries.remove(next(r for r in entries if "step_record" in r and r["step_id"]=="check"))
        read.rename(read.with_suffix(".lost"))
    assert recover() == ({"error":"E_RECONCILE_STEP"},after)


@pytest.mark.parametrize("assert_value", [False, True])
def test_read_reentry_uses_real_control_and_assertion_facts_without_copying_values(tmp_path, assert_value):
    req = approved(tmp_path)
    send, read = req["fixture_steps"][0]["steps"]
    read.pop("expect")
    grants = req["midscene_consent"]["instruction"]["decisions"]
    observations = [
        ("check", dict(observe=dict(control=dict(selector="#check")))),
        ("with_label", dict(observe=dict(control=dict(selector="#check",label="sample control")))),
        ("with_value", dict(observe=dict(control=dict(selector="#check",value="")))),
        ("visible", dict(observe=dict(visible=dict(selector="#check",text="ready")))),
        ("false_result", dict(expect=dict(selector="#absent",visible=False))),
        ("empty_value", dict(expect=dict(selector="#check",value=""))),
        ("missing", dict(observe=dict(control=dict(selector="#absent")))),
    ]
    if assert_value:
        observations[-1][1]["observe"]["control"].update(value="required",timeoutMs=80)
    steps = [dict(read,step_id=key,**options) for key,options in observations]
    req["fixture_steps"][0]["steps"] = [send,*steps]
    grants.update({s["step_id"]:s["permission"] for s in steps})
    script = tmp_path / "explore.cjs"
    script.write_text(RUNNER.replace("const cases=", """
page.locator=selector=>({
  count:()=>selector==='#absent'?0:1,isVisible:()=>true,innerText:()=> 'ready',inputValue:()=> '',
  and(){return this;},evaluate:()=>({label:'sample control',state:{checked:false}}),
  ariaSnapshot:()=>'- checkbox "sample control"'
});
const cases="""),encoding="utf8")
    req["explore"]["files"]["explore.cjs"] = sha(script)
    result, events = start(tmp_path,req,"standalone")
    assert events == ["model","write Send"]
    receipt = result["consent"]["attempt"]
    case = json.loads(Path(result["observations"]).read_bytes())["cases"][0]
    assert [s["status"] for s in case["steps"]] == ["passed"]*len(steps)+["failed" if assert_value else "blocked"]
    script.write_text(RUNNER.replace("{page,PlaywrightAgent","{page,authorize:async()=>true,PlaywrightAgent"),
                      encoding="utf8")
    req["midscene_consent"]["instruction"] = dict(
        source="user", ref="later", text="Only reconcile.", mode="reconcile", run_id=receipt["run_id"],
        dispatch_ref=receipt["dispatch_ref"], object="item-7", recipients="team-2", account="writer")
    req["explore"]["run_id"] = "reopened"
    recovery, after = start(tmp_path,req,"standalone")
    assert events == after
    assert [s["step_id"] for s in recovery["not_executed"]] == ["missing"]
    for i in range(2,len(steps)+2):
        raw = (evidence_file(receipt["snapshot"]) / f"step-{i:02}.json").read_bytes()
        assert json.loads(raw)["readback"] is (i<=len(steps))
        assert b"sample control" not in raw and b"ready" not in raw

def test_native_interactive_read_needs_model_grant_but_is_not_an_action(tmp_path, monkeypatch):
    from ui_test_core import workflow as wf
    req, plan, packets = interactive(tmp_path)
    owner, step = next((case, step) for case in plan["cases"] for step in case["steps"]
                       if not step["actions"] and not step.get("credential_entry"))
    owner["original_case"] = {"version": "1.3"}
    step["result_checks"] = [{"id": "test", "expected": "visible"}]
    seen = {}
    monkeypatch.setattr(wf, "evaluate_consent", lambda suite, project, data, result: seen.update(data))
    wf.initial_consent(None, tmp_path, req, {"request_sha256": "demo"}, packets, plan["cases"], interactive=True)
    item = next(c for c in seen["cases"] if c["id"] == owner["case_id"])
    read = next(s for s in item["steps"] if s["step_id"] == step["step_id"])
    assert read["operation"] == "read" and read["observe"]["write"] is None
    assert read.get("native_verification") is True
    assert all(not s.get("native_verification") for c in seen["cases"] for s in c["steps"]
               if s["step_id"] != step["step_id"])
