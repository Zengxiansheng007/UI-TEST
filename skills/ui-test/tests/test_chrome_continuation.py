"""Offline public workflow test. The synthetic emitter never opens a browser."""
import copy
import json
from pathlib import Path
import runpy
import subprocess

from ui_test_core.suite import selected_suite
from ui_test_core.workflow import workflow

fixtures = runpy.run_path(str(Path(__file__).with_name("test_interactive.py")))
digest = fixtures["digest"]


def emit(path, data):
    path.write_text(json.dumps(data), encoding="utf8")


def source(root, *, edit_only=False):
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
    result = fixtures["execute"](root, items)
    assert "exploration_handoff" in result, result
    h = result["exploration_handoff"]
    folder = Path(h["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    subprocess.run(["node", str(host), str(folder), "serial-read-ok", "continuation"], check=True, timeout=30)
    result = fixtures["execute"](root, items)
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


def submit(root, items):
    plan, packets, scope = items
    next_request = json.loads((root / "approved.json").read_bytes())
    next_request["scope"] = scope
    next_request["plan"]["file"] = "next/packets.json"
    exp = next_request["explore"]
    exp.update(run_id=plan["run_id"], steps="next/plan.json")
    (root / "next").mkdir(exist_ok=True)
    for name, data in (("plan.json", plan), ("packets.json", packets)):
        emit(root / "next" / name, data)
        exp["files"]["next/" + name] = digest(root / "next" / name)
        del exp["files"][name]
    path = root / "next" / "request.json"
    emit(path, next_request)
    return workflow(selected_suite(), path, digest(path))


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
                   check=True, timeout=120)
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
