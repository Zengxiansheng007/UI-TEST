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
    context = {k:row[k] for k in ("run_id", "binding", "request_sha256", "plan_sha256")}
    fields = dict(source="Local", type="Post", published="10", title="A")
    facts = dict(context, source_step_id="commit", prior_records=[source["source_record"]], id="save",
                 action_id="submit", operation_ref="write-A", object_id="42", readonly_steps=["lookup"],
                 observed_at="2026-12-01T00:00:16.000Z",
                 queries=[dict(step_id="lookup", title="A", complete=True, ids=["43" if wrong else "42"], rows=[fields])],
                 form=dict(fields, step_id="lookup", body_sha256="3"*64))
    name = "interactive-readback-01.json"
    stamp = state["files"][name] = hashlib.sha256(json.dumps(facts).encode()).hexdigest()
    closure = dict(evidence_ref=dict(file=name, sha256=stamp), object_id="42", subject="A", steps=["lookup"],
                   basis="durable_readback", id="save", prior_records=[source["source_record"]], actual="matched")
    query = dict(context, step_id="lookup", object_ref="A", stop=None, actions=[], write=None, reconciliation=closure,
                 checks=[dict(phase="after", actor="midscene", passed=True, actual="A", expected="A")],
                 started_at=row["ended_at"], ended_at="2026-12-01T00:00:17.000Z")
    reconcile_readback(query, {"actions": []}, {"source_record": {"file": "lookup"}}, scope, state, lambda _: facts)
    return source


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
