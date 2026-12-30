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


def serial_items(tmp_path):
    plan, _, scope = example(tmp_path)
    del plan["linked_call"]
    plan.update(serial_batch=True, cases=[], order=[])
    scope.update(writes=[], write_targets={})
    packets = []
    for case_id, effects in [("A", ["create-A"]), ("B", ["create-B"]), ("D", ["edit-A"]),
                             ("E", ["edit-B"]), ("F", [None]), ("G", [None]), ("C", ["delete-A", "delete-B"])]:
        steps, operations = [], []
        for index, write in enumerate(effects):
            key = case_id + ("03b" if index else "03")
            plan["order"].append(key)
            step = dict(step_id=key, intent="Inspect " + key, expected_result="Verified", checks=["seen"], actions=[])
            if write:
                effect, ref = write.split("-")
                scope["writes"].append(write)
                target = dict(object="generated." + ref, effect=effect)
                scope["write_targets"][write] = target
                step.update(permission=dict(target, count=1, environment="test", account="operator"),
                            before_checks=["verify"], actions=[dict(kind="click", intent="Select", id=key+"-pick"),
                                                              dict(kind="click", intent=effect, write=write, id=key)])
                operations.append({"create": "submit", "edit": "update", "delete": "delete"}[effect])
            else:
                operations.append("assert")
            steps.append(step)
        packet = pack(plan["run_id"], case_id, steps)
        if effects == [None]:
            packet["effective_risk_level"] = "r0-read-only"
        for row, action in zip(packet["steps"], operations):
            row["action"] = action
        packets.append(packet)
        plan["cases"].append(dict(case_id=case_id, branch_id="main", case_version="v1", packet_id=packet["packet_id"],
                                  attempt_ref="one", start_module="Requests", steps=steps))
    return plan, packets, scope


def resume_items(tmp_path):
    plan, packets, scope = serial_items(tmp_path)
    plan["executor"] = "midscene"
    plan["cases"].pop(0)
    plan["order"].pop(0)
    packets.pop(0)
    scope["writes"].pop(0)
    del scope["write_targets"]["create-A"]
    scope.pop("model_calls")
    for case in plan["cases"]:
        for step in case["steps"]:
            step.setdefault("permission", dict(effect="read"))
            if step["permission"]["effect"] != "read":
                step["effect_guard"] = {"state": True}
    poc = {k: packets[0]["scope"][k] for k in ("project_group", "product", "system", "environment")}
    poc["source"] = "confirmed-test-data"
    for packet in packets:
        packet["scope"]["poc"] = poc
        packet["evidence_policy"] = dict(business_values="poc-original", credential_isolation=True,
                                         screenshot_on_ui_change=True)
    scope.update(poc=poc, resume_create=dict(run_id="previous", dispatch_ref="f2284ac2-bd38-4622-876c-51861414af87",
                                              step_id="A03", write="create-A", object="generated.A",
                                              subject="First", account="Test operator", identity="First timestamp"))
    return plan, packets, scope


@pytest.mark.parametrize("fault", [None, "chrome", "no poc", "incomplete", "same run", "same step",
                                   "reissue", "other object", "extra", "blank", "malformed"])
def test_resume_create_plan_keeps_prior_creation_outside_current_writes(tmp_path, fault):
    from ui_test_core.interactive_flow import authorized
    plan, packets, scope = resume_items(tmp_path)
    ref = scope["resume_create"]
    if fault == "chrome":
        plan["executor"] = "chrome"
        scope["model_calls"] = 0
    elif fault == "no poc":
        scope.pop("poc")
        for packet in packets:
            packet["scope"].pop("poc")
            packet["evidence_policy"] = dict(screenshot_on_ui_change=True, redaction_required=True)
    elif fault == "incomplete":
        ref.pop("account")
    elif fault == "same run":
        ref.update(run_id=plan["run_id"])
    elif fault == "same step":
        ref.update(step_id=plan["order"][0])
    elif fault == "reissue":
        ref.update(write="create-B")
    elif fault == "other object":
        ref.update(object="generated.B")
    elif fault == "extra":
        ref.update(created=True)
    elif fault == "blank":
        ref.update(identity="  ")
    elif fault == "malformed":
        scope["resume_create"] = None
    else:
        assert list(authorized(plan, packets, scope, "midscene", plan["run_id"])) == plan["order"]
        assert "create-A" not in scope["writes"] and "A03" not in plan["order"]
        return
    with pytest.raises(ValueError, match="E_INTERACTIVE_(RESUME|WRITE)"):
        authorized(plan, packets, scope, plan["executor"], plan["run_id"])


def cancelled_items(root):
    plan, packets, scope = resume_items(root)
    scope["resume_cancelled"] = dict(run_id="interrupted", dispatch_ref="2329c23d-044b-417d-b04c-ae92784dc898",
                                     step_id="B03", write="create-B", subject="Second",
                                     check="read-check/check-03/B.json", sha256="a"*64)
    return plan, packets, scope


@pytest.mark.parametrize("fault", ["missing source", "null", "same run", "same dispatch", "same subject",
                                   "wrong step", "wrong write", "unsafe check", "digest", "extra"])
def test_resume_cancelled_rejects_malformed_reference(tmp_path, fault):
    from ui_test_core.interactive_flow import authorized
    plan, packets, scope = cancelled_items(tmp_path)
    ref = scope["resume_cancelled"]
    if fault == "missing source":
        del scope["resume_create"]
    elif fault == "null":
        scope["resume_cancelled"] = None
    elif fault == "same run":
        ref["run_id"] = plan["run_id"]
    elif fault == "same dispatch":
        ref["dispatch_ref"] = scope["resume_create"]["dispatch_ref"]
    elif fault == "same subject":
        ref["subject"] = scope["resume_create"]["subject"]
    elif fault == "wrong step":
        ref["step_id"] = "D03"
    elif fault == "wrong write":
        ref["write"] = "edit-A"
    elif fault == "unsafe check":
        ref["check"] = "read-check/../B.json"
    elif fault == "digest":
        ref["sha256"] = "0"
    else:
        ref["allow_unknown"] = True
    with pytest.raises(ValueError, match="E_INTERACTIVE_RESUME"):
        authorized(plan, packets, scope, "midscene", plan["run_id"])


def test_seven_cases_share_one_ordered_reservation(tmp_path):
    result = execute(tmp_path, serial_items(tmp_path))
    assert result.get("reason") == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED", result
    plan = json.loads(Path(result["exploration_handoff"]["plan"]).read_bytes())
    assert plan["order"] == ["A03", "B03", "D03", "E03", "F03", "G03", "C03", "C03b"]


@pytest.mark.parametrize("fault", ["effect", "object", "duplicate", "missing", "reorder", "linked", "rename"])
def test_serial_stops_on_scope_drift(tmp_path, fault):
    from ui_test_core.interactive_flow import authorized
    plan, packets, scope = serial_items(tmp_path)
    target = scope["write_targets"]["edit-A"]
    edit = plan["cases"][2]["steps"][0]
    if fault == "effect":
        edit["permission"]["effect"] = target["effect"] = "delete"
    if fault == "object":
        edit["permission"]["object"] = "generated.B"
    if fault == "duplicate":
        edit["permission"]["object"] = target["object"] = "generated.B"
    if fault == "missing":
        del scope["write_targets"]["edit-A"]
    if fault == "reorder":
        plan["order"].reverse()
    if fault == "linked":
        plan["linked_call"] = {}
    if fault == "rename":
        scope["write_targets"]["delete-A"]["rename"] = {"from": "Old", "to": "New"}
    with pytest.raises(ValueError, match="E_INTERACTIVE_(WRITE|RENAME|ORDER)"):
        authorized(plan, packets, scope, "chrome", plan["run_id"])


def execute(tmp_path, items, *, runner="host.cjs", consent=None, authority=None):
    from ui_test_core.workflow import workflow
    from ui_test_core.suite import selected_suite

    suite = selected_suite()
    plan, packets, scope = items
    data = {"plan.json": plan, "packets.json": packets}
    if authority is not None:
        data["decision.json"] = authority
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


@pytest.mark.parametrize("side", ["steps", "original_case"])
def test_root_chrome_hint_cannot_claim_an_interactive_batch(tmp_path, side):
    approval = example(tmp_path)
    plan = approval[0]
    step = dict(step_id="read", result_checks=[dict(id="seen", expected="B", read_hint="First row")])
    plan[side] = [step] if side == "steps" else dict(steps=[step])
    result = execute(tmp_path, approval)
    assert "read_hint" in result["reason"] and "exploration_handoff" not in result
    assert not (tmp_path / "运行").exists()
    assert not list(tmp_path.rglob("explore-claim.json"))
    corrected = example(tmp_path)
    assert execute(tmp_path, corrected)["reason"] == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED"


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

@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("kind", ["fill", "press_key"])
def test_serial_autosave_binds_the_only_trigger_to_the_approved_edit(executor, kind):
    from ui_test_core.interactive_flow import authorized

    plan, packets, scope = serial_items(None)
    plan["executor"] = executor
    scope["model_calls"] = 20 if executor == "midscene" else 0
    step = plan["cases"][2]["steps"][0]
    trigger = dict(step["actions"][-1], kind=kind)
    trigger.update({"value_ref": "draft"} if kind == "fill" else {"key": "Tab"})
    step.update(actions=[trigger], autosave=True, effect_guard={"state": "Draft"})
    step["permission"]["entry"] = "https://example.invalid/start"
    original = plan["cases"][0]["steps"][0]["permission"]
    for entry in (None, "https://example.invalid/other"):
        original["entry"] = entry
        with pytest.raises(ValueError, match="WRITE"):
            authorized(plan, packets, scope, executor, plan["run_id"])
    original["entry"] = step["permission"]["entry"]
    assert authorized(plan, packets, scope, executor, plan["run_id"])
    for bad in (dict(trigger, optional=True), dict(trigger, write="edit-B"),
                dict(trigger, kind="press_key", key="Enter"), dict(trigger, write=None)):
        step["actions"] = [bad]
        with pytest.raises(ValueError, match="E_INTERACTIVE_"):
            authorized(plan, packets, scope, executor, plan["run_id"])
    step["actions"] = [trigger]
    step["permission"]["count"] = 0
    with pytest.raises(ValueError, match="WRITE_TARGET"):
        authorized(plan, packets, scope, executor, plan["run_id"])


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

@pytest.mark.parametrize("fault", [None, "create", "no first", "cancelled", "malformed", "object", "account",
                                   "run_id", "dispatch_ref", "step_id", "subject", "write", "missing identity"])
def test_resume_second_excludes_both_spent_creations(tmp_path, fault):
    from ui_test_core.interactive_flow import authorized
    plan, packets, scope = resume_items(tmp_path)
    first = scope["resume_create"]
    second = dict(first, run_id="control", dispatch_ref="2329c23d-044b-417d-b04c-ae92784dc898",
                  step_id="B03", object="generated.B", subject="Second", write="create-B", identity="Later")
    scope["resume_second"] = second
    if fault != "create":
        for seq in (plan["cases"], plan["order"], packets, scope["writes"]):
            seq.pop(0)
        del scope["write_targets"]["create-B"]
    if fault == "no first":
        del scope["resume_create"]
    elif fault == "cancelled":
        scope["resume_cancelled"] = dict(second)
    elif fault == "malformed":
        scope["resume_second"] = None
    elif fault == "account":
        second["account"] = "Other"
    elif fault == "missing identity":
        del second["identity"]
    elif fault in second:
        second[fault] = first[fault]
    elif fault is None:
        assert list(authorized(plan, packets, scope, "midscene", plan["run_id"])) == plan["order"]
        return
    with pytest.raises(ValueError, match="E_INTERACTIVE_(RESUME|WRITE)"):
        authorized(plan, packets, scope, "midscene", plan["run_id"])


def test_resumed_autosave_uses_the_ledger_bound_target():
    from ui_test_core.interactive_flow import authorized

    plan, packets, scope = resume_items(None)
    step = plan["cases"][1]["steps"][0]
    step.update(actions=[dict(step["actions"][-1], kind="fill", value_ref="draft")], autosave=True)
    scope["target_ref"] = "https://example.invalid/original"
    step["permission"]["entry"] = "https://example.invalid/other"
    with pytest.raises(ValueError, match="WRITE"):
        authorized(plan, packets, scope, "midscene", plan["run_id"])
    step["permission"]["entry"] = scope["target_ref"]
    assert authorized(plan, packets, scope, "midscene", plan["run_id"])


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("fault", ["old", "other-route", "reopen", "no-answer", "valid"])
def test_p1_selection_checked_before_run_creation(tmp_path, executor, fault):
    from copy import deepcopy
    import hashlib

    plan, packets, scope = example(tmp_path, executor)
    rule = dict(phase="p1-after", account="operator", recipient="existing", limit=1,
                authority_file="decision.json", project_ref="current-project", selection_ref="this-round",
                decisions={k: "approve" for k in plan["order"]})
    scope.update(limited_read=rule)
    if fault == "reopen":
        rule.update(reopened=True)
    if fault == "no-answer":
        del rule["decisions"]["read"]
    proof = dict(run_id=plan["run_id"], executor=executor, order=plan["order"],
                 plan_sha256=hashlib.sha256(json.dumps(plan).encode()).hexdigest(),
                 approval_ref=scope["approval_ref"], target_ref=scope["target_ref"],
                 disclosure=scope["disclosure"], limited_read=deepcopy(rule))
    if fault == "old":
        proof["limited_read"]["selection_ref"] = "previous-round"
    if fault == "other-route":
        proof["executor"] = "chrome" if executor == "midscene" else "midscene"
    result = execute(tmp_path, (plan, packets, scope), authority=proof)
    if fault == "valid":
        assert result["reason"] == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED", result
    else:
        assert "LIMITED_SCOPE" in result["reason"], result
        assert not list(tmp_path.glob("运行/*/interactive-reservation.json"))
        assert not list(tmp_path.glob("临时/workflow/*/explore-claim.json"))


@pytest.mark.parametrize("fault", [None, "changed-identity", "account", "reissue", "missing-create", "empty"])
def test_resume_prefix_only_retains_read_and_cleanup(tmp_path, fault):
    from ui_test_core.interactive_flow import authorized
    plan, packets, scope = resume_items(tmp_path)
    first = scope["resume_create"]
    prefix = [dict(step_id="B03", write="create-B", object="generated.B", effect="create",
                   subject="Second", identity="B-2", account=first["account"]),
              dict(step_id="D03", write="edit-A", object=first["object"], effect="edit",
                   subject=first["subject"], identity=first["identity"], account=first["account"],
                   rename={"from": "First", "to": "Renamed"})]
    scope["resume_prefix"] = prefix
    for _ in range(3):
        for seq in (plan["cases"], plan["order"], packets):
            seq.pop(0)
        del scope["write_targets"][scope["writes"].pop(0)]
    if fault == "changed-identity":
        prefix[1]["identity"] = "different"
    elif fault == "account":
        prefix[0]["account"] = "different"
    elif fault == "reissue":
        prefix[1]["write"] = "delete-A"
    elif fault == "missing-create":
        prefix.pop(0)
    elif fault == "empty":
        prefix.clear()
    else:
        assert list(authorized(plan, packets, scope, "midscene", plan["run_id"])) == plan["order"]
        assert scope["writes"] == ["delete-A", "delete-B"]
        return
    with pytest.raises(ValueError, match="E_INTERACTIVE_(WRITE|RESUME)"):
        authorized(plan, packets, scope, "midscene", plan["run_id"])


@pytest.mark.parametrize("fault", [None, "candidate", "actor", "unconfirmed", "extra", "changed", "pending"])
def test_checked_prefix_rechecks_the_prior_candidate_and_actual_effects(fault):
    from ui_test_core.interactive_flow import checked_prefix
    scope = resume_items(None)[2]
    first = scope["resume_create"]
    edit = dict(step_id="D04", effect="edit", object=first["object"], write="rename")
    scope["resume_prefix"] = [edit]
    events = [dict(id=r["write"], object=r["object"], effect=r.get("effect", "create"), step_id=r["step_id"],
                   run_id=first["run_id"], actor="midscene", state="accepted") for r in (first, edit)]
    prior = dict(candidate="same", executor="midscene", segments=[{}], writes=events)
    if fault == "candidate":
        prior["candidate"] = "other"
    elif fault == "actor":
        events[-1]["actor"] = "other"
    elif fault == "extra":
        events.append(events[0])
    elif fault == "changed":
        events[-1]["object"] = "other"
    elif fault in ("unconfirmed", "pending"):
        events[-1]["state"] = "unknown"
        if fault == "pending":
            edit["pending"] = True
    if fault in (None, "pending"):
        checked_prefix(scope, prior, "same")
    else:
        with pytest.raises(ValueError, match="RESUME_BINDING"):
            checked_prefix(scope, prior, "same")
    if fault == "pending":
        with pytest.raises(ValueError, match="RESUME_BINDING"):
            checked_prefix(scope, prior, "other")
        scope.update(writes=[], write_targets={})
        checked_prefix(scope, prior, "other")
