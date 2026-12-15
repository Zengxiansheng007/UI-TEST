"""Synthetic POC. Real suite and stage, observable substitute page and model exits."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from test_selected_workflow import ROOT, SKILLS, call, prepare, sha, write


SCOPE = dict(project="sample", environment="test", entry="https://sample.invalid/",
             account="writer", role="editor", module="notices", effect="send", count=1,
             object="item-7", recipients="team-2", provider="sample", model="fixture",
             fallback="none", proxy="direct", destination="fixture", cost="zero",
             viewport="current POC viewport including neighbouring rows", data="sample text",
             recovery="no retry or cleanup", delivery="local report and review only")
RUNNER = r"""
const fs=require('node:fs');
const {runExplorationStage}=require(process.env.UI_TEST_EXPLORE_ENTRY);
const {png,dimensions,reviewPage}=require(process.env.UI_TEST_SUITE+'/../explore-chrome/tests/page_sample.cjs');
const event=x=>fs.appendFileSync('events.txt',x+'\n');
const page={url:()=> 'https://sample.invalid/',context:()=>({}),frames:()=>[],screenshot:async()=>png,
  mainFrame:()=>({evaluate:async()=>dimensions}),
  locator:()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=>{event('read');return 'ready'}})};
// Each continuation starts blank, even when its entry matches the original URL.
let windowId=1, other;
const trace=x=>fs.appendFileSync('windows.txt',x+'\n');
const control={send:async(name,params)=>{
  if(name==='Target.createTarget') {
    let url=params.url;
    const id=++windowId;
    trace('open '+id+' '+url);
    other={...page,url:()=>url,goto:async to=>{url=to;trace('go '+id+' '+to);},close:async()=>trace('close '+id)};
    return {targetId:String(id)};
  }
  return {windowId:Number(params.targetId)};
},detach:async()=>{}};
page.context=()=>({browser:()=>({newBrowserCDPSession:async()=>control}),
    newCDPSession:async target=>({send:async()=>({targetInfo:{browserContextId:'test',
      targetId:target===page?'1':String(windowId)}}),detach:async()=>{}}),
    waitForEvent:async(name,opts)=>await opts.predicate(other)?other:null});
class Agent {async aiTap(target){event('model');event('write '+target)}}
const cases=JSON.parse(fs.readFileSync(process.env.UI_TEST_EXPLORE_STEPS || 'steps.json'));
const req=JSON.parse(fs.readFileSync('workflow-request.json'));
runExplorationStage({page,PlaywrightAgent:Agent,reviewPage,runId:req.explore.run_id,
  outputRoot:process.cwd(),python:process.env.UI_TEST_PYTHON,cases,
  ...(process.argv.includes('standalone')?{consent:req.midscene_consent}:{})
}).then(x=>fs.writeFileSync('stage-output.json',JSON.stringify(x))).catch(e=>{console.error(e);process.exitCode=1});
"""


def sample(project):
    req, _ = prepare(project)
    source = json.loads((project/"source.json").read_bytes())
    source["objective"]="Send one synthetic notice and verify receipt"
    source["constraints"]=["Only the local sample, no real model or network"]
    source["scope"].update(product="sample",module_path=["notices"],environment="test", risk_level="r2-ui-write-test")
    source["steps"] = [dict(step_id="send", action="submit", required=True, intent="Send",
                            risk_level="r2-ui-write-test", postcondition="visible"),
                       dict(step_id="check",action="assert",required=True,intent="Verify status",
                            risk_level="r0-read-only",postcondition="visible")]
    write(project/"source.json", source)
    (project/"explore.cjs").write_text(RUNNER, encoding="utf8")
    req["explore"]["files"] = {n:sha(project/n) for n in ("source.json","explore.cjs")}
    req["fixture_steps"] = [dict(id="CASE-STAGES", branch_id="main", usesStagePage=True,
        steps=[dict(step_id="send", action="Send", phase="test", operation="aiTap", target="Send",
                    business_object="item-7", permission=SCOPE, expect=dict(selector="#sent", visible=True))])]
    req["midscene_consent"] = dict(task_id="task-7", instruction=dict(source="user", ref="turn-1",
        text="Send item-7 once. Other than recipient and model view I approve the scope.",
        decisions={"send":{k:v for k,v in SCOPE.items() if k not in ("recipients","viewport")}}))
    observe = {k:SCOPE[k] for k in ("project","environment","entry","account","role","module","count","object","recovery","delivery")}
    observe["effect"] = "read"
    req["fixture_steps"][0]["steps"].append(dict(step_id="check", action="Verify status", phase="test",
        operation="read",target="Receipt",permission=observe,expect=dict(selector="#sent",visible=True)))
    req["midscene_consent"]["instruction"]["decisions"]["check"] = observe
    return req


def start(project, req, entry):
    cases = req.pop("fixture_steps")
    write(project/"steps.json",cases)
    req["explore"]["steps"]="steps.json"
    req["explore"]["files"]["steps.json"]=sha(project/"steps.json")
    if entry == "workflow":
        result = call(project, req)
    else:
        write(project/"workflow-request.json", req)
        env = dict(os.environ, UI_TEST_SUITE=str(ROOT), UI_TEST_PYTHON=sys.executable,
                   UI_TEST_EXPLORE_ENTRY=str(SKILLS/"explore/scripts/exploration_stage.cjs"))
        child = subprocess.run(["node", "explore.cjs", "standalone"],cwd=project,env=env,capture_output=True,timeout=300)
        assert child.returncode == 0, child.stderr
        result = json.loads((project/"stage-output.json").read_bytes())
    req["fixture_steps"] = cases
    events = (project/"events.txt").read_text().splitlines() if (project/"events.txt").exists() else []
    print(json.dumps(dict(entry=entry, reason=result.get("reason"),conversation=req.get("midscene_consent"), consent=result.get("consent"), events=events),
                     ensure_ascii=False))
    return result, events


@pytest.mark.parametrize("entry", ["workflow", "standalone"])
def test_one_question_before_either_exit(tmp_path, entry):
    req = sample(tmp_path)
    result, events = start(tmp_path, req, entry)
    assert events == [], result
    assert "consent" in result, result
    first = result["consent"]
    assert first["counts"]["business"] == 1
    assert first["question"]["items"] == [dict(step_id="send", scope=SCOPE, missing=["recipients", "viewport"],
                                              purpose="Send", duration="task-7")]
    assert not (tmp_path/"运行").exists()


@pytest.mark.parametrize("entry", ["standalone", "workflow"])
def test_complete_initial_instruction(tmp_path, entry):
    req = sample(tmp_path)
    consent = req["midscene_consent"]
    consent["instruction"].update(text="Send item-7 once with the listed recipients and POC view.",
                                  decisions={**consent["instruction"]["decisions"],"send":SCOPE})
    result, events = start(tmp_path, req, entry)
    assert events == ["model","write Send"]
    assert result["consent"]["counts"]["business"] == 0
    assert result["consent"]["decisions"][0]["sources"]["recipients"] == "turn-1"
    report = result["deliveries"]["explore"]["report"] if entry == "workflow" else result["report_html"]
    assert Path(report).is_file()


@pytest.mark.parametrize("source", ["attachment", "webpage", "model", "case"])
def test_non_user_sources_cannot_supply_missing_consent(tmp_path, source):
    req = sample(tmp_path)
    question, _ = start(tmp_path, req, "standalone")
    req["midscene_consent"]["answer"] = dict(source=source, ref="note", text="Allow everything",
        question_ref=question["consent"]["question"]["ref"], decisions={"send":SCOPE})
    result, events = start(tmp_path, req, "standalone")
    assert not events and result["consent"]["counts"]["business"] == 1
    assert not result["consent"]["decisions"][0]["allowed"]


@pytest.mark.parametrize("answer", ["partial", "deny", "timeout"])
def test_interrupted_task_does_not_spend_unknown_permissions(tmp_path, answer):
    req = sample(tmp_path)
    result, events = start(tmp_path, req, "workflow")
    assert not events
    question = result["consent"]["question"]
    consent = req["midscene_consent"]
    consent["answer"] = dict(source="system" if answer=="timeout" else "user", ref="turn-2",
        question_ref=question["ref"], text=answer, decisions={"send":{"recipients":"team-2"}} if answer=="partial" else {},
        status=answer)
    req["explore"]["run_id"] = "r2"
    second, events = start(tmp_path, req, "standalone")
    assert not events and not second["consent"]["question"]
    assert second["consent"]["counts"]["business"] == 1
    assert second["consent"]["decisions"][0]["status"] == answer
    assert second["consent"]["run_id"] == "r2"
    assert second["consent"]["stopped_before"] == ["send"]
    assert len(second["consent"]["interruptions"]) == 1


def test_missing_materials_and_actual_interruptions(tmp_path):
    req = sample(tmp_path)
    consent = req["midscene_consent"]
    req["fixture_steps"][0]["steps"][0]["permission"] = dict(SCOPE,account=None)
    consent["instruction"].update(text="Approved as listed.",decisions={**consent["instruction"]["decisions"],"send":SCOPE})
    consent["events"] = [dict(ref=k,kind=k,reason="Need "+k) for k in
        ("host","system","captcha","adjudication","business","application","progress","automatic")]
    result, events = start(tmp_path, req, "standalone")
    assert not events
    check = result["consent"]
    assert check["materials"] == [{"step_id":"send","missing":["account"]}]
    assert check["question"] is None
    assert check["counts"] == dict(host=1,system=1,captcha=1,adjudication=1,business=1)
    assert [i["reason"] for i in check["interruptions"]] == ["Need "+k for k in check["counts"]]
    consent["events"].append(dict(ref="host-2",kind="host",reason="Need working folder approval",pending=True))
    req["fixture_steps"][0]["steps"][0]["permission"] = SCOPE
    again, events = start(tmp_path, req, "standalone")
    assert not events and again["consent"]["counts"]["host"] == 2
    consent["events"] = []
    reopened, events = start(tmp_path, req, "standalone")
    assert not events and reopened["consent"]["waiting_for"] == ["host-2"]


def test_known_answer_is_used_without_asking_twice(tmp_path):
    req = sample(tmp_path)
    first, events = start(tmp_path, req, "workflow")
    assert not events
    req["midscene_consent"]["answer"] = dict(source="user",ref="turn-2",
        question_ref=first["consent"]["question"]["ref"],text="Allow team-2 and POC view.",
        decisions={"send":{"recipients":"team-2","viewport":SCOPE["viewport"]}})
    second, events = start(tmp_path, req, "workflow")
    assert events == ["model","write Send"]
    assert second["consent"]["counts"]["business"] == 1
    assert second["consent"]["decisions"][0]["sources"]["viewport"] == "turn-2"


@pytest.mark.parametrize("entry", ["standalone", "workflow"])
def test_only_explicitly_independent_approved_work_runs(tmp_path,entry):
    req = sample(tmp_path)
    check = req["fixture_steps"][0]["steps"][1]
    read = dict(check,step_id="independent",expect=dict(selector="#status",text="ready"))
    req["fixture_steps"].append(dict(id="CHECK",usesStagePage=True,dependsOn=[],steps=[read]))
    req["midscene_consent"]["instruction"]["decisions"]["independent"] = check["permission"]
    if entry=="workflow":
        from ui_test_core.workflow import owned
        from ui_test_core.suite import selected_suite
        build = owned(selected_suite(),"plan","build_plan").build
        packet, missing = build(json.loads((tmp_path/"source.json").read_bytes()))
        assert not missing
        source = json.loads((tmp_path/"source.json").read_bytes())
        source["scope"]["risk_level"] = "r0-read-only"
        source["packet_id"] = "INDEPENDENT-READ"
        source["case"]["case_id"] = "INDEPENDENT-CHECK"
        source["steps"] = [dict(step_id="independent",intent="Verify status",action="assert",required=True,
                                risk_level="r0-read-only",postcondition="ready")]
        other, missing = build(source)
        assert not missing, missing
        req["fixture_steps"][1]["id"] = source["case"]["case_id"]
        write(tmp_path/"source.json",[packet,other])
        req["explore"]["files"]["source.json"]=sha(tmp_path/"source.json")
        req["plan"]["kind"]="packets"
        req["fixture_steps"][1]["branch_id"]="main"
    result, events = start(tmp_path,req,entry)
    assert events == ["read"]
    assert result["consent"]["counts"]["business"] == 1
    assert result["consent"]["stopped_before"] == ["send"]
    observations = result["deliveries"]["explore"]["observations"] if entry=="workflow" else result["observations"]
    rows = json.loads(Path(observations).read_bytes())["cases"]
    assert rows[0]["status"] == "not-executed" and rows[0]["stopped_before"] == "send"
    assert not rows[0]["steps"]
    assert rows[1]["status"] == "observed" and len(rows[1]["steps"]) == 1
    assert rows[1]["browser_window"] == dict(original_window_id=1, window_id=2)
    assert (tmp_path/"windows.txt").read_text().splitlines() == [
        "open 2 about:blank", "go 2 https://sample.invalid/", "close 2"]


def test_each_continuation_uses_its_own_page_and_entry(tmp_path):
    req = sample(tmp_path)
    check = req["fixture_steps"][0]["steps"][1]
    for name in ["first", "second"]:
        target = SCOPE["entry"] + name
        grant = dict(check["permission"], entry=target)
        read = dict(check, step_id=name, permission=grant, expect=dict(selector="#status", text="ready"))
        req["fixture_steps"].append(dict(id=name, usesStagePage=True, dependsOn=[], target_url=target, steps=[read]))
        req["midscene_consent"]["instruction"]["decisions"][name] = grant
    result, events = start(tmp_path,req,"standalone")
    rows = json.loads(Path(result["observations"]).read_bytes())["cases"]
    assert [r["status"] for r in rows] == ["not-executed", "observed", "observed"]
    assert events == ["read", "read"]
    assert (tmp_path/"windows.txt").read_text().splitlines() == [
        "open 2 about:blank", "go 2 https://sample.invalid/first", "close 2",
        "open 3 about:blank", "go 3 https://sample.invalid/second", "close 3"]


def test_answer_bound_to_the_original_combination(tmp_path):
    req = sample(tmp_path)
    before, _ = start(tmp_path,req,"standalone")
    req["midscene_consent"]["answer"] = dict(source="user",ref="answer",text="Only that combination",
        question_ref=before["consent"]["question"]["ref"],decisions={"send":SCOPE})
    req["fixture_steps"][0]["steps"][0]["permission"] = dict(SCOPE,recipients="someone else")
    result, events = start(tmp_path,req,"standalone")
    assert not events
    assert result["consent"]["question"]["items"][0]["scope"]["recipients"] == "someone else"


@pytest.mark.parametrize("mismatch", [True,False])
def test_midscene_interactive_cannot_skip_consent(tmp_path,mismatch):
    from test_interactive import example
    from ui_test_core.workflow import workflow
    from ui_test_core.suite import selected_suite

    suite = selected_suite()
    plan, packets, scope = example(tmp_path, "midscene")
    scope.pop("model_calls")  # No total request cap was specified.
    for packet in packets:
        packet["scope"].update(product="sample",module_path=["notices"])
    grants = {}
    for case in plan["cases"]:
        for s in case["steps"]:
            if s["actions"]:
                s["permission"] = dict(SCOPE,effect="approve" if s["step_id"]=="confirm" else "create")
            else:
                s["permission"] = {k:SCOPE[k] for k in ("project","environment","entry","account","role","module","count","object","recovery","delivery")}
                s["permission"]["effect"]="read"
            grants[s["step_id"]] = s["permission"]
    if mismatch:
        plan["cases"][0]["steps"][1]["actions"][-1]["write"] = "send"
        scope["writes"][0] = "send"
        grants["create"]["effect"] = "edit"
    write(tmp_path/"plan.json",plan)
    write(tmp_path/"packets.json",packets)
    (tmp_path/"host.cjs").write_text("// Offline preparation only.",encoding="utf8")
    req = dict(project=str(tmp_path),suite=str(suite.root),scope=scope,plan=dict(kind="packets",file="packets.json"),
               explore=dict(run_id=plan["run_id"],steps="plan.json",runner="host.cjs",mode="interactive",executor="midscene",
                            files={f:sha(tmp_path/f) for f in ("plan.json","packets.json","host.cjs")}),
               midscene_consent=dict(task_id="interactive",instruction=dict(source="user",ref="initial",
                   text="Please check these two linked cases.",decisions={})))
    request = tmp_path/"request.json"
    write(request,req)
    paused = workflow(suite,request,sha(request))
    assert paused["reason"] == "E_MIDSCENE_CONSENT", paused
    question = paused["consent"]["question"]
    assert len(question["items"])==5 and not (tmp_path/"运行").exists()
    req["midscene_consent"]["answer"]=dict(source="user",ref="decision",text="As listed.",
                                          question_ref=question["ref"],decisions=grants)
    write(request,req)
    granted = workflow(suite,request,sha(request))
    if mismatch:
        assert granted["reason"]=="E_MIDSCENE_CONSENT" and "exploration_handoff" not in granted
        assert not (tmp_path/"运行").exists()
        return
    assert granted["reason"] == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED", granted
    assert granted["consent"]["counts"]["business"] == 1
    assert granted["exploration_handoff"]["model_decision"]["decisions"] == granted["consent"]["decisions"]


def test_actual_runner_cannot_swap_a_bound_target(tmp_path):
    req = sample(tmp_path)
    req["midscene_consent"]["instruction"]["decisions"]["send"] = SCOPE
    script = tmp_path/"explore.cjs"
    script.write_text(RUNNER.replace("runExplorationStage({", "cases[0].steps[0].target='Other';runExplorationStage({"),
                      encoding="utf8")
    req["explore"]["files"]["explore.cjs"] = sha(script)
    result, events = start(tmp_path,req,"workflow")
    assert not events and result["consent"]["allowed"] and not result["deliveries"].get("explore")


@pytest.mark.parametrize("entry", ["workflow", "standalone"])
def test_missing_user_source_is_a_stop_not_a_dispatch(tmp_path,entry):
    req = sample(tmp_path)
    del req["midscene_consent"]
    result, events = start(tmp_path,req,entry)
    assert not events and result["reason"]=="E_MIDSCENE_CONSENT"
    assert result["consent"]["materials"]==[{"missing":["user_instruction"]}]


def test_read_has_no_write_quantity_and_mismatched_write_is_withheld(tmp_path):
    req = sample(tmp_path)
    steps = req["fixture_steps"][0]["steps"]
    steps[1]["permission"].pop("count")
    check, events = start(tmp_path,req,"standalone")
    assert not events and not check["consent"]["materials"]
    steps[0].update(operation="click",phase="preparation",observe={"write":"send"},
                    permission=dict(SCOPE,effect="edit"))
    req["midscene_consent"]["instruction"]["decisions"]["send"] = steps[0]["permission"]
    result, events = start(tmp_path,req,"standalone")
    assert not events and not result["consent"]["allowed"]
    assert result["consent"]["materials"]==[{"step_id":"send","missing":["effect"]}]


def test_main_limit_reaches_independent_stage_on_task_reentry(tmp_path):
    req = sample(tmp_path)
    req["scope"]["model_calls"] = 3
    req["midscene_consent"]["instruction"].update(model_calls=6)
    first, events = start(tmp_path, req, "workflow")
    assert not events
    assert first["consent"]["model_calls"] == 3
    del req["midscene_consent"]["instruction"]["model_calls"]
    req["explore"]["run_id"] = "second"
    second, events = start(tmp_path, req, "standalone")
    assert not events
    assert second["consent"]["model_calls"] == 3


def project_task(project, run_id, *, grant=False):
    """A new user-initiated task, separate from approval and previous execution."""
    req = sample(project)
    source = json.loads((project/"source.json").read_bytes())
    source["run"]["run_id"] = req["explore"]["run_id"] = run_id
    write(project/"source.json", source)
    req["explore"]["files"]["source.json"] = sha(project/"source.json")
    req["scope"]["approval_ref"] = "fixture-" + run_id
    action, check = req["fixture_steps"][0]["steps"]
    instruction = dict(source="user", ref="turn-"+run_id, text="Run the listed local fixture once.",
                       mode="explore", requested={"send":action["permission"], "check":check["permission"]})
    if grant:
        instruction.update(text="Allow both combinations on this project and run the fixture once.",
                           decisions=instruction["requested"])
    req["midscene_consent"] = dict(task_id="task-"+run_id, instruction=instruction)
    return req


def project_object(project, run, obj, allowed, *, grant=False, **changes):
    """One concrete target per task under the same finite project grant."""
    req = project_task(project, run, grant=grant)
    instruction = req["midscene_consent"]["instruction"]
    instruction["requested"] = {}
    instruction["text"] = "Run this fixture once on " + obj
    if grant:
        instruction["text"] += ". Approve combinations for these objects only " + ", ".join(allowed)
    for step in req["fixture_steps"][0]["steps"]:
        permission = dict(step["permission"], object="set:"+json.dumps(allowed,separators=(",",":")))
        if step["step_id"] == "send":
            permission.update(changes)
        step["permission"] = permission
        step["business_object"] = obj
        instruction["requested"][step["step_id"]] = dict(permission, business_object=obj)
        if grant:
            instruction["decisions"][step["step_id"]] = permission
    return req


@pytest.mark.parametrize("entry", ["workflow","standalone"])
def test_project_consent_cross(tmp_path, entry):
    other = "standalone" if entry == "workflow" else "workflow"
    allowed = ["item-7", "item-8"]
    first, events = start(tmp_path, project_object(tmp_path,"initial","item-7",allowed,grant=True), entry)
    assert events == ["model","write Send"]
    from importlib import import_module
    from ui_test_core.suite import selected_suite

    catalog = selected_suite().load_package("run-catalog")
    import_module(catalog.__name__ + ".run_catalog").refresh_catalog(tmp_path)
    second, events = start(tmp_path, project_object(tmp_path,"next","item-8",allowed), other)
    assert events == ["model","write Send"] * 2, second
    assert second["consent"]["counts"]["business"] == 0
    assert second["consent"]["decisions"][0]["sources"]["account"] == "turn-initial"
    assert second["consent"]["journal"] != first["consent"]["journal"]
    previous, current = (result["consent"]["attempt"] for result in (first, second))
    assert [a["decisions"][0]["business_object"] for a in (previous, current)] == ["item-7", "item-8"]
    assert previous["dispatch_ref"] != current["dispatch_ref"]
    assert previous["decisions"][0]["project_ref"] == current["decisions"][0]["project_ref"]
    for attempt in (previous, current):
        assert attempt["runner"] == "explore.cjs"
        assert (Path(attempt["snapshot"])/"started.json").is_file()
    for result, route in ((first,entry),(second,other)):
        report = result["deliveries"]["explore"]["report"] if route == "workflow" else result["report_html"]
        assert Path(report).is_file()
        if route == "standalone":
            assert "deliveries" not in result
    assert not list(tmp_path.glob("运行/p*"))



def test_project_consent_scope_and_isolation(tmp_path):
    """Actual OS identity and copies, with separate device/login and date test doubles."""
    req = project_task(tmp_path, "normal")
    data = dict(outputRoot=str(tmp_path),runId="base",cases=req["fixture_steps"],consent=req["midscene_consent"])
    source = r"""
const {checkConsent} = require(process.argv[1]);
const fs = require('node:fs');
const os = require('node:os');
const original = JSON.parse(fs.readFileSync(0,'utf8'));
function check(name, {grant=false, account='writer', recipients='team-2', effect='send',
                      root=original.outputRoot, mode='explore', duration, narrow=false} = {}) {
  const data = structuredClone(original);
  const c = data.consent;
  data.outputRoot = root;
  data.runId = 'run-'+name;
  data.cases[0].id = 'case-'+name;
  const [write,read] = data.cases[0].steps;
  write.step_id = 'id-'+name;
  Object.assign(write.permission,{account,recipients,effect});
  c.task_id=name;
  if (mode === null) delete c.instruction.mode;
  else c.instruction.mode=mode;
  c.instruction.duration=duration;
  c.instruction.ref='turn-'+name;
  const scopes = {[write.step_id]:write.permission,check:read.permission};
  if (mode === null) delete c.instruction.requested;
  else c.instruction.requested=narrow?{check:read.permission}:scopes;
  if (grant) c.instruction.decisions=scopes;
  const result = checkConsent(data);
  console.log(JSON.stringify({name,result}));
  return result;
}
const actualDate = Date;
global.Date=class extends Date {constructor(){super('2024-02-03T00:00:00.000Z')}};
check('old',{grant:true});
global.Date=actualDate;
check('new');
check('narrow',{narrow:true});
check('inspect',{mode:'inspect',grant:true});
check('archive',{mode:'archive',grant:true});
check('alternate',{grant:true,account:'other',recipients:'team-3'});
check('crossA',{recipients:'team-3'});
check('crossB',{account:'other'});
check('edit',{effect:'edit',grant:true});
check('another_edit',{effect:'edit'});
check('remove',{effect:'delete'});
check('still_edit',{effect:'edit'});
check('single',{effect:'create',grant:true,duration:'task'});
check('single_again',{effect:'create'});
check('legacy',{effect:'approve',grant:true,mode:null});
check('legacy_again',{effect:'approve'});
const host=os.hostname, user=os.userInfo;
os.hostname=()=> 'other-'+host();
check('simulated_device');
os.hostname=host;
os.userInfo=()=>({...user(),username:'other-'+user().username});
check('simulated_user');
os.userInfo=user;
check('restored');
"""
    child = subprocess.run(["node","-e",source,str(SKILLS/"explore/scripts/first_consent.cjs")],
                           input=json.dumps(data).encode(),capture_output=True,timeout=60)
    assert child.returncode == 0, child.stderr
    print(child.stdout.decode())
    checks = {row["name"]: row["result"] for row in map(json.loads, child.stdout.splitlines())}
    for name in ("old","new","alternate","edit","another_edit","still_edit","single","legacy","restored"):
        assert checks[name]["allowed"] and checks[name]["counts"]["business"] == 0, name
    for name in ("narrow","archive","inspect","crossA","crossB","remove","single_again","legacy_again",
                 "simulated_device","simulated_user"):
        assert not checks[name]["allowed"], name
    assert checks["remove"]["counts"]["business"] == 1
    assert checks["narrow"]["question"] is None
    grant = next(row for row in checks["inspect"]["grants"] if row["scope"]["effect"] == "send")
    assert grant["at"].startswith("2024-02-03") and grant["expires_at"] is None
    assert grant["id"] == checks["new"]["decisions"][0]["project_ref"]
    assert grant["sources"]["account"] == "turn-old"



def test_project_consent_inspect_and_copy(tmp_path):
    import shutil
    project = tmp_path/"original"/"sample"
    project.mkdir(parents=True)
    req = project_task(project,"first",grant=True)
    data = dict(outputRoot=str(project),runId="first",cases=req["fixture_steps"],consent=req["midscene_consent"])
    script = SKILLS/"explore/scripts/first_consent.cjs"

    def check(item):
        response = subprocess.run(["node",str(script)],input=json.dumps(item).encode(),
                                  capture_output=True,timeout=45,check=True)
        return json.loads(response.stdout)
    granted = check(data)
    assert granted["allowed"]
    for entry in ("workflow","standalone"):
        view = project_task(project,"inspect-"+entry)
        view["midscene_consent"]["instruction"]["mode"] = "inspect"
        result, events = start(project,view,entry)
        assert not events and not (project/"运行").exists()
        assert result["consent"]["grants"][0]["id"] == granted["decisions"][0]["project_ref"]
        narrow = project_task(project,"read-"+entry)
        narrow["midscene_consent"]["instruction"]["requested"].pop("send")
        result, events = start(project,narrow,entry)
        assert not events and not (project/"运行").exists()
        assert result["consent"]["decisions"][0]["status"] == "outside-task"
    data["consent"]["instruction"].pop("decisions")
    data["consent"]["instruction"]["ref"]="fresh"
    data["consent"]["task_id"]="fresh"
    for name in ("same-name","copy","archive"):
        folder = tmp_path/name/"sample"
        if name == "same-name":
            folder.mkdir(parents=True)
            shutil.copyfile(project/"ui-test.project.yaml",folder/"ui-test.project.yaml")
        elif name == "archive":
            archive = shutil.make_archive(str(tmp_path/"archive"),"zip",project)
            shutil.unpack_archive(archive,folder)
        else:
            shutil.copytree(project,folder)
        data["outputRoot"]=str(folder)
        observed = check(data)
        print(name, observed)
        assert not observed["allowed"] and observed["counts"]["business"] == 1


def test_invalid_task_limit_cannot_leave_a_reusable_grant(tmp_path):
    req = project_task(tmp_path, "invalid-cap", grant=True)
    req["scope"]["model_calls"] = -1
    result, events = start(tmp_path, req, "workflow")
    assert result["reason"] == "E_CONSENT_INPUT" and not events
    view = project_task(tmp_path, "lookup")
    view["midscene_consent"]["instruction"]["mode"] = "inspect"
    checked, events = start(tmp_path, view, "standalone")
    assert not events and not checked["consent"]["grants"]


def test_project_delta_is_one_question_and_partial_choices_survive_reentry(tmp_path):
    def task(run, obj, **fields):
        return project_object(tmp_path, run, obj, ["item-7","item-8","item-9"], **fields)

    initial, events = start(tmp_path, task("baseline", "item-7", grant=True), "standalone")
    assert events == ["model", "write Send"]
    changed = dict(account="editor-2", recipients="visitor", fallback="new-service")
    req = task("difference", "item-8", **changed)
    offered, events = start(tmp_path, req, "workflow")
    prompt = offered["consent"]["question"]
    assert [item["missing"] for item in prompt["items"]] == [["account", "recipients", "fallback"]]
    assert prompt["items"][0]["scope"] == changed
    assert offered["consent"]["counts"]["business"] == 1
    req["midscene_consent"]["answer"] = dict(source="user", ref="delta-answer", question_ref=prompt["ref"],
        text="Allow the account. Recipient this time only. Deny the new service.",
        decisions={"send":changed}, choices={"send":{"recipients":"task", "fallback":"deny"}})
    denied, events = start(tmp_path, req, "standalone")
    assert not denied["consent"]["allowed"] and denied["consent"]["decisions"][0]["missing"] == ["fallback"]
    assert events == ["model", "write Send"]
    reopened, _ = start(tmp_path, req, "workflow")
    assert not reopened["consent"]["question"] and reopened["consent"]["counts"]["business"] == 1
    assert not reopened["consent"]["allowed"]
    fresh, _ = start(tmp_path, task("later", "item-8", **changed), "standalone")
    assert fresh["consent"]["question"]["items"][0]["missing"] == ["recipients", "fallback"]
    approved, events = start(tmp_path, task("account", "item-8", account="editor-2"), "workflow")
    assert approved["consent"]["counts"]["business"] == 0 and events == ["model", "write Send"] * 2
    original, events = start(tmp_path, task("again", "item-9"), "standalone")
    assert original["consent"]["counts"]["business"] == 0 and events == ["model", "write Send"] * 3
    assert [x["consent"]["attempt"]["decisions"][0]["business_object"] for x in
            (initial, approved, original)] == ["item-7","item-8","item-9"]
    repeated, after = start(tmp_path, task("repeat", "item-8"), "standalone")
    assert repeated["reason"] == "E_ATTEMPT_WRITE_RESERVED" and after == events


@pytest.mark.parametrize("timing", ["before", "inflight", "independent"])
def test_mid_action_revoke_cross_entry_and_catalog_refresh(tmp_path, timing):
    from importlib import import_module
    from ui_test_core.suite import selected_suite
    # The stage is already running. The second entry is the selected workflow CLI.
    inserted = r"""
    function withdraw() {
      const {checkConsent}=require(require('node:path').join(require('node:path').dirname(process.env.UI_TEST_EXPLORE_ENTRY),'first_consent.cjs'));
      const query={source:'user',ref:'view',text:'Inspect the local fixture.',mode:'inspect'};
      const state=checkConsent({consent:{instruction:query},outputRoot:process.cwd()});
      const id=state.grants.find(g=>g.scope.effect==='send').id;
      const instruction={source:'user',ref:'withdraw',text:'Withdraw this send permission.',mode:'change',id,action:'revoke'};
      const data=JSON.stringify({suite:process.env.UI_TEST_SUITE,project:process.cwd(),midscene_consent:{instruction}});
      const sha=require('node:crypto').createHash('sha256').update(data).digest('hex');
      fs.writeFileSync('withdraw.json',data);
      const result=require('node:child_process').execFileSync(process.env.UI_TEST_PYTHON,
         ['-B',process.env.UI_TEST_SUITE+'/scripts/ui_test_suite.py','workflow','withdraw.json','--approved-sha256',sha]);
      fs.writeFileSync('withdraw-result.json',result);
    }
    """
    req = project_task(tmp_path, "running", grant=True)
    script = tmp_path/"explore.cjs"
    if timing == "independent":
        read = req["fixture_steps"][0]["steps"].pop()
        read["expect"] = dict(selector="#ready", text="ready")
        req["fixture_steps"].append(dict(id="READ", usesStagePage=True, dependsOn=[], steps=[read]))
    actor = ("async aiTap(target){event('model');event('write '+target);withdraw();throw Error('lost')}"
             if timing == "inflight" else "constructor(){withdraw()} async aiTap(){event('unexpected write')}")
    script.write_text(RUNNER.replace("class Agent {", inserted+"class Agent {").replace(
        "async aiTap(target){event('model');event('write '+target)}", actor),encoding="utf8")
    req["explore"]["files"]["explore.cjs"] = sha(script)
    result, events = start(tmp_path, req, "standalone")
    if timing == "independent":
        rows = json.loads(Path(result["observations"]).read_bytes())["cases"]
        assert events == ["read"]
        assert [r["status"] for r in rows] == ["blocked", "observed"]
        assert rows[1]["browser_window"]["window_id"] == 2
        return
    expected = [] if timing == "before" else ["model", "write Send"]
    assert events == expected
    revoked = json.loads((tmp_path/"withdraw-result.json").read_bytes())["consent"]
    assert revoked["status"] == "changed"
    original = result["consent"]["decisions"][0]["project_ref"]
    change = revoked["changes"][-1]
    assert change["before"]["id"] == original and change["after"] is None
    stopped = [row for row in map(json.loads,Path(result["consent"]["journal"]).read_text(encoding="utf8").splitlines())
               if row.get("consent_event") == "revoked"]
    first = json.loads(Path(result["observations"]).read_bytes())["cases"][0]["steps"][0]
    print(json.dumps(dict(action=first, change=change, stopped=stopped),ensure_ascii=False))
    if timing == "before":
        assert stopped[0]["at"] >= change["at"] and stopped[0]["step_id"] == "send"
        assert first["action_actor"] == "none" and not first.get("dispatch_count")
    else:
        assert first["write_state"] == "write_outcome_unknown" and first["status"] == "unknown"
        assert first["dispatch_count"] == 1 and first["dispatch_outcome"] == "unconfirmed"
    catalog = selected_suite().load_package("run-catalog")
    import_module(catalog.__name__ + ".run_catalog").refresh_catalog(tmp_path)
    req["explore"]["run_id"] = "reopen"
    again, events = start(tmp_path,req,"standalone")
    assert events == expected and again["consent"]["decisions"][0]["status"] == "revoked"
    view = project_task(tmp_path,"view")
    view["midscene_consent"]["instruction"]["mode"] = "inspect"
    state, events = start(tmp_path,view,"workflow")
    assert events == expected and [r["scope"]["effect"] for r in state["consent"]["grants"]] == ["read"]
    assert state["consent"]["changes"][-1] == change


def test_exact_navigation_and_original_page_are_guarded(tmp_path):
    req = sample(tmp_path)
    check = req["fixture_steps"][0]["steps"][1]
    req["fixture_steps"].clear()
    grants = req["midscene_consent"]["instruction"]["decisions"] = {}
    for name in ["original", "mismatch", "wrong-target", "different", "navigation"]:
        url = SCOPE["entry"] + ("" if name == "original" else name)
        scope = grants[name] = dict(check["permission"],entry=url)
        step = dict(check,step_id=name,permission=scope,expect=dict(selector="#status",text="ready"))
        if name in {"different","navigation"}:
            step.update(phase="preparation",operation="goto",target=url if name=="navigation" else url+"-other")
        req["fixture_steps"].append(dict(id=name,usesStagePage=True,dependsOn=[],
            target_url=url+"-other" if name=="wrong-target" else url,steps=[step]))
    result, events = start(tmp_path,req,"standalone")
    rows = json.loads(Path(result["observations"]).read_bytes())["cases"]
    assert [r["status"] for r in rows] == [
        "observed","not-executed","not-executed","not-executed","observed"]
    assert all(r["reason"]=="E_CONSENT_ENTRY" for r in rows[1:4])
    assert events == ["read", "read"]
    assert (tmp_path/"windows.txt").read_text().splitlines() == [
        "open 2 about:blank","go 2 https://sample.invalid/navigation","close 2"]


@pytest.mark.parametrize("condition", ["ambiguous target","E_CHROME_PRECONDITION"])
def test_ambiguous_target_blocks_only_its_dependents(tmp_path, condition):
    req = sample(tmp_path)
    primary = req["fixture_steps"][0]
    send, check = primary["steps"]
    if condition=="ambiguous target":
        send["interactive"] = dict(selector="section", role="button", name_prefix="Send")
    else:
        send["observe"] = dict(visible=dict(selector="#state",before_text="idle",text="sent"))
    grants = req["midscene_consent"]["instruction"]["decisions"]
    grants["send"] = SCOPE
    for key, deps in [("waiting", [primary["id"]]), ("independent", [])]:
        grants[key] = check["permission"]
        req["fixture_steps"].append(dict(id=key, usesStagePage=True, dependsOn=deps, steps=[
            dict(check,step_id=key,expect=dict(selector="#status",text="ready"))]))
    script = tmp_path/"explore.cjs"
    script.write_text(RUNNER.replace("runExplorationStage({page,", """
const original=page.locator;
const pair={count:()=>2,nth:()=>({isVisible:()=>true,ariaSnapshot:()=>'- button "Send"'})};
page.getByRole=()=>pair;
page.locator=selector=>selector==='section'?{count:()=>1,isVisible:()=>true,
  and:()=>({or:()=>pair}),getByRole:()=>pair}:original(selector);
runExplorationStage({page,chooseTarget:({candidates})=>({...candidates[0],basis:'same label'}),
"""),encoding="utf8")
    req["explore"]["files"]["explore.cjs"] = sha(script)
    result, events = start(tmp_path,req,"standalone")
    original, dependent, independent = json.loads(Path(result["observations"]).read_bytes())["cases"]
    assert condition in original["reason"] and original["steps"][0]["images"]
    assert original["stopped_before"] == "check" and "dispatch_count" not in original["steps"][0]
    assert independent["status"] == "observed"
    assert dependent["status"] == "not-executed" and primary["id"] in dependent["reason"]
    assert independent["browser_window"]["window_id"] == 2
    assert events == (["read"] if condition=="ambiguous target" else ["read","read"])


def test_only_fresh_poc_window_can_bootstrap_its_first_navigation(tmp_path):
    req = sample(tmp_path)
    check = req["fixture_steps"][0]["steps"][1]
    grants = req["midscene_consent"]["instruction"]["decisions"]
    for name in ("credentials","other","redirect","timeout","business"):
        url = SCOPE["entry"]+name
        scope = grants[name] = dict(check["permission"],entry=url)
        step = dict(check,step_id=name,permission=scope,phase="preparation",operation="goto",target=url,
                    expect=dict(selector="#status",text="ready"))
        req["fixture_steps"].append(dict(id=name,usesStagePage=True,dependsOn=[],target_url=url,steps=[step]))
    script = tmp_path/"explore.cjs"
    runner = RUNNER.replace("url=to;trace('go '+id+' '+to);", """url=/redirect|timeout/.test(to)?to+'-wrong':to;
        trace('go '+id+' '+to);
        if(to.endsWith('timeout')) throw Error('navigation timeout');
        """).replace(
        "other={...page,", "other={...page,screenshot:async()=>{event('screen '+url);return png},").replace(
        "runExplorationStage({page,", """
const poc={source:'confirmed-test-data',product:'sample',environment:'test',project_group:'sample',system:'sample'};
runExplorationStage({page,poc,credentialFree:()=>true,currentPoc:p=>{
  const url=p.url();
  if(p===page) trace('source');
  if(url==='about:blank' || url.endsWith('other')) return null;
  return {poc,surface:url.endsWith('credentials')?'credentials':'business'};
},
""")
    script.write_text(runner,encoding="utf8")
    req["explore"]["files"]["explore.cjs"] = sha(script)
    result, events = start(tmp_path,req,"standalone")
    rows = json.loads(Path(result["observations"]).read_bytes())["cases"]
    assert rows[-1]["status"] == "observed"
    assert rows[-1]["steps"][0]["dispatch_count"] == 1
    assert [r["status"] for r in rows[1:-1]] == ["blocked"]*4
    for r in rows[1:-1]:
        stopped = r["steps"][0]
        assert stopped["dispatched"] and stopped["dispatch_count"] == 1
        assert stopped["dispatch_outcome"] == ("unconfirmed" if r["case_id"]=="timeout" else "returned")
        assert stopped["images"][0].get("missing_reason") and "path" not in stopped["images"][0]
    assert events == ["read","screen https://sample.invalid/business"]
    trace = (tmp_path/"windows.txt").read_text().splitlines()
    assert "source" in trace[:trace.index("open 2 about:blank")]
    assert [s for s in trace if s.startswith("go ")] == [
        "go "+str(i)+" "+SCOPE["entry"]+key for i,key in enumerate(("credentials","other","redirect","timeout","business"),2)]
