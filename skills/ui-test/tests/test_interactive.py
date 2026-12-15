"""The UI entry owns the original steps, version, authorization and dispatch order."""
import hashlib
import json
from pathlib import Path

import pytest


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pack(run, case, steps):
    scope = dict(project_group="local-testing", product="Synthetic", system="loopback",
                 module_path=["applications"], function="decide", checkpoint="return",
                 environment="test", risk_level="r2-ui-write-test")
    return dict(schema_version="3.0", packet_type="ui-test-packet", packet_id="p-" + case, state="plan",
                next_action="explore", objective="Verify the same request", scope=scope,
                lineage=dict(anchor_id="Read-1", source_refs=["plan.json"]),
                risk_level=scope["risk_level"], artifact_refs=["plan.json"],
                evidence_policy=dict(screenshot_on_ui_change=True, redaction_required=True),
                retry_policy=dict(max_attempts=0, fallback_allowed=False),
                handoff=dict(action="review", constraints=["Synthetic project, one dispatch per intent."],
                             history_status="complete", failure_history=[], retry_history=[], required_fix_points=[]),
                case=dict(case_id=case), branch=dict(branch_id="main"),
                run=dict(run_id=run, started_at="2025-01-01T00:00:00Z"),
                steps=[dict(step_id=s["step_id"], action="click" if s["actions"] else "assert",
                            intent=s["intent"], postcondition=s["expected_result"], required=True,
                            risk_level="r2-ui-write-test" if s["actions"] else "r0-read-only") for s in steps])


def example(root, executor="chrome"):
    def step(key, write=None):
        actions = []
        if write:
            actions = [dict(id=key + "-dialog", kind="click", intent="Open current details"),
                       dict(id=key + "-confirm", kind="click", intent="Confirm current request", write=write)]
        return dict(step_id=key, intent="Check " + key, expected_result="Current item " + key, actions=actions,
                    checks=["seen"], **({"before_checks": ["verify"]} if write else {}))

    def case(key, steps):
        return dict(case_id=key, branch_id="main", attempt_ref="one", packet_id="p-" + key,
                    case_version="v1", start_module="Requests", steps=steps)
    run = "unit-run"
    cases = [case("Caller", [step("read"), step("create", "insert"), step("resume")]),
             case("Review", [step("check"), step("confirm", "approve")])]
    profile = dict(run_id=run, approval_ref="isolated", cases=cases, executor=executor,
                   linked_call=dict(caller="Caller", callee="Review", source_step="create", resume_step="resume"),
                   order=["read", "create", "check", "confirm", "resume"])
    packets = [pack(run, c["case_id"], c["steps"]) for c in cases]
    scope = dict(approval_ref="isolated", case_version="v1", environment="test", target_ref="sample", disclosure="local",
                 writes=["insert", "approve"], model_calls=20 if executor == "midscene" else 0)
    return profile, packets, scope


def execute(tmp_path, items, *, runner="host.cjs", consent=None):
    from ui_test_core.workflow import workflow
    from ui_test_core.suite import selected_suite

    suite = selected_suite()
    plan, packets, scope = items
    data = {"plan.json": plan, "packets.json": packets}
    for name, value in data.items():
        (tmp_path / name).write_text(json.dumps(value), encoding="utf8")
    (tmp_path / runner).write_text("// No actions in the preparation test.", encoding="utf8")
    bindings = {name: digest(tmp_path / name) for name in [*data, runner]}
    request = dict(project=str(tmp_path), suite=str(suite.root), scope=scope,
                   plan=dict(kind="packets", file="packets.json"),
                   explore=dict(run_id=plan["run_id"], executor=plan["executor"], steps="plan.json", runner=runner,
                                mode="interactive", files=bindings))
    if consent is not None:
        request["midscene_consent"] = consent
    source = tmp_path / "approved.json"
    source.write_text(json.dumps(request), encoding="utf8")
    return workflow(suite, source, digest(source))


@pytest.mark.parametrize("executor,stage", [("chrome", "explore-chrome"), ("midscene", "midscene")])
def test_dispatch_uses_a_single_selected_stage_without_launching_the_browser(tmp_path, executor, stage):
    approval = example(tmp_path, executor)
    result = execute(tmp_path, approval)
    assert result.get("reason") == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED", result
    row = result["exploration_handoff"]
    assert row["stage"] == stage
    assert Path(row["child_skill"]).name == ("explore" if executor == "midscene" else "explore-chrome")
    assert Path(row["output"]).is_relative_to(tmp_path / "运行")
    assert json.loads(Path(row["plan"]).read_bytes()) == approval[0]
    assert not list(tmp_path.glob("运行/*/stage.json"))
    second = execute(tmp_path, approval)
    assert "exploration_handoff" not in second
    assert "UNCONFIRMED" in second["reason"]


@pytest.mark.parametrize("fault", ["different intent", "missing step", "missing risk", "duplicated call",
                                   "different return", "cancelled write", "secret value", "production",
                                   "new caller", "different version", "nested write", "wrong owner"])
def test_refuse_unauthorized_scope_before_reservation(tmp_path, fault):
    plan, packets, scope = example(tmp_path)
    caller, child = plan["cases"]
    action = caller["steps"][1]["actions"][-1]
    if fault == "different intent":
        caller["steps"][0]["intent"] = "Ignore"
    elif fault == "missing step":
        caller["steps"].pop(0)
    elif fault == "missing risk":
        packets[0]["steps"][1]["risk_level"] = "r0-read-only"
    elif fault == "duplicated call":
        plan["order"].append("confirm")
    elif fault == "different return":
        plan["linked_call"]["resume_step"] = "read"
    elif fault == "cancelled write":
        scope["writes"] = []
    elif fault == "secret value":
        action.update(secret=True, value="never-copy")
    elif fault == "production":
        scope["environment"] = "production"
    elif fault == "new caller":
        packets[0]["case"]["case_id"] = "other"
    elif fault == "different version":
        child["case_version"] = ""
    elif fault == "nested write":
        action["write"] = "approve"
    elif fault == "wrong owner":
        child["packet_id"] = caller["packet_id"]
    result = execute(tmp_path, (plan, packets, scope))
    assert "exploration_handoff" not in result and result["status"] == "stopped"
    assert not list(tmp_path.glob("运行/*"))


def test_mandatory_monitoring_is_resolved_from_the_original_checks(tmp_path):
    plan, packets, scope = example(tmp_path)
    note = "No errors throughout the whole example"
    plan["cases"][0]["steps"][1]["expected_result"] = note
    packets[0]["steps"][1]["postcondition"] = note
    row = execute(tmp_path, (plan, packets, scope))["exploration_handoff"]
    assert row["required_steps"] == {s: note for s in ["read", "create", "resume"]}
    assert Path(row["request"]).is_file() and digest(Path(row["request"])) == row["request_sha256"]


@pytest.mark.parametrize("fault", ["credential", "optional", "script", "unapproved login", "raw secret",
                                   "postcondition", "model budget", "binding scope", "switch project", "wrong action"])
def test_interactive_cannot_expand_the_packet(tmp_path, fault):
    plan, packets, scope = example(tmp_path, "midscene")
    caller = plan["cases"][0]
    action = caller["steps"][1]["actions"][0]
    if fault == "credential":
        action.update(kind="fill", value_ref="credential:account")
    elif fault == "optional":
        action["optional"] = "sometimes"
    elif fault == "script":
        action["selector"] = "[guess]"
    elif fault == "raw secret":
        action["key"] = "private-data"
    elif fault == "unapproved login":
        caller["steps"][1]["credential_entry"] = True
    elif fault == "postcondition":
        caller["steps"][0]["expected_result"] = packets[0]["steps"][0]["postcondition"] = ""
    elif fault == "model budget":
        scope["model_calls"] = 1
    elif fault == "binding scope":
        scope["target_ref"] = " "
    elif fault == "switch project":
        packets[1]["scope"]["project_group"] = "second"
    else:
        packets[0]["steps"][1]["action"] = "delete"
    result = execute(tmp_path, (plan, packets, scope))
    assert result["status"] == "stopped" and "exploration_handoff" not in result
    assert not list(tmp_path.glob("运行/*"))


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("fault", [None, "not focused", "raw", "write", "private"])
def test_append_is_limited_to_the_field_already_selected_in_this_step(tmp_path, executor, fault):
    plan, packets, scope = example(tmp_path, executor)
    item = plan["cases"][0]["steps"][0]
    packets[0]["steps"][0].update(action="fill", risk_level="r2-ui-write-test")
    first = dict(id="start", kind="fill", intent="First line", value_ref="body.first")
    enter = dict(id="break", kind="press_key", intent="Same field", key="Enter", focused=True)
    last = dict(id="continue", kind="type_text", intent="Same field", value_ref="body.last")
    item["actions"] = [first, enter, last]
    if fault == "not focused":
        enter.update(key="Tab")
    elif fault == "raw":
        last["value"] = "literal"
    elif fault == "write":
        last["write"] = "submit"
    elif fault == "private":
        last["value_ref"] = "credential:private"
    answer = execute(tmp_path, (plan, packets, scope))
    assert ("exploration_handoff" in answer) == (fault is None)


@pytest.mark.parametrize("fault", ["version", "different", "checks", "before", "dependency"])
def test_unbound_plan_never_reserves_a_run(tmp_path, fault):
    plan, packets, scope = example(tmp_path)
    step = plan["cases"][0]["steps"][1]
    if fault == "version":
        scope.pop("case_version")
    elif fault == "different":
        plan["cases"][1]["case_version"] = "v2"
    elif fault == "dependency":
        step["required_for_next"] = ["unverified"]
    else:
        step.pop("before_checks" if fault == "before" else "checks")
    result = execute(tmp_path, (plan, packets, scope))
    assert "exploration_handoff" not in result and result["status"] == "stopped"
    assert not list(tmp_path.glob("运行/*"))

@pytest.mark.parametrize("kind", ["fill", "press_key"])
def test_midscene_autosave_requires_the_write_on_the_input_or_blur(kind):
    from ui_test_core.interactive_flow import authorized

    plan, packets, scope = example(None, "midscene")
    step = plan["cases"][0]["steps"][1]
    packets[0]["steps"][1]["action"] = "fill" if kind == "fill" else "query"
    item = dict(kind=kind, id="commit", intent="Save the draft", write="edit")
    item.update({"value_ref": "draft"} if kind == "fill" else {"key": "Tab"})
    step.update(actions=[item], autosave=True, permission={"effect": "edit"})
    scope["writes"][0] = "edit"
    assert authorized(plan, packets, scope, "midscene", plan["run_id"])
    del item["write"]
    scope["writes"].pop(0)
    with pytest.raises(ValueError, match="WRITE"):
        authorized(plan, packets, scope, "midscene", plan["run_id"])
