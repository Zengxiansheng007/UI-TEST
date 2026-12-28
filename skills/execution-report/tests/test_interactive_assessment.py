"""Offline synthetic interactive actions with actual native observation files."""
from hashlib import sha256
import json

import pytest
from test_native_receipts import assess, outcome, sample


def interactive(project, stage, operation="query", kinds=("click", "fill", "click"), actual=0):
    path, batch = sample(project, stage, actual=actual)
    case, = batch["cases"]
    step, = case["steps"]
    req, = case["original_requirements"]["steps"]
    req["operation"] = case["planned_steps"][0]["operation"] = operation
    actor = step["action_actor"]
    batch.update(source_files={}, plan_sha256="a"*64, request_sha256="b"*64,
                 observation_version=1, binding={"pageId": 1})
    actions, children = [], []
    for i, kind in enumerate(kinds, 1):
        tool = kind if stage == "explore-chrome" else {"click": "aiTap", "fill": "aiInput"}[kind]
        ref = f"receipt-{i}.json"
        proof = dict(actor=actor, tool=tool, receipt=dict(ref=ref), basis="Selected row")
        actions.append(dict(id=f"action-{i}", kind=kind, intent="Add", step_id="s",
                            disposition="dispatched", dispatched=True, evidence=proof))
        children.append(dict(operation=kind, actor=actor, tool=tool, action_actor=actor, action_tool=tool,
                             evidence=proof.copy(), parent_step_id="s", sequence=i, dispatched=True,
                             dispatch_outcome="dispatched", action_receipt_ref=ref))
    row = {k: batch[k] for k in ("stage", "run_id", "binding", "plan_sha256", "request_sha256")}
    row.update(case_id="C", branch_id="main", attempt_ref="A", step_id="s", sequence=1,
               actions=actions, object_ref="row-a", stop=None)
    filename = "interactive-01.json"
    raw = path / filename
    raw.write_text(json.dumps(row), "utf8")
    digest = batch["source_files"][filename] = sha256(raw.read_bytes()).hexdigest()
    step.update(sequence=1, source_record=dict(file=filename, sha256=digest),
                phase="test", expected_result=req["expected_result"], object_ref="row-a",
                action_receipt_ref=ref, operation=tool, action_tool=tool, subactions=children,
                target_actor=step["verification_actor"], dispatch_count=len(children),
                monitoring=dict(source="standard"))
    return path, batch, step


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_query_projects_action_and_real_tool_separately(assess, tmp_path, stage):
    path, batch, step = interactive(tmp_path, stage)
    result = outcome(assess, path, batch)
    assert result["business"] == "passed"
    row, = result["steps"]
    assert row["operation"] == "query" and row["action_tool"] == step["action_tool"]
    assert row["disposition"] == "executed" and row["checks"][0]["actual"] == 0


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("operation,kinds", [
    ("click", ["click"]), ("fill", ["fill"]), ("query", ["click", "click", "click"]),
    ("navigate", ["click", "click"]), ("query", ["fill", "click"]),
])
@pytest.mark.parametrize("actual,expected", [(0, "passed"), (1, "failed")])
def test_business_truth_still_uses_the_native_read(assess, tmp_path, stage, operation, kinds, actual, expected):
    path, batch, step = interactive(tmp_path, stage, operation, kinds, actual)
    result = outcome(assess, path, batch)
    assert result["business"] == expected
    assert result["steps"][0]["disposition"] == "executed"
    assert result["steps"][0]["action_actor"] == step["action_actor"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("defect", [
    "actor", "tool", "missing", "order", "receipt", "undispatched", "missing-original", "plan",
    "native", "verifier", "action", "extra", "wrong-parent", "wrong-source", "untrusted", "count",
    "negative-probe", "wrong-kind",
])
def test_a_good_final_read_does_not_replace_the_interaction(assess, tmp_path, stage, defect):
    path, batch, step = interactive(tmp_path, stage, "click", ("fill",) if defect == "wrong-kind" else ("fill", "click"))
    children = step["subactions"]
    if defect == "actor":
        children[0]["actor"] = "playwright"
    elif defect == "tool":
        children[0]["action_tool"] = "hover"
    elif defect == "missing":
        children.pop(0)
    elif defect == "order":
        children.reverse()
    elif defect == "receipt":
        step["action_receipt_ref"] = "unrelated"
    elif defect == "undispatched":
        children[0]["dispatched"] = False
    elif defect == "missing-original":
        (path / "interactive-01.json").write_bytes(b"{}")
    elif defect == "plan":
        batch["cases"][0]["planned_steps"][0]["operation"] = "fill"
    elif defect == "native":
        (tmp_path / "raw.json").write_bytes(b"[]")
    elif defect == "verifier":
        step["verification_actor"] = "playwright"
    elif defect == "action":
        step["action"] = "Add B"
    elif defect == "extra":
        children.append(children[0])
    elif defect == "wrong-parent":
        children[0]["parent_step_id"] = "other"
    elif defect == "wrong-source":
        step["monitoring"]["source"] = "conflict"
    elif defect == "untrusted":
        assert assess(batch, path)[0]["assessment"]["business"] == "undetermined"
        return
    elif defect == "count":
        step["dispatch_count"] = 0
    elif defect == "negative-probe":
        step["findings"] = [dict(source="负向操作", status="insufficient")]
    assert outcome(assess, path, batch)["business"] == "undetermined"


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_completed_login_is_preparation_only_without_business_assertions(assess, tmp_path, stage):
    path, batch, step = interactive(tmp_path, stage)
    case, = batch["cases"]
    auth = dict(step_id="AUTH", action="login", operation="login", expected_result="session", result_checks=[])
    case["original_requirements"]["steps"].insert(0, auth)
    case["planned_steps"].insert(0, {k:v for k,v in auth.items() if k != "result_checks"})
    mcp = "chrome-devtools-mcp"
    children = [dict(operation=k, tool=k, action_tool=k, actor=mcp, action_actor=mcp, dispatched=True,
                     dispatch_outcome="dispatched", sequence=i, parent_step_id="AUTH", action_receipt_ref=f"login-{i}")
                for i, k in enumerate(("fill", "fill", "click"), 1)]
    case["steps"].insert(0, dict(auth, phase="preparation", action_actor="chrome-devtools-mcp",
                                 action_tool="click", operation="click", status="passed",
                                 action_receipt_ref="login-3", dispatch_count=3, monitoring={"source":"standard"},
                                 verification_actor="playwright", target_actor="codex", subactions=children,
                                 checks=[dict(phase="after", actor="playwright", passed=True)],
                                 page_result=dict(status="passed"),
                                 source_record={"file":"interactive-00.json"}))
    result = outcome(assess, path, batch)
    assert result["business"] == "passed" and not result["evidence"]["gaps"]
    assert result["steps"][0]["business"] is None
    assert result["steps"][0]["disposition"] == "executed"
    children[1]["actor"] = "midscene"
    assert outcome(assess, path, batch)["business"] == "undetermined"
    children[1]["actor"] = mcp
    case["steps"][0]["checks"][0]["passed"] = False
    assert outcome(assess, path, batch)["business"] == "undetermined"
    case["steps"][0]["checks"][0]["passed"] = True
    auth["result_checks"] = [dict(id="session", expected=True)]
    assert outcome(assess, path, batch)["business"] == "undetermined"


@pytest.mark.parametrize("mode", ["valid", "wrong-state", "wrong-owner", "unreadable", "receipt", "unreviewed"])
def test_retake_reduces_current_gaps_but_not_capture_history(assess, tmp_path, mode):
    from base64 import b64decode
    path, batch = sample(tmp_path, "midscene")
    point = "receipt" if mode == "receipt" else "ordinary"
    common = dict(stage="midscene", run_id="R", case_id="C", branch_id="main", attempt_ref="A", step_id="s",
                  full_page=True, point=point, moment_ref="current", object_ref="row-a", state_ref="one",
                  document_time_origin=7)
    original = dict(common, request_id="first", missing_reason="not full page",
                    onsite=dict(decision="retake", repair="viewport", repaired_at="2026-12-13T12:00:01Z"))
    source = path / "page.gif"
    source.write_bytes(b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="))
    capture_id = "0312c727-959c-49ac-9daf-28fac45f6854"
    replacement = dict(common, request_id="second", repair_of="first", path="page.gif",
                       sha256=sha256(source.read_bytes()).hexdigest(), capture_id=capture_id, original_origin=7,
                       captured_at="2026-12-13T12:00:02Z",
                       visual_review=dict(context="same row", at="2026-12-13T12:00:03Z"))
    if mode == "wrong-state":
        replacement.update(state_ref="two")
    if mode == "wrong-owner":
        replacement.update(attempt_ref="other")
    if mode == "unreadable":
        replacement.update(path="absent.gif")
    if mode == "unreviewed":
        replacement.pop("visual_review")
    (path / "images").mkdir()
    (path / "images" / (capture_id + ".json")).write_text(json.dumps(replacement), "utf8")
    step, = batch["cases"][0]["steps"]
    step["images"] = [original, replacement]
    result = outcome(assess, path, batch)
    assert result["evidence"]["missing_images"] == ([] if mode == "valid" else ["s"])
    assert result["evidence"]["missing_auxiliary_images"] == int(mode != "valid")
    assert result["evidence"]["repaired_images"] == (["s"] if mode == "valid" else [])
    assert step["images"][0]["missing_reason"] == "not full page"


def test_only_strict_interactive_preparation_can_omit_business_results():
    from ui_test_core.interactive_native import check_plan
    first = dict(step_id="AUTH", action="Sign in", operation="login", expected_result="session", result_checks=[])
    step = dict(step_id="AUTH", intent="Sign in", operation="login", expected_result="session", credential_entry=True, checks=["session"],
                actions=[dict(kind="fill", secret=True), dict(kind="fill", secret=True), dict(kind="click")])
    case = dict(case_id="A", steps=[step], original_case=dict(case_id="A", source="approved", version="1.3", steps=[first]))
    with pytest.raises(ValueError):
        check_plan(case, "midscene")
    spec = dict(id="home", expected=True)
    business = dict(step_id="read", operation="read", expected_result="home", result_checks=[spec])
    case["steps"].append(dict(business, actions=[], intent="verify", checks=["home"]))
    case["original_case"]["steps"].append(dict(business, action="verify"))
    check_plan(case, "midscene")
    for change in (dict(credential_entry=False), dict(actions=[]), dict(case_binding={}), dict(result_checks=[])):
        with pytest.raises(ValueError):
            check_plan(dict(case, steps=[dict(step, **change), case["steps"][1]]), "midscene")


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_interactive_delivery_and_catalog(assess, stage):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as work:
        verify_delivery(assess, Path(work), stage)


def verify_delivery(assess, tmp_path, stage, *, skipped=None, actual=0, dependency=None):
    from importlib import import_module
    from pathlib import Path
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.suite import selected_suite

    path, batch, step = interactive(tmp_path, stage, "click" if skipped in ("all", "partial") else "query",
                                    ("click",) * (2 if skipped == "partial" else 1), actual=actual)
    folder = ProjectLayout(tmp_path).reserve_run(stage, "R", exclusive=True)
    case, = batch["cases"]
    case.update(status="observed", browser_binding=dict(targetId="fixture", pageId=1))
    case["planned_steps"] = [dict(case["original_requirements"]["steps"][0])]
    step["actual_result"] = "Observed"
    step["monitoring"].update(kind="action", feedback=dict(status="clear", events=0, reason=None),
                              technical=dict(status="clear", events=0, reason=None))
    for child in step["subactions"]:
        child["target"] = "Add"
    raw = tmp_path / "raw.json"
    fact, = json.loads(raw.read_bytes())
    del fact["source_branch_id"], fact["case_plan_sha256"]
    raw.write_bytes(json.dumps([fact]).encode())
    step["results"][0]["evidence"]["sha256"] = sha256(raw.read_bytes()).hexdigest()
    if skipped:
        skip_last(path, case, batch, step)
    if dependency:
        dependency_row(path, batch, step, skipped, dependency)
    filename = step["source_record"]["file"]
    (folder / filename).write_bytes((path / filename).read_bytes())
    outcome(assess, folder, batch)
    suite = selected_suite()
    delivery = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    html = Path(delivery["report_html"]).read_text("utf8")
    reader = import_module(suite.load_package("run-catalog").__name__ + ".lookup")
    match, = reader.lookup(tmp_path, stage="R", read_only=True)["matches"]
    assessment = summary["cases"][0]["assessment"]
    assert match["attempts"][0]["assessment"] == assessment
    assert match["assessment_summary"] == summary["assessment_summary"]
    if dependency:
        expected = "failed" if actual else "undetermined"
        row, = assessment["steps"]
        assert assessment["progress"] == "interrupted" and row["reason"] == "E_INTERACTIVE_DEPENDENCY"
        assert assessment["business"] == row["business"] == expected
        assert row["checks"][0]["actual"] == actual
        assert row["disposition"] == ("observed" if skipped == "selected" else "executed")
        assert ("负向操作未执行" in html) == (skipped == "partial")
        assert ("本步业务必验 · 失败" in html) == bool(actual)
        assert any("missing" in gap for gap in assessment["evidence"]["gaps"]) == (dependency != "mismatch")
        reopened = assess(json.loads((folder / "observations.json").read_bytes()), folder)[0]["assessment"]
        for key in ("progress", "business", "steps", "evidence"):
            assert reopened[key] == assessment[key]
        assert reopened["review"]["findings"] == assessment["review"]["findings"]
        raw.write_bytes(b"[]")
        assert assess(batch, folder)[0]["assessment"]["business"] == "undetermined"
        return
    if skipped:
        expected = "failed" if actual else "undetermined"
        row, = assessment["steps"]
        assert assessment["business"] == row["business"] == expected
        assert row["checks"][0]["actual"] == actual
        assert row["disposition"] == ("observed" if skipped == "all" else "executed")
        assert "负向操作未执行" in html
        assert any("负向操作未执行" in gap for gap in assessment["evidence"]["gaps"])
        return
    assert assessment["business"] == "passed" and match["assessment_summary"]["passed"] == 1
    assert "本步业务必验 · 通过" in html and f'query · {step["action_tool"]}' in html



def skip_last(path, case, batch, step):
    file = path / step["source_record"]["file"]
    row = json.loads(file.read_bytes())
    last = row["actions"][-1]
    last.update(optional=True, disposition="skipped", dispatched=False, evidence=None, reason="no target")
    case["planned_steps"][0]["negative_probe"] = last["id"]
    step["subactions"][-1].update(actor="none", action_actor="none", tool="click", action_tool="click",
                                  action_receipt_ref=None, dispatched=False, dispatch_outcome="skipped", evidence=None)
    step.update(dispatch_count=len(row["actions"]) - 1, status="blocked",
                findings=[dict(source="负向操作", status="insufficient", occurrence_id="probe-s",
                               observed_step_id="s", impact="untried", recommendation="review")])
    if not step["dispatch_count"]:
        step.update(operation="action", observation_actor=step["action_actor"], action_actor="none")
        for key in ("action_tool", "target_actor", "action_receipt_ref"):
            step.pop(key)
    else:
        step["action_receipt_ref"] = "receipt-1.json"
    row["native_readback"] = dict(action_receipt_ref=step.get("action_receipt_ref"),
                                  verification_actor=step["verification_actor"], results=step["results"])
    file.write_text(json.dumps(row), "utf8")
    step["source_record"]["sha256"] = batch["source_files"][file.name] = sha256(file.read_bytes()).hexdigest()


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("skipped", ["all", "partial"])
@pytest.mark.parametrize("actual", [0, 1])
def test_probe_gap_preserves_independent_read_in_delivery_and_catalog(assess, tmp_path, stage, skipped, actual):
    verify_delivery(assess, tmp_path, stage, skipped=skipped, actual=actual)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("operation", ["query", "check", "select"])
@pytest.mark.parametrize("fault", ["none", "undeclared", "mandatory", "probe", "no-proof", "other-actor", "mismatch"])
def test_conditional_query_with_no_dispatch_is_only_an_observation(assess, tmp_path, stage, fault, operation):
    path, batch, step = interactive(tmp_path, stage, operation, ("click", "click"), actual=int(fault == "mismatch"))
    case, = batch["cases"]
    if fault != "undeclared":
        case["original_requirements"]["steps"][0]["observe_if_skipped"] = True
        case["planned_steps"][0]["observe_if_skipped"] = True
    file = path / step["source_record"]["file"]
    row = json.loads(file.read_bytes())
    for entry, child in zip(row["actions"], step["subactions"], strict=True):
        entry.update(optional=True, disposition="skipped", dispatched=False, evidence=None, reason="first row enough")
        child.update(actor="none", action_actor="none", tool=entry["kind"], action_tool=entry["kind"],
                     action_receipt_ref=None, dispatched=False, dispatch_outcome="skipped", evidence=None)
    if fault == "mandatory":
        row["actions"][0].pop("optional")
    if fault == "probe":
        step["findings"] = [dict(source="负向操作", status="insufficient")]
    if fault == "no-proof":
        (tmp_path / "raw.json").write_bytes(b"[]")
    row["native_readback"] = dict(action_receipt_ref=None, verification_actor=step["verification_actor"],
                                  results=step["results"])
    file.write_text(json.dumps(row), "utf8")
    step["source_record"]["sha256"] = batch["source_files"][file.name] = sha256(file.read_bytes()).hexdigest()
    step.update(operation="action", dispatch_count=0, observation_actor=step["action_actor"], action_actor="none")
    for key in ("action_tool", "target_actor", "action_receipt_ref"):
        step.pop(key)
    if fault == "other-actor":
        step["observation_actor"] = "playwright"
    result = outcome(assess, path, batch)
    if fault in ("none", "mismatch"):
        assert result["business"] == ("passed" if fault == "none" else "failed")
        assert result["steps"][0]["disposition"] == "observed"
        assert result["steps"][0]["operation"] == operation
        assert result["steps"][0]["action_actor"] is None
    else:
        assert result["business"] == "undetermined"
    assert result["steps"][0]["disposition"] != "executed"



@pytest.mark.parametrize("operation", ["query", "check", "select"])
@pytest.mark.parametrize("change", ["valid", "unapproved", "probe", "mandatory", "write", "missing"])
def test_conditional_read_needs_both_plan_and_source(change, operation):
    from ui_test_core.interactive_native import check_plan
    spec = dict(id="home", expected=True)
    shared = dict(step_id="s", operation=operation, expected_result="home", result_checks=[spec], observe_if_skipped=True)
    original = dict(shared, action="verify")
    plan = dict(shared, intent="verify", checks=["home"], actions=[dict(id="a", kind="click", optional=True)])
    case = dict(case_id="A", steps=[plan], original_case=dict(case_id="A", source="approved", version="1.3", steps=[original]))
    if change == "valid":
        check_plan(case, "midscene")
        return
    if change == "unapproved":
        original.pop("observe_if_skipped")
    if change == "probe":
        plan["negative_probe"] = "a"
    if change == "mandatory":
        plan["actions"][0].pop("optional")
    if change == "write":
        plan["actions"][0]["write"] = "create"
    if change == "missing":
        original["result_checks"] = [spec, dict(id="extra", expected=True)]
    with pytest.raises(ValueError):
        check_plan(case, "midscene")


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("variant", ["old", "valid", "drop", "add", "change", "space", "null", "empty",
                                    "blank", "number", "list", "area", "target", "wrong-fact", "absent-fact", "extra-fact"])
def test_hint_is_bound_to_each_native_result(assess, tmp_path, stage, variant):
    from copy import deepcopy
    from ui_test_core.interactive_native import check_plan

    path, batch, step = interactive(tmp_path, stage, kinds=("click",))
    case, = batch["cases"]
    req, = case["original_requirements"]["steps"]
    original, = req["result_checks"]
    hint = "  Only first row.  "
    if variant not in ("old", "add", "extra-fact"):
        original["read_hint"] = {"blank": "  ", "empty": "", "null": None, "number": 1,
                                 "list": ["first"]}.get(variant, hint)
    if variant in ("area", "target"):
        original.pop(variant)
    planned = deepcopy(original)
    if variant == "drop":
        del planned["read_hint"]
    if variant in ("add", "change", "space"):
        planned["read_hint"] = {"change": "Only second row.", "space": hint.strip()}.get(variant, hint)
    # Keep the query contract valid even when testing a legacy hint-free result.
    req["query_ids"] = ["action-1"]
    case["planned_steps"][0].update(result_checks=[planned], query_ids=["action-1"])
    plan = dict(step_id="s", operation="query", intent=req["action"], expected_result=req["expected_result"],
                checks=["count"], actions=[dict(id="action-1", kind="click")],
                query_ids=["action-1"], result_checks=[planned])
    packet = dict(case_id="C", original_case=case["original_requirements"], steps=[plan])
    if stage == "explore-chrome" and variant in ("valid", "wrong-fact", "absent-fact"):
        for executor in ("chrome", stage):
            with pytest.raises(ValueError, match="read_hint"):
                check_plan(packet, executor)
    elif variant in ("old", "valid", "wrong-fact", "absent-fact", "extra-fact"):
        check_plan(packet, stage)
    else:
        with pytest.raises(ValueError, match="read_hint"):
            check_plan(packet, stage)
    raw = tmp_path / "raw.json"
    fact, = json.loads(raw.read_bytes())
    if variant not in ("old", "absent-fact"):
        reading = "Only second row." if variant == "wrong-fact" else hint
        fact["read_hint_sha256"] = sha256(reading.encode()).hexdigest()
    raw.write_bytes(json.dumps([fact]).encode())
    step["results"][0]["evidence"]["sha256"] = sha256(raw.read_bytes()).hexdigest()
    expected = "passed" if variant in ("old", "valid") else "undetermined"
    assert outcome(assess, path, batch)["business"] == expected
    assert assess(batch, path)[0]["assessment"]["business"] == expected


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_changed_read_hint_does_not_erase_a_verified_sibling(assess, tmp_path, stage):
    from copy import deepcopy
    path, batch, step = interactive(tmp_path, stage, actual=1)
    case, = batch["cases"]
    req, = case["original_requirements"]["steps"]
    case["planned_steps"] = deepcopy(case["planned_steps"])
    original = dict(req["result_checks"][0], id="next", read_hint="first")
    req["result_checks"].append(original)
    case["planned_steps"][0]["result_checks"].append(dict(original, read_hint="second"))
    raw = tmp_path / "raw.json"
    fact, = json.loads(raw.read_bytes())
    changed = dict(fact, id="next", read_hint_sha256=sha256(b"second").hexdigest())
    raw.write_bytes(json.dumps([fact, changed]).encode())
    first, = step["results"]
    first["evidence"]["sha256"] = sha256(raw.read_bytes()).hexdigest()
    step["results"].append(dict(first, result_id="next", evidence=dict(first["evidence"], pointer="/1/value")))
    result = outcome(assess, path, batch)
    assert result["business"] == "failed"
    assert [c["status"] for c in result["steps"][0]["checks"]] == ["mismatch", "unreadable"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_missing_probe_cannot_validate_corrupt_or_unrelated_reads(assess, tmp_path, stage):
    path, batch, step = interactive(tmp_path, stage, "click", ("click", "click"), actual=1)
    case, = batch["cases"]
    skip_last(path, case, batch, step)
    assert outcome(assess, path, batch)["business"] == "failed"
    file = path / step["source_record"]["file"]
    for patch in ({"verification_actor": "playwright"}, {"action_receipt_ref": "other"},
                  {"object_id": "other"}, {"results": []}, {"native_trace": ["stale"]}):
        row = json.loads(file.read_bytes())
        row["native_readback"] = dict(action_receipt_ref="receipt-1.json",
                                      verification_actor=step["verification_actor"], results=step["results"])
        row["native_readback"].update(patch)
        file.write_text(json.dumps(row), "utf8")
        step["source_record"]["sha256"] = batch["source_files"][file.name] = sha256(file.read_bytes()).hexdigest()
        assert outcome(assess, path, batch)["business"] == "undetermined"
    skip_last(path, case, batch, step)
    (tmp_path / "raw.json").write_bytes(b"[]")
    assert outcome(assess, path, batch)["business"] == "undetermined"


def dependency_row(path, batch, step, skipped, variant):
    from copy import deepcopy
    case, = batch["cases"]
    plan, = case["planned_steps"]
    source, = case["original_requirements"]["steps"]
    file = path / step["source_record"]["file"]
    row = json.loads(file.read_bytes())
    start, end = "2026-12-10T12:00:00.000Z", "2026-12-10T12:00:01.000Z"
    if skipped == "selected":
        del plan["negative_probe"]
        plan["observe_if_skipped"] = source["observe_if_skipped"] = True
        step["findings"] = []
    else:
        row["actions"][0]["evidence"]["ended_at"] = step["subactions"][0]["evidence"]["ended_at"] = start
    if variant != "mismatch":
        source["result_checks"].append(dict(id="missing", expected=True, target="Other", area="review"))
    stop = "E_INTERACTIVE_DEPENDENCY"
    row.update(stop=stop, signals=dict(started_at=start, ended_at=end), write=None, checks=[])
    for i, check in enumerate(plan["result_checks"]):
        value = step["results"][0]["actual"] if i == 0 else None
        row["checks"].append(dict(id=check["id"], label=check["target"], phase="after", kind="native",
                                  actor=step["verification_actor"], private=False, at=end, expected=check["expected"],
                                  actual=value, passed=value == check["expected"]))
    step.update(status="blocked" if variant == "missing" else "failed", reason=stop, stop=stop,
                checks=deepcopy(row["checks"]))
    case.update(status="blocked", attempt_progress="interrupted", reason=stop)
    batch["stop"] = stop
    file.write_text(json.dumps(row), "utf8")
    step["source_record"]["sha256"] = batch["source_files"][file.name] = sha256(file.read_bytes()).hexdigest()
    return row


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("skipped", ["selected", "partial"])
@pytest.mark.parametrize("variant", ["mismatch", "mixed", "missing"])
def test_stop_delivery(assess, stage, skipped, variant):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as work:
        verify_delivery(assess, Path(work), stage, skipped=skipped, actual=int(variant != "missing"), dependency=variant)


@pytest.mark.parametrize("defect", ["short", "wrong-id", "no-dependency", "all-passed", "unknown"])
def test_dependency_can_only_stop_after_the_full_sequence_and_an_unmet_condition(tmp_path, defect):
    from ui_test_core.interactive_projection import checks
    path, batch, step = interactive(tmp_path, "midscene", "query", ("click",), actual=int(defect != "all-passed"))
    case, = batch["cases"]
    skip_last(path, case, batch, step)
    row = dependency_row(path, batch, step, "selected", "mismatch")
    plan = dict(case["planned_steps"][0], checks=["count"], actions=list(row["actions"]),
                required_for_next=["count"])
    if defect == "short":
        plan["actions"].append(dict(id="second", kind="click"))
    if defect == "wrong-id":
        plan["required_for_next"] = ["other"]
    if defect == "no-dependency":
        plan.pop("required_for_next")
    if defect == "unknown":
        row["actions"][0]["disposition"] = "unknown"
    with pytest.raises(ValueError, match="DEPENDENCY"):
        checks(row, plan)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("defect", ["other", "stop", "complete", "later", "reason", "checks", "time", "empty", "write",
                                    "other-receipt", "actor", "observer", "object", "projection", "raw"])
def test_dependency_stop_cannot_recover_unrelated_or_incomplete_records(assess, tmp_path, stage, defect):
    path, batch, step = interactive(tmp_path, stage, "query", ("click",), actual=1)
    case, = batch["cases"]
    skip_last(path, case, batch, step)
    row = dependency_row(path, batch, step, "selected", "mismatch")
    if defect == "other":
        row["stop"] = step["stop"] = step["reason"] = batch["stop"] = "E_INTERACTIVE_TIMEOUT"
    if defect == "stop":
        step["stop"] = None
    if defect == "complete":
        case["attempt_progress"] = "complete"
    if defect == "later":
        batch["timeline"] = [dict(sequence=2, step_id="other")]
    if defect == "reason":
        row["actions"][0]["reason"] = ""
    if defect == "checks":
        step["checks"] = []
    if defect == "time":
        row["checks"][0]["at"] = step["checks"][0]["at"] = "2026-12-10T11:59:00.000Z"
    if defect == "empty":
        row["actions"] = step["subactions"] = []
    if defect == "write":
        row["actions"][0]["write"] = "delete"
    if defect == "other-receipt":
        row["native_readback"]["action_receipt_ref"] = "other"
    if defect == "actor":
        row["native_readback"]["verification_actor"] = "other"
    if defect == "observer":
        step["observation_actor"] = "other"
    if defect == "object":
        row["native_readback"]["object_id"] = "other"
    if defect == "projection":
        step["results"] = []
    file = path / step["source_record"]["file"]
    file.write_text(json.dumps(row), "utf8")
    if defect == "raw":
        file.write_bytes(b"{}")
    else:
        step["source_record"]["sha256"] = batch["source_files"][file.name] = sha256(file.read_bytes()).hexdigest()
    assert outcome(assess, path, batch)["business"] == "undetermined"


if __name__ == "__main__":
    # Candidate-bound offline check. Keep the fixture for independent review.
    import sys
    from pathlib import Path
    from ui_test_core.suite import selected_suite

    root = Path(sys.argv[1])
    for route in ("midscene", "explore-chrome"):
        mode = sys.argv[2]
        if mode in ("stopped-state", "stopped-probe", "stopped-gap"):
            state = mode == "stopped-state"
            gap = mode == "stopped-gap"
            run, observations, step = interactive(root / route, route, "query" if state else "click",
                                                  ("click",) if state else ("click", "click"), actual=int(not gap))
            skip_last(run, observations["cases"][0], observations, step)
            dependency_row(run, observations, step, "selected" if state else "partial", "missing" if gap else "mixed")
            verdict = outcome(selected_suite().load_package("execution-report").assess_batch, run, observations)
            row, = verdict["steps"]
            print(route, verdict["progress"], verdict["business"], row["disposition"],
                  row["checks"][0]["actual"], row["checks"][1]["status"], row.get("operation_gap"))
            continue
        probe = mode in ("mismatch", "skipped")
        run, observations, actual_step = interactive(root / route, route, "click" if probe else "query",
                                                      ("click", "click"), actual=int(sys.argv[2] == "mismatch"))
        if probe:
            skip_last(run, observations["cases"][0], observations, actual_step)
        if sys.argv[2] == "damaged":
            actual_step["subactions"].reverse()
        verdict = outcome(selected_suite().load_package("execution-report").assess_batch, run, observations)
        print(route, verdict["steps"][0]["disposition"], verdict["business"])
        if probe:
            print(verdict["steps"][0]["checks"][0]["actual"], verdict["steps"][0]["operation_gap"])
