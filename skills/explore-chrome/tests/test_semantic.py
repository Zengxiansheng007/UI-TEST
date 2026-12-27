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
const binding={pageId:9,targetId:'page',url:'http://127.0.0.1:8989/',timeOrigin:110};
let fired=false,n=0;
runChromeCase({project:output,output,plan_sha256,bound:{binding,async assertCurrent(){}},
  host:{source:'chrome-devtools-mcp',version:'controlled'},
  tools:['take_snapshot','evaluate_script','click'],call:async(tool,args)=>{
    const ref='call-'+(++n);
    if (tool==='evaluate_script') return {ref,text:JSON.stringify({...binding,clear:true})};
    if (tool==='click'){fired=true;return {ref};}
    return {ref,text:'uid=1_1 region "Filter"\\n  uid=1_2 button "Search"\\nuid=1_3 region "Result"\\n  uid=1_4 textbox "Site" value="'+(fired?'B':'A')+'"'};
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
