"""Recheck raw readback facts independently of outcome labels, including a recomputed digest."""
import hashlib
import json

import pytest

from ui_test_core.interactive_projection import verify_readback_original


def sample(effect):
    edit = effect == "edit"
    fields = dict(type="Post", source="Local", published="10")
    expected = dict(**fields, query_steps=["lookup", "old"] if edit else ["old", "old"])
    if edit:
        expected.update(body_sha256="a"*64, form_step="detail")
    ids = ["lookup", "detail", "old"] if edit else ["old"]
    request = dict(steps=ids, title="Revised", expected=expected)
    source = dict(sequence=2, step_id="commit", write=dict(id="action", action_id="save", subject="Original",
                                                         pending_readback=request))
    pending = dict(source=source, operation_ref="tool.json", target=dict(effect=effect), refs=[{"file": "write"}])
    row = dict(run_id="local", binding={"pageId": 1}, request_sha256="b"*64, plan_sha256="c"*64)
    facts = dict(row, source_step_id="commit", action_id="save", operation_ref="tool.json",
                 id="action", object_id="42", readonly_steps=ids, prior_records=pending["refs"],
                 observed_at="2026-12-20T10:00:01.000Z")
    row.update(started_at="2026-12-20T10:00:00.000Z", ended_at="2026-12-20T10:00:02.000Z")
    old = dict(step_id="old", title="Original", ids=[], rows=[], complete=True)
    current = dict(step_id="lookup" if edit else "old", title="Revised", complete=True,
                   ids=["42"] if edit else [], rows=[dict(title="Revised", **fields)] if edit else [])
    if effect == "delete":
        request["object_id"] = "42"
        source.update(signals=dict(traffic=[], started_at="2026-12-20T09:59:58.950Z",
                                   ended_at="2026-12-20T09:59:59.500Z"), ended_at="2026-12-20T09:59:59.999Z")
        expected["deletion"] = dict(operation_ref="tool.json", object_id="42", title="Revised", message="删除成功",
                                    submit_ms=1797760799000, notice_ms=1797760799300, network="unattributed",
                                    peers=[dict(title=name, ids=[], rows=[]) for name in ("Original", "Revised")])
    facts["queries"] = [current, old] if edit else [old, current]
    if edit:
        facts["form"] = dict(step_id="detail", title="Revised", body_sha256="a"*64, source="Local", type="Post")
    return pending, row, facts


def replay(pending, row, facts):
    raw = json.dumps(facts).encode()
    stamp = hashlib.sha256(raw).hexdigest()
    name = "interactive-readback-02.json"
    closure = dict(object_id="42", evidence_ref=dict(file=name, sha256=stamp))
    verify_readback_original(pending, row, closure, lambda _: json.loads(raw), {name: stamp})


@pytest.mark.parametrize("effect", ["edit", "delete"])
def test_readback_replay(effect):
    replay(*sample(effect))


@pytest.mark.parametrize("effect, fault", [
    ("edit", "form"), ("edit", "no-form"), ("edit", "stale"), ("edit", "wrong-step"),
    ("delete", "still-present"), ("delete", "missing-query"), ("delete", "different-run"),
    ("delete", "partial"), ("delete", "late"), ("edit", "different-page")])
def test_unproven_edit_or_delete_is_not_accepted(effect, fault):
    pending, row, facts = sample(effect)
    if fault == "form":
        facts["form"]["body_sha256"] = "b"*64
    if fault == "no-form":
        del facts["form"]
    if fault == "wrong-step":
        facts["form"]["step_id"] = "old"
    if fault == "stale":
        facts["queries"][0]["rows"][0]["published"] = "09"
    if fault == "still-present":
        facts["queries"][-1].update(ids=["42"], rows=[{"title": "Revised"}])
    if fault == "missing-query":
        facts["queries"].pop()
    if fault == "partial":
        facts["queries"][0]["complete"] = False
    if fault == "different-run":
        facts["run_id"] = "previous"
    if fault == "different-page":
        facts["binding"] = {"pageId": 2}
    if fault == "late":
        facts["observed_at"] = "2026-12-20T10:00:03.000Z"
    with pytest.raises(ValueError, match="READBACK|TIME"):
        replay(pending, row, facts)

CONTRARY = ["删除已回滚", "删除失败", "删除不成功", "无权限删除", "本次删除已撤销", "未授权删除", "拒绝本次删除", "删除操作被拒绝"]


@pytest.mark.parametrize("variant", ["ok", "no-notice", "other-click", "stale", "changed-peer", "target",
                                     "missing-notice", "unrelated", "other-message", "window-end", "late", *CONTRARY])
def test_deletion_replay_keeps_the_witness_and_other_records(variant):
    pending, row, facts = sample("delete")
    source = pending["source"]
    source["actions"] = [dict(id="save", write="action", disposition="dispatched", dispatched=True,
                             evidence=dict(started_at="2026-12-20T09:59:59.000Z", receipt=dict(ref="tool.json")))]
    request = source["write"]["pending_readback"]
    request["object_id"] = "42"
    peer = dict(title="Original", type="Post", source="Local", published="10", region="Site")
    peers = [dict(title="Original", ids=["41"], rows=[peer]), dict(title="Revised", ids=[], rows=[])]
    facts["queries"][0].update(ids=["41"], rows=[dict(peer)])
    witness = dict(operation_ref="tool.json", object_id="42", title="Revised", message="删除成功",
                   submit_ms=1797760799000, notice_ms=1797760799300, peers=peers, network="unattributed")
    request["expected"]["deletion"] = witness
    if variant == "no-notice":
        witness["message"] = "dialog closed"
    if variant == "other-click":
        witness["operation_ref"] = "other"
    if variant == "stale":
        witness["notice_ms"] = witness["submit_ms"] - 1
    if variant == "changed-peer":
        facts["queries"][0]["rows"][0]["source"] = "Different"
    if variant == "target":
        peers[0]["ids"] = facts["queries"][0]["ids"] = ["42"]
    if variant in ("window-end", "late"):
        witness["notice_ms"] = 1797760799500 + (variant == "late")
    if variant in CONTRARY or variant in ("unrelated", "other-message"):
        origin = "other" if variant == "unrelated" else "action"
        message = {"unrelated": "删除失败", "other-message": "无权限查看统计"}.get(variant, variant)
        source["signals"]["feedback"] = [dict(events=[dict(receipt_origin="action", text="删除成功"),
                                                       dict(receipt_origin=origin, text=message)])]
    if variant == "missing-notice":
        del request["expected"]["deletion"]
        facts["queries"][0].update(ids=[], rows=[])
    if variant in ("ok", "unrelated", "other-message", "window-end"):
        replay(pending, row, facts)
    else:
        with pytest.raises(ValueError, match="READBACK"):
            replay(pending, row, facts)

@pytest.mark.parametrize("network", ["no-request", "unattributed", "missing", "accepted", "mixed", "rejected"])
def test_delete_business_and_receipt_are_independent(network):
    from ui_test_core.interactive_projection import reconcile_readback
    pending, row, facts = sample("delete")
    source = pending["source"]
    pending.update(matched=False)
    pending["target"]["object"] = "obj"
    source.update(object_ref="Original", write_state="unknown", write_result={"acceptance": "unknown"},
                  decision_reason="initial", findings=[])
    source["write"].update(outcome="unknown", traffic=[])
    source["write"]["pending_readback"]["expected"]["deletion"]["network"] = (
        "accepted" if network == "accepted" else "unattributed")
    event = dict(write="action", receipt_state=network, transport="finished", http_status=200,
                 started_at="2026-12-20T09:59:59.030Z")
    if network in ("rejected", "accepted"):
        event["accepted"] = network == "accepted"
    if network == "unattributed":
        event["write"] = None
    if network == "mixed":
        event.update(receipt_state="accepted", accepted=True)
        source["signals"]["traffic"].append(dict(event, write=None, receipt_state="unattributed"))
    if network != "no-request":
        source["signals"]["traffic"].append(event)
        if event["write"]:
            source["write"]["traffic"].append(event)
    raw = json.dumps(facts).encode()
    name = "interactive-readback-02.json"
    stamp = hashlib.sha256(raw).hexdigest()
    row.update(write=None, step_id="old", object_ref="Original", stop=None, actions=[],
               checks=[dict(phase="after", passed=True, expected="Revised", actual="Revised")],
               reconciliation=dict(steps=["old"], basis="durable_readback", id="action", actual="gone",
                                   prior_records=pending["refs"], subject="Original", object_id="42",
                                   evidence_ref=dict(file=name, sha256=stamp)))
    state = dict(readback=pending, files={name: stamp}, subjects={"obj": "Original"})
    def apply():
        reconcile_readback(row, {"actions": []}, {"source_record": {"file": "last"}}, {}, state,
                           lambda _: json.loads(raw))
    if network in ("mixed", "rejected"):
        with pytest.raises(ValueError, match="READBACK"):
            apply()
        return
    apply()
    assert source["status"] == "passed" and source["write"]["outcome"] == "unknown"
    assert source["write_result"]["acceptance"] == ("accepted" if network == "accepted" else "unknown")
    assert source["write_state"] == "deleted" and "业务删除成功" in source["decision_reason"]
    assert "readback" not in state


def test_review_accepts_only_the_reconciled_business_deletion():
    from ui_test_core.suite import selected_suite
    decisions = selected_suite().load_package("review").decisions
    step = dict(write_state="deleted", write_result=dict(acceptance="unknown", object_id="Original"),
                write=dict(id="remove", subject="Original", outcome="unknown", pending_readback=dict(
                    object_id="42", steps=["lookup"], expected=dict(deletion=dict(object_id="42", network="unattributed")))),
                reconciliation=dict(id="remove", object_id="42", subject="Original", basis="durable_readback",
                                    steps=["lookup"], evidence_ref={"file": "a", "sha256": "a"*64}))
    assert not decisions.write_outcome_unknown(step)
    for change in (dict(subject="Other"), dict(object_id="41"), dict(id="save"), dict(steps=[]), dict(evidence_ref=None)):
        assert decisions.write_outcome_unknown(dict(step, reconciliation=dict(step["reconciliation"], **change)))
    assert decisions.write_outcome_unknown(dict(step, reconciliation=None))
    assert decisions.write_outcome_unknown(dict(step, write_result={"acceptance": "conflict"}))


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("fault", ["ok", "page", "receipt", "actor", "filter", "missing", "failed", "clock", "ids", "no-notice", "wrong-receipt", "old-notice", "pre-delete-query"])
def test_native_lookup_rechecks_query_and_actor(actor, fault):
    pending, row, facts = sample("delete")
    pending["source"].update(verification_actor=actor, action_receipt_ref="tool.json",
                            checks=[dict(phase="after", actor=actor, actual="删除成功", passed=True,
                                         at="2026-12-20T09:59:59.400Z")])
    actions = []
    for i, query in enumerate(facts["queries"]):
        ref = "search-" + str(i)
        actions.append(dict(dispatched=True, evidence=dict(receipt=dict(ref=ref), started_at=row["started_at"])))
        query["lookup"] = dict(actor=actor, result="success", completed_at=facts["observed_at"], operation_ref=ref,
                               filters=dict(title=query["title"], published=["", ""], source="", effective=["", ""]),
                               total=0, page_size=10, pages=[dict(number=1, ids=[])])
    pending["reads"] = {"old":dict(row, actions=actions, native_readback=dict(verification_actor=actor),
                                 checks=[dict(phase="after", at=row["ended_at"])])}
    lookup = facts["queries"][0]["lookup"]
    if fault == "ok":
        return replay(pending, row, facts)
    if fault == "page":
        lookup["pages"] = []
    elif fault == "receipt":
        lookup["operation_ref"] = "tool.json"
    elif fault == "actor":
        lookup["actor"] = "playwright"
    elif fault == "filter":
        lookup["filters"]["source"] = "Other"
    elif fault == "missing":
        del facts["queries"][0]["lookup"]
    elif fault == "failed":
        lookup["result"] = "failed"
    elif fault == "no-notice":
        pending["source"]["checks"][0]["actual"] = "已关闭"
    elif fault == "wrong-receipt":
        pending["source"]["action_receipt_ref"] = "other"
    elif fault == "old-notice":
        pending["source"]["checks"].append(dict(phase="before", actual="删除成功"))
    elif fault == "pre-delete-query":
        # 保留重查记录内的先后关系，但实际查询早于本次删除。
        pending["reads"]["old"]["started_at"] = actions[0]["evidence"]["started_at"] = "2026-12-20T09:59:58.990Z"
        lookup["completed_at"] = "2026-12-20T09:59:59.050Z"
    elif fault == "clock":
        lookup["completed_at"] = "2026-12-20T09:59:59.000Z"
    else:
        lookup["pages"][0]["ids"] = ["42"]
    with pytest.raises(ValueError, match="READBACK"):
        replay(pending, row, facts)


@pytest.mark.parametrize("fault,valid", [
    ("before-notice", False), ("different-clock", False), ("at-notice", True), ("hidden", False),
    ("replaced", False), ("same-ms", False), ("after", True), ("no-signal", True),
    ("no-signal-late-notice", False), ("different-frame", False)])
def test_deletion_readback_cannot_use_a_later_notice_for_an_earlier_frame(fault, valid):
    source, _, apply = native_deletion("midscene", "no-request")
    events = source["signals"]["feedback"][0]["events"]
    at = "299" if fault in ("before-notice", "no-signal-late-notice") else "300" if fault == "at-notice" else "350"
    frame = dict(observed_at=f"2026-12-20T09:59:59.{at}Z", image_sha256="1"*64)
    source["native_trace"] = [
        dict(tool=tool, receipt_frame=dict(frame), started_at="2026-12-20T09:59:59.360Z",
             ended_at="2026-12-20T09:59:59.360Z") for tool in ("aiQuery", "aiAssert")]
    if fault == "different-frame":
        source["native_trace"][1]["receipt_frame"]["observed_at"] = "2026-12-20T09:59:59.351Z"
    if fault.startswith("no-signal"):
        events.clear()
        source["findings"].clear()
    if fault == "different-clock":
        events[0]["wall_ms"] += 1
    if fault in ("hidden", "replaced", "same-ms", "after"):
        events.append(dict(events[0], visible=fault == "replaced", text="其他", at_ms=400,
                           wall_ms=1797760799350 + {"same-ms": 0, "after": 1}.get(fault, -1)))
    apply()
    assert source["write_state"] == ("deleted" if valid else "unknown")


def native_deletion(actor, network, *, document=True):
    from ui_test_core.interactive_projection import reconcile_readback

    pending, row, facts = sample("delete")
    pending.update(matched=False)
    pending["target"]["object"] = "obj"
    source = pending["source"]
    deletion = source["write"]["pending_readback"]["expected"]["deletion"]
    source.update(object_ref="Original", write_state="unknown", write_result={"acceptance": "unknown"},
                  verification_actor=actor, action_receipt_ref="tool.json", decision_reason="initial",
                  checks=[dict(phase="after", actor=actor, kind="native", actual="删除成功", passed=True,
                               at="2026-12-20T09:59:59.400Z")],
                  findings=[dict(source="网页提示", frame_index=0, frame_event_index=0, status="pending")],
                  monitoring=dict(feedback=dict(status="detected", events=1)))
    source["write"].update(outcome="unknown", traffic=[])
    signal = dict(node=1, visible=True, receipt_origin="unbound", in_dialog=False, channel=0, text="删除成功",
                  wall_ms=deletion["notice_ms"], at_ms=350)
    if document:
        pending["feedback_document"] = dict(frame_index=0, timeOrigin=123)
    source["signals"]["feedback"] = [dict(frame=None, document=dict(timeOrigin=123), binding=row["binding"],
                                         step_id=source["step_id"], channels=[dict(kind="success")], actions=[dict(at_ms=40)],
                                         events=[signal])]
    if network != "no-request":
        event = dict(write="action" if network != "unattributed" else None, receipt_state=network,
                     transport="finished", http_status=200, started_at="2026-12-20T09:59:59.030Z")
        if network == "accepted":
            deletion["network"] = "accepted"
            event["accepted"] = True
        source["signals"]["traffic"].append(event)
        if event["write"]:
            source["write"]["traffic"].append(event)

    row.update(write=None, step_id="old", object_ref="Original", stop=None, actions=[],
               native_readback=dict(verification_actor=actor),
               checks=[dict(phase="after", actor=actor, passed=True, at=row["ended_at"],
                            expected="Revised", actual="Revised")])
    for index, query in enumerate(facts["queries"]):
        ref = f"lookup-{index}"
        row["actions"].append(dict(disposition="dispatched", dispatched=True,
                                   evidence=dict(receipt=dict(ref=ref), started_at=row["started_at"])))
        query["lookup"] = dict(actor=actor, result="success", completed_at=facts["observed_at"], operation_ref=ref,
                               filters=dict(title=query["title"], published=["", ""], source="", effective=["", ""]),
                               total=0, page_size=10, pages=[dict(number=1, ids=[])])
    name = "interactive-readback-02.json"
    stamp = hashlib.sha256(json.dumps(facts).encode()).hexdigest()
    row["reconciliation"] = dict(steps=["old"], basis="durable_readback", id="action", actual="gone",
                                 prior_records=pending["refs"], subject="Original", object_id="42",
                                 evidence_ref=dict(file=name, sha256=stamp))
    state = dict(readback=pending, files={name: stamp}, subjects={"obj": "Original"})

    def apply():
        reconcile_readback(row, {"actions": []}, {"source_record": {"file": "last"}}, {}, state, lambda _: facts)

    return source, row, apply


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("timeout", [True, False, 1])
@pytest.mark.parametrize("status", [None, 200, 409])
def test_only_explicit_transport_timeout_can_clear_a_failed_match(actor, timeout, status):
    source, _, apply = native_deletion(actor, "missing")
    event, = source["signals"]["traffic"]
    event.update(transport="failed", http_status=status, transport_timeout=timeout)
    if timeout is not True or status == 409:
        with pytest.raises(ValueError, match="READBACK"):
            apply()
        return
    apply()
    assert source["write_state"] == "deleted" and source["write_result"]["acceptance"] == "unknown"


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("code", [None, 200, 409])
def test_matched_timeout_is_not_a_deletion_refusal(actor, code):
    source, _, apply = native_deletion(actor, "missing")
    event, = source["signals"]["traffic"]
    event.update(transport="pending", http_status=code)
    if code == 409:
        with pytest.raises(ValueError, match="READBACK"):
            apply()
        return
    apply()
    assert source["write_state"] == "deleted"
    assert source["write_result"]["acceptance"] == source["write"]["outcome"] == "unknown"


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("fault", ["pending", "late", "other", "write", "wrong-index", "rejected", "conflict",
                                   "wrong-step", "wrong-route", "wrong-target", "legacy", "refused", "timeout", "failure"])
def test_only_planned_lookup_can_cross_pending_delete(actor, fault):
    from ui_test_core.interactive_projection import late_responses

    source, row, _ = native_deletion(actor, "missing")
    event, = source["signals"]["traffic"]
    event.update(index=1, transport="pending", http_status=None)
    if fault == "legacy":
        source["verification_actor"] = "playwright"
    if fault == "wrong-route":
        row["native_readback"]["verification_actor"] = "other"
    if fault == "wrong-target":
        row["object_ref"] = "Other"
    if fault == "wrong-step":
        row["step_id"] = "later"
    if fault == "write":
        row["actions"][0]["write"] = "save"
    ref = ("other" if fault == "other" else "commit", 2 if fault == "wrong-index" else 1)
    state = dict(readback=dict(source=source, target=dict(effect="delete"), refs=[{}]),
                 pending_traffic={ref: event}, traffic_end=source["signals"]["ended_at"])
    row.update(signals=dict(traffic=[], late_responses=[], ended_at=row["ended_at"]), findings=[])
    if fault in ("late", "rejected", "conflict", "refused"):
        row["signals"]["late_responses"].append(dict(source_step_id="commit", request_index=1,
            response_at=row["started_at"], ended_at=row["ended_at"], transport="finished",
            http_status=409 if fault == "refused" else 200, receipt_state="missing" if fault == "late" else fault))
        row["findings"].append(dict(source="迟到响应", source_step_id="commit", request_index=1, status="note"))
    if fault in ("timeout", "failure"):
        row["signals"]["late_responses"].append(dict(source_step_id="commit", request_index=1, ended_at=row["ended_at"],
            transport="failed", http_status=None, transport_timeout=fault == "timeout"))
        row["findings"].append(dict(source="迟到响应", source_step_id="commit", request_index=1, status="note"))
    if fault in ("late", "pending", "timeout"):
        late_responses(row, state)
    else:
        with pytest.raises(ValueError, match="LATE_RESPONSE"):
            late_responses(row, state)


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("transport,status", [("pending", None), ("failed", None), ("cancelled", None),
                                               ("finished", 503)])
def test_unattributed_transport_does_not_decide_native_deletion(actor, transport, status):
    source, _, apply = native_deletion(actor, "unattributed")
    event, = source["signals"]["traffic"]
    event.update(transport=transport, http_status=status)
    original = event.copy()
    apply()
    assert source["status"] == "passed" and source["write_state"] == "deleted"
    assert source["write_result"]["acceptance"] == source["write"]["outcome"] == "unknown"
    assert source["signals"]["traffic"] == [original] and not source["write"]["traffic"]


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("fault", ["duplicate", "early", "late", "invalid", "accepted", "negative", "other",
                                   "matched", "rejected", "conflict", "claimed", "refusal", "wrong-id", "stale"])
def test_unattributed_candidate_cannot_override_delete_guards(actor, fault):
    source, row, apply = native_deletion(actor, "unattributed")
    traffic = source["signals"]["traffic"]
    event, = traffic
    event["http_status"] = 503
    if fault == "duplicate":
        traffic.append(event.copy())
    elif fault in ("early", "late"):
        event["started_at"] = "2026-12-20T09:59:58.990Z" if fault == "early" else "2026-12-20T09:59:59.501Z"
    elif fault == "invalid":
        event["transport"] = "invalid"
    elif fault in ("accepted", "negative"):
        event["accepted"] = fault == "accepted"
    elif fault == "other":
        event["write"] = "other"
    elif fault in ("matched", "rejected", "conflict"):
        event.update(write="action", receipt_state="missing" if fault == "matched" else fault)
        source["write"]["traffic"].append(event)
    elif fault == "claimed":
        source["write"]["pending_readback"]["expected"]["deletion"]["network"] = "accepted"
    elif fault == "refusal":
        source["signals"]["feedback"][0]["events"].append(dict(receipt_origin="action", text="删除被拒绝"))
    elif fault == "wrong-id":
        row["reconciliation"]["object_id"] = "other"
    elif fault == "stale":
        source["checks"].append(dict(phase="before", actual="删除成功"))
    with pytest.raises(ValueError, match="READBACK"):
        apply()
    assert source["write"]["outcome"] == source["write_state"] == "unknown"


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("network", ["no-request", "missing", "accepted", "unattributed"])
def test_deletion_notice_is_classified_only_after_verified_queries(actor, network):
    source, _, apply = native_deletion(actor, network)
    apply()
    assert source["write_state"] == "deleted" and source["write"]["outcome"] == "unknown"
    assert source["write_result"]["acceptance"] == ("accepted" if network == "accepted" else "unknown")
    assert source["findings"][0]["status"] == "note"
    assert source["monitoring"]["feedback"] == dict(status="clear", events=1)


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("fault", ["old", "old-only", "wrong-time", "early", "other", "duplicate",
                                   "wrong-subject", "preexisting", "incomplete", "wrong-id", "partial",
                                   "pending", "failed"])
def test_deletion_preserves_unrelated_or_unverified_findings(actor, fault):
    source, row, apply = native_deletion(actor, "missing")
    frame = source["signals"]["feedback"][0]
    event = frame["events"][0]
    finding = source["findings"][0]
    feedback = source["monitoring"]["feedback"]
    if fault in ("old", "old-only"):
        frame["baseline"] = [dict(event)]
        if fault == "old-only":
            frame["events"].clear()
            source["findings"].clear()
    if fault == "wrong-subject":
        source["object_id"] = "Other subject"
    if fault == "preexisting":
        frame["events"].insert(0, dict(event, at_ms=10, wall_ms=event["wall_ms"]-340))
        finding["frame_event_index"] = 1
    if fault == "early":
        event["at_ms"] = frame["actions"][0]["at_ms"]
    if fault == "wrong-time":
        event["wall_ms"] -= 500
    if fault == "other":
        event["receipt_origin"] = "other"
    if fault == "partial":
        feedback["status"] = "partial"
    if fault in ("duplicate", "pending", "failed"):
        red = fault != "duplicate"
        frame["channels"].append(dict(kind="error"))
        frame["events"].append(dict(event, node=2, channel=int(red), text="同步异常" if red else "删除成功"))
        source["findings"].append(dict(finding, frame_event_index=1, status=fault if red else "pending"))
        feedback["events"] = 2
    if fault in ("incomplete", "wrong-id"):
        if fault == "incomplete":
            row.update(stop="E_INTERACTIVE_STOP", reconciliation=None)
            apply()
        else:
            row["reconciliation"]["object_id"] = "43"
            with pytest.raises(ValueError, match="READBACK"):
                apply()
        assert source["write_state"] == "unknown"
        assert finding["status"] == "pending"
        return
    apply()
    if fault in ("old", "old-only", "wrong-time", "early", "other", "duplicate", "wrong-subject", "preexisting"):
        assert source["write_state"] == source["status"] == source["write_result"]["acceptance"] == "unknown"
        assert "reconciliation" not in source
        assert all(item["status"] == "pending" for item in source["findings"])
        return
    assert source["write_state"] == "deleted"
    if fault in ("pending", "failed"):
        assert [item["status"] for item in source["findings"]] == ["note", fault]
        assert source["status"] == ("failed" if fault == "failed" else "passed")
    elif fault == "partial":
        assert finding["status"] == "note"
    assert source["monitoring"]["feedback"]["status"] == ("partial" if fault == "partial" else "detected")


@pytest.mark.parametrize("actor", ["codex", "midscene"])
def test_only_the_new_notice_proves_deletion(actor):
    source, _, apply = native_deletion(actor, "missing")
    frame = source["signals"]["feedback"][0]
    event = frame["events"][0]
    frame["baseline"] = [dict(event)]
    frame["events"].append(dict(event, node=2))
    source["findings"].append(dict(source["findings"][0], frame_event_index=1))
    apply()
    assert source["write_state"] == "deleted"
    assert [item["status"] for item in source["findings"]] == ["pending", "note"]


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("case", ["notification", "toast", "message", "unbound", "no-monitor", "legacy",
                                  "old-cross-frame", "wrong-page", "other-document", "old-no-document",
                                  "legacy-child", "legacy-unproven", "wrong-step", "error", "dialog", "old-status"])
def test_delete_notice_needs_ownership_not_component_style(actor, case):
    source, row, apply = native_deletion(actor, "missing", document=not case.startswith("legacy"))
    frames = source["signals"]["feedback"]
    main = frames[0]
    event = main["events"][0]
    if case in ("notification", "toast", "message", "error", "dialog", "old-status", "unbound"):
        main["channels"][0]["kind"] = "notification" if case in ("dialog", "old-status", "unbound") else case
        event.update(receipt_origin="unbound" if case == "unbound" else "action", in_dialog=case == "dialog")
    if case == "no-monitor":
        frames.clear()
        source["findings"].clear()
        source["monitoring"]["feedback"].update(status="missing", events=None)
    if case == "old-cross-frame":
        frames.append(dict(main, frame=dict(title="frame", timeOrigin=124), document=dict(timeOrigin=124)))
        main.update(baseline=[dict(event)], events=[])
        source["findings"][0]["frame_index"] = 1
    if case == "old-status":
        main["baseline"] = [dict(event)]
    if case == "wrong-page":
        main["binding"] = dict(pageId=9)
    if case == "wrong-step":
        main["step_id"] = "other"
    if case == "other-document":
        main["document"]["timeOrigin"] += 5
    if case == "old-no-document":
        del main["document"]
    if case in ("legacy", "legacy-child"):
        source["images"] = [dict(point=p, document_time_origin=123) for p in ("pre_submit", "final")]
    if case == "legacy-child":
        main["frame"] = dict(title="frame", timeOrigin=123)
    apply()
    proven = case in ("notification", "toast", "message", "unbound", "no-monitor", "legacy")
    assert source["write_state"] == ("deleted" if proven else "unknown")
    assert source["write_result"]["acceptance"] == "unknown"
    if case != "no-monitor":
        assert source["findings"][0]["status"] == ("note" if proven else "pending")
    if not proven:
        assert source["status"] == "unknown" and "reconciliation" not in source


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("timing", ["tail", "next"])
@pytest.mark.parametrize("response", ["rejected", "conflict", "missing", "timeout", "body-timeout", "non-2xx"])
def test_only_a_bound_late_contradiction_retracts_the_original_deletion(actor, timing, response):
    from ui_test_core.interactive_projection import attribute_late, late_responses

    source, row, apply = native_deletion(actor, "missing")
    source["monitoring"]["technical"] = dict(status="clear")
    event, = source["write"]["traffic"]
    event.update(index=1, transport="pending", http_status=None)
    ref = ("commit", 1)
    state = dict(readback=dict(source=source, target=dict(effect="delete"), refs=[{}]),
                 pending_traffic={ref: event}, traffic_end=row["ended_at"])
    stamp = "2026-12-20T10:00:03.000Z"
    late = dict(source_step_id="commit", request_index=1, http_status=200, transport="finished",
                response_at=stamp, ended_at=stamp, receipt_state=response)
    if response == "timeout":
        late = dict(source_step_id="commit", request_index=1, http_status=None, transport="failed",
                    ended_at=stamp, transport_timeout=True)
    if response == "body-timeout":
        late.update(transport="failed", transport_timeout=True, receipt_state="missing")
    if response == "non-2xx":
        late.update(http_status=409, receipt_state="missing")
    blocked = response in ("rejected", "conflict", "non-2xx")
    row.update(signals=dict(started_at=row["started_at"], ended_at=row["ended_at"], technical={}, traffic=[]),
               findings=[])
    indexed = {"commit": source, "old": row}
    tail = None
    if timing == "tail":
        tail = dict(late_responses=[late], ended_at=stamp)
        pending = late_responses(row, state, tail=tail)
        assert pending is blocked
        apply()
    else:
        apply()
        state.pop("readback")
        observed = dict(step_id="next", actions=[], stop="E_INTERACTIVE_LATE_RESPONSE", findings=[
            dict(source="迟到响应", source_step_id="commit", request_index=1, status="pending", impact="late")],
            signals=dict(started_at=stamp, ended_at=stamp, technical={}, traffic=[], late_responses=[late]))
        late_responses(observed, state)
        indexed["next"] = observed
    spec = dict(case_id="c", packet_id="p", branch_id="b", attempt_ref="a")
    attribute_late(indexed, {key:(spec,{}) for key in indexed}, "local", **({"tail":tail} if tail else {}))
    assert source["status"] == ("unknown" if blocked else "passed")
    assert source["write_state"] == ("unknown" if blocked else "deleted")
    assert source["write_result"]["acceptance"] == "unknown"
    assert source["write"]["outcome"] == "unknown" and event["transport"] == "pending"
    assert source["reconciliation"]["object_id"] == "42"
    assert len([f for f in source["findings"] if f["source"] == "迟到自然响应"]) == 1
    assert row["signals"].get("late_responses") is None


@pytest.mark.parametrize("actor", ["codex", "midscene"])
@pytest.mark.parametrize("fault", [None, "wrong-route", "actor", "write", "target", "plan", "receipt", "reuse",
                                   "unknown", "no-stop", "reconciliation", "read", "other-request"])
def test_stopped_native_lookup_uses_its_actual_dispatch_without_claiming_verification(actor, fault):
    from ui_test_core.interactive_projection import late_responses

    source, row, _ = native_deletion(actor, "missing")
    event, = source["write"]["traffic"]
    event.update(index=1, transport="pending", http_status=None)
    state = dict(readback=dict(source=source, target=dict(effect="delete"), refs=[{}]),
                 pending_traffic={("commit", 2 if fault == "other-request" else 1):event},
                 traffic_end=source["signals"]["ended_at"])
    row.pop("native_readback")
    if fault != "reconciliation":
        row.pop("reconciliation")
    row.update(stop=None if fault == "no-stop" else "E_INTERACTIVE_NATIVE_READ",
               stage="midscene" if (actor == "midscene") != (fault == "wrong-route") else "explore-chrome",
               findings=[], signals=dict(traffic=[], ended_at=row["ended_at"]))
    if fault != "read":
        row["checks"] = []
    for action in row["actions"]:
        action["evidence"]["actor"] = "midscene" if actor == "midscene" else "chrome-devtools-mcp"
    entry = row["actions"][0]
    if fault == "actor":
        entry["evidence"]["actor"] = "playwright"
    if fault == "receipt":
        entry["evidence"].pop("receipt")
    if fault == "reuse":
        entry["evidence"]["receipt"]["ref"] = source["action_receipt_ref"]
    if fault == "unknown":
        entry["disposition"] = "unknown"
    if fault == "write":
        entry["write"] = "remove"
    if fault == "target":
        row["object_ref"] = "wrong"
    if fault == "plan":
        row["step_id"] = "later"
    if fault:
        with pytest.raises(ValueError, match="LATE_RESPONSE"):
            late_responses(row, state)
    else:
        late_responses(row, state)
        assert source["write_state"] == source["write_result"]["acceptance"] == "unknown"
        assert "native_readback" not in row and "reconciliation" not in source


@pytest.mark.parametrize("change", ["valid", "page", "host", "owner", "old", "frame", "shape", "actor"])
def test_deletion_replay_checks_chrome_snapshot_identity(change):
    from ui_test_core.interactive_projection import current_deletion_notice
    pending, row, _ = sample("delete")
    source = pending["source"]
    deletion = source["write"]["pending_readback"]["expected"]["deletion"]
    trace = dict(native_version=2, tool="take_snapshot", pageId=1, before_ref="before", execution_ref="new",
                 action_receipt_ref="tool.json", host=dict(source="chrome-devtools-mcp", version="test"),
                 snapshot_sha256="a"*64)
    source.update(object_ref="Original", verification_actor="codex", action_receipt_ref="tool.json", native_trace=trace)
    if change == "page":
        trace["pageId"] = 2
    if change == "host":
        trace["host"]["source"] = "other"
    if change == "owner":
        trace["action_receipt_ref"] = "other"
    if change == "old":
        trace["execution_ref"] = "before"
    if change == "frame":
        trace["receipt_frame"] = {}
    if change == "shape":
        source["native_trace"] = []
    if change == "actor":
        source["verification_actor"] = "midscene"
    assert current_deletion_notice(pending, deletion, row["binding"]) == (change == "valid", None)
