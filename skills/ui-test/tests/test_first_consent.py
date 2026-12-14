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
