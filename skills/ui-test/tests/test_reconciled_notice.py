"""W014. Reclassify a single bound native notice only after durable readback."""
from copy import deepcopy
import hashlib
import json

import pytest

from test_native_interactive import paired_write
from ui_test_core.interactive_projection import checks, reconcile_readback, verify_feedback


def sample(effect="create"):
    row, step = paired_write()
    case = dict(run_id="local", plan_sha256="1"*64, request_sha256="2"*64, stage="midscene", binding={"pageId": 1})
    row.update(case, step_id="commit", sequence=1, images=[], stop=None)
    step.update(permission=dict(effect=effect, account="local", object="obj"), readonly_steps=["lookup"],
                effect_guard=dict(state=True))
    action = row["actions"][-1]
    action.update(id="submit", disposition="dispatched", kind="click")
    native = row["native_readback"]
    native.update(notice_document=dict(frame_index=0, timeOrigin=42))
    native["results"][0].update(source="midscene-receipt", wait="receipt")
    frame = dict(binding=case["binding"], document={"timeOrigin": 42}, frame=None, step_id="commit",
                 channels=[dict(kind="success", selector=".next-message-success,.el-message--success,.ant-message-success",
                                severity="unknown"), dict(kind="error", severity="error")],
                 baseline=[], actions=[dict(at_ms=10, tool="observe"), dict(at_ms=20, tool="click")],
                 events=[dict(channel=0, text="Saved", visible=True, node=1, change="added", in_dialog=False,
                              receipt_origin="unbound", at_ms=30, wall_ms=1796083200900)],
                 coverage=dict(started_ms=0, ended_ms=60))
    row["signals"].update(feedback=[frame], traffic=[])
    row["monitoring"] = dict(feedback=dict(status="detected"))
    row["findings"] = [dict(source="网页提示", status="pending", frame_index=0, event_index=0)]
    fields = dict(source="Local", type="Post", published="10")
    expected = dict(fields, body_sha256="3"*64, query_steps=["lookup"])
    if effect == "edit":
        expected.update(form_step="lookup")
    request = dict(title="A", steps=["lookup"], object_id="42", expected=expected)
    row["write"] = dict(id="save", action_id="submit", subject="A", outcome="unknown", traffic=[],
                        pending_readback=request)
    row["effect_checks"] = []
    for phase, stamp, data in [
            ("before", "2026-11-30T23:59:59.990Z", dict(object="A", state=True, account="Tester")),
            ("after", "2026-12-01T00:00:14.500Z", dict(object="A", identity="42"))]:
        values = {k:dict(id=k, kind="enabled" if val is True else "text", phase=phase, passed=True, private=False,
                         actor="playwright", count=1, actual=val, expected=val, at=stamp, ref=step["permission"].get(k))
                  for k, val in data.items()}
        row["effect_checks"].append(dict(verified=True, phase=phase, remaining=["save"] if phase == "before" else [],
                                         action="submit", write="save", step_id="commit", at=stamp, fields=values))
    row["signals"]["started_at"] = "2026-11-30T23:59:59.900Z"
    step.update(before_checks=["object"], actions=[dict(id="submit", write="save")])
    row["checks"].insert(0, dict(row["effect_checks"][0]["fields"]["object"], label="Object"))
    row["ended_at"] = "2026-12-01T00:00:15.500Z"
    return row, step


def readback(row, step, *, wrong=False, legacy=False):
    scope = dict(writes=["save"], write_targets={"save": step["permission"]})
    state = dict(files={}, writes=1, subjects={}, legacy_readback=legacy)
    source = dict(write=row["write"], object_ref="A", step_id="commit", sequence=1, source_record={"file": "commit"},
                  verification_actor="midscene", action_receipt_ref="write-A", object_id="A", signals=row["signals"],
                  write_result=dict(acceptance="unknown"), write_state="unknown", monitoring=row["monitoring"],
                  decision_reason="initial", findings=deepcopy(row["findings"]))
    for f in source["findings"]:
        f["frame_event_index"] = f.pop("event_index")
    reconcile_readback(row, step, source, scope, state, None)
    assert source["findings"][0]["status"] == "pending"
    query, facts = lookup_records(row, source["source_record"], wrong)
    state["files"]["interactive-readback-01.json"] = query["reconciliation"]["evidence_ref"]["sha256"]
    reconcile_readback(query, {"actions": []}, {"source_record": {"file": "lookup"}}, scope, state, lambda _: facts)
    return source


def lookup_records(row, first, wrong=False):
    context = {k:row[k] for k in ("run_id", "binding", "request_sha256", "plan_sha256")}
    fields = dict(source="Local", type="Post", published="10", title="A")
    facts = dict(context, source_step_id="commit", prior_records=[first], id="save",
                 action_id="submit", operation_ref="write-A", object_id="42", readonly_steps=["lookup"],
                 observed_at="2026-12-01T00:00:16.000Z",
                 queries=[dict(step_id="lookup", title="A", complete=True, ids=["43" if wrong else "42"], rows=[fields])],
                 form=dict(fields, step_id="lookup", body_sha256="3"*64))
    name = "interactive-readback-01.json"
    stamp = hashlib.sha256(json.dumps(facts).encode()).hexdigest()
    closure = dict(evidence_ref=dict(file=name, sha256=stamp), object_id="42", subject="A", steps=["lookup"],
                   basis="durable_readback", id="save", prior_records=[first], actual="matched")
    query = dict(context, step_id="lookup", object_ref="A", stop=None, actions=[], write=None, reconciliation=closure,
                 checks=[dict(phase="after", actor="midscene", passed=True, actual="A", expected="A")],
                 started_at=row["ended_at"], ended_at="2026-12-01T00:00:17.000Z")
    return query, facts


@pytest.mark.parametrize("effect", ["create", "edit"])
@pytest.mark.parametrize("variant", ["normal", "toast", "error", "partial", "legacy"])
def test_reconciled_notice_without_network_or_receipt_picture(effect, variant):
    row, step = sample(effect)
    frame = row["signals"]["feedback"][0]
    if variant == "error":
        frame["events"].append(dict(frame["events"][0], node=2, text="Failed", channel=1))
        row["findings"].append(dict(row["findings"][0], event_index=1))
    elif variant == "partial":
        row["monitoring"]["feedback"]["status"] = "partial"
    elif variant == "toast":
        frame["channels"][0]["kind"] = "toast"
    assert not checks(row, step)[0]
    assert not verify_feedback(row, False, None, 1796083200500)
    original = deepcopy(row)
    source = readback(row, step, legacy=variant == "legacy")
    assert row == original and row["write"]["outcome"] == "unknown" and not row["write"]["traffic"]
    assert source["write_state"] == "accepted" and source["status"] == "passed"
    assert source["findings"][0]["status"] == ("pending" if variant == "legacy" else "note")
    if variant == "error":
        assert source["findings"][1]["status"] == "pending"
    assert source["monitoring"]["feedback"]["status"] == (
        "partial" if variant == "partial" else "detected" if variant in ("error", "legacy") else "clear")


@pytest.mark.parametrize("fault", ["old", "repeat", "other-doc", "before", "missing-document", "frame", "other",
                                   "hidden", "conflict", "wrong-object", "wrong-action", "missing-expectation",
                                   "wrong-actual", "wrong-read", "changed-clock", "bad-ref", "lookup"])
def test_unbound_notice_cannot_be_dismissed(fault):
    row, step = sample()
    frame = row["signals"]["feedback"][0]
    event = frame["events"][0]
    native = row["native_readback"]
    if fault == "old":
        frame["baseline"] = [dict(event)]
    elif fault == "repeat":
        frame["events"].append(dict(event, node=2))
    elif fault == "other-doc":
        frame["document"]["timeOrigin"] += 1
    elif fault == "before":
        event["at_ms"] = 19
    elif fault == "missing-document":
        del native["notice_document"]
    elif fault == "frame":
        frame["frame"] = "child"
    elif fault == "other":
        event["receipt_origin"] = "other"
    elif fault == "hidden":
        frame["events"].append(dict(event, visible=False, wall_ms=1796083200950))
    elif fault == "conflict":
        native["receipt_conflict"] = {}
    elif fault == "wrong-object":
        native["object_id"] = "B"
    elif fault == "wrong-action":
        native["action_receipt_ref"] = "other"
    elif fault == "missing-expectation":
        step["result_checks"][0].pop("source")
    elif fault == "wrong-actual":
        native["results"][0]["actual"] = "Created"
    elif fault == "wrong-read":
        native["results"][0]["status"] = "mismatch"
    elif fault == "changed-clock":
        event["wall_ms"] = 1796083201001
    elif fault == "bad-ref":
        row["images"].append(dict(point="receipt", feedback_ref=dict(frame_index=0, event_index=1)))
    elif fault == "lookup":
        with pytest.raises(ValueError, match="READBACK"):
            readback(row, step, wrong=True)
        return
    assert readback(row, step)["findings"][0]["status"] == "pending"


@pytest.mark.parametrize("archive", ["old", "new", "stale", "tampered", "unsealed"])
def test_reopening_requires_a_full_projection_match(tmp_path, monkeypatch, archive):
    from ui_test_core import interactive_publish as publisher

    row, step = sample()
    def reconstruct(*args, legacy_readback=False):
        source = readback(row, step, legacy=legacy_readback)
        source["results"] = row["native_readback"]["results"]
        return dict(stage="midscene", cases=[dict(steps=[source])])

    monkeypatch.setattr(publisher, "_reconcile", reconstruct)
    args = tmp_path, {}, {}, "midscene", {}, {}
    if archive != "unsealed":
        sealed = reconstruct(legacy_readback=archive != "new")
        if archive == "stale":
            sealed["cases"][0]["steps"][0]["status"] = "failed"
        publisher.seal(tmp_path, sealed, create=True)
        if archive == "tampered":
            sealed["cases"][0]["steps"][0]["write_state"] = "unknown"
        (tmp_path / "observations.json").write_text(json.dumps(sealed), encoding="utf8")
    if archive in ("stale", "tampered"):
        with pytest.raises(ValueError, match="PROJECTION|SEALED"):
            publisher.verify_sealed(*args)
        return
    batch = publisher.reconcile(*args)
    if archive != "unsealed":
        publisher.verify_sealed(*args)
    assert batch["cases"][0]["steps"][0]["findings"][0]["status"] == (
        "pending" if archive == "old" else "note")


def with_previous(change="hidden"):
    row, step = sample()
    frame = row["signals"]["feedback"][0]
    event, = frame["events"]
    frame["baseline"] = [dict(node=2, text=event["text"], visible=True)]
    frame["events"].insert(0, dict(event, node=2, visible=False, text="", change=change, at_ms=15,
                                   wall_ms=1796083200400))
    row["findings"][0]["event_index"] = 1
    return row, step


@pytest.mark.parametrize("actual,comparison,text,valid", [
    ("新建成功！", "contains", "新建成功！", True),
    (" 新建成功。", "contains", " 新建成功。", True),
    ("新建成功！", "equal", "新建成功！", False),
    ("新建成功！", "contains", "新建成功", False),
    ("未新建成功", "contains", "未新建成功", False),
    ("新建成功，但已撤回", "contains", "新建成功，但已撤回", False),
    ("新建成功！！", "contains", "新建成功！！", False),
    ("更新成功！", "contains", "更新成功！", False),
])
def test_compare_by_plan_but_bind_event_to_complete_reading(actual, comparison, text, valid):
    from ui_test_core.interactive_projection import native_success_position
    row, step = sample()
    first = step["result_checks"][0]
    first.update(compare=comparison, expected="新建成功")
    for item in (row["checks"][1], row["native_readback"]["results"][0]):
        item.update(expected=first["expected"], actual=actual)
    row["signals"]["feedback"][0]["events"][0]["text"] = text
    assert native_success_position(row, step, "create") == ((0, 0) if valid else None)
    if valid:
        assert readback(row, step)["findings"][0]["status"] == "note"


@pytest.mark.parametrize("mode", ["hidden", "removed", "same-node", "wrong-node", "not-hidden", "uncertain",
                                  "missing-time", "missing-mark", "late", "same-time", "same-mark", "reshown",
                                  "other-frame", "other-action", "second-visible", "same-word", "wrong-document", "gap",
                                  "no-baseline", "ambiguous-copy"])
def test_old_notice_requires_unambiguous_retirement_before_action(mode):
    row, step = with_previous("removed" if mode == "removed" else "hidden")
    frame = row["signals"]["feedback"][0]
    old, new = frame["events"]
    if mode == "same-node":
        new["node"] = old["node"]
    elif mode == "wrong-node":
        old["node"] = 9
    elif mode == "not-hidden":
        old["visible"] = True
    elif mode == "uncertain":
        old["change"] = "changed"
    elif mode == "missing-time":
        del old["wall_ms"]
    elif mode == "missing-mark":
        del old["at_ms"]
    elif mode == "late":
        old.update(at_ms=25, wall_ms=1796083200800)
    elif mode == "same-time":
        old["wall_ms"] = 1796083200500
    elif mode == "same-mark":
        old["at_ms"] = 20
    elif mode == "reshown":
        frame["events"].insert(1, dict(new, node=2, at_ms=18, wall_ms=1796083200440))
    elif mode == "other-frame":
        row["signals"]["feedback"].append(dict(frame, frame="child", events=[old]))
        frame["baseline"] = []
    elif mode == "other-action":
        new["receipt_origin"] = "other"
    elif mode == "second-visible":
        frame["baseline"].append(dict(frame["baseline"][0], node=3))
    elif mode == "same-word":
        frame["events"].append(dict(new, text="Saved!", node=4))
    elif mode == "wrong-document":
        frame["document"]["timeOrigin"] += 1
    elif mode == "gap":
        frame["coverage"]["gap"] = "lost history"
    elif mode == "no-baseline":
        del frame["baseline"]
    elif mode == "ambiguous-copy":
        frame["baseline"].append(dict(node=4, text="Saved!", visible=True))
    source = readback(row, step)
    assert source["findings"][0]["status"] == ("note" if mode in ("hidden", "removed") else "pending")



def sealed_attempt(folder):
    """Synthetic SDK, action, lookup and capture-gap records for the real publisher."""
    from test_interactive_publish import emit
    from ui_test_core.interactive_native import check_plan

    row, step = with_previous()
    row["binding"]["page_ref"] = "main"
    identity = dict(case_id="C", branch_id="main", attempt_ref="try")
    step.update(step_id="commit", operation="aiTap", intent="Save", expected_result="Saved",
                required_for_next=["title"])
    step["actions"][0].update(kind="click", intent="Save")
    step["result_checks"][0].update(compare="contains")
    for item in (row["checks"][1], row["native_readback"]["results"][0]):
        item.update(actual="Saved!")
    frame = row["signals"]["feedback"][0]
    frame["baseline"][0]["text"] = frame["events"][1]["text"] = "Saved!"
    lookup = dict(step_id="lookup", operation="read", intent="Lookup", expected_result="A", actions=[],
                  checks=["title"], result_checks=[step["result_checks"][1]])
    case = dict(identity, case_version="v1", steps=[step, lookup], original_case=dict(
        version="1.3", source="synthetic.md", case_id="C", steps=[dict(s, action=s["intent"]) for s in (step, lookup)]))
    check_plan(case, "midscene")
    plan = dict(run_id="local", order=["commit", "lookup"], cases=[case])
    claim = dict(plan_sha256=emit(folder, "plan.json", plan)["sha256"], request_sha256="2"*64)
    keys = dict(claim, run_id="local", stage="midscene")
    scope = dict(writes=["save"], write_targets={"save": step["permission"]})
    emit(folder, "interactive-reservation.json", dict(keys, output=str(folder), scope=scope, required_steps={}))
    start = dict(keys, binding=row["binding"], started_at=row["signals"]["started_at"])
    stamp = emit(folder, "interactive-start.json", start)
    row.update(identity, **claim, started_at=start["started_at"], actual_result="Saved!")
    row["findings"][0].update(occurrence_id="local-1", impact="new message", recommendation="check")
    row["write"].update(actual="Await lookup")
    action = row["actions"][0]
    action.update(step_id="commit", intent="Save")
    proof = action["evidence"]
    proof.update(actor="midscene", tool="aiTap", basis="Save")
    sdk = dict(actor="midscene", tool="aiTap", run_id="local", step_id="commit", action_id="submit", sequence=1,
               sdk_version="1.17.7", started_at=proof["started_at"], ended_at=proof["ended_at"], returned=True,
               verified=True, execution_ref="1"*64, hit=dict(approved=True, x=2, y=3),
               locate=dict(task_ref="2"*64, status="finished", start_ms=1796083200000, end_ms=1796083200100),
               execution=dict(task_ref="3"*64, status="finished", start_ms=1796083200500, end_ms=1796083200600,
                              operation="Tap"))
    proof["receipt"] = dict(sdk, ref="write-A", sha256=emit(folder, "write-A", sdk)["sha256"])
    write = dict(run_id="local", id="save", action_id="submit", subject="A")
    emit(folder, "interactive-write-01.json", dict(write, at=proof["started_at"]))
    emit(folder, "interactive-result-01.json", dict(write, outcome="unknown", at=row["ended_at"]))

    def capture(record, point, at):
        return dict(identity, step_id=record["step_id"], run_id="local", stage="midscene", point=point,
                    object_ref="A", full_page=True, request_id=point, document_time_origin=42,
                    moment_ref="receipt:commit:submit" if point == "receipt" else point, missing_reason="gap",
                    requested_at=at, captured_at=at, onsite=dict(decision="missing", auxiliary=True, checked_origin=42,
                                                                reason="gap", at=at))

    def observe(record, feedback):
        record["signals"].update(termination="complete", technical=dict(
            signals=[], coverage=dict(script="page", network="status-only")))
        record["monitoring"] = dict(source="standard", required=False, kind="action" if record["actions"] else "read",
                                    feedback=feedback, technical=dict(events=0, status="clear", reason=""))

    row["images"] = [capture(row, "pre_submit", start["started_at"]), capture(row, "receipt", proof["ended_at"]),
                     capture(row, "final", row["ended_at"])]
    observe(row, dict(status="detected", events=2, reason=""))
    first = emit(folder, "interactive-01.json", row)
    query, facts = lookup_records(row, first)
    query.update(identity, stage="midscene", sequence=2, actual_result="A", images=[], findings=[])
    query["signals"] = dict(started_at=query["started_at"], ended_at=query["ended_at"], traffic=[], feedback=[
        dict(step_id="lookup", binding=row["binding"], events=[], actions=[dict(tool="observe", at_ms=2)],
             coverage=dict(started_ms=1, ended_ms=100))])
    query["checks"] = [dict(row["checks"][-1], at=query["ended_at"])]
    lookup_trace = [dict(tool=tool, result_id="title", started_at=facts["observed_at"], ended_at=query["ended_at"],
                         request_id=tool, task_ref="lookup-" + tool, execution_ref="query-" + tool)
                    for tool in ("aiQuery", "aiAssert")]
    lookup_trace[1].update(started_at=query["ended_at"], passed=True)
    query["native_readback"] = dict(verification_actor="midscene", object_id="A", action_receipt_ref=None,
                                     native_trace=lookup_trace, results=[dict(result_id="title", expected="A",
                                     status="passed", actual="A", verification_actor="midscene", wait="direct",
                                     assertion=lookup_trace[1])])
    observe(query, dict(status="clear", events=0, reason=""))
    query["images"].append(capture(query, "query", query["ended_at"]))
    query["reconciliation"]["evidence_ref"] = emit(folder, "interactive-readback-01.json", facts)
    last = emit(folder, "interactive-02.json", query)
    emit(folder, "interactive-end.json", dict(start, start_sha256=stamp["sha256"], records=[first, last],
                                               ended_at=query["ended_at"], stop=None))
    return folder, plan, {s["step_id"]: (case, s) for s in case["steps"]}, "midscene", claim, scope


@pytest.mark.parametrize("prior", [False, True])
def test_complete_attempt_reopens_original_notice_and_detects_changed_lookup(tmp_path, prior):
    from test_interactive_publish import emit, load
    from ui_test_core import interactive_publish as publisher

    args = sealed_attempt(tmp_path)
    current = publisher.reconcile(*args)
    assert current["cases"][0]["steps"][0]["findings"][0]["status"] == "note"
    assert current["summary"]["passed"] == 1
    batch = publisher._reconcile(*args, legacy_readback=True) if prior else current
    assert batch["summary"]["passed"] == int(not prior)
    publisher.seal(tmp_path, batch, create=True)
    emit(tmp_path, "observations.json", batch)
    assert publisher.reconcile(*args) == batch
    publisher.verify_sealed(*args)
    assert load(tmp_path / "interactive-01.json")["findings"][0]["status"] == "pending"
    facts = load(tmp_path / "interactive-readback-01.json")
    facts["queries"][0]["ids"] = ["43"]
    emit(tmp_path, "interactive-readback-01.json", facts)
    with pytest.raises(ValueError, match="READBACK"):
        publisher.verify_sealed(*args)
