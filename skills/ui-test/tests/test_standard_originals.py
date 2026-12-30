"""Standard POC handoff retains the original approval and the complete test identity."""
import json

import pytest

from test_chrome_batch import manifest, call
from test_selected_workflow import ROOT, sha, write

POC = dict(project_group="public-fixture", product="public-ui", system="the-internet",
           environment="test", source="confirmed-test-data")


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("change", ["approved", "unbound", "changed", "missing-policy", "other-approval"])
def test_chrome_original_scope_is_bound_before_handoff(tmp_path, batch, change):
    plan, packets, _ = manifest(tmp_path)
    for row in packets:
        packet = row["packet"]
        packet["scope"].update(environment="test", poc=POC)
        packet["evidence_policy"] = dict(screenshot_on_ui_change=True, business_values="poc-original",
                                         credential_isolation=True)
    scope = dict(approval_ref="local-one", writes=0, poc=POC)
    if change == "unbound":
        scope.pop("poc")
    elif change == "changed":
        scope.update(poc=dict(POC, product="other"))
    elif change == "missing-policy":
        packets[0]["packet"]["evidence_policy"] = dict(screenshot_on_ui_change=True, redaction_required=True)
    elif change == "other-approval":
        scope.update(approval_ref="unapproved")
    if not batch:
        packets = packets[0]["packet"]
        plan = dict(plan["cases"][0], run_id="batch")
    write(tmp_path/"plan.json", plan)
    write(tmp_path/"packets.json", packets)
    files = {k: sha(tmp_path/k) for k in ("packets.json", "plan.json")}
    result = call(tmp_path, dict(suite=str(ROOT), project=str(tmp_path), scope=scope,
                  plan=dict(kind="packets" if batch else "packet", file="packets.json"),
                  explore=dict(run_id="batch", executor="chrome", steps="plan.json", files=files)))
    if change != "approved":
        assert "exploration_handoff" not in result and not list(tmp_path.glob("运行/*"))
        return
    assert result["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", result
    handoff = result["exploration_handoff"]
    assert handoff["approval_ref"] == "local-one" and handoff["poc"] == POC
    assert json.loads(open(handoff["packet"], "rb").read()) == packets


@pytest.mark.parametrize("mode", ["business", "recovery", "foreign", "credential"])
def test_midscene_standard_checks_surface_at_runtime(tmp_path, mode):
    from test_first_consent import sample, start, SCOPE, RUNNER
    req = sample(tmp_path)
    source = json.loads((tmp_path/"source.json").read_bytes())
    scope = source["scope"]
    poc = {key: scope[key] for key in ("project_group", "product", "system", "environment")}
    poc.update(source="confirmed-test-data")
    scope["poc"] = req["scope"]["poc"] = poc
    write(tmp_path/"source.json", source)
    req["midscene_consent"]["instruction"]["decisions"]["send"] = SCOPE
    runner = RUNNER.replace("frames:()=>[],screenshot:async()=>png", """
      frames:()=>[{locator:()=>({}),evaluate:async()=>['林沐']}],
      screenshot:async options=>{event(options.mask?.length || options.style?'masked':'original');return png}""")
    runner = runner.replace("page,PlaywrightAgent:Agent", """
        currentPoc:()=>({surface:mode==='recovery'?'credentials':'business',
          poc:mode==='foreign'?{...req.scope.poc,product:'other'}:req.scope.poc}),
        credentialFree:()=>mode!=='credential',page,PlaywrightAgent:Agent""")
    (tmp_path/"explore.cjs").write_text(f"const mode='{mode}';"+runner, encoding="utf8")
    req["fixture_steps"][0]["maskSelectors"] = ["#staff"]
    req["explore"]["files"] = {n: sha(tmp_path/n) for n in ("source.json", "explore.cjs")}
    result, events = start(tmp_path, req, "workflow")
    if mode == "business":
        assert events == ["model", "write Send", "original", "original"], result
    else:
        assert not events and result["status"] == "stopped", result
