"""Synthetic page events, real reserved Chrome runner and publication projection."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import pytest

DIR = Path(__file__).resolve().parents[1] / "scripts"
chrome = runpy.run_path(str(DIR / "publish.py"))

RUN = r"""
const {runChromeCase}=require('./chrome_step.cjs');
const {beginSignals}=require('./technical.cjs');
const [output,plan_sha256,input]=process.argv.slice(1);
const {message,reply,monitor,final,changed,ambiguous,late}=JSON.parse(input);
const binding={pageId:9,targetId:'page',url:'http://127.0.0.1:8989/',timeOrigin:110};
const page=new (require('node:events').EventEmitter)();
page.mainFrame=()=>page;
const line='uid=1_1 region "Filter"\n  uid=1_2 row "T2"\n    uid=1_3 cell "T2"\n    uid=1_4 button "Save"\n    uid=1_5 textbox "State" value="draft"\n';
const req={url:()=>binding.url+'save',method:()=>'POST',frame:()=>page,
  redirectedFrom:()=>null,postData:()=>JSON.stringify({task:'T2'})};
let fired=0,n=0,after=0;
const bound={binding,async assertCurrent(){},
  async capturePage(output,entry){Object.assign(entry,{path:'controlled.png',capture_id:'stub-'+entry.step_id});}};
if (monitor) bound.beginSignals=(step,pending)=>beginSignals(page,page,step.verify,pending,binding);
runChromeCase({project:output,output,plan_sha256,bound,host:{source:'chrome-devtools-mcp',version:'controlled'},
  tools:['take_snapshot','evaluate_script','click'],call:async(tool,args)=>{
    const ref='call-'+(++n);
    if (tool==='evaluate_script') return {ref,text:JSON.stringify({...binding,clear:true})};
    if (tool==='click'){
      fired++;
      if(late) page.emit('request',req);
      if(reply){
        page.emit('request',req);
        page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,json:async()=>reply});
        page.emit('requestfinished',req);
      }
      return {ref};
    }
    if (!fired && ambiguous) return {ref,text:line+'  uid=1_6 status "Receipt" value="'+message+'"\n  uid=1_8 status "Receipt" value="ready"'};
    if (late && fired && after===2) {
      const lateReq=late==='other-request'?{...req}:req;
      page.emit('response',{request:()=>lateReq,status:()=>409,ok:()=>false,
        json:async()=>({task:late==='other-object'?'T20':'T2',accepted:false})});
    }
    const text=fired?(++after===1?message:final??message):'ready';
    const other='    uid=1_10 textbox "Identifier" value="T2"\n  uid=1_11 row "Other"\n    uid=1_12 cell "T3"\n    uid=1_13 cell "T2"\n    uid=1_14 textbox "State" value="draft"\n';
    return {ref,text:(changed && fired?line.replace('draft','published'):line)+other+'  uid=1_6 status "Receipt" value="'+text+'"'};
  }}).then(row=>console.log(JSON.stringify({row,fired,after})));
"""


def exercise(tmp_path, message, level="accepted", *, monitor=True, reply=None, unchanged=False, final=None,
             kind="business", changed=False, ambiguous=False, extra=None, late=None, state_cell=False):
    tmp_path = tmp_path / "project" / "run"
    tmp_path.mkdir(parents=True)
    checks = [dict(id="receipt", area="Filter", target="Receipt", expected=message, kind=kind)]
    if extra:
        checks.append(extra)
    if unchanged:
        checks.append(dict(id="unchanged", area="Filter", target="State", row=["T2"], expected="draft"))
    verify = dict(native=True, write=dict(level=level, allow_receipt_only=False),
                  response=dict(origin="http://127.0.0.1:8989", method="POST", pathname="/save", timeoutMs=80,
                                object=dict(source="json", key="task", value="T2"),
                                business=dict(key="accepted", value=level == "accepted")))
    step = dict(action="click", step_id="submit", intent="Save", expected_result=message,
                risk_level="r2-ui-write-test", verify=verify, result_checks=checks,
                target=dict(strategy="semantic", role="button", name="Save", area="Filter", row=["T2"]))
    plan = dict(run_id="save", approval_ref="local", case_id="Q1", branch_id="main",
                attempt_ref="try", target_url="http://127.0.0.1:8989/", steps=[step])
    if late:
        plan["steps"].append(dict(action="read", step_id="status", intent="Read", expected_result="draft",
                                  risk_level="r0-read-only", verify=dict(native=True), target=step["target"],
                                  result_checks=[dict(id="state", area="Filter", target="State", row=["T2"], expected="draft")]))
    runner = RUN
    if state_cell:
        prior = '    uid=1_3 cell "T2"'
        runner = runner.replace(prior, prior + r'\n    uid=1_15 cell "draft"')
        step["target"]["row"].append("draft")
        checks[-1]["row"].append("draft")
    raw = json.dumps(plan).encode()
    digest = hashlib.sha256(raw).hexdigest()
    chrome["validate_plan"](raw, digest)
    (tmp_path / "chrome-plan.json").write_bytes(raw)
    (tmp_path / ".chrome-plan-approval.json").write_text(json.dumps(
        dict(run_id="save", approval_ref="local", plan_sha256=digest)))
    data = dict(message=message, reply=reply, monitor=monitor, final=final, changed=changed, ambiguous=ambiguous, late=late)
    result = json.loads(subprocess.check_output(["node", "-e", runner, str(tmp_path), digest, json.dumps(data)], cwd=DIR))
    assert result["fired"] == 1, result['row']['steps'][0].get('reason')
    receipt = result["row"]
    receipt.update(run_id="save", plan_sha256=digest, started_at="2026-12-22T10:00:00Z", ended_at="2026-12-22T10:01:00Z")
    if late:
        return tmp_path, plan, digest, receipt
    def build():
        return chrome["build_batch"](tmp_path, plan, digest, receipt, check_observations=True)["cases"][0]["steps"][0]
    build.plan = step
    build.binding = receipt["binding"]
    return build, receipt["steps"][0], result["after"]


@pytest.mark.parametrize("level,message,expected", [
    ("rejected", "T2 正在处理", "unknown"),
    ("accepted", "T2 已送达", "unknown"),
    ("accepted", "诊断 T2 已受理", "unknown"),
    ("accepted", "T20 已受理", "unknown"),
    ("accepted", "T2 已拒绝", "failed"),
    ("rejected", "T2 已受理", "failed"),
    ("rejected", "T2 已拒绝", "unknown"),
    ("accepted", "T2 已受理", "passed"),
])
def test_effect_is_observed_not_copied(tmp_path, level, message, expected):
    build, raw, _ = exercise(tmp_path, message, level)
    assert raw["status"] == expected
    assert build()["status"] == expected


def test_expected_refusal_also_requires_unaffected_object(tmp_path):
    build, _, _ = exercise(tmp_path, "T2 已拒绝", "rejected", unchanged=True)
    step = build()
    assert step["status"] == "passed"
    assert step["write_result"]["required"] == {"unchanged": "passed"}


@pytest.mark.parametrize("reply", [None, dict(task="T20", accepted=False), dict(task="T2"), dict(task="T2", accepted=True)])
def test_visible_acceptance_needs_no_network_confirmation(tmp_path, reply):
    build, _, count = exercise(tmp_path, "T2 已受理", reply=reply)
    step = build()
    assert count == 1
    assert step["status"] == "passed"
    assert step["interface_result"]["status"] == ("passed" if reply and reply.get("accepted") else "insufficient")
    assert step["technical"]["coverage"]["network"] == "object"


@pytest.mark.parametrize("final,expected", [("T2 已受理", "unknown"), ("T2 已拒绝", "failed")])
def test_reliable_counterevidence_gets_one_readonly_recheck(tmp_path, final, expected):
    build, raw, count = exercise(tmp_path, "T2 已受理", reply=dict(task="T2", accepted=False), final=final)
    assert count == 2
    assert raw["status"] == expected
    step = build()
    assert step["interface_result"]["actual"] is False
    assert step["results"][0]["actual"] == "T2 已受理"
    assert step["write_result"]["recheck"]["actual"] == final
    assert step["status"] == expected


def test_publish_rejects_forged_acceptance_even_without_listener(tmp_path):
    build, raw, _ = exercise(tmp_path, "T2 已受理", monitor=False)
    assert build()["status"] == "passed"
    raw["readback"]["write_result"]["acceptance"] = "rejected"
    with pytest.raises(ValueError):
        build()


@pytest.mark.parametrize("kind", ["diagnostic", "technical"])
def test_a_non_business_check_cannot_certify_a_write(tmp_path, kind):
    build, _, _ = exercise(tmp_path, "T2 已受理", kind=kind)
    assert build()["status"] == "unknown"


def test_negative_case_cannot_ignore_a_changed_business_field(tmp_path):
    build, _, _ = exercise(tmp_path, "T2 已拒绝", "rejected", unchanged=True, changed=True)
    step = build()
    assert step["status"] == "failed"
    assert step["write_result"]["required"]["unchanged"] == "failed"

@pytest.mark.parametrize("target,row,expected", [
    ("Identifier", ["T2"], "T2"), ("State", ["T3", "T2"], "draft")
])
def test_other_state_cannot_prove_no_effect(tmp_path, target, row, expected):
    other = dict(id="unchanged", area="Filter", target=target, row=row, expected=expected)
    build, _, _ = exercise(tmp_path, "T2 已拒绝", "rejected", changed=True, extra=other)
    assert build()["status"] == "unknown"


def test_old_receipt_left_when_its_sibling_disappears(tmp_path):
    build, _, _ = exercise(tmp_path, "T2 已受理", ambiguous=True)
    assert build()["status"] == "unknown"


@pytest.mark.parametrize("kind", ["technical", "diagnostic"])
def test_missing_auxiliary_does_not_undo_a_known_receipt(tmp_path, kind):
    extra = dict(id="optional", kind=kind, area="Filter", target="Not present", expected="none")
    build, _, _ = exercise(tmp_path, "T2 已受理", extra=extra)
    result = build()
    assert result["status"] == "passed"
    assert result["results"][1]["status"] == "unreadable"

def test_old_native_receipt_only_reopens_under_existing_seal(tmp_path):
    build, row, _ = exercise(tmp_path, "T2 已受理")
    read = row["readback"]
    read.pop("object_id")
    check = chrome["semantic_proof"]
    with pytest.raises(ValueError, match="E_CHROME_NATIVE"):
        check(build.plan, row, build.binding, sealed_native=True)
    read["native_trace"].pop("native_version")
    with pytest.raises(ValueError, match="E_CHROME_NATIVE"):
        check(build.plan, row, build.binding)
    assert check(build.plan, row, build.binding, sealed_native=True)["write_result"]["object_id"] == "T2"
    read["write_result"]["object_id"] = "other"
    with pytest.raises(ValueError, match="E_CHROME_NATIVE"):
        check(build.plan, row, build.binding, sealed_native=True)


@pytest.mark.parametrize("mode", ["rejected", "other-request", "other-object"])
def test_late_native_response_stays_with_the_original_window(tmp_path, mode):
    output, plan, digest, receipt = exercise(tmp_path, "T2 已受理", late=mode)
    original, observed = receipt["steps"]
    interface = original["readback"]["interface_result"]
    assert interface["status"] == "insufficient" and interface["events"][0]["transport"] == "pending"
    assert original["status"] == observed["status"] == "passed"
    if mode == "other-request":
        assert "late_responses" not in observed["technical"]
        return
    late, = observed["technical"]["late_responses"]
    assert (late["source_step_id"], late["request_index"], late["http_status"]) == ("submit", 0, 409)
    if mode == "other-object":
        assert "accepted" not in late
    else:
        assert late["accepted"] is False
    case = chrome["build_batch"](output, plan, digest, receipt, check_observations=True)["cases"][0]
    first, second = case["steps"]
    assert case["status"] == "blocked"
    assert first["status"] == second["status"] == "passed"
    assert first["interface_result"]["status"] == "insufficient"
    assert second["monitoring"]["technical"]["events"] == 1
    finding, = [f for f in first["findings"] if f.get("observed_step_id") == "status"]
    assert finding["source_step_id"] == "submit" and finding["status"] == "pending"
    for key, value in (("document", {"before": {"url": plan["target_url"], "timeOrigin": 111}}),
                       ("frame", {"url": plan["target_url"], "timeOrigin": 110})):
        old = observed["readback"].get(key)
        observed["readback"][key] = value
        with pytest.raises(ValueError, match="TECHNICAL"):
            chrome["build_batch"](output, plan, digest, receipt, check_observations=False)
        if old is None:
            del observed["readback"][key]
        else:
            observed["readback"][key] = old


def test_state_in_full_row_can_still_prove_the_refusal(tmp_path):
    build, _, _ = exercise(tmp_path, "T2 已拒绝", "rejected", unchanged=True, state_cell=True)
    observed = build()
    assert observed["status"] == "passed"
    assert observed["write_result"]["required"] == {"unchanged": "passed"}
