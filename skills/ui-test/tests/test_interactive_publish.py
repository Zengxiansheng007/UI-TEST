"""Synthetic receipts only. Exercise the selected workflow, renderer, review and registration."""
from datetime import datetime, timedelta, timezone
from functools import cache
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

fixtures = runpy.run_path(str(Path(__file__).with_name("test_interactive.py")))
example, execute = fixtures["example"], fixtures["execute"]
WRITE_START_MS = {"chrome": 400, "midscene": 353}


def stamp(n):
    moment = datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=n)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def load(path):
    return json.loads(Path(path).read_bytes())


def emit(folder, name, payload):
    raw = json.dumps(payload, ensure_ascii=False).encode()
    (folder / name).write_bytes(raw)
    return dict(file=name, sha256=hashlib.sha256(raw).hexdigest())


def command(root):
    from ui_test_core.suite import selected_suite
    source = root / "approved.json"
    result = subprocess.run([sys.executable, "-X", "utf8", "-B",
                             str(selected_suite().root / "scripts/ui_test_suite.py"), "workflow", str(source),
                             "--approved-sha256", fixtures["digest"](source)],
                            capture_output=True, encoding="utf8", timeout=90)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def sample(root, executor="chrome", *, stop=1, login=False, mandatory=False, write_plan=None, navigate=False,
           serial=False, historical=False):
    items = fixtures["serial_items"](root) if serial else example(root, executor)
    if navigate:
        items[0]["cases"][0]["steps"][0]["actions"] = [dict(id="open", kind="click", intent="Open details")]
        items[1][0]["steps"][0].update(action="navigate", risk_level="r2-ui-write-test")
    plan = items[0]
    if write_plan:
        plan["cases"][1]["steps"][1].update(write_plan)
    if login:
        plan["cases"][0]["steps"][0].update(credential_entry=True, actions=[
            dict(id="one", intent="First approved field", kind="fill", secret=True, value_ref="credential:first"),
            dict(id="two", intent="Second approved field", kind="fill", secret=True, value_ref="credential:second"),
            dict(id="sign", intent="Enter workspace", kind="click")])
        items[1][0]["steps"][0].update(action="login", risk_level="r2-ui-write-test")
        items[2]["credential_entry"] = "read"
    if mandatory:
        plan["cases"][0]["steps"][0]["feedback"] = dict(expectation="no-error")
    handoff = execute(root, items)["exploration_handoff"]
    folder = Path(handoff["output"])
    if historical:
        # Reconstruct the earlier approved shape in the synthetic fixture
        # before generating any receipts. Never hand this plan to an actor.
        plan["original_case"] = dict(steps=[dict(step_id="read", result_checks=[
            dict(id="seen", expected="B", read_hint="First row")])])
        raw = json.dumps(plan).encode()
        (root / "plan.json").write_bytes(raw)
        (folder / "chrome-plan.json").write_bytes(raw)
        request = load(root / "approved.json")
        digest = hashlib.sha256(raw).hexdigest()
        request["explore"]["files"]["plan.json"] = handoff["files"]["plan.json"] = digest
        (root / "approved.json").write_bytes(json.dumps(request).encode())
        claim = dict(plan_sha256=digest, request_sha256=fixtures["digest"](root / "approved.json"))
        trace = root / "临时" / "workflow"
        emit(trace / plan["run_id"], "explore-claim.json", claim)
        emit(trace, next(trace.glob("interactive-*.json")).name, claim)
        handoff.update(claim)
        emit(folder, "interactive-reservation.json", handoff)
    binding = dict(pageId=13, targetId="A") if executor == "chrome" else dict(page_ref="B")
    if login:
        binding.update(pageId=13, targetId="A")
    owner = {k: handoff[k] for k in ("stage", "run_id", "plan_sha256", "request_sha256")}
    owner["binding"] = binding
    start = dict(owner, started_at=stamp(0))
    first = emit(folder, "interactive-start.json", start)
    end = dict(start, start_sha256=first["sha256"], records=[], ended_at=stamp(9900), stop="E_TEST_STOP" if stop else None)
    for n, key in enumerate(plan["order"][:stop], 1):
        case, step = next((c, s) for c in plan["cases"] for s in c["steps"] if s["step_id"] == key)
        base = n * 1000
        identity = {k: case[k] for k in ("case_id", "branch_id", "attempt_ref")}
        row = dict(owner, **identity, sequence=n, step_id=key, started_at=stamp(base), ended_at=stamp(base+999),
                   actions=[], checks=[], images=[], findings=[], write=None, actual_result="Read " + key,
                   object_ref=("Second" if key in ("B03", "E03", "C03b") else "First") if serial else "Object 025",
                   stop=end["stop"] if n == stop else None)
        channel = dict(status="clear", events=0, reason="")
        row["monitoring"] = dict(source="standard", kind="action" if step["actions"] else "read", required=False,
                                 feedback=channel.copy(), technical=channel.copy())
        row["signals"] = dict(started_at=stamp(base), ended_at=stamp(base+990),
                              termination="cancelled" if row["stop"] else "complete", traffic=[],
                              feedback=[dict(binding=binding, step_id=key, coverage=dict(started_ms=1, ended_ms=990),
                                             actions=[dict(tool="observe", at_ms=2)], events=[])],
                              technical=dict(coverage=dict(script="page", network="status-only"), signals=[], elapsed_ms=980))
        row["checks"].append(dict(id="seen", label="Review queue", kind="text", phase="after", actor="playwright",
                                  at=stamp(base+800), private=False, actual="Ready", expected="Ready", passed=True))
        row["images"].append(dict(**identity, step_id=key, stage=owner["stage"], run_id=owner["run_id"],
                                  point="blocked", full_page=True, role="key", object_ref=row["object_ref"],
                                  requested_at=stamp(base+901), missing_reason="Synthetic capture unavailable"))
        end["records"].append(emit(folder, f"interactive-{n:02}.json", row))
    emit(folder, "interactive-end.json", end)
    return items, folder


def test_interrupted_historical_attempt_can_finish_once_and_reopen(tmp_path):
    items, folder = sample(tmp_path, historical=True)
    before = {p: p.read_bytes() for p in folder.glob("*.json")}
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
    assert "exploration_handoff" not in result
    report = Path(result["deliveries"]["explore"]["report"])
    assert report.is_file() and (folder / "stage.json").is_file()
    sealed = (folder / "observations.json").read_bytes()
    assert execute(tmp_path, items) == result
    assert (folder / "observations.json").read_bytes() == sealed
    assert all(p.read_bytes() == raw for p, raw in before.items())


@pytest.mark.parametrize("missing", ["interactive-end.json", "interactive-reservation.json",
                                      "explore-claim.json", "interactive-*.json", "packet.json", "chrome-plan.json"])
def test_interrupted_attempt_never_replaces_missing_material(tmp_path, missing):
    items, folder = sample(tmp_path, historical=True)
    trace = tmp_path / "临时" / "workflow"
    path = folder / missing if (folder / missing).is_file() else next(trace.rglob(missing))
    path.unlink()
    result = execute(tmp_path, items)
    assert not path.exists() and not (folder / "stage.json").exists()
    assert "explore" not in result["deliveries"] and "exploration_handoff" not in result


def test_stop_keeps_only_the_observed_prefix_and_the_registered_report(tmp_path):
    items, folder = sample(tmp_path)
    result = execute(tmp_path, items)
    assert result.get("reason") == "E_WORKFLOW_EXPLORATION_REVIEW", result
    original = load(folder / "observations.json")
    assert original["cases"][0]["stopped_before"] == "create"
    assert original["cases"][1]["steps"] == []
    assert original["cases"][1]["attempt_progress"] == "not_started"
    assert [t["step_id"] for t in original["timeline"]] == ["read"]
    report = Path(result["deliveries"]["explore"]["report"])
    assert "E_TEST_STOP" in report.read_text(encoding="utf8")
    assert len(load(folder / "step-evidence.json")["steps"]) == 1


@pytest.mark.parametrize("sealed", [False, True])
@pytest.mark.parametrize("hinted", [False, True])
def test_interactive_run_conflict_keeps_new_approval_available(tmp_path, sealed, hinted):
    original, folder = sample(tmp_path)
    if sealed:
        assert "explore" in execute(tmp_path, original)["deliveries"]
    before = {p: p.read_bytes() for p in (tmp_path / "临时").rglob("*.json")}
    plan, packets, scope = inputs = example(tmp_path, "chrome")
    scope["approval_ref"] = plan["approval_ref"] = "next"
    if hinted:
        plan["original_case"] = dict(steps=[dict(step_id="read", result_checks=[dict(read_hint="row")])])
    rejected = execute(tmp_path, inputs)
    assert "exploration_handoff" not in rejected and "explore" not in rejected["deliveries"]
    assert {p: p.read_bytes() for p in (tmp_path / "临时").rglob("*.json")} == before
    assert (folder / "stage.json").exists() == sealed
    plan.pop("original_case", None)
    plan["run_id"] = "fresh"
    for packet in packets:
        packet["run"]["run_id"] = "fresh"
    assert execute(tmp_path, inputs)["reason"] == "E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED"


@cache
def synthetic_png():
    picture = Path(__file__).resolve().parents[2] / "explore-chrome/tests/page_sample.cjs"
    return subprocess.check_output(["node", "-e", "process.stdout.write(require(process.argv[1]).png)", str(picture)])


def complete(root, executor, *, unknown=False, **scenario):
    import uuid
    items, folder = sample(root, executor, stop=2 if unknown else None, **scenario)
    end = load(folder / "interactive-end.json")
    number = 0
    writes = sdk = 0
    original = {s["step_id"]: s for c in items[0]["cases"] for s in c["steps"]}
    png = synthetic_png()
    (folder / "images").mkdir()
    for pos, ref in enumerate(end["records"]):
        row = load(folder / ref["file"])
        key, base = row["step_id"], row["sequence"] * 1000
        row["signals"]["feedback"][0]["step_id"] = key
        for i, action in enumerate(original[key]["actions"]):
            number += 1
            ms = base + (50, 350, 550)[i]
            row["signals"]["feedback"][0]["actions"].append(dict(tool=action["kind"], at_ms=ms-base))
            interval = dict(started_at=stamp(ms), ended_at=stamp(ms+100))
            name = f"tool-{number}.json"
            if executor == "chrome" or original[key].get("credential_entry"):
                for offset, label in [(10, "selection"), (20, "snapshot"), (50, "tool")]:
                    file = f"{label}-{number}.json"
                    emit(folder, file, dict(run_id=row["run_id"], tool=action["kind"] if label == "tool" else "take_snapshot",
                                            pageId=13, ref=file, started_at=stamp(ms+offset), ended_at=stamp(ms+offset+1),
                                            outcome="dispatched"))
                proof = dict(actor="chrome-devtools-mcp", tool=action["kind"], pageId=13, uid=f"{number}_3",
                             basis="Full identity and state agree", receipt=dict(ref=name), **interval,
                             selection_ref=f"selection-{number}.json", snapshot_ref=f"snapshot-{number}.json")
            else:
                sdk += 1
                tick = 1735689600000 + ms
                raw = dict(run_id=row["run_id"], step_id=key, action_id=action["id"], sequence=sdk,
                           actor="midscene", tool="aiTap", **interval, returned=True, sdk_version="1.17.7",
                           execution_ref=f"{number:064x}", verified=True,
                           locate=dict(task_ref=f"{100+number:064x}", status="finished", start_ms=tick+1, end_ms=tick+2),
                           execution=dict(operation="Tap", task_ref=f"{200+number:064x}", status="finished",
                                          start_ms=tick+3, end_ms=tick+5))
                if action.get("write"):
                    raw["hit"] = dict(x=1, y=8, approved=True)
                seal = emit(folder, name, raw)
                proof = dict(actor="midscene", tool="aiTap", basis="Synthetic SDK contract", **interval,
                             receipt=dict(raw, ref=name, sha256=seal["sha256"]))
            row["actions"].append(dict(action, step_id=key, dispatched=True, disposition="dispatched", evidence=proof))
            if action.get("write"):
                writes += 1
                outcome = "unknown" if unknown and writes == 1 else "accepted"
                claim = dict(run_id=row["run_id"], subject=row["object_ref"], id=action["write"], action_id=action["id"])
                emit(folder, f"interactive-write-{writes:02}.json", dict(claim, at=stamp(base+310)))
                emit(folder, f"interactive-result-{writes:02}.json", dict(claim, at=row["signals"]["ended_at"], outcome=outcome))
                row["checks"].insert(0, dict(row["checks"][0], id="verify", phase="before", at=stamp(base+200)))
                requests = [dict(index=1, method="POST", transport="finished", http_status=200, write=action["write"],
                                 started_at=stamp(base+400), ended_at=stamp(base+500))]
                row["signals"]["traffic"] = requests
                if items[0].get("serial_batch"):
                    requests[0]["accepted"] = True
                row["write"] = dict(id=claim["id"], action_id=claim["action_id"], subject=claim["subject"],
                                    actual="Management receipt", outcome=outcome, traffic=requests)
                if outcome == "unknown":
                    row["stop"] = end["stop"] = "E_UNKNOWN_WRITE"
                    row["signals"]["termination"] = "cancelled"
        missing = row["images"].pop()
        missing.pop("missing_reason")
        points = [("pre_submit", 230), ("receipt", 451)] if row["write"] else []
        if original[key]["actions"] and not original[key].get("credential_entry"):
            points.insert(0, ("locator", 10))
        points.append(("unknown" if row["stop"] else "final", 905))
        for point, offset in points:
            ident = str(uuid.uuid4())
            image = folder / "images" / (ident + ".png")
            image.write_bytes(png)
            data = dict(missing, capture_id=ident, point=point, moment_ref=point, path=str(image),
                        captured_at=stamp(base+offset), completed_at=stamp(base+offset+1),
                        requested_at=stamp(base+offset), width=120, height=120, sha256=fixtures["digest"](image),
                        support="direct", caption="Controlled sample")
            if point == "locator":
                data.update(full_page=False, role="ordinary", support="context")
            else:
                data.update(visual_review=dict(at=stamp(base+offset+2), context="Synthetic evidence"),
                            onsite=dict(decision="verified", at=stamp(base+offset+3)))
            emit(folder / "images", ident + ".json", data)
            row["images"].append(data)
        end["records"][pos] = emit(folder, ref["file"], row)
        if row["stop"]:
            end["records"] = end["records"][:pos+1]
            break
    emit(folder, "interactive-end.json", end)
    return items, folder


@pytest.mark.parametrize("fault", [None, "missing attempt", "scope", "task", "subject", "identity", "account",
                                   "previous", "decisions", "request", "files", "unverified", "original title",
                                   "missing state", "false state", "integer state", "cancelled", "cancelled previous",
                                   "cancelled subject", "cancelled account", "cancelled state", "cancelled identity",
                                   "both accepted", "both accepted swapped identity"])
def test_resume_create_seal_reconciles_only_current_writes(tmp_path, monkeypatch, fault):
    """Stub consent at the Python boundary. No host, live model or business data."""
    from ui_test_core import workflow

    cancelled = str(fault).startswith("cancelled")
    both = str(fault).startswith("both accepted")

    def consent(suite, project, data, result):
        exp = data["execution"]["explore"]
        scope = data["execution"]["scope"]
        decisions = [dict(step_id=s["step_id"], scope=s["permission"], allowed=True)
                     for case in data["cases"] for s in case["steps"]]
        answer = dict(task_id="task", run_id=data["runId"], decisions=decisions, journal="local", allowed=True,
                      stopped_before=[])
        result["consent"] = answer
        if fault == "missing attempt":
            return
        attempt = dict(task_id="other" if fault == "task" else "task", run_id=data["runId"],
                       scope={} if fault == "scope" else scope, executor="midscene", mode="interactive",
                       serial_batch=True, previous_ref=scope["resume_create"]["dispatch_ref"], dispatch_ref="current",
                       files=exp["files"], decisions=decisions, request_sha256=result["request_sha256"])
        if fault == "previous":
            attempt["previous_ref"] = "different"
        elif cancelled and fault != "cancelled previous":
            attempt["previous_ref"] = scope["resume_cancelled"]["dispatch_ref"]
        elif both:
            attempt["previous_ref"] = scope["resume_second"]["dispatch_ref"]
        elif fault == "decisions":
            attempt["decisions"] = decisions[1:]
        elif fault == "request":
            attempt["request_sha256"] = "0" * 64
        elif fault == "files":
            attempt["files"] = {}
        answer["attempt"] = attempt

    def renamed(root):
        items = fixtures["cancelled_items" if cancelled else "resume_items"](root)
        if both:
            plan, packets, scope = items
            scope["resume_second"] = dict(scope["resume_create"], run_id="control", step_id="B03",
                                          dispatch_ref="2329c23d-044b-417d-b04c-ae92784dc898", write="create-B",
                                          object="generated.B", subject="Second", identity="Second timestamp")
            for pos in (2, 0):  # Remove edit-B and create-B from this run.
                for seq in (plan["cases"], plan["order"], packets):
                    seq.pop(pos)
                del scope["write_targets"][scope["writes"].pop(pos)]
        items[2]["write_targets"]["edit-A"]["rename"] = {"from": "First", "to": "Revised"}
        return items

    monkeypatch.setattr(workflow, "evaluate_consent", consent)
    monkeypatch.setitem(fixtures, "serial_items", renamed)
    if fault in ("missing attempt", "scope", "task", "previous", "decisions", "request", "files", "cancelled previous"):
        result = execute(tmp_path, renamed(tmp_path))
        assert result.get("reason") == "E_INTERACTIVE_RESUME_BINDING" and "exploration_handoff" not in result
        assert not list(tmp_path.glob("运行/*"))
        return
    items, folder = complete(tmp_path, "midscene", serial=True)
    scope = items[2]
    end = load(folder / "interactive-end.json")
    for index, ref in enumerate(end["records"]):
        row = load(folder / ref["file"])
        write = row["write"]
        if not write or not (cancelled or both) and write["id"] not in {"edit-A", "delete-A"}:
            continue
        target = scope["write_targets"][write["id"]]
        second = target["object"] == "generated.B"
        values = dict(object="Second" if second else "Revised", account="Test operator", state=True)
        if target["effect"] == "delete":
            values["identity"] = "Second timestamp" if second else "First timestamp"
        fields = {name: dict(actual=value, expected=value, id=name, count=1, actor="playwright", phase="before",
                             passed=True, private=False, kind="enabled" if name == "state" else "text",
                             ref=target["object"] if name == "object" else "operator", at=stamp((index+1)*1000+201))
                  for name, value in values.items()}
        if fault in ("identity", "account", "subject") and write["id"] == "delete-A":
            fields["object" if fault == "subject" else fault].update(actual="Other", expected="Other")
        if fault == "original title" and write["id"] == "delete-A":
            fields["object"].update(actual="First", expected="First")
        if fault == "missing state" or fault == "cancelled state" and second:
            fields.pop("state")
        elif fault == "false state":
            fields["state"].update(actual=False, expected=False)
        elif fault == "integer state":
            fields["state"].update(actual=1, expected=1)
        elif fault in {"cancelled account", "cancelled subject"} and write["id"] == "create-B":
            fields["account" if fault == "cancelled account" else "object"].update(actual="Other", expected="Other")
        elif fault == "cancelled identity" and write["id"] == "delete-B":
            fields["identity"].update(actual="Other", expected="Other")
        n = scope["writes"].index(write["id"])
        base = (index+1)*1000
        before = dict(verified=fault != "unverified", phase="before", step_id=row["step_id"], action=write["action_id"],
                      write=write["id"], remaining=scope["writes"][n:], fields=fields, at=stamp(base+200))
        hit = dict(before, remaining=scope["writes"][n+1:], at=stamp(base+352),
                   fields={k: dict(v, at=stamp(base+353)) for k, v in fields.items()})
        row["effect_checks"] = [before, hit]
        if fault == "both accepted swapped identity" and write["id"] == "delete-B":
            hit["fields"]["identity"].update(actual="First timestamp", expected="First timestamp")
        if write["id"] == "create-B":
            after = {k: dict(fields["object"], id=k, phase="after", actual=v, expected=v, at=stamp((index+1)*1000+810))
                     for k, v in {"object": "Second", "identity": "Second timestamp"}.items()}
            row["effect_checks"].append(dict(before, phase="after", fields=after, at=stamp(base+800),
                                             remaining=scope["writes"][n+1:]))
        end["records"][index] = emit(folder, ref["file"], row)
    emit(folder, "interactive-end.json", end)
    result = execute(tmp_path, items)
    if fault and fault not in ("cancelled", "both accepted"):
        assert result.get("reason") == "E_INTERACTIVE_RESUME_EFFECT", result
        assert not (folder / "observations.json").exists()
        return
    assert result["status"] == "completed", result
    batch = load(folder / "observations.json")
    assert batch["resume_create"] == scope["resume_create"]
    if cancelled:
        assert batch["resume_cancelled"] == scope["resume_cancelled"]
    if both:
        assert batch["resume_second"] == scope["resume_second"]
        assert scope["writes"] == ["edit-A", "delete-A", "delete-B"]
    assert [s["write"]["id"] for c in batch["cases"] for s in c["steps"] if s["write"]] == scope["writes"]
    assert execute(tmp_path, items)["status"] == "completed"


@pytest.mark.parametrize("fault", [None, "stopped", "duplicate", "swapped", "missing hit", "missing first",
                                   "first remaining", "hit remaining", "first late", "hit early", "hit late",
                                   "field early", "field late", "wrong action", "wrong account", "wrong subject",
                                   "wrong identity", "wrong source", "both sources", "unverified", "prefix", "old title"])
def test_resume_second_delete_guards(fault):
    """Two previously accepted creates. Neither creation belongs to the current write list."""
    from ui_test_core.interactive_projection import resume_effect

    prior = dict(object="generated.A", subject="First", identity="A-1", account="operator")
    second = dict(object="generated.B", subject="Second", identity="B-2", account="operator", write="create-B")
    target = dict(effect="delete", object=second["object"])
    scope = dict(resume_create=prior, resume_second=second, writes=["delete-A", "delete-B"],
                 write_targets={"delete-A": dict(effect="delete", object=prior["object"]), "delete-B": target})
    step = dict(permission=dict(target, account="account-ref"), effect_guard=dict(state=True))
    tick = 1735689600000
    receipt = dict(locate=dict(end_ms=tick+30), execution=dict(start_ms=tick+50), hit=dict(approved=True))
    entry = dict(id="confirm", write="delete-B", disposition="dispatched",
                 evidence=dict(receipt=receipt, started_at=stamp(25), ended_at=stamp(55)))
    write = dict(id="delete-B", subject="Second", action_id="confirm", outcome="accepted")

    def proof(ms, remaining):
        fields = {k: dict(id=k, actual=v, expected=v, phase="before", passed=True, private=False, count=1,
                          actor="playwright", at=stamp(ms+1), kind="enabled" if k == "state" else "text",
                          ref=step["permission"].get(k))
                  for k, v in dict(object="Second", identity="B-2", state=True, account="operator").items()}
        return dict(action="confirm", write="delete-B", step_id="C03b", phase="before", verified=True,
                    fields=fields, at=stamp(ms), remaining=remaining)

    first, hit = proof(10, ["delete-B"]), proof(40, [])
    proofs = [first, hit]
    row = dict(signals=dict(started_at=stamp(0)), step_id="C03b", actions=[entry], write=write, effect_checks=proofs)
    if fault in ("prefix", "old title"):
        del scope["resume_second"]
        scope["resume_prefix"] = [dict(second, effect="create"),
                                  dict(second, effect="edit", rename={"from": "Second", "to": "Renamed"})]
        if fault == "prefix":
            for p in proofs:
                p["fields"]["object"].update(actual="Renamed", expected="Renamed")
    elif fault == "stopped":
        proofs.pop()
        entry.update(disposition="unknown", evidence=None)
        write.update(outcome="unknown")
    elif fault == "duplicate":
        proofs.append(hit)
    elif fault == "swapped":
        proofs.reverse()
    elif fault == "missing hit":
        proofs.pop()
    elif fault == "missing first":
        proofs.pop(0)
    elif fault == "first remaining":
        first["remaining"] = []
    elif fault == "hit remaining":
        hit["remaining"] = ["delete-B"]
    elif fault == "first late":
        first["at"] = stamp(21)
    elif fault == "hit early":
        hit["at"] = stamp(29)
    elif fault == "hit late":
        hit["at"] = stamp(51)
    elif fault == "field early":
        hit["fields"]["account"]["at"] = stamp(39)
    elif fault == "field late":
        hit["fields"]["account"]["at"] = stamp(51)
    elif fault == "wrong action":
        hit["action"] = "other"
    elif fault == "wrong account":
        first["fields"]["account"].update(actual="other", expected="other")
    elif fault == "wrong subject":
        second["subject"] = "First"
    elif fault == "wrong identity":
        second["identity"] = "A-1"
    elif fault == "wrong source":
        second["object"] = "generated.C"
    elif fault == "both sources":
        scope["resume_cancelled"] = second
    elif fault == "unverified":
        hit["verified"] = False

    def check():
        resume_effect(row, step, scope, target, dict(writes=2), stamp(20), stamp(90))

    if fault in (None, "stopped", "prefix"):
        check()
    else:
        with pytest.raises(ValueError, match="E_INTERACTIVE_(TIME|RESUME_EFFECT)"):
            check()


@pytest.mark.parametrize("fault", ["no decision", "conflict", "ambiguous", "late", "unexpected"])
def test_serial_delivery_refuses_unattributed_response(tmp_path, fault):
    items, folder = complete(tmp_path, "chrome", serial=True)
    end = load(folder / "interactive-end.json")
    ref = end["records"][-1]
    row = load(folder / ref["file"])
    for events in (row["signals"]["traffic"], row["write"]["traffic"]):
        if fault == "no decision":
            events[0].pop("accepted")
        else:
            events[0]["receipt_state"] = fault
    end["records"][-1] = emit(folder, ref["file"], row)
    emit(folder, "interactive-end.json", end)
    assert execute(tmp_path, items)["reason"] == "E_INTERACTIVE_TRAFFIC"
    assert not (folder / "stage.json").exists()


def test_serial_delivery_rechecks_both_objects_and_both_deletes(tmp_path):
    items, folder = complete(tmp_path, "chrome", serial=True)
    result = execute(tmp_path, items)
    assert result["status"] == "completed", result
    batch = load(folder / "observations.json")
    assert [r["step_id"] for r in batch["timeline"]] == items[0]["order"]
    assert len(batch["cases"]) == 7 and not batch.get("linked_calls")
    assert execute(tmp_path, items)["status"] == "completed"


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
def test_two_real_suite_deliveries_from_synthetic_observations(tmp_path, executor):
    items, folder = complete(tmp_path, executor)
    result = command(tmp_path)
    assert result["status"] == "completed", result
    delivery = result["deliveries"]["explore"]
    batch = load(delivery["observations"])
    assert [r["step_id"] for r in batch["timeline"]] == items[0]["order"]
    assert [r["case_id"] for r in batch["timeline"]] == ["Caller", "Caller", "Review", "Review", "Caller"]
    assert [r["case_version"] for r in batch["cases"]] == ["v1", "v1"]
    assert batch["linked_calls"][0]["returned"]["source_sequence"] == 4
    assert delivery["summary"]["passed"] == 2
    assert len(load(delivery["evidence"])["steps"]) == 5
    assert load(folder / "stage.json")["stage_id"] == "unit-run"
    html = Path(delivery["report"]).read_text(encoding="utf8")
    for value in ("返回并接续", "v1", "tool-1.json", "tool-4.json", "Ready", "已监测未发现",
                  "Current item resume", "Object 025", "chrome-devtools-mcp" if executor == "chrome" else "midscene"):
        assert value in html, value
    assert len(list((tmp_path / "report").rglob("*.html"))) == 1
    reread = execute(tmp_path, items)
    assert reread["deliveries"]["explore"]["observations_sha256"] == delivery["observations_sha256"]


def set_first_request_time(folder, offset):
    row = load(folder / "interactive-02.json")
    for traffic in (row["write"]["traffic"], row["signals"]["traffic"]):
        traffic[0]["started_at"] = stamp(2000 + offset)
    replace_row(folder, 2, row)


@pytest.mark.parametrize("executor,offset", [("chrome", 349), ("chrome", 400), ("chrome", 399), ("midscene", 352)])
def test_unknown_write_protects_the_unstarted_review(tmp_path, executor, offset):
    items, folder = complete(tmp_path, executor, unknown=True)
    set_first_request_time(folder, offset)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN", result
    assert result["deliveries"]["explore"]["summary"]["unknown_writes"] == 1
    cases = load(folder / "observations.json")["cases"]
    assert not cases[1]["steps"]
    assert cases[0]["steps"][-1]["write"]["traffic"][0]["started_at"] == stamp(2000 + offset)
    assert not (folder / "interactive-write-02.json").exists()


def replace_row(folder, n, row):
    end = load(folder / "interactive-end.json")
    end["records"][n-1] = emit(folder, f"interactive-{n:02}.json", row)
    emit(folder, "interactive-end.json", end)


@pytest.mark.parametrize("fault", [
    "swapped-attempt", "wrong-page", "bad-original", "false-clear", "empty-monitor", "readback",
    "late-check", "stale-claim", "orphan-write", "wrong-return", "duplicate-tool", "missing-write",
    "refresh-only", "unknown-action", "invalid-image", "path", "stale-subject", "reordered",
    "sdk-source", "sdk-hit", "sdk-time"
])
def test_inconsistent_source_never_registers_a_stage(tmp_path, fault):
    items, folder = complete(tmp_path, "midscene" if fault.startswith("sdk") else "chrome")
    row = load(folder / "interactive-02.json")
    sequence = 2
    if fault == "swapped-attempt":
        row["attempt_ref"] = "other"
    elif fault == "wrong-page":
        row["actions"][0]["evidence"]["pageId"] = 99
    elif fault == "bad-original":
        raw = load(folder / "tool-1.json")
        emit(folder, "tool-1.json", dict(raw, run_id="other"))
    elif fault == "false-clear":
        row["signals"]["technical"]["signals"] = [dict(channels=["pageerror"], offsets_ms=[12])]
        row["monitoring"]["technical"]["events"] = 1
    elif fault == "empty-monitor":
        row["signals"]["technical"]["coverage"] = dict(script="unavailable", network="unavailable")
    elif fault == "readback":
        row["checks"][-1]["actual"] = "different"
    elif fault == "late-check":
        row["checks"][0]["at"] = stamp(2805)
    elif fault == "stale-claim":
        raw = load(folder / "interactive-write-01.json")
        emit(folder, "interactive-write-01.json", dict(raw, subject="another"))
    elif fault == "orphan-write":
        emit(folder, "interactive-write-03.json", dict(id="extra"))
    elif fault == "wrong-return":
        row, sequence = load(folder / "interactive-05.json"), 5
        row["object_ref"] = "another"
    elif fault == "duplicate-tool":
        row["actions"][1]["evidence"]["receipt"] = dict(ref="tool-1.json")
    elif fault == "missing-write":
        row["write"] = None
    elif fault == "refresh-only":
        row["signals"]["traffic"][0]["write"] = None
        row["write"]["traffic"] = []
    elif fault == "unknown-action":
        row["actions"][0]["disposition"] = "unknown"
    elif fault == "invalid-image":
        row["images"][0]["case_id"] = "Review"
    elif fault == "path":
        row["actions"][0]["evidence"]["selection_ref"] = "../review.json"
    elif fault == "stale-subject":
        row["object_ref"] = "different"
    elif fault == "reordered":
        row["actions"].reverse()
    elif fault.startswith("sdk"):
        raw = load(folder / "tool-2.json")
        if fault == "sdk-source":
            raw["actor"] = "chrome-devtools-mcp"
        elif fault == "sdk-hit":
            raw["hit"]["approved"] = False
        else:
            raw["execution"]["start_ms"] = 1
        receipt = emit(folder, "tool-2.json", raw)
        row["actions"][1]["evidence"]["receipt"] = dict(raw, ref=receipt["file"], sha256=receipt["sha256"])
    replace_row(folder, sequence, row)
    result = execute(tmp_path, items)
    assert result["status"] == "stopped", result
    assert not (folder / "stage.json").exists() and not (folder / "observations.json").exists()


def test_read_only_reopen_detects_changed_receipt_even_with_matching_labels(tmp_path):
    items, folder = complete(tmp_path, "chrome")
    assert execute(tmp_path, items)["status"] == "completed"
    report = next((tmp_path / "report").rglob("*.html"))
    before = fixtures["digest"](report)
    raw = load(folder / "tool-2.json")
    emit(folder, "tool-2.json", dict(raw, ended_at=stamp(2402)))
    result = execute(tmp_path, items)
    assert result["status"] == "stopped" and fixtures["digest"](report) == before


def test_independent_transition_keeps_no_response_distinct_from_http_success(tmp_path):
    items, folder = complete(tmp_path, "chrome")
    row = load(folder / "interactive-02.json")
    row["signals"]["traffic"] = []
    row["write"].update(traffic=[], transition="seen")
    replace_row(folder, 2, row)
    assert execute(tmp_path, items)["status"] == "completed"
    assert not load(folder / "step-evidence.json")["steps"][1]["network"]


def test_partial_auxiliary_channel_is_not_converted_to_success_or_failure(tmp_path):
    items, folder = complete(tmp_path, "chrome")
    row = load(folder / "interactive-01.json")
    row["signals"]["feedback"] = []
    row["monitoring"].update(feedback=dict(status="missing", events=None, reason="No monitor"), verdict="note")
    replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    assert result["status"] == "completed"
    html = Path(result["deliveries"]["explore"]["report"]).read_text(encoding="utf8")
    assert "No monitor" in html and "辅助观察受限，保留附注" in html



def test_controlled_first_login_is_not_misattributed_to_the_model(tmp_path):
    items, folder = complete(tmp_path, "midscene", login=True)
    result = execute(tmp_path, items)
    assert result["status"] == "completed", result
    rows = load(folder / "observations.json")["cases"][0]["steps"]
    assert rows[0]["action_actor"] == "chrome-devtools-mcp"
    assert [a["tool"] for a in rows[0]["subactions"]] == ["fill", "fill", "click"]
    assert rows[1]["action_actor"] == "midscene"
    assert "credential:first" not in json.dumps(rows)


def test_mandatory_monitor_gap_does_not_pass_even_with_matching_business_read(tmp_path):
    items, folder = complete(tmp_path, "chrome", mandatory=True)
    row = load(folder / "interactive-01.json")
    row["signals"]["feedback"] = []
    row["monitoring"].update(feedback=dict(status="missing", events=None, reason="gap"), required=True,
                             basis="feedback.expectation = no-error", verdict="insufficient")
    row["findings"] = [dict(occurrence_id="event-1", source="feedback", impact="missing",
                            recommendation="inspect", status="insufficient", observed_step_id="read")]
    replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
    assert result["deliveries"]["explore"]["summary"]["passed"] == 1


def test_snapshot_requests_and_delayed_success_do_not_override_non_dispatch(tmp_path):
    items = example(tmp_path)
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    observed = json.loads(subprocess.check_output(["node", str(host), str(folder)], timeout=20))
    row = load(folder / "interactive-02.json")
    assert row["actions"][-1]["disposition"] == "not-dispatched", row["stop"]
    first, second = row["write"]["traffic"]
    assert first["accepted"] is True and second["transport"] == "pending"
    assert observed == dict(stop="E_CHROME_INTERACTIVE_NOT_DISPATCHED", clicks=2, snapshots=4)
    assert row["write"]["outcome"] == load(folder / "interactive-result-01.json")["outcome"] == "not-dispatched"
    result = execute(tmp_path, items)
    assert result.get("reason") == "E_WORKFLOW_EXPLORATION_REVIEW", result
    assert not (folder / "interactive-write-02.json").exists()
    assert load(folder / "observations.json")["cases"][1]["attempt_progress"] == "not_started"


def test_blind_review_separates_matching_traffic_from_the_undispatched_write(tmp_path):
    items, folder = non_dispatch(tmp_path, [350, 410])
    result = execute(tmp_path, items)
    assert result.get("reason") == "E_WORKFLOW_EXPLORATION_REVIEW", result
    from ui_test_core.suite import selected_suite

    engine = selected_suite().load_package("execution-report")
    delivery = engine.review_delivery(folder / "stage.json")
    first = engine.prepare_business_review(delivery, tmp_path.with_name(tmp_path.name + "-blind"))
    fact = next(item for item in load(first["blind"])["steps"] if item["step_id"] == "create")
    assert engine.review_delivery(folder / "stage.json") == delivery
    assert "response" not in fact
    assert fact["tool_dispatch"] == "not-dispatched"
    assert [(e["index"], e["accepted"]) for e in fact["unattributed_requests"]] == [(1, True), (2, True)]
    assert "MCP did not dispatch" not in str(fact) and "status" not in fact


@pytest.mark.parametrize("fault", ["no-proof", "lost-request", "pre-claim", "missing-write", "changed-tool"])
def test_unproven_non_dispatch_or_lost_match_cannot_be_registered(tmp_path, fault):
    items, folder = non_dispatch(tmp_path, [300 if fault == "pre-claim" else 350])
    row = load(folder / "interactive-02.json")
    if fault == "no-proof":
        row["actions"][-1]["evidence"] = None
    elif fault == "lost-request":
        row["write"]["traffic"].clear()
    elif fault == "missing-write":
        row["write"] = None
    elif fault == "changed-tool":
        emit(folder, "tool-2.json", dict(load(folder / "tool-2.json"), outcome="dispatched"))
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    assert result["status"] == "stopped" and "explore" not in result["deliveries"]
    assert not (folder / "stage.json").exists()


def non_dispatch(root, offsets):
    items, folder = complete(root, "chrome", unknown=True)
    row = load(folder / "interactive-02.json")
    row["actions"][-1].update(dispatched=False, disposition="not-dispatched")
    for key in ("signals", "write"):
        event, = row[key]["traffic"]
        row[key]["traffic"] = [dict(event, index=i, started_at=stamp(2000 + ms), accepted=True)
                               for i, ms in enumerate(offsets, 1)]
    row["write"].update(outcome="not-dispatched", actual="MCP did not dispatch")
    row["checks"] = row["checks"][:1]
    row["images"] = [im for im in row["images"] if im["point"] != "receipt"]
    row["stop"] = "E_CHROME_INTERACTIVE_NOT_DISPATCHED"
    end = load(folder / "interactive-end.json")
    emit(folder, "interactive-end.json", dict(end, stop=row["stop"]))
    for filename in ("interactive-result-01.json", "tool-2.json"):
        emit(folder, filename, dict(load(folder / filename), outcome="not-dispatched"))
    replace_row(folder, 2, row)
    return items, folder


@pytest.mark.parametrize("offsets", [[], [350], [350, 400, 450]])
def test_no_matching_identity_means_no_spurious_write_or_return(tmp_path, offsets):
    items, folder = non_dispatch(tmp_path, offsets)
    result = execute(tmp_path, items)
    assert result.get("reason") == "E_WORKFLOW_EXPLORATION_REVIEW", result
    delivery = result["deliveries"]["explore"]
    assert delivery["summary"]["unknown_writes"] == delivery["summary"]["passed"] == 0
    caller, review = load(folder / "observations.json")["cases"]
    assert review["attempt_progress"] == "not_started" and not review["steps"]
    assert not (folder / "interactive-write-02.json").exists()
    step = caller["steps"][-1]
    assert step["status"] == "blocked" and step["write_state"] == "not-dispatched"
    assert [r["started_at"] for r in step["write"]["traffic"]] == [stamp(2000 + ms) for ms in offsets]
    assert not load(folder / "step-evidence.json")["steps"][1]["network"]
    html = Path(delivery["report"]).read_text(encoding="utf8")
    assert "E_CHROME_INTERACTIVE_NOT_DISPATCHED" in html
    assert ("请求归属冲突" in html) == bool(offsets)
    assert execute(tmp_path, items)["deliveries"]["explore"]["observations_sha256"] == delivery["observations_sha256"]
    assert step["dispatch_count"] == 1
    assert not step.get("write_result")


@pytest.mark.parametrize("fault", ["no-actor", "no-frame-identity", "no-before-shot", "wrong-overlap", "wrong-step-order"])
def test_no_silent_success_from_incomplete_or_out_of_order_proof(tmp_path, fault):
    items, folder = complete(tmp_path, "chrome")
    row = load(folder / "interactive-02.json")
    if fault == "no-actor":
        row["actions"][0]["evidence"]["actor"] = "none"
    elif fault == "no-frame-identity":
        del row["signals"]["feedback"][0]["step_id"]
    elif fault == "no-before-shot":
        row["images"].pop(1)
    elif fault == "wrong-overlap":
        row["images"][1].update(captured_at=stamp(2800), completed_at=stamp(2803))
    else:
        row["signals"]["started_at"] = stamp(2700)
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    assert result["status"] == "stopped", result
    assert not (folder / "stage.json").exists()


@pytest.mark.parametrize("kind", ["enabled", "selected"])
def test_visible_boolean_observations_preserve_their_types(tmp_path, kind):
    items, folder = complete(tmp_path, "chrome")
    row = load(folder / "interactive-01.json")
    row["checks"][0].update(kind=kind, actual=True, expected=True)
    replace_row(folder, 1, row)
    delivery = execute(tmp_path, items)
    assert delivery["status"] == "completed", delivery
    recorded = load(folder / "observations.json")["cases"][0]["steps"][0]["checks"][0]
    assert recorded["kind"] == kind and recorded["actual"] is True


def test_negative_business_response_cannot_be_overridden_by_http_200(tmp_path):
    items, folder = complete(tmp_path, "chrome")
    row = load(folder / "interactive-02.json")
    for request in (row["write"]["traffic"][0], row["signals"]["traffic"][0]):
        request.update(accepted=False, matches=["subject"])
    replace_row(folder, 2, row)
    assert execute(tmp_path, items)["reason"] == "E_INTERACTIVE_TRAFFIC"
    assert not (folder / "stage.json").exists()


@pytest.mark.parametrize("changed", [None, "action", "wrong case", "hit", "stamp", "wrong page step", "repeat"])
def test_focused_return_needs_the_preceding_input_in_this_same_step(changed):
    from ui_test_core.interactive_projection import midscene

    key = lambda n: format(n, "064x")
    start = int(datetime.fromisoformat(stamp(0)).timestamp() * 1000)
    row = dict(case_id="Test", step_id="Text", run_id="test")
    state = dict(sdk=0, files={}, tasks=set())
    def record(i, kind, tool, operation, locate, hit):
        name = "action" + str(i)
        entry = dict(id=name, step_id="Text", kind=kind, disposition="dispatched", focused=i == 2)
        action = dict(status="finished", operation=operation, task_ref=key(10+i),
                      start_ms=start+3*i, end_ms=start+3*i+1)
        original = dict(actor="midscene", sequence=i, action_id=name, **row, sdk_version="1.17.7", tool=tool,
                        started_at=stamp(3*i-2), ended_at=stamp(3*i+1), hit=hit, execution_ref=key(20+i),
                        returned=True, verified=True, locate=locate, execution=action)
        if i == 2:
            if changed == "wrong case":
                original["case_id"] = "Other"
            elif changed == "wrong page step":
                original["step_id"] = "Different"
            elif changed == "repeat":
                action["task_ref"] = key(11)
            elif changed == "hit":
                hit["approved"] = False
        ref = name + ".json"
        state["files"][ref] = key(30+i)
        receipt = dict(original, ref=ref, sha256=key(30+i))
        evidence = dict(actor="midscene", tool=tool, basis="SDK", receipt=receipt,
                        started_at=original["started_at"], ended_at=original["ended_at"])
        midscene(row, evidence, entry, lambda _: original, state)

    record(1, "fill", "aiInput", "Input",
           dict(status="finished", task_ref=key(1), start_ms=start+1, end_ms=start+2), dict(approved=True, x=10, y=20))
    inherited = dict(status="inherited", task_ref=key(1), source_sha256=key(31), source_receipt_ref="action1.json",
                     source_action_id="action1", source_execution_ref=key(21))
    if changed in ("action", "stamp"):
        inherited["source_action_id" if changed == "action" else "source_sha256"] = "other"
    def enter():
        record(2, "press_key", "aiKeyboardPress", "KeyboardPress", inherited, dict(focused=True, approved=True))
    if changed:
        with pytest.raises(ValueError):
            enter()
    else:
        enter()


def flash(row, kind="error", status="pending"):
    view = row["signals"]["feedback"][0]
    view.update(channels=[dict(kind=kind, severity="error" if kind == "error" else "unknown")],
                events=[dict(channel=0, visible=True, text="（受控内容）", node=2, at_ms=20, change="added"),
                        dict(channel=0, visible=False, text="", node=2, at_ms=22, change="removed")])
    row["monitoring"]["feedback"].update(events=2, status="detected")
    row["findings"].append(dict(source="网页提示", frame_index=0, event_index=0, status=status,
                                occurrence_id="flash", recommendation="Check", impact="Transient feedback",
                                observed_step_id=row["step_id"]))


@pytest.mark.parametrize("fault", ["hidden", "downgraded", "wrong-event", "unfounded", None])
def test_seal_reconciles_redacted_flash_by_origin_and_severity(tmp_path, fault):
    items, folder = complete(tmp_path, "chrome", mandatory=True)
    row = load(folder / "interactive-01.json")
    row["monitoring"].update(required=True, basis="feedback.expectation = no-error")
    flash(row, status="failed")
    if fault == "hidden":
        row["findings"].clear()
        row["monitoring"]["feedback"]["status"] = "clear"
    elif fault == "downgraded":
        row["findings"][0]["status"] = "note"
    elif fault == "wrong-event":
        row["findings"][0]["event_index"] = 1
    elif fault == "unfounded":
        row["signals"]["feedback"][0]["events"].clear()
        row["monitoring"]["feedback"]["events"] = 0
    replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    if fault:
        assert not (folder / "stage.json").exists(), result
    else:
        assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
        assert load(folder / "observations.json")["cases"][0]["steps"][0]["status"] == "failed"


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
def test_display_difference_preserves_verified_write_and_linked_return(tmp_path, executor):
    items, folder = complete(tmp_path, executor, write_plan=dict(checks=["seen", "subtitle"], required_for_next=["seen"]))
    row = load(folder / "interactive-04.json")
    row["checks"].append(dict(row["checks"][-1], id="subtitle", label="Caption", expected="Text", passed=False))
    replace_row(folder, 4, row)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
    batch = load(folder / "observations.json")
    step = batch["cases"][1]["steps"][-1]
    assert step["write_state"] == "accepted" and step["status"] == "failed"
    assert batch["timeline"][-1]["step_id"] == "resume"
    assert batch["summary"]["completed"] == 2 and batch["summary"]["passed"] == 1


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("claim_at,offset,error", [
    (310, 349, "WRITE_TIME"), (350, 350, "WRITE_TIME"), (351, 400, "WRITE_TIME"), (199, 400, "PRECONDITION"),
    (350, "before-call", "WRITE_TIME"), (350, "at-call", None),
])
def test_write_request_cannot_predate_dispatch(tmp_path, executor, claim_at, offset, error):
    items, folder = complete(tmp_path, executor)
    claim = load(folder / "interactive-write-01.json")
    emit(folder, "interactive-write-01.json", dict(claim, at=stamp(2000 + claim_at)))
    start = WRITE_START_MS[executor]
    set_first_request_time(folder, {"before-call": start - 1, "at-call": start}.get(offset, offset))
    result = execute(tmp_path, items)
    if error:
        assert result.get("reason") == "E_INTERACTIVE_" + error, result
        assert not (folder / "stage.json").exists()
    else:
        assert result["status"] == "completed", result


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("fault", ["missing", "conflict", "unrelated", "early-request", "late-check", None])
def test_negative_branch_needs_both_checks_and_no_conflict(tmp_path, fault, executor):
    spec = dict(checks=["seen", "unchanged"], expected_rejection=dict(rejected="seen", unchanged="unchanged"))
    items, folder = complete(tmp_path, executor, write_plan=spec)
    row = load(folder / "interactive-04.json")
    row["checks"].append(dict(row["checks"][-1], id="unchanged", label="Record",
                              expected="Ready" if fault != "missing" else "Other", passed=fault != "missing"))
    row["write"].update(outcome="rejected", actual="Refused")
    final = load(folder / "interactive-result-02.json")
    if fault == "late-check":
        final["at"] = stamp(4810)
        row["checks"][-1]["at"] = stamp(4850)
    emit(folder, "interactive-result-02.json", dict(final, outcome="rejected"))
    for traffic in (row["write"]["traffic"], row["signals"]["traffic"]):
        traffic[0].update(http_status=409, accepted=fault == "conflict")
        traffic[0]["started_at"] = stamp(4000 + (350 if fault == "early-request" else WRITE_START_MS[executor]))
    flash(row, status="note")
    event = row["signals"]["feedback"][0]["events"][0]
    event.update(text="Ready", source="other" if fault == "unrelated" else row["write"]["action_id"])
    row["monitoring"]["technical"].update(status="detected", events=1)
    row["findings"].append(dict(source="自然流量", status="note", occurrence_id="denied",
                                impact="409", recommendation="Check", request_index=1))
    replace_row(folder, 4, row)
    result = execute(tmp_path, items)
    if fault:
        if fault in ("early-request", "late-check"):
            reason = "E_INTERACTIVE_WRITE_TIME" if fault == "early-request" else "E_INTERACTIVE_TIME"
            assert result.get("reason") == reason, result
        assert not (folder / "stage.json").exists()
    else:
        assert result["status"] == "completed", result
        step = load(folder / "observations.json")["cases"][1]["steps"][-1]
        assert step["status"] == "passed" and step["write_state"] == "rejected"


@pytest.mark.parametrize("fault", ["wrong-step", "wrong-time", "continued", "missing", None])
def test_late_denial_cannot_be_lost_or_allow_a_dependent_write(tmp_path, fault):
    items, folder = complete(tmp_path, "chrome")
    source = load(folder / "interactive-04.json")
    source["write"]["transition"] = "seen"
    for request in (source["signals"]["traffic"][0], source["write"]["traffic"][0]):
        request.update(http_status=None, transport="pending")
        request.pop("ended_at")
    replace_row(folder, 4, source)
    row = load(folder / "interactive-05.json")
    row["signals"]["late_responses"] = [dict(source_step_id="read" if fault == "wrong-step" else "confirm",
                                             request_index=1, http_status=409, accepted=False, transport="finished",
                                             response_at=stamp(4120 if fault == "wrong-time" else 5020), ended_at=stamp(5030))]
    row["monitoring"]["technical"].update(events=1, status="detected")
    if fault != "missing":
        row["findings"].append(dict(source="迟到响应", source_step_id="confirm", request_index=1,
                                    occurrence_id="late", status="pending", recommendation="Check", impact="409"))
    if fault != "continued":
        row["stop"] = "E_INTERACTIVE_LATE_RESPONSE"
        end = load(folder / "interactive-end.json")
        emit(folder, "interactive-end.json", dict(end, stop=row["stop"]))
    replace_row(folder, 5, row)
    result = execute(tmp_path, items)
    if fault:
        assert not (folder / "stage.json").exists()
    else:
        assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
        batch = load(folder / "observations.json")
        assert batch["cases"][1]["steps"][-1]["write"]["traffic"][0]["http_status"] is None
        assert batch["cases"][0]["steps"][-1]["signals"]["late_responses"][0]["http_status"] == 409


def test_pending_redacted_feedback_retains_its_real_frame_through_review(tmp_path):
    items, folder = complete(tmp_path, "midscene")
    row = load(folder / "interactive-02.json")
    flash(row, kind="message")
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
    assert result["deliveries"]["explore"]["summary"]["pending_occurrences"] == 1
    event = load(folder / "observations.json")["cases"][0]["steps"][1]["findings"][0]
    assert event["frame_index"] == 0 and event["frame_event_index"] == 0


@pytest.mark.parametrize("fault", ["end", "reverse", "zero", "missing", "wrong", "order", "outside", "extra-frame"])
def test_incomplete_action_window_cannot_be_clear(tmp_path, fault):
    items, folder = complete(tmp_path, "midscene", login=True, mandatory=True)
    row = load(folder / "interactive-01.json")
    row["monitoring"].update(required=True, basis="feedback.expectation = no-error")
    view = row["signals"]["feedback"][0]
    marks = view["actions"]
    if fault in {"end", "reverse", "zero"}:
        view["coverage"]["ended_ms"] = {"end": None, "reverse": 0, "zero": 1}[fault]
    elif fault == "missing":
        marks.pop()
    elif fault == "wrong":
        marks[-1]["tool"] = "hover"
    elif fault == "order":
        marks[-1]["at_ms"] = 100
    elif fault == "outside":
        marks[-1]["at_ms"] = 1000
    else:
        row["signals"]["feedback"].append(dict(view, actions=[]))
    replace_row(folder, 1, row)
    assert execute(tmp_path, items)["reason"] == "E_INTERACTIVE_COVERAGE"
    assert not (folder / "stage.json").exists()


def test_partial_window_keeps_the_safe_continuation(tmp_path):
    items, folder = complete(tmp_path, "midscene", login=True, mandatory=True)
    row = load(folder / "interactive-01.json")
    row["signals"]["feedback"][0]["coverage"]["ended_ms"] = None
    row["monitoring"].update(required=True, basis="feedback.expectation = no-error", verdict="insufficient",
                             feedback=dict(status="partial", events=0, reason="document changed"))
    row["findings"] = [dict(source="监测覆盖", impact="Gap", status="insufficient",
                            occurrence_id="limited", recommendation="Inspect")]
    replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW"
    assert result["deliveries"]["explore"]["summary"]["passed"] == 1
    assert load(folder / "observations.json")["timeline"][-1]["step_id"] == "resume"


def test_native_confirm_is_pending_even_when_errors_are_forbidden(tmp_path):
    items, folder = sample(tmp_path, mandatory=True)
    row = load(folder / "interactive-01.json")
    row["signals"]["native"] = dict(type="confirm", at=stamp(1300))
    row["signals"]["feedback"][0]["coverage"].update(gap="interrupted", ended_ms=None)
    partial = dict(status="partial", events=0, reason="interrupted")
    row["monitoring"].update(required=True, basis="feedback.expectation = no-error", verdict="insufficient",
                             feedback=partial, technical=partial)
    row["findings"] = [dict(source=kind, impact="Interrupted", recommendation="Inspect", status=status,
                            occurrence_id=status) for kind, status in [("原生弹框", "pending"), ("监测覆盖", "insufficient")]]
    replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW"
    step = load(folder / "observations.json")["cases"][0]["steps"][0]
    assert step["status"] == "blocked" and step["findings"][0]["status"] == "pending"


@cache
def passive_windows():
    # The real listener and feedback adapter run against a synthetic Page, without opening a browser.
    program = r"""
const {EventEmitter}=require('node:events');
const {join}=require('node:path');
const {beginWindow,observeTraffic}=require(join(process.argv[1],'interactive_monitor.cjs'));
const page=new EventEmitter(), clock=Date;
let now=0;
global.Date=class extends clock {constructor(){super(1735689600000+now);}};
const frame={isDetached:()=>false,page:()=>page,evaluate:async()=>1,evaluateHandle:async()=>({
  evaluate:async fn=>fn({started_ms:1,baseline:[],read:async()=>({closed:true,events:[]}),
    mark:()=>now%1000,stop:()=>({ended_ms:990,limits:[]})}),dispose:async()=>{}})};
Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
const traffic=observeTraffic(page);
const h={observer:join(process.argv[1],'../../explore-chrome/scripts'),required_steps:{}};
const requests=['redirect','target','cancel'].map(id=>({frame:()=>frame,method:()=> 'GET',
  failure:()=>({errorText:id==='cancel'?'ABORTED':'closed'})}));
const response=(i,status)=>page.emit('response',{request:()=>requests[i],status:()=>status});
async function run(){
  const rows=[];
  for (const [i,step_id] of ['read','create','check'].entries()){
    const base=now=(i+1)*1000;
    const step={step_id,actions:i===1?[{kind:'click'},{kind:'click'}]:[]};
    const window=await beginWindow(h,page,{pageId:13,targetId:'A'},step,{},traffic);
    now+=2;
    await window.mark('observe');
    if (!i){
      for (const req of requests) page.emit('request',req);
      now+=20;
      response(0,302);
    } else if (i===1){
      now+=18;
      page.emit('requestfinished',requests[0]);
      response(1,200);
      page.emit('requestfailed',requests[2]);
      for (const delta of [50,350]) { now=base+delta;await window.mark('click'); }
    } else {
      now+=28;
      page.emit('requestfailed',requests[1]);
    }
    now=base+990;
    rows.push(await window.finish(false));
  }
  traffic.stop();
  console.log(JSON.stringify(rows));
}
run();
"""
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    return subprocess.check_output(["node", "-e", program, str(scripts)], timeout=20)


@pytest.mark.parametrize("fault", [None, "early", "previous", "duplicate", "changed", "unobserved", "end", "cancel"])
def test_passive_traffic_survives_three_steps(tmp_path, fault):
    items, folder = complete(tmp_path, "chrome")
    rows = json.loads(passive_windows())
    source, middle, last = [r["signals"] for r in rows]
    if fault == "early":
        source["traffic"][0]["response_at"] = stamp(1001)
    if fault == "previous":
        last["late_responses"][0]["ended_at"] = stamp(2150)
    if fault == "duplicate":
        last["late_responses"][0]["response_at"] = stamp(3010)
    if fault == "changed":
        last["late_responses"][0]["http_status"] = 503
    if fault == "unobserved":
        last["late_responses"][0]["request_index"] = 4
    if fault == "end":
        del last["late_responses"][0]["ended_at"]
    if fault == "cancel":
        middle["late_responses"][2]["response_at"] = stamp(2010)
    for n, window in enumerate(rows, 1):
        row = load(folder / f"interactive-{n:02}.json")
        window["signals"]["traffic"].extend(row["signals"]["traffic"])
        replace_row(folder, n, dict(row, **window))
    result = execute(tmp_path, items)
    if fault:
        assert not (folder / "stage.json").exists(), result
        return
    assert result["status"] == "completed", result
    batch = load(folder / "observations.json")
    original, observed = batch["cases"][0]["steps"][:2]
    assert original["signals"]["traffic"][1]["http_status"] is None
    assert observed["technical"]["late_responses"][1]["response_at"] == stamp(2020)
    final, = batch["cases"][1]["steps"][0]["technical"]["late_responses"]
    assert final["ended_at"] == stamp(3030) and final["offset_ms"] == 30
    assert final["transport"] == "failed" and "response_at" not in final
    assert final["source_step_id"] == "read" and final["request_index"] == 2
    assert len(original["findings"]) == 4


@pytest.mark.parametrize("fault", [None, "message", "pre-action", "failed-check", "conflicting", "wrong-selector"])
def test_success_component_needs_independent_same_object_effect(tmp_path, fault):
    items, folder = complete(tmp_path, "chrome")
    row = load(folder / "interactive-02.json")
    flash(row, kind="message" if fault == "message" else "success", status="note")
    if not fault or fault == "conflicting":
        row["monitoring"]["feedback"]["status"] = "clear"
    frame = row["signals"]["feedback"][0]
    frame["channels"][0]["selector"] = ".next-message-success,.el-message--success,.ant-message-success"
    frame["events"][0].update(text="成功", at_ms=20 if fault == "pre-action" else 520)
    frame["events"][1].update(at_ms=530)
    if fault == "wrong-selector":
        frame["channels"][0]["selector"] = ".message"
    if fault == "failed-check":
        row["checks"][-1].update(expected="Another", passed=False)
    if fault == "conflicting":
        row["signals"]["technical"]["signals"].append(dict(channels=["pageerror"], offsets_ms=[700]))
        row["monitoring"]["technical"].update(status="detected", events=1)
        row["findings"].append(dict(source="技术异常", occurrence_id="fault", status="pending",
                                    impact="signal", recommendation="Check"))
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    if fault and fault != "conflicting":
        assert result["reason"] == "E_INTERACTIVE_FEEDBACK", result
    else:
        if fault == "conflicting":
            assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW"
        else:
            assert result["status"] == "completed", result
        item = load(folder / "observations.json")["cases"][0]["steps"][1]
        if fault == "conflicting":
            assert item["findings"][1]["status"] == "pending"
        assert item["findings"][0]["status"] == "note"
        assert item["monitoring"]["feedback"] == dict(status="clear", events=2, reason="")
        html = Path(result["deliveries"]["explore"]["report"]).read_text("utf8")
        assert "网页反馈 · 已监测未发现 5 · 已监测有异常 0" in html
        assert "已监测未发现 · 事件 2" in html
        assert item["signals"]["feedback"][0]["events"][0]["text"] == "成功"


@pytest.mark.parametrize("mandatory", [False, True])
def test_login_window_does_not_join_marks_across_documents(tmp_path, mandatory):
    items, folder = complete(tmp_path, "midscene", login=True, mandatory=mandatory)
    row = load(folder / "interactive-01.json")
    frames = row["signals"]["feedback"]
    frames[0]["coverage"].update(ended_ms=None, gap="document left")
    frames.append(dict(frames[0], actions=[], coverage=dict(started_ms=10, ended_ms=50, limits=["canvas"])))
    row["monitoring"].update(feedback=dict(status="partial", events=0, reason="document changed, canvas"),
                             verdict="insufficient" if mandatory else "note")
    if mandatory:
        row["monitoring"].update(required=True, basis="feedback.expectation = no-error")
        row["findings"].append(dict(source="监测覆盖", status="insufficient", occurrence_id="window",
                                    impact="gap", recommendation="Inspect"))
    replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    assert result["deliveries"]["explore"]["summary"]["passed"] == (1 if mandatory else 2)
    batch = load(folder / "observations.json")
    login = batch["cases"][0]["steps"][0]
    assert login["monitoring"]["feedback"]["status"] == "partial"
    assert login["signals"]["feedback"] == frames and batch["timeline"][-1]["step_id"] == "resume"


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("offset,success", [(20, True), (110, False), (150, True), (800, False)])
def test_after_read_requires_finished_navigation(tmp_path, executor, offset, success):
    items, folder = complete(tmp_path, executor, navigate=True)
    row = load(folder / "interactive-01.json")
    row["checks"][0]["at"] = stamp(1000 + offset)
    if success:
        flash(row, kind="success", status="note")
        row["monitoring"]["feedback"]["status"] = "clear"
        frame = row["signals"]["feedback"][0]
        frame["channels"][0]["selector"] = ".next-message-success,.el-message--success,.ant-message-success"
        frame["events"][0]["at_ms"], frame["events"][1]["at_ms"] = 120, 130
    replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    if offset < 150:
        assert result.get("reason") == "E_INTERACTIVE_CHECK_TIME", result
        assert not (folder / "stage.json").exists()
    else:
        assert result["status"] == "completed", result


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("before,after,final_at,error", [
    (20, 800, 990, "CHECK_TIME"),    # before the first action ends
    (200, 520, 990, "CHECK_TIME"),   # before navigation ends
    (200, 850, 810, "TIME"),         # after the recorded decision
    (200, 800, 989, "TIME"),         # before the observation window closes
    (200, 800, 990, None),           # close and record in the same millisecond
])
def test_reads_bracket_the_write_and_follow_final_navigation(tmp_path, executor, before, after, final_at, error):
    plan = example(tmp_path, executor)[0]
    actions = plan["cases"][1]["steps"][1]["actions"]
    actions.append(dict(id="return", kind="click", intent="View updated list"))
    items, folder = complete(tmp_path, executor, write_plan=dict(actions=actions))
    row = load(folder / "interactive-04.json")
    row["checks"][0]["at"] = stamp(4000 + before)
    row["checks"][1]["at"] = stamp(4000 + after)
    final = load(folder / "interactive-result-02.json")
    emit(folder, "interactive-result-02.json", dict(final, at=stamp(4000 + final_at)))
    replace_row(folder, 4, row)
    result = execute(tmp_path, items)
    if error:
        assert result.get("reason") == "E_INTERACTIVE_" + error, result
        assert not (folder / "stage.json").exists()
    else:
        assert result["status"] == "completed", result


@pytest.mark.parametrize("next_write,offset", [(True, 200), (True, 20), (False, 200)])
def test_stopped_baseline_only_for_the_next_planned_write(next_write, offset):
    from ui_test_core.interactive_projection import checks

    step = dict(actions=[dict(kind="click")], before_checks=["verify"], checks=["result"])
    if next_write:
        step["actions"].append(dict(kind="click", write="approve"))
    row = dict(signals=dict(started_at=stamp(0), ended_at=stamp(990)), stop="E_INTERACTIVE_WRITE_PRECONDITION",
               actions=[dict(dispatched=True, evidence=dict(started_at=stamp(50), ended_at=stamp(150)))],
               write=None, checks=[dict(id="verify", kind="text", label="State", private=False, actor="playwright",
                                        phase="before", expected="Ready", actual="Old", passed=False, at=stamp(offset))])
    if next_write and offset == 200:
        assert checks(row, step)[0] is True
    else:
        with pytest.raises(ValueError, match="E_INTERACTIVE_CHECK_TIME"):
            checks(row, step)


def test_capture_delayed_feedback_before_review_without_repeating_operations(tmp_path):
    items = example(tmp_path)
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    result = json.loads(subprocess.check_output(["node", str(host), str(folder), "delayed"], timeout=30))
    assert result == dict(stop=None, clicks=4, snapshots=8)
    for number, seen in ((2, True), (4, False)):
        row = load(folder / f"interactive-{number:02}.json")
        before, receipt, final = (item for item in row["images"] if item["full_page"])
        assert [before["point"], receipt["point"], final["point"]] == ["pre_submit", "receipt", "final"]
        assert receipt["completed_at"] <= final["captured_at"]
        if seen:
            event = row["signals"]["feedback"][0]["events"][0]
            assert event["wall_ms"] <= datetime.fromisoformat(receipt["captured_at"]).timestamp() * 1000
            assert receipt["feedback_ref"] == {"frame_index": 0, "event_index": 0}
        else:
            assert receipt["feedback_ref"] is None and "回执缺口" in receipt["caption"]
    delivered = execute(tmp_path, items)
    assert delivered["status"] == "completed", delivered
    html = Path(delivered["deliveries"]["explore"]["report"]).read_text("utf8")
    assert "回执缺口" in html and "提示时段" in html
    batch = load(folder / "observations.json")
    assert [step["receipt_evidence"] for case in batch["cases"] for step in case["steps"]
            if step["write"]] == ["observed", "gap"]


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("fault", [None, "late", "expired", "early", "legacy"])
def test_receipt_projection_needs_a_visible_signal_during_the_image(tmp_path, executor, fault):
    items, folder = complete(tmp_path, executor)
    row = load(folder / "interactive-02.json")
    image = next(pic for pic in row["images"] if pic["point"] == "receipt")
    flash(row, kind="success", status="note")
    row["monitoring"]["feedback"]["status"] = "clear"
    view = row["signals"]["feedback"][0]
    view["channels"][0]["selector"] = ".next-message-success,.el-message--success,.ant-message-success"
    if fault != "legacy":
        view.update(receipt_start_ms=450, receipt_end_ms=455)
    wall = 2000 + {"early": WRITE_START_MS[executor]-1, "late": 460}.get(fault, 440)
    view["events"][0].update(at_ms=460 if fault == "late" else 440, wall_ms=1735689600000 + wall)
    view["events"][1].update(at_ms=445 if fault == "expired" else 470)
    if fault == "legacy":
        del view["events"][0]["wall_ms"]
    if fault != "legacy":
        image["feedback_ref"] = dict(frame_index=0, event_index=0)
        emit(folder / "images", image["capture_id"] + ".json", image)
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    assert result["status"] == "completed", result
    published = load(folder / "observations.json")["cases"][0]["steps"][1]
    assert published["write_state"] == "accepted"
    if fault == "legacy":
        # Reconciliation must preserve the pre-existing schema and seal.
        assert "receipt_evidence" not in published
        quality = load(folder / "execution-summary.json")["page_quality"]
        assert quality["missing_steps"] == 0  # Historical page totals are sealed.
        assert execute(tmp_path, items)["status"] == "completed"
    else:
        assert published["receipt_evidence"] == ("gap" if fault else "observed")
    html = Path(result["deliveries"]["explore"]["report"]).read_text("utf8")
    assert ("回执缺口" in html.split('<li id="case-1-step-2"')[1].split("</li>")[0]) == bool(fault)


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("mode", ["linked", "missing", "conflict", "modal", "loading", "bound", "legacy", "early"])
def test_write_feedback_before_later_navigation(tmp_path, executor, mode):
    actions = example(tmp_path, executor)[0]["cases"][1]["steps"][1]["actions"]
    actions.append(dict(id="return", kind="click", intent="View updated list"))
    items, folder = complete(tmp_path, executor, write_plan=dict(actions=actions))
    row = load(folder / "interactive-04.json")
    image = next(pic for pic in row["images"] if pic["point"] == "receipt")
    generic = mode in ("loading", "bound", "legacy")
    flash(row, kind="notification" if generic else "success")
    if mode == "linked":
        row["findings"][0]["status"] = "note"
        row["monitoring"]["feedback"]["status"] = "clear"
    if mode != "missing":
        row["write"]["traffic"][0]["accepted"] = row["signals"]["traffic"][0]["accepted"] = True
    view = row["signals"]["feedback"][0]
    if not generic:
        view["channels"][0]["selector"] = ".next-message-success,.el-message--success,.ant-message-success"
    view.update(receipt_start_ms=450, receipt_end_ms=455)
    event = view["events"][0]
    event.update(at_ms=440, wall_ms=1735689604000 + (120 if mode == "early" else 440))
    if mode != "legacy":
        event.update(in_dialog=mode == "modal",
                     receipt_origin={"bound": "action", "conflict": "other"}.get(mode, "unbound"))
    view["events"][1].update(at_ms=470)
    image["feedback_ref"] = dict(frame_index=0, event_index=0)
    emit(folder / "images", image["capture_id"] + ".json", image)
    replace_row(folder, 4, row)
    result = execute(tmp_path, items)
    if mode == "linked":
        assert result["status"] == "completed", result
    else:
        assert result.get("reason") == "E_WORKFLOW_EXPLORATION_REVIEW", result
    published = load(folder / "observations.json")["cases"][1]["steps"][1]
    assert published["write_state"] == "accepted"
    observed = mode in ("linked", "missing", "bound", "legacy")
    assert published["receipt_evidence"] == ("observed" if observed else "gap")
    assert published["findings"][0]["status"] == ("note" if mode == "linked" else "pending")
    if mode == "legacy":
        assert execute(tmp_path, items)["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW"


def test_transient_notice_keeps_its_own_image_without_stealing_a_later_receipt(tmp_path):
    items = example(tmp_path)
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    result = json.loads(subprocess.check_output(["node", str(host), str(folder), "flash"], timeout=30))
    assert result == dict(stop=None, clicks=4, snapshots=8)
    row = load(folder / "interactive-02.json")
    pictures = [item for item in row["images"] if item["full_page"]]
    assert [im["point"] for im in pictures] == ["pre_submit", "notice", "receipt", "final"]
    _, notice, receipt, _ = pictures
    assert notice["feedback_ref"] == {"frame_index": 0, "event_index": 0}
    assert receipt["feedback_ref"] == {"frame_index": 0, "event_index": 2}
    assert notice["completed_at"] <= receipt["captured_at"] < notice["visual_review"]["at"]
    assert "未归属" in notice["caption"]
    assert any(item["status"] == "pending" for item in row["findings"])
    other = load(folder / "interactive-04.json")
    assert [im["point"] for im in other["images"] if im["full_page"]] == [
        "pre_submit", "notice", "receipt", "final"]
    assert next(im for im in other["images"] if im["point"] == "receipt")["feedback_ref"] is None
    delivered = execute(tmp_path, items)
    # Both writes finished. Unattributed notices must still go to anomaly review.
    assert delivered["status"] == "stopped" and delivered["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", delivered
    report = Path(delivered["deliveries"]["explore"]["report"]).read_text("utf8")
    assert "未归属" in report
    batch = load(folder / "observations.json")
    assert [step["receipt_evidence"] for case in batch["cases"] for step in case["steps"]
            if step["write"]] == ["observed", "gap"]


def test_missing_caption_preserves_verified_write_and_safe_continuation(tmp_path):
    items = example(tmp_path)
    items[0]["cases"][0]["steps"][1].update(checks=["caption", "seen"], required_for_next=["seen"])
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    result = json.loads(subprocess.check_output(["node", str(host), str(folder), "missing-caption"], timeout=30))
    assert result == dict(stop=None, clicks=4, snapshots=8)
    delivered = execute(tmp_path, items)
    assert delivered["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", delivered
    batch = load(folder / "observations.json")
    step = batch["cases"][0]["steps"][1]
    assert step["status"] == "failed" and step["write_state"] == "accepted"
    assert [check["passed"] for check in step["checks"]] == [True, False, True]
    assert batch["timeline"][-1]["step_id"] == "resume"
    assert batch["summary"] == {"total": 2, "completed": 2, "passed": 1}


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
def test_hidden_display_does_not_stop_next_independent_read(tmp_path, executor):
    plan, packets, scope = fixtures["serial_items"](tmp_path)
    plan.update(cases=plan["cases"][4:6], order=["F03", "G03"], executor=executor)
    scope.update(writes=[], write_targets={}, model_calls=0 if executor == "chrome" else 1)
    items = plan, packets[4:6], scope
    plan["cases"][0]["steps"][0].update(checks=["caption", "seen"], required_for_next=["seen"])
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    result = json.loads(subprocess.check_output(["node", str(host), str(folder), "hidden-caption"], timeout=30))
    assert result == dict(stop=None, clicks=0, snapshots=0)
    delivered = execute(tmp_path, items)
    assert delivered["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", delivered
    batch = load(folder / "observations.json")
    first, second = batch["cases"]
    assert first["steps"][0]["status"] == "failed" and first["steps"][0]["checks"][0]["display_count"] == 1
    assert second["steps"][0]["status"] == "passed"
    assert batch["summary"] == {"total": 2, "completed": 2, "passed": 1}


@pytest.mark.parametrize("mode,required", [
    ("missing-caption", ["caption"]), ("missing-caption", None), ("duplicate-caption", ["seen"]),
])
def test_uncertain_read_stops_linked_approval_and_never_retries(tmp_path, mode, required):
    items = example(tmp_path)
    step = items[0]["cases"][0]["steps"][1]
    step.update(checks=["caption", "seen"])
    if required:
        step.update(required_for_next=required)
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    result = json.loads(subprocess.check_output(["node", str(host), str(folder), mode], timeout=30))
    assert result == dict(stop="E_INTERACTIVE_CHECK_AMBIGUOUS", clicks=2, snapshots=4)
    assert load(folder / "interactive-result-01.json")["outcome"] == "unknown"
    assert not (folder / "interactive-write-02.json").exists()
    delivered = execute(tmp_path, items)
    assert delivered["reason"] == "E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN", delivered
    batch = load(folder / "observations.json")
    assert batch["cases"][1]["progress"] == "not_started"
    assert batch["summary"] == {"total": 2, "completed": 0, "passed": 0}


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("fault", ["required", "fake-pass", "multiple", None])
def test_display_gap_receipt_must_match_declared_dependencies(tmp_path, executor, fault):
    items, folder = complete(tmp_path, executor, write_plan=dict(
        checks=["seen", "caption"], required_for_next=["caption" if fault == "required" else "seen"]))
    row = load(folder / "interactive-04.json")
    row["checks"].append(dict(row["checks"][-1], id="caption", display_count=2 if fault == "multiple" else 0,
                              label="Caption", actual="未找到展示项", expected="Created", passed=fault == "fake-pass"))
    replace_row(folder, 4, row)
    result = execute(tmp_path, items)
    if fault:
        assert result["reason"] == ("E_INTERACTIVE_CHECK_RESULT" if fault == "fake-pass"
                                    else "E_INTERACTIVE_DISPLAY_GAP"), result
        assert not (folder / "observations.json").exists()
    else:
        assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
        batch = load(folder / "observations.json")
        assert batch["cases"][1]["steps"][-1]["status"] == "failed"
        assert batch["timeline"][-1]["step_id"] == "resume"


@pytest.mark.parametrize("mode", ["resize", "timeout", "unknown", "before", "refusal", "document"])
def test_receipt_capture_and_business_readback_are_independent(tmp_path, mode):
    items = example(tmp_path)
    if mode in ("before", "refusal"):
        items[0]["cases"][0]["steps"][1]["evidence_required"] = "original-page"
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), "capture-" + mode], timeout=30))
    row = load(folder / "interactive-02.json")
    if mode == "before":
        assert stats["stop"] and stats["clicks"] == 1 and row["write"] is None
        assert not (folder / "interactive-write-01.json").exists()
        return
    if mode in ("refusal", "document"):
        assert stats["stop"] and stats["clicks"] == 2
        assert row["write"]["outcome"] == "unknown"
        return
    assert [c["id"] for c in row["checks"] if c["phase"] == "after"] == ["seen"], stats
    receipts = [pic for pic in row["images"] if pic["point"] == "receipt"]
    assert len(receipts) == 1 and receipts[0].get("missing_reason")
    if mode == "unknown":
        assert stats["stop"] == "E_INTERACTIVE_WRITE_UNKNOWN" and stats["clicks"] == 2
        assert row["write"]["outcome"] == "unknown"
        assert not (folder / "interactive-write-02.json").exists()
        return
    assert stats == dict(stop=None, clicks=4, snapshots=8)
    assert row["write"]["outcome"] == load(folder / "interactive-result-01.json")["outcome"] == "accepted"
    assert row["images"][-1]["point"] == "final" and row["images"][-1]["onsite"]["decision"] == "verified"
    delivered = execute(tmp_path, items)
    assert delivered.get("reason") == "E_WORKFLOW_EXPLORATION_REVIEW", delivered.get("reason")
    batch = load(folder / "observations.json")
    step = batch["cases"][0]["steps"][1]
    assert step["receipt_evidence"] == "gap" and step["write_state"] == "accepted"
    assert batch["timeline"][-1]["step_id"] == "resume"
    html = Path(delivered["deliveries"]["explore"]["report"]).read_text("utf8")
    assert "回执缺口" in html and receipts[0]["missing_reason"] in html
    assert "报告质量未通过" in html and not batch["cases"][0]["final_passed"]
    assert execute(tmp_path, items)["reason"] == delivered["reason"]


@pytest.mark.parametrize("mode", ["gap", "retake", "twice", "document", "refused", "tamper"])
def test_pending_final_gutter_keeps_the_original_and_allows_only_planned_readback(tmp_path, mode):
    plan, packets, scope = fixtures["serial_items"](tmp_path)
    plan.update(cases=[plan["cases"][0], plan["cases"][4]], order=["A03", "F03"])
    step = plan["cases"][0]["steps"][0]
    step["permission"].update(entry="https://example.invalid/", project="sample")
    step.update(effect_guard={"state": "Ready"}, readonly_steps=["F03"])
    scope.update(writes=["create-A"], write_targets={"create-A": scope["write_targets"]["create-A"]})
    items = plan, [packets[0], packets[4]], scope
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), "serial-read-final-" + mode], timeout=30))
    assert stats["clicks"] == 2 and len(list(folder.glob("interactive-write-*.json"))) == 1
    assert stats["retakes"] == int(mode in ("retake", "twice", "refused"))
    assert load(folder / "interactive-result-01.json")["outcome"] == "unknown"
    row = load(folder / "interactive-01.json")
    images = row["images"]
    assert [i["point"] for i in images[:4]] == ["locator", "pre_submit", "receipt", "final"]
    assert images[1]["onsite"]["decision"] == images[2]["onsite"]["decision"] == "verified"
    assert images[3]["missing_reason"]
    if mode in ("document", "refused"):
        assert stats["stop"] and not (folder / "interactive-02.json").exists()
        return
    assert stats["stop"] is None, stats
    assert load(folder / "interactive-02.json")["step_id"] == "F03"
    if mode == "retake":
        assert images[4]["repair_of"] == images[3]["request_id"]
        assert images[4]["onsite"]["decision"] == "verified"
    else:
        assert images[-1]["onsite"]["decision"] == "missing"
        assert any(f["source"] == "最终取证" and f["status"] == "insufficient" for f in row["findings"])
    if mode == "tamper":
        images[-1]["document_extent_after"]["origin"] += 1
        replace_row(folder, 1, row)
    result = execute(tmp_path, items)
    if mode == "tamper":
        assert "explore" not in result.get("deliveries", {}) and "FINAL_IMAGE" in str(result)
        return
    assert "explore" in result["deliveries"], result.get("reason")
    delivery = result["deliveries"]["explore"]
    assert delivery["summary"]["unknown_writes"] == 0
    if mode != "retake":
        assert not load(folder / "observations.json")["cases"][0]["final_passed"]
        assert "报告质量未通过" in Path(delivery["report"]).read_text(encoding="utf8")


@pytest.mark.parametrize("mode", ["ok", "wrong", "candidate", "mismatch", "forged", "matched",
                                  "foreign", "swap", "move", "bad-ref", "wrong-call", "missing-proof", "wrong-row"])
def test_serial_durable_readback(tmp_path, mode):
    plan, packets, scope = fixtures["serial_items"](tmp_path)
    plan.update(cases=[plan["cases"][0], plan["cases"][4]], order=["A03", "F03"])
    step = plan["cases"][0]["steps"][0]
    step["permission"].update(entry="https://example.invalid/", project="sample")
    step.update(effect_guard={"state": "Ready"}, readonly_steps=["F03"])
    scope.update(writes=["create-A"], write_targets={"create-A": scope["write_targets"]["create-A"]})
    items = plan, [packets[0], packets[4]], scope
    suffix = plan["cases"][1]["steps"][0]
    if mode == "foreign":
        suffix["permission"] = {"effect": "read", "object": "generated.B"}
        rejected = execute(tmp_path, items)
        assert "exploration_handoff" not in rejected and "READBACK" in str(rejected)
        return
    if mode in ("swap", "move"):
        suffix["actions"] = [dict(id="select", kind="click", intent="Search")]
        items[1][1]["steps"][0].update(action="click", risk_level="r2-ui-write-test")
        items[1][1].pop("effective_risk_level", None)
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), "serial-read-" + mode], timeout=30))
    assert stats["clicks"] == 2 and len(list(folder.glob("interactive-write-*.json"))) == 1
    assert load(folder / "interactive-result-01.json")["outcome"] == "unknown"
    forged = mode in ("forged", "bad-ref", "wrong-call", "missing-proof", "wrong-row")
    assert (stats["stop"] is None) == (mode in ("ok", "matched") or forged), stats
    if mode in ("swap", "move"):
        assert "READBACK" in stats["stop"] and not load(folder / "interactive-02.json")["actions"]
    if not stats["stop"]:
        last = load(folder / "interactive-02.json")
        assert last["reconciliation"]["object_id"] == "025"
        assert load(folder / "interactive-01.json")["write"]["pending_readback"]["object_id"] is None
        if mode == "forged":
            last["reconciliation"]["object_id"] = "026"
            replace_row(folder, 2, last)
        elif forged:
            ref = last["reconciliation"]["evidence_ref"]
            if mode == "missing-proof":
                del last["reconciliation"]["evidence_ref"]
            elif mode == "bad-ref":
                ref["sha256"] = "0" * 64
            else:
                proof = load(folder / ref["file"])
                if mode == "wrong-call":
                    proof["operation_ref"] = "wrong-call"
                else:
                    proof["queries"][0]["ids"] = ["026"]
                ref.update(emit(folder, ref["file"], proof))
            replace_row(folder, 2, last)
    result = execute(tmp_path, items)
    if forged:
        assert "explore" not in result.get("deliveries", {}) and "READBACK" in str(result)
    else:
        assert "explore" in result["deliveries"], result.get("reason")
        if mode == "ok":
            assert "独立查回" in Path(result["deliveries"]["explore"]["report"]).read_text(encoding="utf8")
        if mode == "matched":
            original = load(folder / "interactive-01.json")
            item = load(folder / "observations.json")["cases"][0]["steps"][0]
            assert original["findings"][0]["status"] == "pending"
            assert item["findings"][0]["status"] == "note" and item["monitoring"]["feedback"]["status"] == "clear"


@pytest.mark.parametrize("mode", ["ok", "no-match", "conflict", "extra", "plain-first", "plain-last", "body-timeout"])
def test_serial_capture_gap_keeps_the_natural_response_requirement(tmp_path, mode):
    plan, packets, scope = fixtures["serial_items"](tmp_path)
    plan.update(cases=[plan["cases"][0], plan["cases"][4]], order=["A03", "F03"])
    step = plan["cases"][0]["steps"][0]
    step["permission"].update(entry="https://example.invalid/", project="sample")
    step["effect_guard"] = {"state": "Ready"}
    scope.update(writes=["create-A"], write_targets={"create-A": scope["write_targets"]["create-A"]})
    items = plan, [packets[0], packets[4]], scope
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), "serial-" + mode], timeout=30))
    row = load(folder / "interactive-01.json")
    assert stats["clicks"] == 2 and stats["snapshots"] == 4, stats
    assert row["checks"][-1]["phase"] == "after" and row["checks"][-1]["passed"]
    assert len(list(folder.glob("interactive-write-*.json"))) == 1
    if mode == "body-timeout":
        assert stats["stop"] == "E_INTERACTIVE_WRITE_UNKNOWN"
        assert load(folder / "interactive-end.json")["stop"] == stats["stop"]
        assert load(folder / "interactive-result-01.json")["outcome"] == "unknown"
        assert row["write"]["traffic"][0]["receipt_state"] == "missing"
        assert row["monitoring"]["technical"]["status"] == "partial"
        assert [p["point"] for p in row["images"] if p["full_page"]] == ["pre_submit", "receipt", "unknown"]
        assert row["images"][-1]["onsite"]["decision"] == "verified"
    if mode.startswith("plain-"):
        assert row["write"]["traffic"][0]["receipt_state"] == "ambiguous"
    ok = mode == "ok"
    assert row["write"]["outcome"] == ("accepted" if ok else "unknown"), row["write"]
    assert (stats["stop"] is None) == ok
    assert (folder / "interactive-02.json").exists() == ok
    first = execute(tmp_path, items)
    assert "explore" in first["deliveries"], first.get("reason")
    assert first["status"] == "stopped"
    assert execute(tmp_path, items)["reason"] == first["reason"]
    assert len(list(folder.glob("interactive-write-*.json"))) == 1


def test_capture_gap_must_not_be_invented_to_allow_a_following_action(tmp_path):
    items = example(tmp_path)
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    subprocess.check_output(["node", str(host), str(folder), "capture-resize"], timeout=30)
    original = load(folder / "interactive-02.json")
    for fault in ("origin", "object", "reason", "duplicate", "review", "finding"):
        row = json.loads(json.dumps(original))
        receipt = next(pic for pic in row["images"] if pic["point"] == "receipt")
        if fault == "origin":
            receipt["onsite"]["checked_origin"] = 10
        elif fault == "object":
            receipt["object_ref"] = "different"
        elif fault == "reason":
            receipt["missing_reason"] = "review rejected"
        elif fault == "duplicate":
            row["images"].append(receipt)
        elif fault == "review":
            receipt["onsite"]["decision"] = "verified"
        else:
            row["findings"] = [item for item in row["findings"] if item["source"] != "回执取证"]
        replace_row(folder, 2, row)
        assert "explore" not in execute(tmp_path, items)["deliveries"], fault
        assert not (folder / "observations.json").exists()


@pytest.mark.parametrize("mode", ["first", "prepare", "guard", "snapshot", "double", "conflict", "ok"])
def test_current_window_candidate_blocks_followup_navigation(tmp_path, mode):
    plan, packets, scope = fixtures["serial_items"](tmp_path)
    plan.update(cases=[plan["cases"][0], plan["cases"][4]], order=["A03", "F03"])
    step = plan["cases"][0]["steps"][0]
    step["permission"].update(entry="https://example.invalid/", project="sample")
    step["effect_guard"] = {"state": "Ready"}
    step["actions"].append({"id": "navigate", "kind": "click", "intent": "Next"})
    scope.update(writes=["create-A"], write_targets={"create-A": scope["write_targets"]["create-A"]})
    items = plan, [packets[0], packets[4]], scope
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), "serial-window-" + mode], timeout=30))
    row = load(folder / "interactive-01.json")
    ok = mode == "ok"
    assert stats["clicks"] == (3 if ok else 2), stats
    assert stats["preparations"] == (0 if mode in ("first", "double", "conflict") else 1), stats
    assert len(list(folder.glob("interactive-write-*.json"))) == 1
    assert row["write"]["outcome"] == ("accepted" if ok else "unknown"), row["write"]
    assert (stats["stop"] is None) == ok
    if not ok:
        if mode == "double":
            assert len(row["write"]["traffic"]) == 2
        else:
            state = "conflict" if mode == "conflict" else "ambiguous"
            assert row["write"]["traffic"][0]["receipt_state"] == state
        assert not any(a["id"] == "navigate" and a["dispatched"] for a in row["actions"])
        assert not (folder / "interactive-02.json").exists()
    first = execute(tmp_path, items)
    assert "explore" in first["deliveries"], first.get("reason")
    assert len(list(folder.glob("interactive-write-*.json"))) == 1


def order_policy():
    return dict(heading="seen", columns=["Name", "Time"], match=[], edit=False, page=1, size=3,
                filters={"category": [""]}, offset_minutes=0, tolerance_ms=1000, check_notice=False)


@pytest.mark.parametrize("mode", ["normal", "reverse", "duplicate", "off"])
def test_display_order_stage(tmp_path_factory, mode):
    tmp_path = tmp_path_factory.mktemp("o")
    plan, packets, scope = fixtures["serial_items"](tmp_path)
    plan.update(cases=[plan["cases"][0], plan["cases"][4]], order=["A03", "F03"])
    step = plan["cases"][0]["steps"][0]
    step["permission"].update(entry="https://example.invalid/", project="sample")
    step.update(effect_guard={"state": "Ready"}, readonly_steps=["F03"])
    scope.update(writes=["create-A"], write_targets={"create-A": scope["write_targets"]["create-A"]})
    packets = [packets[0], packets[4]]
    poc = {k: packets[0]["scope"][k] for k in ("project_group", "product", "system", "environment")}
    scope["poc"] = dict(poc, source="confirmed-test-data")
    for packet in packets:
        packet["scope"]["poc"] = scope["poc"]
        packet["evidence_policy"] = dict(business_values="poc-original", credential_isolation=True,
                                         screenshot_on_ui_change=True)
    suffix = plan["cases"][1]["steps"][0]
    suffix["required_for_next"] = ["seen"]
    if mode != "off":
        suffix["display_order"] = order_policy()
    items = plan, packets, scope
    response = execute(tmp_path, items)
    assert "exploration_handoff" in response, response.get("reason")
    folder = Path(response["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), "serial-read-matched", mode], timeout=30))
    assert stats["stop"] is None and stats["clicks"] == 2
    assert len(list(folder.glob("interactive-write-*.json"))) == 1
    raw = load(folder / "interactive-02.json")
    assert raw["checks"][0]["passed"] and raw["findings"] == []
    assert ("display_order" in raw) == (mode != "off")
    assert load(folder / "interactive-result-01.json")["outcome"] == "unknown"
    assert raw["reconciliation"]["object_id"] == "025"
    result = execute(tmp_path, items)
    assert "explore" in result["deliveries"]
    summary = load(folder / "execution-summary.json")["summary"]
    assert summary["completed"] == 2 and summary["passed"] == (1 if mode in ("reverse", "duplicate") else 2)
    case = load(folder / "observations.json")["cases"][1]
    observed = case["steps"][0]
    assert observed["status"] == {"reverse": "failed", "duplicate": "blocked"}.get(mode, "passed")
    assert observed["findings"] == [] and observed["monitoring"] == raw["monitoring"]
    if mode != "off":
        actual = observed["page_result"]["actual"]
        assert "首次返回 1 ｜ " in actual and "列表业务断言" not in actual and "{" not in actual
    assert ("order_comparison" in observed) == (mode != "off")
    assert ("列表业务断言" in Path(result["deliveries"]["explore"]["report"]).read_text(encoding="utf8")) == (mode != "off")


def test_display_order_boundaries():
    from ui_test_core.display_order import allowed, compare, project_order
    policy = order_policy()
    step = dict(display_order=policy, checks=["seen"], required_for_next=["seen"], actions=[])
    assert not allowed(step, {})
    assert not allowed(dict(step, actions=[{}]), {"poc": True})
    assert not allowed(dict(step, display_order=dict(policy, tolerance_ms=True)), {"poc": True})
    row = dict(stop=None, object_ref="Old", checks=[dict(phase="after", id="seen", kind="text",
                                                         private=False, actual="Top")])
    stamp = "2025-01-01 02:00"
    before = [["X", stamp], ["Y", stamp]]
    facts = dict(before=before, after=[["Top", stamp], *before], filters={"category":""}, page=1, size=3,
                 server=1735689601000, notice=True)
    rule = dict(policy, offset_minutes=120, check_notice=True)
    assert all(compare(row, rule, facts).values())
    assert compare(row, rule, dict(facts, server=facts["server"]+1))["时间"] is False
    assert compare(row, rule, dict(facts, filters={"category":"other"}))["筛选条件"] is False
    assert compare(row, rule, dict(facts, page=2))["页码和条数"] is False
    for key in facts:
        assert None in compare(row, rule, {k:v for k,v in facts.items() if k != key}).values()
    for stamp_bad in ("", "2025-02-30 02:00", "2025-01-01 02:00:Z"):
        assert compare(row, rule, dict(facts, after=[["Top", stamp_bad], *before]))["时间"] is None
    edit = dict(rule, edit=True)
    moved = dict(facts, before=[["Old", stamp], *before], original_time=stamp)
    assert all(compare(row, edit, moved).values())
    for prior in (None, "not-a-time"):
        assert compare(row, edit, dict(moved, original_time=prior))["时间"] is None
    for peers in (before[:1], before[::-1], [before[0]]*2, [before[0], ["New", stamp]]):
        assert compare(row, rule, dict(facts, before=peers))["相对行序"] is not True
    with pytest.raises(ValueError, match="ORDER_FACTS"):
        compare(row, rule, dict(facts, after=[["Other", stamp], *before]))
    result = dict(status="blocked")
    project_order(dict(row, stop="STOP"), step, result)
    assert result == dict(status="blocked")
    incomplete = dict(status="passed")
    project_order(dict(row, display_order=facts), step, incomplete)
    assert incomplete["status"] == "blocked" and "page_result" not in incomplete
    row["checks"][0]["actual"] = ""
    assert compare(row, rule, facts)["时间"] is None


def test_display_order_local_clock():
    from ui_test_core.display_order import allowed, project_order
    stamp, now = "2025-01-01 00:00:00", 1735689600000
    policy = dict(order_policy(), columns=["Name", "Time", "Type", "Source", "Region"], check_notice=True,
                  tolerance_ms=60000, local_clock=dict(queries=2, fields=dict(type=2, source=3, region=4)))
    step = dict(display_order=policy, actions=[], checks=["seen"], required_for_next=["seen"])
    assert allowed(step, {"poc": True})
    for change in (dict(edit=True), dict(check_notice=False), dict(local_clock=True),
                   dict(local_clock=dict(queries=2, fields=dict(type=2, source=2)))):
        assert not allowed(dict(step, display_order=dict(policy, **change)), {"poc": True})
    check = dict(phase="after", id="seen", kind="text", private=False, expected="Top", actual="Top", passed=True)
    before = [[name, stamp, "Post", "Local", "R"] for name in ("X", "Y")]
    top = ["Top", stamp, "Post", "Local", "R"]
    facts = dict(before=before, after=[top, *before], filters={"category": ""}, page=1, size=3, server=None, notice=True)
    row = dict(step_id="read", stop=None, object_ref="Top", checks=[check], display_order=facts)
    hit = dict(title="Top", published=stamp, type="Post", source="Local", region="R")
    request = dict(title="Top", steps=["read", "search"])
    source = dict(step_id="add", write=dict(pending_readback=request), reconciliation={"object_id": "1"})
    q = dict(step_id="search", title="Top", rows=[hit], ids=["1"], complete=True)
    clock = dict(submit_ms=now-60000, return_ms=now+60000, identity=stamp)
    pending = dict(target=dict(effect="create"), source=source, clock=clock, queries=[q,q])

    def result(**overrides):
        item = dict(status="passed", page_result=dict(status="passed", actual="Top"))
        project_order(row, step, item, dict(pending, **overrides))
        return item

    assert result()["status"] == "passed"
    assert result()["order_comparison"]["local_clock"]["deltas_ms"] == [60000,60000]
    assert "本机提交" in result()["page_result"]["actual"] and "通过" not in result()["page_result"]["actual"]
    for delta in (dict(submit_ms=now-60001), dict(return_ms=now+60001)):
        assert result(clock=dict(clock, **delta))["status"] == "failed"
    for missing in (dict(clock=None), dict(clock=dict(clock, identity="other")), dict(queries=[q]),
                    dict(queries=[q,dict(q, step_id="read")]), dict(source=dict(source, reconciliation=None)),
                    dict(queries=[q,dict(q, ids=["2"])]), dict(queries=[q,dict(q,complete=False)]),
                    dict(queries=[q,dict(q,rows=[dict(hit,region="S")])]), dict(queries=[q,dict(q,rows=[hit,hit])])):
        assert result(**missing)["status"] == "blocked"
    facts["notice"] = None
    assert result()["status"] == "blocked"
    facts.update(notice=True,server=now+60001)
    assert result()["status"] == "failed"
    facts.update(server=now)
    assert result(clock=None)["status"] == "passed"
    facts.update(server=None,after=[top,*before[::-1]])
    assert result()["status"] == "failed"
    facts["final"] = True
    with pytest.raises(ValueError, match="ORDER_FACTS"):
        result()


def test_display_order_clock_flow(tmp_path_factory):
    from ui_test_core.interactive_projection import epoch_ms, first_return
    root = tmp_path_factory.mktemp("c")
    plan, packets, scope = fixtures["serial_items"](root)
    plan.update(cases=[plan["cases"][i] for i in (0,4,5)], order=["A03", "F03", "G03"])
    step, listing, _ = [case["steps"][0] for case in plan["cases"]]
    step["permission"].update(entry="https://example.invalid/", project="sample")
    step.update(effect_guard={"state": "Ready"}, readonly_steps=plan["order"][1:])
    listing.update(required_for_next=["seen"], display_order=dict(order_policy(), check_notice=True,
        columns=["Name","Time","Type","Source","Region"], tolerance_ms=60000,
        local_clock=dict(queries=2, fields=dict(type=2, source=3, region=4))))
    packets = [packets[i] for i in (0,4,5)]
    poc = {k: packets[0]["scope"][k] for k in ("project_group","product","system","environment")}
    scope.update(writes=["create-A"], write_targets={"create-A": scope["write_targets"]["create-A"]},
                 poc=dict(poc, source="confirmed-test-data"))
    for packet in packets:
        packet["scope"]["poc"] = scope["poc"]
        packet["evidence_policy"] = dict(business_values="poc-original", credential_isolation=True,
                                         screenshot_on_ui_change=True)
    items = plan, packets, scope
    response = execute(root, items)
    assert "exploration_handoff" in response, response.get("reason")
    folder = Path(response["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node",str(host),str(folder),"serial-read-matched","clock"], timeout=30))
    assert stats["stop"] is None and stats["clicks"] == 2
    raw = load(folder / "interactive-01.json")
    original = load(folder / raw["actions"][-1]["evidence"]["receipt"]["ref"])
    submit = epoch_ms(original["started_at"])
    assert first_return(raw,submit)["return_ms"] == raw["first_return_ms"]
    assert first_return(dict(raw,first_return_ms=submit-1),submit) is None
    assert first_return(dict(raw,first_return_ms=submit+600000),submit) is None
    assert first_return(dict(raw,findings=[]),submit) is None
    assert first_return(dict(raw,images=[]),submit) is None
    assert "explore" in execute(root,items)["deliveries"]
    comparison = load(folder / "observations.json")["cases"][1]["steps"][0]["order_comparison"]
    assert comparison["status"] == "passed"
    assert comparison["local_clock"]["submit_ms"] == submit
    assert comparison["local_clock"]["return_ms"] == raw["first_return_ms"]
    assert raw == load(folder / "interactive-01.json")
    assert load(folder / "interactive-result-01.json")["outcome"] == "unknown"
    assert len(list(folder.glob("interactive-write-*.json"))) == 1


@pytest.mark.parametrize("mode", ["skip", "ordinary", "performed"])
def test_optional_negative_probe_is_not_a_pass_when_skipped(tmp_path, mode):
    plan, _, scope = fixtures["serial_items"](tmp_path)
    first, later = plan["cases"][4:6]
    plan.update(cases=[first, later], order=["F03", "G03"])
    scope.update(writes=[], write_targets={})
    step = first["steps"][0]
    step["actions"] = [dict(id="try-switch", kind="click", intent="Try switching", optional=True)]
    step["required_for_next"] = ["seen"]
    if mode != "ordinary":
        step["negative_probe"] = "try-switch"
    items = plan, [fixtures["pack"](plan["run_id"], c["case_id"], c["steps"]) for c in plan["cases"]], scope
    items[1][1]["effective_risk_level"] = "r0-read-only"
    response = execute(tmp_path, items)
    assert "exploration_handoff" in response, response.get("reason")
    folder = Path(response["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    fault = "serial-ok" if mode == "performed" else "serial-skip-probe"
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), fault], timeout=30))
    assert stats["stop"] is None and stats["clicks"] == int(mode == "performed"), stats
    original = load(folder / "interactive-01.json")
    assert original["checks"][0]["passed"] and original["findings"] == []
    assert (folder / "interactive-02.json").exists()
    result = execute(tmp_path, items)
    assert "explore" in result["deliveries"], result.get("reason")
    case, later_case = load(folder / "observations.json")["cases"]
    observed = case["steps"][0]
    gap = mode == "skip"
    assert observed["status"] == ("blocked" if gap else "passed")
    assert observed["page_result"]["status"] == "passed" and observed["checks"] == original["checks"]
    assert observed["monitoring"] == original["monitoring"] and not observed["stop"]
    assert observed["dispatch_count"] == int(mode == "performed")
    assert case["progress"] == "complete" and case["final_passed"] is (not gap)
    assert later_case["final_passed"] is True
    summary = load(folder / "execution-summary.json")["summary"]
    assert summary["completed"] == 2 and summary["passed"] == (1 if gap else 2)
    html = Path(result["deliveries"]["explore"]["report"]).read_text("utf8")
    assert ("负向操作未执行" in html) is gap
    if gap:
        assert "证据不足" in html and observed["findings"][0]["status"] == "insufficient"
        assert observed["subactions"][0]["dispatch_outcome"] == "skipped"
        assert observed["action_actor"] == "none" and not observed.get("action_receipt_ref")
    else:
        assert observed["findings"] == []
    assert "explore" in execute(tmp_path, items)["deliveries"]


@pytest.mark.parametrize("fault", ["missing", "duplicate", "required", "non-click", "write", "effect", "type"])
def test_negative_probe_rejects_invalid_declarations(fault):
    from ui_test_core.interactive_flow import operations
    action = dict(id="probe", kind="click", optional=True, intent="Try")
    step = dict(step_id="read", checks=["seen"], actions=[action], negative_probe="probe")
    if fault == "missing":
        step["negative_probe"] = "other"
    elif fault == "duplicate":
        step["actions"].append(dict(action))
    elif fault == "required":
        action.pop("optional")
    elif fault == "non-click":
        action["kind"] = "hover"
        step["actions"].append(dict(id="menu", kind="click", intent="Menu"))
    elif fault == "write":
        step["actions"].append(dict(id="save", kind="click", intent="Save", write="save"))
    elif fault == "effect":
        step["permission"] = {"effect": "edit"}
    else:
        step["negative_probe"] = True
    with pytest.raises(ValueError, match="NEGATIVE_PROBE"):
        operations(step, dict(action="click", risk_level="r2-ui-write-test"), {}, False)


def test_auxiliary_disk_failure_preserves_preconditions_and_independent_writes(tmp_path):
    items = example(tmp_path)
    folder = Path(execute(tmp_path, items)["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), str(folder), "capture-disk"], timeout=30))
    assert stats["stop"] is None and stats["clicks"] == 4
    row = load(folder / "interactive-02.json")
    before, = [pic for pic in row["images"] if pic["point"] == "pre_submit"]
    assert "ENOSPC" in before["missing_reason"] and before["onsite"]["decision"] == "missing"
    assert row["write"]["outcome"] == "accepted"
    before["onsite"]["checked_origin"] += 1
    replace_row(folder, 2, row)
    assert "explore" not in execute(tmp_path, items)["deliveries"]
    before["onsite"]["checked_origin"] -= 1
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    assert "explore" in result["deliveries"], result.get("reason")
    html = Path(result["deliveries"]["explore"]["report"]).read_text("utf8")
    assert "ENOSPC" in html and 'data-page-proof="missing"' in html
    # Both linked attempts also lack a confirmed immediate feedback window.
    caller, review = load(folder / "observations.json")["cases"]
    assert caller["steps"][1]["receipt_evidence"] == review["steps"][1]["receipt_evidence"] == "gap"
    assert "截图待补 2 例" in html and "报告质量未通过" in html


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("strict", [False, True])
def test_mixed_messages_visible_after_safe_final_step(tmp_path, executor, strict):
    items, folder = complete(tmp_path, executor)
    row = load(folder / "interactive-02.json")
    flash(row, kind="success", status="note")
    frame = row["signals"]["feedback"][0]
    frame["channels"][0]["selector"] = ".next-message-success,.el-message--success,.ant-message-success"
    frame["channels"].append(dict(kind="error", severity="error"))
    frame["events"][0].update(text="Successful", at_ms=520)
    frame["events"][1].update(at_ms=529)
    frame["events"].extend([
        dict(channel=1, visible=True, text="Additional error", node=3, at_ms=540, change="added"),
        dict(channel=1, visible=False, text="", node=3, at_ms=840, change="removed")])
    row["monitoring"]["feedback"].update(events=4)
    row["findings"].append(dict(row["findings"][0], occurrence_id="error", event_index=2,
                                status="failed" if strict else "pending"))
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    if strict:  # A receipt cannot invent a prohibition omitted by the approved case.
        assert result["reason"] == "E_INTERACTIVE_FEEDBACK"
        return
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW", result
    observed = load(folder / "observations.json")
    assert observed["timeline"][-1]["step_id"] == items[0]["order"][-1]
    assert [f["status"] for f in observed["cases"][0]["steps"][1]["findings"]] == ["note", "pending"]
    html = Path(result["deliveries"]["explore"]["report"]).read_text("utf8")
    assert "Successful" in html and "Additional error" in html and "540 ms" in html and "840 ms" in html
    assert "网页观察时段" in html and "技术观察时段" in html


@pytest.mark.parametrize("missed", [False, True])
def test_midscene_seeds_original_object_and_keeps_missing_first_return(tmp_path, missed):
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.interactive_publish import prior_readback
    import hashlib
    import json

    root = tmp_path.resolve()
    folder = ProjectLayout(root).run_dir("midscene", "previous")
    folder.mkdir(parents=True)
    title = "Old title"
    creation = dict(subject=title, object="A", write="create", step_id="A11", run_id="previous")
    edit = dict(creation, step_id="D04", write="edit", effect="edit", pending=True,
                rename={"from": "Old", "to": "New"})
    scope = dict(resume_create=creation, resume_prefix=[edit])
    keys = dict(run_id="new", stage="midscene", binding={"page_ref": "new"}, plan_sha256="new", request_sha256="new")
    events = [dict(id="create", step_id="A11", object="A", effect="create", state="accepted"),
              dict(id="edit", step_id="D04", object="A", effect="edit", state="unknown")]
    rows = []

    def save(name, **data):
        file = folder / name
        file.write_text(json.dumps(data), encoding="utf8")
        return dict(file=name, sha256=hashlib.sha256(file.read_bytes()).hexdigest())

    def step(sid, **data):
        record = save(sid + ".json", stage="midscene", step_id=sid, object_ref=title, sequence=len(rows)+1,
                      run_id="previous", plan_sha256="old", request_sha256="old", binding={"page_ref": "old"}, **data)
        rows.append(dict(step_id=sid, source_record=record))

    signature = dict(title=title, type="sample", source="local", published="today", region="here")
    ref = save("record.json", object_id="stable-A", id="create",
               queries=[dict(title=title, ids=["stable-A"], rows=[signature])])
    step("A11", write=dict(id="create", pending_readback=dict(steps=["A12"], title=title)))
    step("A12", reconciliation=dict(id="create", object_id="stable-A", evidence_ref=ref))
    step("D04", write=dict(id="edit", outcome="unknown", pending_readback=dict(
        object_id="stable-A", steps=["D05", "D06", "D07", "D07-return", "D08"])))
    step("D05", stop="E_STOP" if missed else None)
    if not missed:
        step("D06", stop="E_STOP")
    prior = dict(segments=[dict(steps=rows)], writes=events)

    def recover():
        state = dict(subjects={"A": title})
        pending = prior_readback(folder.parent / "new", dict(scope=scope), prior, state, keys)
        assert state["selection_records"]["A"]["sequence"] == 0
        assert state["readback_ids"]["A"] == "stable-A"
        return pending

    pending = recover()
    assert pending["source"]["run_id"] == "previous" and pending["record"] == signature
    assert len(pending["refs"]) == (1 if missed else 2)
    (folder / "record.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="RESUME_BINDING"):
        recover()
