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


def sample(root, executor="chrome", *, stop=1, login=False, mandatory=False, write_plan=None):
    items = example(root, executor)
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
                   object_ref="Object 025", stop=end["stop"] if n == stop else None)
        channel = dict(status="clear", events=0, reason="")
        row["monitoring"] = dict(source="standard", kind="action" if step["actions"] else "read", required=False,
                                 feedback=channel.copy(), technical=channel.copy())
        row["signals"] = dict(started_at=stamp(base), ended_at=stamp(base+990),
                              termination="cancelled" if row["stop"] else "complete", traffic=[],
                              feedback=[dict(binding=binding, step_id=key, coverage=dict(started_ms=1, ended_ms=500), events=[])],
                              technical=dict(coverage=dict(script="page", network="status-only"), signals=[], elapsed_ms=980))
        row["checks"].append(dict(id="seen", label="Review queue", kind="text", phase="after", actor="playwright",
                                  at=stamp(base+800), private=False, actual="Ready", expected="Ready", passed=True))
        row["images"].append(dict(**identity, step_id=key, stage=owner["stage"], run_id=owner["run_id"],
                                  point="blocked", full_page=True, role="key", object_ref=row["object_ref"],
                                  requested_at=stamp(base+901), missing_reason="Synthetic capture unavailable"))
        end["records"].append(emit(folder, f"interactive-{n:02}.json", row))
    emit(folder, "interactive-end.json", end)
    return items, folder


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


@cache
def synthetic_png():
    picture = Path(__file__).resolve().parents[2] / "explore-chrome/tests/page_sample.cjs"
    return subprocess.check_output(["node", "-e", "process.stdout.write(require(process.argv[1]).png)", str(picture)])


def complete(root, executor, *, unknown=False, login=False, mandatory=False, write_plan=None):
    import uuid
    items, folder = sample(root, executor, stop=2 if unknown else None, login=login, mandatory=mandatory, write_plan=write_plan)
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
            interval = dict(started_at=stamp(ms), ended_at=stamp(ms+100))
            name = f"tool-{number}.json"
            if executor == "chrome" or login and key == "read":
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
                emit(folder, f"interactive-result-{writes:02}.json", dict(claim, at=stamp(base+810), outcome=outcome))
                row["checks"].insert(0, dict(row["checks"][0], id="verify", phase="before", at=stamp(base+200)))
                requests = [dict(index=1, method="POST", transport="finished", http_status=200, write=action["write"],
                                 started_at=stamp(base+400), ended_at=stamp(base+500))]
                row["signals"]["traffic"] = requests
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


def test_unknown_write_protects_the_unstarted_review(tmp_path):
    items, folder = complete(tmp_path, "chrome", unknown=True)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN", result
    assert result["deliveries"]["explore"]["summary"]["unknown_writes"] == 1
    assert not load(folder / "observations.json")["cases"][1]["steps"]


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


def test_no_matching_identity_means_no_spurious_write_or_return(tmp_path):
    items, folder = complete(tmp_path, "chrome", unknown=True)
    row = load(folder / "interactive-02.json")
    row["actions"][-1].update(dispatched=False, disposition="not-dispatched")
    row["write"].update(outcome="not-dispatched", traffic=[])
    row["signals"]["traffic"] = []
    raw = load(folder / "interactive-result-01.json")
    emit(folder, "interactive-result-01.json", dict(raw, outcome="not-dispatched"))
    raw = load(folder / "tool-2.json")
    emit(folder, "tool-2.json", dict(raw, outcome="not-dispatched"))
    replace_row(folder, 2, row)
    result = execute(tmp_path, items)
    assert result["reason"] == "E_WORKFLOW_EXPLORATION_REVIEW"
    assert result["deliveries"]["explore"]["summary"]["unknown_writes"] == 0
    case = load(folder / "observations.json")["cases"][0]
    assert case["steps"][-1]["dispatch_count"] == 1
    assert not case["steps"][-1].get("write_result")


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
                actions=[dict(tool="observe", at_ms=2)],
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


@pytest.mark.parametrize("fault", ["missing", "conflict", "unrelated", None])
def test_negative_branch_needs_both_checks_and_no_conflict(tmp_path, fault):
    spec = dict(checks=["seen", "unchanged"], expected_rejection=dict(rejected="seen", unchanged="unchanged"))
    items, folder = complete(tmp_path, "chrome", write_plan=spec)
    row = load(folder / "interactive-04.json")
    row["checks"].append(dict(row["checks"][-1], id="unchanged", label="Record",
                              expected="Ready" if fault != "missing" else "Other", passed=fault != "missing"))
    row["write"].update(outcome="rejected", actual="Refused")
    final = load(folder / "interactive-result-02.json")
    emit(folder, "interactive-result-02.json", dict(final, outcome="rejected"))
    for traffic in (row["write"]["traffic"], row["signals"]["traffic"]):
        traffic[0].update(http_status=409, accepted=fault == "conflict")
    flash(row, status="note")
    event = row["signals"]["feedback"][0]["events"][0]
    event.update(text="Ready", source="other" if fault == "unrelated" else row["write"]["action_id"])
    row["monitoring"]["technical"].update(status="detected", events=1)
    row["findings"].append(dict(source="自然流量", status="note", occurrence_id="denied",
                                impact="409", recommendation="Check", request_index=1))
    replace_row(folder, 4, row)
    result = execute(tmp_path, items)
    if fault:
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
                                             response_at=stamp(4120 if fault == "wrong-time" else 5020))]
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
