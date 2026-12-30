"""Sealed edit with an interrupted readback. All tools and data are synthetic."""
import copy
import json
from pathlib import Path
import runpy
import subprocess

import pytest

chrome = runpy.run_path(str(Path(__file__).with_name("test_chrome_continuation.py")))
fixtures = chrome["fixtures"]
submit = chrome["submit"]
digest = chrome["digest"]


def run_emitter(handoff):
    folder = Path(handoff["output"])
    subprocess.run(["node", str(Path(__file__).with_name("interactive_non_dispatch.cjs")),
                    str(folder), "serial-read-ok", "continuation"], check=True, timeout=240)
    return folder


def sample(root, *, with_cleanup=True):
    plan, packets, scope = fixtures["serial_items"](root)
    cases = plan["cases"]
    create, read, edit, cleanup = [cases[i]["steps"][0] for i in (0, 4, 2, 6)]
    create["readonly_steps"] = ["F03"]
    checks = ["D05", "D06", "D07", "D07-return", "D08"]
    edit.update(step_id="D04", readonly_steps=checks)
    cleanup.update(readonly_steps=["absent"])
    for step in (create, edit, cleanup):
        step["permission"].update(entry="https://example.invalid/", project="Synthetic")
        step["effect_guard"] = dict(state="Ready")
    cases[0]["steps"].append(read)
    cases[2]["steps"].extend(dict(read, step_id=name, actions=[] if name=="D05" else [
        dict(kind="click", intent="Lookup", id=name+"-lookup")]) for name in checks)
    select = dict(read, step_id="C02", actions=[dict(kind="click", intent="Find revised record", id="C02-find")])
    cases[6]["steps"] = [select, cleanup, dict(read, step_id="absent")]
    plan["cases"] = [cases[i] for i in ((0, 2, 6) if with_cleanup else (0, 2))]
    plan["order"] = [s["step_id"] for c in plan["cases"] for s in c["steps"]]
    poc = {k: packets[0]["scope"][k] for k in ("project_group", "product", "system", "environment")}
    poc["source"] = "confirmed-test-data"
    packets = [fixtures["pack"](plan["run_id"], c["case_id"], c["steps"]) for c in plan["cases"]]
    for packet, op in zip(packets, ("submit","update","delete")):
        packet["steps"][1 if op == "delete" else 0]["action"] = op
        packet["scope"]["poc"] = poc
        packet["evidence_policy"] = dict(business_values="poc-original", credential_isolation=True,
                                         screenshot_on_ui_change=True)
    writes = ["create-A", "edit-A"] + (["delete-A"] if with_cleanup else [])
    scope.update(task_id="edit-stop", writes=writes, write_targets={k: scope["write_targets"][k] for k in writes},
                 poc=poc, account_ref="operator", target_ref="https://example.invalid/")
    scope["write_targets"]["edit-A"]["rename"] = {"from":"Object", "to":"Revised"}
    items = plan, packets, scope
    result = fixtures["execute"](root, items)
    assert "exploration_handoff" in result, result
    folder = run_emitter(result["exploration_handoff"])
    result = fixtures["execute"](root, items)
    assert "explore" in result["deliveries"], result
    obs = json.loads((folder / "observations.json").read_bytes())
    assert obs["stop"] and obs["timeline"][-1]["step_id"] == "D06", obs["timeline"]
    assert [w["state"] for w in obs["task_progress"]["writes"]] == ["accepted","unknown"]
    return folder, items


def follow(root, folder, items, run="next"):
    plan, packets, scope = copy.deepcopy(items)
    scope.update(approval_ref=run, writes=scope["writes"][2:], chrome_continuation=dict(
        run_id=plan["run_id"], step_id="D04", request_sha256=digest(root / "approved.json"),
        plan_sha256=digest(folder / "chrome-plan.json"), observations_sha256=digest(folder / "observations.json")))
    for name in ("create-A", "edit-A"):
        del scope["write_targets"][name]
    plan.update(approval_ref=run,run_id=run,order=plan["order"][4:],cases=plan["cases"][1:])
    packets = packets[1:]
    for item in (packets[0],plan["cases"][0]):
        del item["steps"][:2]
    for case, packet in zip(plan["cases"],packets):
        case["attempt_ref"] = run
        packet["run"]["run_id"] = run
    return plan, packets, scope


def test_edit_resume(tmp_path_factory):
    root = tmp_path_factory.mktemp("edit")
    folder, items = sample(root)
    tail = follow(root, folder, items)
    assert tail[0]["order"][:4] == ["D06", "D07", "D07-return", "D08"]
    assert tail[2]["writes"] == ["delete-A"]
    for fault in ("task", "account", "approval", "step", "object", "packet", "skip", "write", "runner"):
        plan, packets, scope = copy.deepcopy(tail)
        if fault == "task":
            scope["task_id"] = "other"
        elif fault == "account":
            scope["account_ref"] = "other"
        elif fault == "approval":
            plan["approval_ref"] = scope["approval_ref"] = items[2]["approval_ref"]
        elif fault == "step":
            scope["chrome_continuation"]["step_id"] = "A03"
        elif fault == "object":
            scope["write_targets"]["delete-A"]["object"] = "another"
        elif fault == "packet":
            packets[0]["branch"]["branch_id"] = "another"
        elif fault == "skip":
            plan["order"].pop(0)
            plan["cases"][0]["steps"].pop(0)
            packets[0]["steps"].pop(0)
        elif fault == "write":
            scope["writes"].insert(0, "edit-A")
            scope["write_targets"]["edit-A"] = items[2]["write_targets"]["edit-A"]
        else:
            plan["executor"] = "midscene"
        assert "exploration_handoff" not in submit(root, (plan, packets, scope)), fault
    trace = root / "临时/workflow"
    expected = {f: digest(f) for f in folder.iterdir() if f.is_file()}
    for target in (folder/"interactive-04.json", folder/"interactive-write-02.json",
                   folder/"interactive-result-02.json", folder/"stage.json", folder/".chrome-projection.sha256",
                   *trace.glob("task-effect-*.json"), *trace.glob("interactive-effect-*.json")):
        hidden = target.with_suffix(".missing")
        target.rename(hidden)
        try:
            assert "exploration_handoff" not in submit(root, tail), target
        finally:
            hidden.rename(target)
    assert not (trace / "next").exists()
    result = submit(root, tail)
    assert "exploration_handoff" in result, result
    result_handoff = result["exploration_handoff"]
    new = run_emitter(result_handoff)
    result = submit(root, tail)
    assert "explore" in result["deliveries"], result
    obs = json.loads((new / "observations.json").read_bytes())
    assert not obs["stop"], (obs["stop"], obs["timeline"])
    only, = new.glob("interactive-write-*.json")
    assert json.loads(only.read_bytes())["id"] == "delete-A"
    assert obs["timeline"][-1]["step_id"] == "absent"
    assert obs["cases"][-1]["steps"][1]["write_state"] == "deleted"
    from ui_test_core.interactive_projection import epoch_ms
    deletion = json.loads((new / obs["cases"][-1]["steps"][1]["source_record"]["file"]).read_bytes())
    action = deletion["actions"][-1]["evidence"]
    receipt = json.loads((new / action["receipt"]["ref"]).read_bytes())
    submit_ms = deletion["write"]["pending_readback"]["expected"]["deletion"]["submit_ms"]
    assert epoch_ms(action["started_at"]) < submit_ms == epoch_ms(receipt["started_at"])
    link = obs["cases"][0]["steps"][-1]["prior_reconciliation"]
    assert link["id"] == "edit-A" and link["object_id"] == "025" and link["run_id"] == "unit-run"
    proof = json.loads((new / link["evidence_ref"]["file"]).read_bytes())
    assert [q["step_id"] for q in proof["queries"]] == ["D06", "D08"]
    assert proof["form"]["step_id"] == "D07"
    assert proof["prior_records"][0]["records"] == [
        dict(file=name, sha256=expected[folder/name]) for name in ("interactive-03.json", "interactive-04.json")]
    assert all(digest(f) == sha for f, sha in expected.items())
    assert "exploration_handoff" not in submit(root, follow(root, folder, items, "again"), "again")

    from ui_test_core.chrome_continuation import _edited, runtime
    prior = runtime(result_handoff)
    pending = prior["pending"]
    info = json.loads((folder / "observations.json").read_bytes())
    rows = [r for case in info["cases"] for r in case["steps"]]
    step = items[0]["cases"][1]["steps"][0]
    current = copy.deepcopy(pending["source"])
    def previous(data, seq):
        return _edited(lambda *_: data, folder, prior, current, rows[2], step, pending["target"], seq)
    assert len(previous(None, rows[:3])["pending"]["refs"]) == 1
    dispatched = dict(stop="E_STOP", actions=[dict(dispatched=True)], write=None)
    with pytest.raises(ValueError):
        previous(dispatched, rows)
    current["write"]["pending_readback"]["object_id"] = "026"
    with pytest.raises(ValueError):
        previous(None, rows[:4])


def test_interrupted_edit_can_finish_reads_without_cleanup_permission(tmp_path_factory):
    root = tmp_path_factory.mktemp("readonly")
    folder, items = sample(root, with_cleanup=False)
    request = follow(root, folder, items)
    assert request[0]["order"] == ["D06", "D07", "D07-return", "D08"]
    assert request[2]["writes"] == [] and request[2]["write_targets"] == {}
    before = {f: digest(f) for f in folder.iterdir() if f.is_file()}
    trace = root / "临时/workflow"
    locks = {f: digest(f) for f in trace.glob("*-effect-*.json")}
    assert len(locks) == 4
    for fault in ("cleanup", "repeat", "old-approval", "stale-proof", "missing-query"):
        plan, packets, scope = copy.deepcopy(request)
        if fault in ("cleanup", "repeat"):
            effect = "delete" if fault == "cleanup" else "edit"
            scope["writes"].append(effect + "-A")
            scope["write_targets"][effect + "-A"] = dict(object="generated.A", effect=effect)
        elif fault == "old-approval":
            plan["approval_ref"] = scope["approval_ref"] = items[2]["approval_ref"]
        elif fault == "stale-proof":
            scope["chrome_continuation"]["observations_sha256"] = "a" * 64
        else:
            plan["order"].pop()
            plan["cases"][0]["steps"].pop()
            packets[0]["steps"].pop()
        assert "exploration_handoff" not in submit(root, (plan, packets, scope)), fault
    assert not (trace / "next").exists()
    result = submit(root, request)
    assert "exploration_handoff" in result, result
    handoff = result["exploration_handoff"]
    assert handoff["scope"]["writes"] == [] and handoff["scope"]["write_targets"] == {}
    current = run_emitter(handoff)
    published = submit(root, request)
    assert "explore" in published["deliveries"], published
    obs = json.loads((current / "observations.json").read_bytes())
    assert not obs["stop"] and [s["step_id"] for s in obs["timeline"]] == request[0]["order"]
    assert obs["cases"][0]["steps"][-1]["prior_reconciliation"]["id"] == "edit-A"
    task = obs["task_progress"]
    assert [w["id"] for w in task["writes"]] == ["create-A", "edit-A"]
    assert task["writes"][1]["state"] == "accepted" and task["writes"][1]["readback_step"] == "D08"
    assert task["segments"][0]["writes"][1]["state"] == "unknown"
    assert not task["segments"][1]["writes"]
    assert all(digest(f) == sha for f, sha in before.items())
    assert {f: digest(f) for f in trace.glob("*-effect-*.json")} == locks
    assert not list(current.glob("interactive-write-*.json"))
    assert not list(current.glob("interactive-result-*.json"))
    assert "exploration_handoff" not in submit(root, follow(root, folder, items, "again"), "again")

    _check_missing_readback(root, folder, current, task)
    assert {f: digest(f) for f in trace.glob("*-effect-*.json")} == locks


def _check_missing_readback(root, folder, current, task):
    from ui_test_core.suite import selected_suite
    from ui_test_core.task_progress import UNKNOWN_EFFECT
    from ui_test_core.workflow import owned
    suite = selected_suite()
    reports = suite.load_package("execution-report")
    lookup = owned(suite, "run-catalog", "lookup").lookup
    stage = current / "stage.json"
    report = root / json.loads(stage.read_bytes())["report_ref"]
    sealed = (current / "observations.json").read_bytes()
    for i, sid in ((1, "D08"), (0, "D04"), (1, "D07")):
        row, = [s for s in task["segments"][i]["steps"] if s["step_id"] == sid]
        source = (folder, current)[i] / row["source_record"]["file"]
        hidden = source.with_suffix(".missing")
        source.rename(hidden)
        try:
            reports.rebuild_daily(stage)
            view = json.loads((current / "execution-summary.json").read_bytes())["task_progress"]
            assert view["source_unavailable"] and not view["independent"] and len(view["writes"]) == 2
            edit = view["writes"][1]
            lost = sid != "D07"
            assert edit["state"] == ("unknown" if lost else "accepted")
            assert ("readback_run" not in edit) is lost and (UNKNOWN_EFFECT in view["limitations"]) is lost
            if lost:
                assert "D04" in view["remaining"]
            assert ("原段未知，后续只读核实" in report.read_text("utf8")) is not lost
            suite.load_package("run-catalog").refresh_catalog(root)
            assert lookup(root, stage="next", read_only=True)["matches"][0]["task_progress"] == view
        finally:
            hidden.rename(source)
    reports.rebuild_daily(stage)
    assert (current / "observations.json").read_bytes() == sealed
    assert "原段未知，后续只读核实" in report.read_text("utf8")
