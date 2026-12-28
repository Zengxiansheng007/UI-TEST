"""#197 AC3. Real workflow and projection, synthetic tool receipts and no model access."""
import hashlib
import json
from pathlib import Path
import runpy

import pytest

from ui_test_core import workflow
from ui_test_core.suite import selected_suite

pub = runpy.run_path(str(Path(__file__).with_name("test_interactive_publish.py")))
fixtures = pub["fixtures"]
load, emit = pub["load"], pub["emit"]
serial = fixtures["serial_items"]


def prepare(root, monkeypatch, owner, other, *, outcome="accepted"):
    # Both requests have distinct immutable file sets, even when run IDs change.
    def execute(project, items):
        plan, packets, scope = items
        folder = project / plan["run_id"]
        folder.mkdir(exist_ok=True)
        emit(folder, "plan.json", plan)
        emit(folder, "packets.json", packets)
        (folder / "host.cjs").write_text("// offline emitter")
        refs = {f.relative_to(project).as_posix(): fixtures["digest"](f)
                for f in folder.iterdir() if f.name != "request.json"}
        prefix = plan["run_id"] + "/"
        request = dict(project=str(project), suite=str(selected_suite().root), scope=scope,
                       plan=dict(kind="packets", file=prefix+"packets.json"),
                       explore=dict(run_id=plan["run_id"], executor=plan["executor"], steps=prefix+"plan.json",
                                    runner=prefix+"host.cjs", mode="interactive", files=refs))
        if plan["executor"] == "midscene":
            request["midscene_consent"] = dict(task_id=scope["task_id"])
        emit(folder, "request.json", request)
        return reopen(project, plan["run_id"])

    def consent(suite, project, data, result):
        result["consent"] = dict(task_id=data["consent"]["task_id"], run_id=data["runId"], decisions=[],
                                 journal="local", stopped_before=[], allowed=True)

    def inputs(project):
        plan, packets, scope = serial(project)
        plan.update(executor=executor, run_id=run, approval_ref=run)
        scope.update(approval_ref=run, task_id="one-task", account_ref="operator",
                     model_calls=20 if executor == "midscene" else 0)
        for case, packet in zip(plan["cases"], packets):
            packet["run"]["run_id"] = run
            for step in case["steps"]:
                step.setdefault("permission", dict(effect="read"))
        if run == "owner" or outcome != "accepted":
            for rows in (plan["cases"], packets, plan["order"]):
                rows.insert(0, rows.pop(4))
        return plan, packets, scope

    monkeypatch.setattr(workflow, "evaluate_consent", consent)
    monkeypatch.setitem(pub["sample"].__globals__, "execute", execute)
    monkeypatch.setitem(fixtures, "serial_items", inputs)
    run, executor = "owner", owner
    items, original = pub["sample"](root, owner, serial=True, stop=1)
    first = execute(root, items)
    assert "explore" in first["deliveries"], first
    run, executor = "other", other
    items, folder = pub["complete"](root, other, serial=True, unknown=outcome != "accepted")
    if outcome == "rejected":
        row = load(folder / "interactive-02.json")
        row["write"].update(outcome=outcome, actual="Refused")
        for signal in (row["signals"], row["write"]):
            signal["traffic"][0].update(accepted=False)
        row["stop"] = "E_TEST_STOP"
        end = load(folder / "interactive-end.json")
        end["records"][1] = emit(folder, "interactive-02.json", row)
        emit(folder, "interactive-end.json", dict(end, stop=row["stop"]))
        final = load(folder / "interactive-result-01.json")
        emit(folder, "interactive-result-01.json", dict(final, outcome=outcome))
    result = execute(root, items)
    assert "explore" in result["deliveries"], result
    ledger = root / "临时/workflow"
    for ref in load(folder / "interactive-end.json")["records"]:
        row = load(folder / ref["file"])
        write = row["write"]
        if not write:
            continue
        target = items[2]["write_targets"][write["id"]]
        receipt = dict(run_id=run, id=write["id"], step_id=row["step_id"],
                       action_id=write["action_id"], at=row["started_at"])
        for name, key in [("task", ["one-task", target["object"]]), ("interactive", ["test", write["subject"]])]:
            raw = json.dumps([*key, target["effect"]], separators=(",", ":")).encode()
            emit(ledger, name+"-effect-"+hashlib.sha256(raw).hexdigest()+".json", receipt)
    return original, folder, items, execute


def reopen(root, run):
    req = root / run / "request.json"
    return workflow.workflow(selected_suite(), req, fixtures["digest"](req))


@pytest.mark.parametrize("owner,other", [("chrome", "midscene"), ("midscene", "chrome")])
def test_workflow_reopens_others_cleanup_without_dispatch_or_coverage(tmp_path, monkeypatch, owner, other):
    original, folder, _, _ = prepare(tmp_path, monkeypatch, owner, other)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    first = load(original / "observations.json")["task_progress"]
    source = load(folder / "observations.json")["task_progress"]
    for _ in range(2):
        result = reopen(tmp_path, "owner")
        assert "exploration_handoff" not in result
        view = result["deliveries"]["explore"]["task_progress"]
        assert view["segments"][0] == first["segments"][0]
        assert view["checked"] == first["checked"] and "C03" in view["remaining"]
        assert not view["independent"] and not view["continuous"] and not view["complete"]
        assert view["business"] == first["business"]
        assert len(view["writes"]) == 6
        cleanup, = [w for w in view["writes"] if w["id"] == "delete-A"]
        assert cleanup["actor"] == ("midscene" if other == "midscene" else "chrome-devtools-mcp")
        assert cleanup["run_id"] == "other" and cleanup["state"] == "accepted"
        assert view["segments"][1]["candidate"] == source["candidate"]
        assert view["segments"][1]["external"] is True
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_query_rejects_unverified_claims_and_never_reissues(tmp_path, monkeypatch):
    from ui_test_core.task_progress import read_task_progress

    original, folder, items, execute = prepare(tmp_path, monkeypatch, "chrome", "midscene")
    def read():
        return read_task_progress(tmp_path, "explore-chrome", "owner")

    assert read() == reopen(tmp_path, "owner")["deliveries"]["explore"]["task_progress"]
    ledger = tmp_path / "临时/workflow"
    path, = [p for p in ledger.glob("task-effect-*.json") if load(p)["id"] == "delete-A"]
    for bad, field in [(path, "action_id"), (folder / "interactive-result-05.json", "subject"),
                       (ledger / "other/task-binding.json", "candidate"),
                       (folder / "interactive-07.json", "object_ref")]:
        saved = bad.read_bytes()
        emit(bad.parent, bad.name, dict(load(bad), **{field: "unverified"}))
        view = read()
        assert any(d == dict(effect="delete", object="generated.A") for d in view["unverified_effects"])
        assert not any(w["id"] == "delete-A" for w in view["writes"])
        assert not view["independent"]
        bad.write_bytes(saved)
    plan, packets, scope = items
    plan.update(run_id="third", approval_ref="third")
    scope.update(approval_ref="third")
    for packet in packets:
        packet["run"]["run_id"] = "third"
    denied = execute(tmp_path, items)
    assert denied["reason"] == "E_INTERACTIVE_EFFECT_SPENT" and "exploration_handoff" not in denied
    assert not (ledger / "third").exists()
    assert not (ledger / ("interactive-" + hashlib.sha256(b"third").hexdigest() + ".json")).exists()


@pytest.mark.parametrize("outcome", ["rejected", "unknown"])
def test_spent_is_distinct_from_accepted(tmp_path, monkeypatch, outcome):
    prepare(tmp_path, monkeypatch, "midscene", "chrome", outcome=outcome)
    view = reopen(tmp_path, "owner")["deliveries"]["explore"]["task_progress"]
    assert [(w["id"], w["state"]) for w in view["writes"]] == [("create-A", outcome)]
    assert any("未知" in text for text in view["limitations"]) == (outcome == "unknown")
    assert not view["independent"] and "A03" in view["remaining"]

def test_same_route_other_candidate_is_effect_only(tmp_path, monkeypatch):
    from ui_test_core import task_progress
    versions = iter(["1" * 64, "2" * 64])
    monkeypatch.setattr(task_progress, "candidate", lambda *_: next(versions))
    prepare(tmp_path, monkeypatch, "chrome", "chrome")
    view = task_progress.read_task_progress(tmp_path, "explore-chrome", "owner")
    assert [s["candidate"] for s in view["segments"]] == ["1" * 64, "2" * 64]
    assert not view["independent"] and "C03" in view["remaining"]
    assert len(view["writes"]) == 6 and view["writes"][-1]["actor"] == "chrome-devtools-mcp"
