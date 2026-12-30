"""Controlled same-page MCP fixture through the actual reserved Chrome runner."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

DIR = Path(__file__).resolve().parents[1] / "scripts"
chrome = runpy.run_path(str(DIR / "publish.py"))
TARGET = dict(strategy="semantic", role="button", name="Search", area="Filter")
CHECK = dict(id="site", expected="B", area="Result", target="Site")
STEP = dict(action="click", step_id="lookup", intent="Filter", expected_result="B",
            risk_level="r0-read-only", verify={"native":True}, target=TARGET, result_checks=[CHECK])


def exercise(tmp_path, step=STEP):
    plan = dict(run_id="lookup", approval_ref="local", case_id="Q1", branch_id="main",
                attempt_ref="try", target_url="http://127.0.0.1:8989/", steps=[step])
    raw = json.dumps(plan).encode()
    digest = hashlib.sha256(raw).hexdigest()
    chrome["validate_plan"](raw, digest)
    (tmp_path / "chrome-plan.json").write_bytes(raw)
    (tmp_path / ".chrome-plan-approval.json").write_text(json.dumps(
        dict(run_id="lookup", approval_ref="local",plan_sha256=digest)))
    command = """
const {runChromeCase}=require('./chrome_step.cjs');
const [output,plan_sha256]=process.argv.slice(1);
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
let lines=0;
function snapshot(ref,args,text){
  const raw={content:[{type:'text',text}]};
  const started_at=new Date().toISOString(), ended_at=started_at;
  const line=JSON.stringify({ref,name:'take_snapshot',args,raw,started_at,ended_at});
  fs.appendFileSync(path.join(output,'original.jsonl'),line+'\\n');
  return {ref,text,source:{file:'original.jsonl',line:++lines,line_sha256:crypto.createHash('sha256').update(line).digest('hex')}};
}
const binding={pageId:9,targetId:'page',url:'http://127.0.0.1:8989/',timeOrigin:110};
let fired=false,n=0;
runChromeCase({project:output,output,plan_sha256,bound:{binding,async assertCurrent(){}},
  host:{source:'chrome-devtools-mcp',version:'controlled'},
  tools:['take_snapshot','evaluate_script','click'],call:async(tool,args)=>{
    const ref='call-'+(++n);
    if (tool==='evaluate_script') return {ref,text:JSON.stringify({...binding,clear:true})};
    if (tool==='click'){fired=true;return {ref};}
    return snapshot(ref,args,'uid=1_1 region "Filter"\\n  uid=1_2 button "Search"\\nuid=1_3 region "Result"\\n  uid=1_4 textbox "Site" value="'+(fired?'B':'A')+'"');
  }}).then(row=>console.log(JSON.stringify(row)));
"""
    receipt = json.loads(subprocess.check_output(["node", "-e", command, str(tmp_path), digest], cwd=DIR))
    receipt.update(run_id="lookup",plan_sha256=digest,started_at="2026-12-22T10:00:00Z",ended_at="2026-12-22T10:01:00Z")
    return lambda:chrome["build_batch"](tmp_path, plan, digest, receipt, check_observations=True),receipt


def test_reserved_receipt_contains_fresh_snapshot_and_no_secondary_verifier(tmp_path):
    build, receipt = exercise(tmp_path)
    case, = build()["cases"]
    step, = case["steps"]
    assert step["action_actor"] == "chrome-devtools-mcp"
    assert step["verification_actor"] == "codex"
    assert step["results"][0]["actual"] == "B"
    assert step["business_data"] == {}
    assert step["interface_result"]["status"] == "unknown"
    receipt["steps"][0]["readback"]["results"][0]["actual"] = "forged"
    with pytest.raises(ValueError):
        build()


def test_local_input_keeps_packet_write_risk_and_never_implies_submit_permission():
    plan = dict(STEP,action="fill",target=dict(TARGET,role="textbox",name="Key"),
                risk_level="r2-ui-write-test",value="needle")
    assert chrome["semantic_plan"](plan)
    assert not chrome["semantic_plan"](dict(STEP,risk_level="r2-ui-write-test"))
    assert not chrome["semantic_plan"](dict(plan,verify={"native":True,"write":{}}))


@pytest.mark.parametrize("source", ["codex-snapshot", "field"])
def test_chrome_rejects_midscene_read_hint_in_later_step_before_reserving(source):
    check = dict(CHECK, source=source, read_hint="Only the first row")
    plan = dict(run_id="lookup", approval_ref="local", case_id="Q1", branch_id="main",
                attempt_ref="try", target_url="http://127.0.0.1:8989/",
                steps=[STEP, dict(STEP, step_id="later", result_checks=[check])])
    raw = json.dumps(plan).encode()
    with pytest.raises(ValueError, match="read_hint"):
        chrome["validate_plan"](raw, hashlib.sha256(raw).hexdigest())


def test_batch_root_hint_stops_before_claim_and_corrected_plan_can_use_same_id(tmp_path):
    case = dict(case_id="Q1", branch_id="main", attempt_ref="try", steps=[STEP])
    original = dict(step_id="lookup", action="Filter", operation="click",
                    expected_result="B", result_checks=[CHECK])
    case["original_case"] = dict(version="1.3", case_id="Q1", source="fixture", steps=[original])
    batch = dict(run_id="lookup", approval_ref="local", target_url="http://127.0.0.1:8989/",
                 cases=[case], original_case=case["original_case"])
    rejected = dict(batch, original_case=dict(batch["original_case"], steps=[
        dict(original, result_checks=[dict(CHECK, read_hint="Only the first row")])]))
    path = tmp_path / "input.json"

    def prepare(plan):
        raw = json.dumps(plan).encode()
        path.write_bytes(raw)
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(DIR / "publish.py"),
                               "--suite", str(DIR.parents[1] / "ui-test"), "--project", str(tmp_path),
                               "prepare", str(path), "--approved-sha256", hashlib.sha256(raw).hexdigest()],
                              capture_output=True, timeout=30)

    result = prepare(rejected)
    assert result.returncode == 2 and b"read_hint" in result.stderr
    assert not (tmp_path / "运行").exists()
    raw = path.read_bytes()
    assert chrome["validate_plan"](raw, hashlib.sha256(raw).hexdigest(), archived=True) == rejected
    result = prepare(batch)
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout)["plan"]).read_bytes() == path.read_bytes()


def test_bound_batch_receipt_keeps_the_original_plan_on_first_seal_and_reopen(tmp_path):
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.suite import selected_suite

    # Historical reservation. No case opened and no action was dispatched.
    folder = ProjectLayout(tmp_path).reserve_run("explore-chrome", "lookup", exclusive=True)
    case = dict(case_id="Q1", branch_id="main", attempt_ref="try")
    plan = dict(run_id="lookup", approval_ref="local", target_url="http://127.0.0.1:8989/",
                cases=[dict(case, steps=[STEP])], original_case=dict(steps=[
                    dict(step_id="lookup", result_checks=[dict(CHECK, read_hint="First row")])]))
    raw = json.dumps(plan).encode()
    (folder / "chrome-plan.json").write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    approval = dict(run_id="lookup", approval_ref="local", plan_sha256=digest)
    path = folder / "chrome-receipt.json"
    receipt = dict(run_id="lookup", started_at="2025-01-01T00:00:00Z", ended_at="2025-01-01T00:00:01Z",
                   plan_sha256=digest, cases=[dict(case, steps=[], reason="Page unavailable")])
    path.write_bytes(json.dumps(receipt).encode())
    suite = selected_suite()
    with pytest.raises(ValueError, match="E_CHROME_PLAN_APPROVAL"):
        chrome["seal"](suite, tmp_path, path)
    (folder / ".chrome-plan-approval.json").write_bytes(json.dumps(approval).encode())
    path.write_bytes(json.dumps(dict(receipt, plan_sha256="other")).encode())
    with pytest.raises(ValueError, match="E_CHROME_RECEIPT_PLAN"):
        chrome["seal"](suite, tmp_path, path)
    assert not (folder / "observations.json").exists()
    path.write_bytes(json.dumps(receipt).encode())
    first = chrome["seal"](suite, tmp_path, path)
    source = Path(first["observations"]).read_bytes()
    assert json.loads(source)["cases"][0]["dispatch_count"] == 0
    assert chrome["seal"](suite, tmp_path, path)["observations"] == first["observations"]
    assert Path(first["observations"]).read_bytes() == source
    assert (folder / "chrome-plan.json").read_bytes() == raw


@pytest.mark.parametrize("operation", ["read", "click"])
def test_standard_snapshot_preserves_original_call_and_step(tmp_path, operation):
    from ui_test_core.native_results import qualified_ids
    approved = dict(STEP, action=operation, result_checks=[dict(CHECK, expected="A" if operation == "read" else "B")])
    build, receipt = exercise(tmp_path, approved)
    batch = build()
    case, = batch["cases"]
    step, = case["steps"]
    plan, = case["planned_steps"]
    assert step["status"] == "passed"
    assert (step["action_receipt_ref"] == step["native_trace"]["execution_ref"]) == (operation == "read")
    assert qualified_ids("explore-chrome", case, step, plan, tmp_path) == {"site"}

    # Only one standard read may use its own receipt. A post-click
    # observation must remain distinct, and a missing source is a gap.
    def rejected(**changes):
        assert not qualified_ids("explore-chrome", case, dict(step, **changes), plan, tmp_path), changes

    rejected(action_tool="click" if operation == "read" else "take_snapshot")
    rejected(action_actor="other")
    rejected(phase="test")
    rejected(operation="click" if operation == "read" else "read")
    rejected(dispatch_count=True)
    rejected(dispatch_count=2)
    rejected(selection_ref=step["native_trace"]["execution_ref"])
    rejected(subactions=[{"dispatched": True}])
    if operation == "read":
        rejected(write_result={"status": "accepted"})
    else:
        rejected(action_receipt_ref=step["native_trace"]["execution_ref"])
    source = tmp_path / "original.jsonl"
    raw = source.read_bytes()
    source.write_bytes(raw.replace(b"take_snapshot", b"edit_snapshot"))
    rejected()
    source.write_bytes(raw)
    path = tmp_path / "chrome-plan.json"
    path.write_bytes(path.read_bytes() + b" ")
    rejected()


@pytest.mark.parametrize("fault", ["other-step", "old", "no-source", "foreign-path", "other-call", "click-as-read"])
def test_unattributed_clock_or_action_is_not_a_current_read(tmp_path, fault):
    from ui_test_core.native_results import qualified_ids

    approved = dict(STEP, action="read", result_checks=[dict(CHECK, expected="A")])
    build, _ = exercise(tmp_path, approved)
    case, = build()["cases"]
    step, = case["steps"]
    plan, = case["planned_steps"]
    trace = step["native_trace"]
    capture = trace["capture"]
    if fault == "other-step":
        capture["step_id"] = "another"
    elif fault == "old":
        capture.update(started_at="2099-01-01T00:00:01Z", ended_at="2099-01-01T00:00:02Z")
    elif fault == "no-source":
        del trace["capture"]
    elif fault == "foreign-path":
        capture["source"]["file"] = "../" + tmp_path.name + "/original.jsonl"
    elif fault == "other-call":
        first = (tmp_path / "original.jsonl").read_bytes().splitlines()[0]
        capture["source"].update(line=1, line_sha256=hashlib.sha256(first).hexdigest())
    elif fault == "click-as-read":
        path = tmp_path / "chrome-plan.json"
        raw = json.loads(path.read_bytes())
        raw["steps"][0]["action"] = "click"
        path.write_text(json.dumps(raw), encoding="utf8")
        capture["plan_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()

    # Keep the inner assertion, fact and digest consistent with the damaged
    # capture so a stale hash cannot mask a missing ownership check.
    result, = step["results"]
    if "capture" not in trace:
        result["assertion"].pop("capture", None)
    result["assertion"].update(trace)
    evidence = result["evidence"]
    file = tmp_path / evidence["file"]
    fact, = json.loads(file.read_bytes())
    fact["assertion"] = result["assertion"]
    file.write_bytes(json.dumps([fact]).encode())
    evidence["sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
    assert not qualified_ids("explore-chrome", case, step, plan, tmp_path)
