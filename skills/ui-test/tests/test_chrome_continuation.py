"""Offline public workflow test. The synthetic emitter never opens a browser."""
import copy
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import pytest

from ui_test_core.suite import selected_suite
from ui_test_core.workflow import workflow

fixtures = runpy.run_path(str(Path(__file__).with_name("test_interactive.py")))
digest = fixtures["digest"]


def emit(path, data):
    path.write_text(json.dumps(data), encoding="utf8")


def approval(plan, scope):
    return dict(run_id=plan["run_id"], executor="chrome", order=plan["order"],
                plan_sha256=hashlib.sha256(json.dumps(plan).encode()).hexdigest(),
                approval_ref=scope["approval_ref"], target_ref=scope["target_ref"],
                disclosure=scope["disclosure"], limited_read=scope["limited_read"])


def synthetic_attempt(folder, scope):
    # The offline emitter has no native view. Supply one failed read before
    # the initial projection is generated and sealed, never after delivery.
    path = folder / "interactive-end.json"
    terminal = json.loads(path.read_bytes())
    last = terminal["records"][-1]
    record = folder / last["file"]
    row = json.loads(record.read_bytes())
    assert row["step_id"] == "G03" and row["stop"] and not row["actions"]
    row["limited_reads"] = [dict(result_id="seen", object_ref=row["object_ref"],
                                 approval_ref=scope["approval_ref"], at=row["started_at"],
                                 actor="chrome-devtools-mcp", outcome="attempted", reason="outside", ordinal=1,
                                 before=dict(timeOrigin=1, top=800, left=0, width=120, height=10, visible=False),
                                 observation_ref="fixture")]
    emit(record, row)
    last["sha256"] = digest(record)
    emit(path, terminal)


def source(root, *, edit_only=False, legacy=False, p1=None):
    plan, packets, scope = fixtures["serial_items"](root)
    indices = [0, 4, 5, 2, 6]
    plan["cases"] = [plan["cases"][i] for i in indices]
    packets = [packets[i] for i in indices]
    packets[-1]["steps"].pop()
    plan["cases"][-1]["steps"].pop()
    plan["order"] = ["A03", "F03", "G03", "D03", "C03"]
    poc = {k: packets[0]["scope"][k] for k in ("project_group", "product", "system", "environment")}
    poc["source"] = "confirmed-test-data"
    for packet, case in zip(packets, plan["cases"]):
        packet["scope"]["poc"] = poc
        packet["evidence_policy"] = dict(business_values="poc-original", credential_isolation=True,
                                         screenshot_on_ui_change=True)
        step = case["steps"][0]
        if step.get("permission"):
            step["permission"].update(entry="https://example.invalid/", project="Synthetic")
            step["effect_guard"] = dict(state="Ready")
    plan["cases"][0]["steps"][0]["readonly_steps"] = ["F03"]
    for i, key in ((3, "refresh"), (4, "absent")):
        case = plan["cases"][i]
        case["steps"][0]["readonly_steps"] = [key]
        case["steps"].append(dict(plan["cases"][1]["steps"][0], step_id=key))
        packets[i]["steps"].append(dict(packets[1]["steps"][0], step_id=key))
    plan["order"] = [step["step_id"] for case in plan["cases"] for step in case["steps"]]
    writes = ["create-A", "edit-A", "delete-A"]
    scope.update(writes=writes, write_targets={k: scope["write_targets"][k] for k in writes},
                 poc=poc, account_ref="operator", target_ref="https://example.invalid/")
    if edit_only:
        plan["cases"].pop()
        packets.pop()
        del plan["order"][-2:]
        del scope["write_targets"][scope["writes"].pop()]
    items = plan, packets, scope
    proof = None
    if p1:
        scope["limited_read"] = dict(phase=p1, account="operator", recipient="existing", limit=2,
                                     authority_file="decision.json", plan_ref="approved-plan",
                                     project_ref="project", selection_ref="selected",
                                     decisions={k: "approve" for k in plan["order"]})
        plan["cases"][2]["steps"][0]["result_checks"] = [
            dict(id="seen", wait="direct", area="List", target="State")]
        proof = approval(plan, scope)
    result = fixtures["execute"](root, items, authority=proof)
    assert "exploration_handoff" in result, result
    h = result["exploration_handoff"]
    folder = Path(h["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    subprocess.run(["node", str(host), str(folder), "serial-read-ok", "continuation"], check=True, timeout=90 if p1 else 30)
    if legacy:
        # Emulate pre-binding registration before the first projection is sealed.
        reservation = folder / "interactive-reservation.json"
        raw = json.loads(reservation.read_bytes())
        del raw["task_binding"]
        emit(reservation, raw)
        (root / "临时/workflow" / plan["run_id"] / "task-binding.json").rename(root / "fixture-unused.json")
    if p1:
        synthetic_attempt(folder, scope)
    result = fixtures["execute"](root, items, authority=proof)
    assert "explore" in result["deliveries"], result
    assert json.loads((folder / "observations.json").read_bytes())["cases"][0]["steps"][0]["write_state"] == "accepted"
    return folder, items


def follow(root, folder, items, run="next"):
    plan, packets, scope = copy.deepcopy(items)
    scope.update(approval_ref=run, writes=scope["writes"][1:], chrome_continuation=dict(
        run_id=plan["run_id"], step_id="A03", request_sha256=digest(root / "approved.json"),
        plan_sha256=digest(folder / "chrome-plan.json"), observations_sha256=digest(folder / "observations.json")))
    del scope["write_targets"]["create-A"]
    plan.update(approval_ref=run, run_id=run, order=plan["order"][2:], cases=plan["cases"][2:])
    packets = packets[2:]
    for case, packet in zip(plan["cases"], packets):
        case["attempt_ref"] = run
        packet["run"]["run_id"] = run
    return plan, packets, scope


def submit(root, items, dest="next"):
    plan, packets, scope = items
    next_request = json.loads((root / "approved.json").read_bytes())
    next_request["scope"] = scope
    next_request["plan"]["file"] = f"{dest}/packets.json"
    exp = next_request["explore"]
    exp.update(run_id=plan["run_id"], steps=f"{dest}/plan.json")
    (root / dest).mkdir(exist_ok=True)
    for name, data in (("plan.json", plan), ("packets.json", packets)):
        emit(root / dest / name, data)
        exp["files"][dest + "/" + name] = digest(root / dest / name)
        del exp["files"][name]
    if "limited_read" in scope:
        name = scope["limited_read"]["authority_file"]
        if name != "decision.json":
            emit(root / name, approval(plan, scope))
            exp["files"][name] = digest(root / name)
            del exp["files"]["decision.json"]
    path = root / dest / "request.json"
    emit(path, next_request)
    return workflow(selected_suite(), path, digest(path))


@pytest.mark.parametrize("phase", ["p1-before", "p1-after"])
def test_p1_snapshot_caps_remaining_reads(tmp_path_factory, phase):
    root = tmp_path_factory.mktemp("p1")
    folder, items = source(root, p1=phase)
    original = digest(root / "decision.json")
    pending = follow(root, folder, items)
    rule = pending[2]["limited_read"]
    rule.update(limit=1)
    assert "exploration_handoff" not in submit(root, pending)  # old approval
    rule.update(authority_file="next/decision.json")
    for delta in (dict(limit=2), dict(limit=0), dict(limit=True), dict(account="other"),
                  dict(recipient="other"), dict(selection_ref="other"), dict(plan_ref="other")):
        invalid = copy.deepcopy(pending)
        invalid[2]["limited_read"].update(delta)
        assert "exploration_handoff" not in submit(root, invalid), delta
    result = submit(root, pending)
    assert "exploration_handoff" in result, result
    assert result["exploration_handoff"]["scope"]["limited_read"] == rule
    assert digest(root / "decision.json") == original
    if phase == "p1-after":
        # One more failed read in the intermediate run exhausts the grant
        # even though the first run considered in isolation still has one.
        handoff = result["exploration_handoff"]
        current = Path(handoff["output"])
        host = Path(__file__).with_name("interactive_non_dispatch.cjs")
        subprocess.run(["node", str(host), str(current), "serial-read-ok", "continuation"],
                       check=True, timeout=90)
        synthetic_attempt(current, pending[2])
        assert "explore" in submit(root, pending)["deliveries"]
        retry = follow(root, folder, items, "third")
        retry[2]["chrome_continuation"]["retry_after"] = dict(
            run_id="next", request_sha256=handoff["request_sha256"],
            plan_sha256=handoff["plan_sha256"], observations_sha256=digest(current / "observations.json"))
        retry[2]["limited_read"].update(limit=1, authority_file="third/decision.json")
        assert "exploration_handoff" not in submit(root, retry, "third")


def test_one_sealed_creation_allows_only_its_undispatched_tail(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp('tail')
    folder, items = source(tmp_path)
    before = {f: digest(f) for f in folder.iterdir() if f.is_file()}
    next_items = follow(tmp_path, folder, items)
    # A fresh request must not be able to mint or widen permission.
    for fault in ("hash", "forged", "target", "account", "approval", "runner", "write", "operation",
                  "requirement", "scope", "drop", "duplicate"):
        changed = copy.deepcopy(next_items)
        plan, packets, scope = changed
        if fault == "hash":
            scope["chrome_continuation"]["observations_sha256"] = "0" * 64
        elif fault == "forged":
            scope["chrome_continuation"]["subject"] = "Other"
        elif fault == "target":
            scope["target_ref"] += "different"
        elif fault == "account":
            scope["account_ref"] = "other"
        elif fault == "approval":
            scope["approval_ref"] = plan["approval_ref"] = items[2]["approval_ref"]
        elif fault == "runner":
            plan["executor"] = "midscene"
        elif fault == "write":
            scope["writes"].insert(0, "create-A")
        elif fault == "operation":
            plan["cases"][1]["steps"][0]["permission"]["count"] = 2
        elif fault == "requirement":
            plan["cases"][0]["steps"][0]["checks"] = ["other"]
        elif fault == "scope":
            packets[1]["objective"] = "Other task"
        elif fault == "drop":
            plan["order"].pop(0)
        elif fault == "duplicate":
            plan["order"].insert(0, "A03")
        assert "exploration_handoff" not in submit(tmp_path, changed), fault
    for name in ("interactive-result-01.json", "interactive-readback-01.json", "interactive-01.json",
                 "interactive-reservation.json", "stage.json", ".chrome-projection.sha256"):
        target = folder / name
        target.rename(target.with_suffix(".absent"))
        assert "exploration_handoff" not in submit(tmp_path, next_items), name
        target.with_suffix(".absent").rename(target)
        assert digest(target) == before[target]
    assert not (tmp_path / "临时/workflow/next").exists()
    result = submit(tmp_path, next_items)
    assert result["reason"] == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED", result
    assert result["exploration_handoff"]["scope"]["writes"] == ["edit-A", "delete-A"]
    assert all(digest(f) == sha for f, sha in before.items())
    command = Path(result["exploration_handoff"]["output"]) / "interactive-reservation.json"
    subprocess.run(["node", str(Path(__file__).with_name("chrome_continuation.cjs")), str(command)],
                   check=True, timeout=660)
    assert "exploration_handoff" not in submit(tmp_path, follow(tmp_path, folder, items, "newer"))


def test_stopped_continuation_has_its_own_delivery_and_cannot_be_reissued(tmp_path_factory):
    root = tmp_path_factory.mktemp("seal")
    folder, items = source(root)
    pending = follow(root, folder, items)
    handoff = submit(root, pending)["exploration_handoff"]
    current = Path(handoff["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    subprocess.run(["node", str(host), str(current), "serial-read-ok", "continuation"], check=True, timeout=90)
    result = submit(root, pending)
    assert "explore" in result["deliveries"], result
    new = json.loads((current / "observations.json").read_bytes())
    assert new["chrome_continuation"] == pending[2]["chrome_continuation"]
    assert new["stop"] and not list(current.glob("interactive-write-*.json"))
    pin, = (root / "临时/workflow").glob("chrome-continuation-*.json")
    pin.rename(pin.with_suffix(".missing"))
    assert "exploration_handoff" not in submit(root, follow(root, folder, items, "newer"))

def test_bind_legacy_query_roles_without_editing_the_sealed_tail():
    import pytest
    from ui_test_core.chrome_continuation import compare_plan
    from ui_test_core.interactive_native import check_plan
    actions = [dict(id="find.fill", kind="fill"), dict(id="find.query", kind="click"),
               dict(id="find.next", kind="click", optional=True)]
    check = dict(id="hit", source="codex-snapshot", wait="direct", area="List",
                 target="Label", expected="Present")
    step = dict(step_id="look", operation="query", intent="Find", expected_result="Listed",
                actions=actions, checks=["hit"], result_checks=[check])
    source = dict(step_id="look", operation="query", action="Find", expected_result="Listed",
                  result_checks=[check])
    case = dict(case_id="sample", steps=[step], attempt_ref="a", original_case=dict(version="1.3",
                source="original", case_id="sample", steps=[source]))
    old = dict(order=["save", "checked", "look"], cases=[case])
    packet = dict(run=dict(run_id="a"), steps=[step])
    tail = dict(order=["look"], run_id="b", approval_ref="b", cases=[copy.deepcopy(case)])
    tail["cases"][0]["attempt_ref"] = "b"
    target = tail["cases"][0]
    target["steps"][0]["query_ids"] = ["find.query"]
    target["original_case"]["steps"][0].update(query_ids=["find.query"],
        arrival_ids=["find.fill", "find.next"], actions=copy.deepcopy(actions))

    def compare(plan, original=old):
        return compare_plan(original, [packet], plan, [dict(packet, run=dict(run_id="b"))],
                            dict(step_id="save", readonly_steps=["checked"]))
    before = copy.deepcopy(old)
    with pytest.raises(ValueError, match="QUERY_SCOPE"):
        check_plan(target, "chrome")
    target["original_case"]["steps"][0]["post_query_ids"] = ["find.next"]
    compare(tail)
    assert old == before
    for executor in ("chrome", "midscene"):
        check_plan(target, executor)
        for fault in ("mandatory", "other", "change", "missing", "duplicate", "write", "partial"):
            broken = copy.deepcopy(target)
            raw = broken["original_case"]["steps"][0]
            trigger = broken["steps"][0]
            if fault == "mandatory":
                trigger["actions"][-1]["optional"] = False
            elif fault == "other":
                trigger["actions"][-1]["id"] = raw["arrival_ids"][-1] = raw["post_query_ids"][0] = "find.reset"
            elif fault == "change":
                trigger["actions"][-1]["kind"] = "fill"
            elif fault == "missing":
                raw.pop("post_query_ids")
            elif fault == "duplicate":
                raw["post_query_ids"].append("find.next")
            elif fault == "write":
                trigger["actions"][-1]["write"] = "publish"
            else:
                trigger["actions"][-1]["id"] = raw["arrival_ids"][-1] = raw["post_query_ids"][0] = "a.identity.back"
            raw["actions"] = copy.deepcopy(trigger["actions"])
            with pytest.raises(ValueError, match="QUERY_SCOPE"):
                check_plan(broken, executor)
    for change in ("optional", "write", "trigger", "drop", "arrival", "original", "reorder"):
        item = copy.deepcopy(tail)
        line = item["cases"][0]["steps"][0]
        src = item["cases"][0]["original_case"]["steps"][0]
        if change == "optional":
            line["actions"][-1]["optional"] = False
        elif change == "write":
            line["actions"][-1]["write"] = "publish"
        elif change == "trigger":
            line["query_ids"] = src["query_ids"] = ["find.fill"]
            src["arrival_ids"] = ["find.query", "find.next"]
        elif change == "drop":
            line["actions"].pop()
        elif change == "arrival":
            src["arrival_ids"].reverse()
        elif change == "original":
            src["actions"][0]["kind"] = "click"
        else:
            line["actions"].reverse()
        with pytest.raises(ValueError, match="CHROME_CONTINUATION"):
            compare(item)
    # A prior declaration is immutable, even on a verified continuation.
    pinned = copy.deepcopy(old)
    pinned["cases"][0]["steps"][0]["query_ids"] = ["find.fill"]
    with pytest.raises(ValueError, match="CHROME_CONTINUATION"):
        compare(tail, pinned)

@pytest.mark.parametrize("legacy", [False, True])
def test_sealed_undispatched_stop_needs_its_own_proof_and_single_successor(tmp_path_factory, legacy):
    root = tmp_path_factory.mktemp("retry")
    folder, items = source(root, legacy=legacy)
    pending = follow(root, folder, items)
    handoff = submit(root, pending)["exploration_handoff"]
    current = Path(handoff["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    subprocess.run(["node", str(host), str(current), "serial-read-ok", "continuation"], check=True, timeout=90)
    assert "explore" in submit(root, pending)["deliveries"]
    retry = follow(root, folder, items, "third")
    ref = retry[2]["chrome_continuation"]
    assert "exploration_handoff" not in submit(root, retry, "third")
    ref["retry_after"] = dict(run_id="next", request_sha256=handoff["request_sha256"],
                              plan_sha256=handoff["plan_sha256"], observations_sha256="0"*64)
    assert "exploration_handoff" not in submit(root, retry, "third")
    ref["retry_after"]["observations_sha256"] = digest(current / "observations.json")
    write = current / "interactive-write-01.json"
    emit(write, {})
    assert "exploration_handoff" not in submit(root, retry, "third")
    write.rename(current / "untrusted-fixture.json")
    accepted = submit(root, retry, "third")
    assert "exploration_handoff" in accepted, accepted
    later = follow(root, folder, items, "fourth")
    later[2]["chrome_continuation"].update(retry_after=ref["retry_after"])
    assert "exploration_handoff" not in submit(root, later, "fourth")
    assert len(list((root / "临时/workflow").glob("chrome-continuation-*.json"))) == 2
    third = Path(accepted["exploration_handoff"]["output"])
    subprocess.run(["node", str(host), str(third), "serial-read-ok", "continuation"], check=True, timeout=90)
    final = submit(root, retry, "third")
    assert "explore" in final["deliveries"], final
    view = json.loads((third / "observations.json").read_bytes())["task_progress"]
    assert [s["run_id"] for s in view["segments"]] == ["unit-run", "next", "third"]
    assert [w["id"] for w in view["writes"]] == ["create-A"]
    assert not view["continuous"] and not view["independent"]
    assert all(s["stop"] for s in view["segments"])
    assert all(sid in view["required"] for sid in items[0]["order"])
    from ui_test_core.task_progress import read_task_progress
    assert read_task_progress(root, "explore-chrome", "third") == view
    from ui_test_core.workflow import owned
    lookup = owned(selected_suite(), "run-catalog", "lookup").lookup
    assert lookup(root, stage="third", read_only=True)["matches"][0]["task_progress"] == view
    page = Path(final["deliveries"]["explore"]["report"]).read_text(encoding="utf8")
    assert "原报告 unit-run" in page and "原报告 next" in page and "尝试 next" in page
    if legacy:
        assert "A03" in view["remaining"] and "历史" in page
        readback = folder / "interactive-readback-01.json"
        readback.rename(folder / "fixture-readback.missing")
        broken = lookup(root, stage="third", read_only=True)["matches"][0]["task_progress"]
        assert broken["source_unavailable"] and not broken["independent"]
        with pytest.raises(ValueError):
            read_task_progress(root, "explore-chrome", "third")


def test_stopped_tail_cannot_repeat_even_one_dispatched_query_or_preparation():
    import pytest
    from ui_test_core.chrome_continuation import _undispatched_tail
    ids = ["open.ops", "open.messages", "open.notices"]
    steps = [dict(step_id="open", operation="query", actions=[dict(id=i, kind="click") for i in ids],
                  query_ids=[ids[-1]]), dict(step_id="find", actions=[dict(id="reset"), dict(id="query")])]
    plan = dict(order=["open", "find"], cases=[dict(steps=steps)])
    stopped = dict(id="reset", dispatched=False, disposition="not-dispatched", evidence=None)
    rows = [dict(step_id="open"), dict(step_id="find", actions=[stopped], stop="blocked")]
    def check():
        _undispatched_tail(dict(stop="blocked"), plan, "find", rows)
    check()
    for bad in (dict(dispatched=True), dict(id="query"), dict(evidence={1: 2}), dict(disposition="unknown")):
        rows[-1]["actions"] = [dict(stopped, **bad)]
        with pytest.raises(ValueError):
            check()
    rows[-1]["actions"] = [stopped]
    steps[0]["actions"][2]["id"] = "open.query"
    with pytest.raises(ValueError):
        check()
