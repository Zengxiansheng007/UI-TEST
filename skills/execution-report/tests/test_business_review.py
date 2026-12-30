"""Only the sealed, same-version opinion opens the execution verdicts."""
import json
from pathlib import Path

import pytest

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite


def publish(tmp_path, stage="midscene", **facts):
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    (tmp_path / 'source').mkdir()
    folder = ProjectLayout(tmp_path / "source").reserve_run(stage, "r")
    stamp = "2026-12-13T10:00:00Z"
    step = dict(step_id="s1", action="查阅对象 X", expected_result="X 已发送", status="passed",
                actual_result="原判说明", reason="对话材料", operation="read",
                page_result=dict(actual="X 已受理", status="passed", explanation="先验结论"),
                interface_result=dict(status="passed", http_status=202, accepted=True),
                timing=dict(started_at=stamp), findings=[])
    step.update(facts)
    case = dict(case_id="C", branch_id="main", attempt_ref="1", run_id="r", status="observed",
                start_module="综合", steps=[step], reason="另一位意见")
    if stage == "explore-chrome":
        case.update(browser_binding=dict(pageId=1, targetId="sample"), dispatch_count=1)
        step.update(action_tool="take_snapshot", action_receipt_ref="m1")
    result = engine.deliver_observations(suite, dict(stage=stage, run_id="r", cases=[case],
                                         started_at=stamp, ended_at=stamp), folder)
    return engine, result


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_first_delivery_keeps_judgements_out_of_the_blind_packet(tmp_path, stage):
    engine, delivery = publish(tmp_path, stage)
    assert "业务判定未请求" in Path(delivery["report_html"]).read_text("utf8")
    ref = engine.prepare_business_review(delivery, tmp_path / "audit")
    path = Path(ref["blind"])
    assert list(path.parent.iterdir()) == [path]
    text = path.read_text("utf8")
    for forbidden in ("原判说明", "对话材料", "先验结论", "另一位意见", "passed", "observed", "report.html", '"status"'):
        assert forbidden not in text
    data = json.loads(text)
    step, = data["steps"]
    assert step["anchor"] == "case-1-step-1"
    assert step["readback"] == "X 已受理" and step["expected_result"] == "X 已发送"
    assert step["response"] == {"http_status": 202, "accepted": True}
    assert step["started_at"] == "2026-12-13T10:00:00Z"
    assert data["cases"][0]["attempt_ref"] == "1"
    assert ref["version"] == delivery["review_version"] == data["version"]


def opinion(version, *, seal=None):
    # Contract stand-in only. No independent judgement is claimed by this test.
    answer = dict(version=version, cases=[], steps=[])
    for key, anchor in [("cases", "case-1"), ("steps", "case-1-step-1")]:
        row = dict(anchor=anchor, basis="对象 X 只显示受理")
        if seal:
            row.update(difference="missing_evidence" if key == "cases" else "false_pass")
        else:
            row.update(verdict="insufficient", evidence=["case-1-step-1/readback"])
        answer[key].append(row)
    if seal:
        answer["seal"] = seal
    return answer


def test_release_requires_complete_independent_same_version_and_attempt(tmp_path):
    engine, delivery = publish(tmp_path)
    out = tmp_path / "audit"
    ref = engine.prepare_business_review(delivery, out)
    version = ref["version"]
    first = opinion(version)
    with pytest.raises(ValueError, match="E_BUSINESS_REVIEW"):
        engine.complete_business_review(delivery, out, opinion(version, seal="x"), reviewer="probe")
    for bad in (dict(first, cases=[]), dict(first, steps=[]), dict(first, version="old"),
                dict(first, steps=[dict(first["steps"][0], evidence=["case-2-step-1/readback"])])):
        with pytest.raises(ValueError, match="E_BUSINESS_REVIEW"):
            engine.seal_business_review(delivery, out, bad, reviewer="probe")
    assert not (out / "compare.json").exists()
    release = engine.seal_business_review(delivery, out, first, reviewer="probe")
    data = json.loads(Path(release["compare"]).read_bytes())
    assert data["original"][1] == {"anchor":"case-1-step-1", "status":"passed"}
    assert data["initial"] == first
    second = opinion(version, seal=release["seal"])
    for bad, name in ((dict(second, seal="wrong"), "probe"), (second, "other"),
                      (dict(second, cases=[]), "probe"), (dict(second, steps=[]), "probe")):
        with pytest.raises(ValueError, match="E_BUSINESS_REVIEW"):
            engine.complete_business_review(delivery, out, bad, reviewer=name)
    result = engine.complete_business_review(delivery, out, second, reviewer="probe")
    assert result["coverage"] == {"cases": 1, "steps": 1}
    assert result["comparison"] == second
    assert result["initial"] == first and result["state"] == "issues"
    assert result["original"] == data["original"]
    assert not any(p.name == "compare.json" for p in Path(ref["blind"]).parent.iterdir())
    assert engine.complete_business_review(delivery, out, second, reviewer="probe") == result
    with pytest.raises(ValueError, match="E_BUSINESS_REVIEW"):
        engine.seal_business_review(delivery, out, dict(first, cases=[]), reviewer="probe")


def test_status_refresh_keeps_version_but_changed_evidence_does_not(tmp_path):
    engine, delivery = publish(tmp_path)
    out = tmp_path / "audit"
    version = engine.prepare_business_review(delivery, out)["version"]
    first = opinion(version)
    report = Path(delivery["report_html"])
    original = report.read_bytes()
    badge = "业务判定未请求".encode()
    assert badge in original
    report.write_bytes(original.replace(badge, "业务判定已收到".encode()))
    release = engine.seal_business_review(delivery, out, first, reviewer="reader")
    answer = opinion(version, seal=release["seal"])
    assert engine.complete_business_review(delivery, out, answer, reviewer="reader")["version"] == version
    for key, old, new in [("observations", "X 已受理", "X 已送达"), ("observations", '"attempt_ref": "1"',
                          '"attempt_ref": "2"'), ("report_html", "查阅对象", "核验对象")]:
        path = Path(delivery[key])
        raw = path.read_bytes()
        assert old.encode() in raw
        path.write_bytes(raw.replace(old.encode(), new.encode()))
        with pytest.raises(ValueError, match="E_BUSINESS_REVIEW"):
            engine.complete_business_review(delivery, out, answer, reviewer="reader")
        path.write_bytes(raw)
    for path in (out / "sealed.json", out / "compare.json", out / "input/facts.json"):
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        with pytest.raises(ValueError, match="E_BUSINESS_REVIEW"):
            engine.complete_business_review(delivery, out, answer, reviewer="reader")
        path.write_bytes(raw)


def test_original_picture_and_renamed_blind_copy_are_both_checked(tmp_path):
    import base64
    import hashlib
    engine = selected_suite().load_package("execution-report")
    folder = tmp_path / "source"
    folder.mkdir()
    source = folder / "failed-assertion.png"
    source.write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="))
    image = dict(path=str(source), sha256=hashlib.sha256(source.read_bytes()).hexdigest(), point="failure",
                 caption="错误结论", source_ref="failed-assertion.png")
    step = dict(step_id="s", action="核实", expected_result="原始预期", images=[image], status="failed",
                page_result=dict(actual="事实"))
    cases = [dict(case_id="A", branch_id="main", attempt_ref="1", status="failed", steps=[step])]
    delivery = engine.publish_stage_report("midscene", "run", cases, folder)
    out = tmp_path / "audit"
    ref = engine.prepare_business_review(delivery, out)
    text = Path(ref["blind"]).read_text("utf8")
    assert "failure" not in text and "错误结论" not in text and "failed" not in text
    blind = out / "input/0001.png"
    assert source.read_bytes() == blind.read_bytes()
    for path in (blind, source):
        raw = path.read_bytes()
        path.write_bytes(b"damaged")
        with pytest.raises(ValueError, match="E_BUSINESS_REVIEW"):
            engine.seal_business_review(delivery, out, opinion(ref["version"]), reviewer="test")
        assert not (out / "compare.json").exists()
        path.write_bytes(raw)


def test_blind_verdict_cannot_cite_a_different_attempt_or_omit_missing_evidence(tmp_path):
    engine = selected_suite().load_package("execution-report")
    out = tmp_path / "audit"
    rows = [dict(case_id="A", branch_id="main", attempt_ref=str(i), status="observed", steps=[
            dict(step_id="s", action="只读", expected_result="已送达", status="passed")]) for i in (1, 2)]
    delivery = engine.publish_stage_report("midscene", "r", rows, tmp_path / "source")
    ref = engine.prepare_business_review(delivery, out)
    first = dict(version=ref["version"], cases=[], steps=[])
    for i in (1, 2):
        for key, anchor in [("cases", f"case-{i}"), ("steps", f"case-{i}-step-1")]:
            first[key].append(dict(anchor=anchor, verdict="passed", basis="无原件",
                                   evidence=[f"case-{i}-step-1/expected_result"]))
    with pytest.raises(ValueError, match="E_BUSINESS_REVIEW_EVIDENCE"):
        engine.seal_business_review(delivery, out, first, reviewer="test")
    for row in first["cases"] + first["steps"]:
        row.update(verdict="insufficient")
    first["steps"][0]["evidence"] = first["steps"][1]["evidence"]
    with pytest.raises(ValueError, match="E_BUSINESS_REVIEW_EVIDENCE"):
        engine.seal_business_review(delivery, out, first, reviewer="test")
    assert not (out / "compare.json").exists()


def test_same_object_facts_keep_actual_timeline_without_exposing_event_assessment(tmp_path):
    from test_timeline import linked
    engine = selected_suite().load_package("execution-report")
    batch = linked()
    step = batch["cases"][0]["steps"][1]
    step.update(expected_result="T-02 待审核", before_readback=dict(actual="T-02 新建", status="passed"),
                write_result=dict(object_id="T-02", acceptance="accepted", sent="unknown", delivered="unknown"),
                interface_result=dict(matches=1, field="accepted", actual=True, response_object="T-02",
                                      http_status=200, reason="不可透出", method="POST",
                                      events=[dict(start_ms=3, response_ms=5, end_ms=6, transport="finished",
                                                   http_status=200, accepted=True, explanation="不可透出")]))
    original = tmp_path / "run/observations.json"
    original.parent.mkdir()
    original.write_text(json.dumps(batch), encoding="utf8")
    delivery = engine.rebuild(original, None, tmp_path / "out")
    ref = engine.prepare_business_review(delivery, tmp_path / "audit")
    raw = Path(ref["blind"]).read_text("utf8")
    assert "不可透出" not in raw and "passed" not in raw
    steps = json.loads(raw)["steps"]
    assert [row["step_id"] for row in steps] == ["C01", "A09", "B01", "B03", "A10"]
    assert steps[1]["object_id"] == "T-02" and steps[1]["before_readback"] == "T-02 新建"
    assert steps[1]["response"]["events"][0]["response_ms"] == 5
    original.write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="E_BUSINESS_REVIEW_SOURCE"):
        engine.prepare_business_review(delivery, tmp_path / "new")


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_standard_delivery_retains_typed_control_and_expect_reads_without_diagnostics(tmp_path, stage):
    expect = dict(key="visible", actual=True, status="passed", binding=dict(url="位置提示", timeOrigin=123))
    first = dict(readback=dict(expect, actual=False, status="failed"), reason="断言解释")
    actual = dict(label="数量", selector="#raw-path", value="", extra="原判注释")
    engine, delivery = publish(tmp_path, stage, page_result={"status": "not-required"},
                               control_result=dict(actual=actual, status="failed", reason="断言解释"),
                               first_attempt=first, readback=expect, timing={},
                               interval=dict(started_at="t0", ended_at="t1", termination="complete"),
                               expected_result='{"selector":"#raw-path","visible":true}')
    packet = engine.prepare_business_review(delivery, tmp_path / "blind")
    text = Path(packet["blind"]).read_text("utf8")
    row, = json.loads(text)["steps"]
    assert row["control_readback"] == {"label": "数量", "value": ""}
    assert row["expect_readback"] == {"key": "visible", "actual": True}
    assert (row["started_at"], row["ended_at"]) == ("t0", "t1")
    assert row["initial_readback"] == {"key": "visible", "actual": False}
    assert row["expected_result"] == {"visible": True}
    assert not any(x in text for x in ("#raw-path", "位置提示", "断言解释", "原判注释", "passed", "failed"))
    for key in ("expect_readback", "control_readback"):
        reply = opinion(packet["version"])
        for item in reply["cases"] + reply["steps"]:
            item.update(evidence=["case-1-step-1/" + key], verdict="passed")
        if key == "expect_readback":
            engine.seal_business_review(delivery, tmp_path / "blind", reply, reviewer="test")
        else:
            engine.prepare_business_review(delivery, tmp_path / "another")
            engine.seal_business_review(delivery, tmp_path / "another", reply, reviewer="test")


def test_null_control_is_a_gap_and_failed_locator_text_is_not_page_evidence(tmp_path):
    engine, delivery = publish(tmp_path, page_result={}, interface_result={},
                               control_result=dict(actual=dict(value=None, selector="#q")),
                               readback=dict(status="blocked", actual="Final read unavailable"))
    ref = engine.prepare_business_review(delivery, tmp_path / "audit")
    raw = Path(ref["blind"]).read_text("utf8")
    row, = json.loads(raw)["steps"]
    assert row["control_readback"] == {"value": None}
    assert "Final read unavailable" not in raw and "expect_readback" not in row
    reply = opinion(ref["version"])
    for item in reply["cases"] + reply["steps"]:
        item.update(evidence=["case-1-step-1/control_readback"], verdict="passed")
    with pytest.raises(ValueError, match="E_BUSINESS_REVIEW_EVIDENCE"):
        engine.seal_business_review(delivery, tmp_path / "audit", reply, reviewer="test")


@pytest.mark.parametrize("status,final,verdict", [
    ("passed", True, "failed"), ("failed", False, "passed"), ("observed", None, "failed")])
def test_disagreement_cannot_be_discarded_by_a_second_round_agree(tmp_path, status, final, verdict):
    engine = selected_suite().load_package("execution-report")
    step = dict(step_id="s", action="读值", expected_result="已送达", status=status,
                page_result=dict(actual="待处理"))
    case = dict(case_id="A", attempt_ref="1", status="observed", steps=[step])
    if final is not None:
        case["final_passed"] = final
    delivery = engine.publish_stage_report("midscene", "r", [case], tmp_path / "source")
    out = tmp_path / "audit"
    version = engine.prepare_business_review(delivery, out)["version"]
    first = opinion(version)
    for item in first["steps"] + first["cases"]:
        item["verdict"] = verdict
    seal = engine.seal_business_review(delivery, out, first, reviewer="test")["seal"]
    second = opinion(version, seal=seal)
    for item in second["steps"] + second["cases"]:
        item["difference"] = "agree"
    if final is None:
        result = engine.complete_business_review(delivery, out, second, reviewer="test")
        assert not result["issues"]
    else:
        for disputed in ("steps", "cases"):
            peer = "steps" if disputed == "cases" else "cases"
            second[peer][0]["difference"] = "other"
            with pytest.raises(ValueError, match="E_BUSINESS_REVIEW_CONTRADICTION"):
                engine.complete_business_review(delivery, out, second, reviewer="test")
            second[peer][0]["difference"] = "agree"
            assert not (out / "business.json").exists()


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_blind_interactive_facts_preserve_nested_technical_evidence_only(tmp_path, stage):
    event = dict(visible=True, text="短暂提示", change="added", at_ms=9, channel=0, node=4, status="failed")
    frame = dict(events=[event, dict(event, text="hidden", visible=False)], channels=[dict(kind="error")])
    traffic = [dict(index=1, method="POST", http_status=202, accepted=True, status="passed", raw="excluded")]
    engine, delivery = publish(tmp_path, stage, interface_result=None,
                               write_result=dict(object_id="X", acceptance="accepted", sent="unknown", delivered="unknown"),
                               write=dict(traffic=traffic, outcome="accepted", actual="prior opinion"),
                               signals=dict(feedback=[frame], technical=dict(signals=[dict(channels=["pageerror"],
                                            offsets_ms=[8], linked=False, status="failed")]),
                                            late_responses=[dict(source_step_id="prior", request_index=1,
                                                                 http_status=409, status="failed")]))
    path = Path(engine.prepare_business_review(delivery, tmp_path / "blind")["blind"])
    text = path.read_text("utf8")
    fact, = json.loads(text)["steps"]
    assert fact["visible_feedback"] == [dict(text="短暂提示", change="added", at_ms=9, node=4, kind="error", frame_index=0)]
    assert fact["response"]["events"] == [dict(index=1, method="POST", http_status=202, accepted=True)]
    assert fact["late_responses"] == [dict(source_step_id="prior", request_index=1, http_status=409)]
    assert fact["technical_signals"] == [dict(channels=["pageerror"], offsets_ms=[8])]
    assert all(s not in text for s in ('"status"', "prior opinion", "passed", "failed", "hidden", "excluded", "outcome"))


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_blind_material_can_trace_late_reads_and_writes_without_payloads(tmp_path, stage):
    engine = selected_suite().load_package("execution-report")
    read = dict(index=2, method="GET", transport="pending", http_status=None, started_at="start",
                url="private-url", body="private-body")
    write = dict(index=3, method="POST", transport="pending", write="private-label")
    first_write = dict(write, index=1)
    traffic = [first_write, read, write, dict(read, index=4)]
    source = dict(step_id="from", action="观察", status="passed", signals=dict(traffic=traffic),
                  write=dict(traffic=[first_write, write], actual="private-summary"))
    response = dict(source_step_id="from", request_index=2, http_status=200, response_at="received",
                    transport="pending", raw="private-body")
    final = dict(source_step_id="from", request_index=2, http_status=200, ended_at="end", transport="failed")
    case = dict(case_id="Case", attempt_ref="one", status="observed", steps=[source,
        dict(step_id="next", action="读值", status="passed", signals=dict(late_responses=[
            response, dict(response, request_index=3)])),
        dict(step_id="last", action="核对", status="passed", signals=dict(late_responses=[final]))])
    delivery = engine.publish_stage_report(stage, "r", [case], tmp_path / "source")
    path = Path(engine.prepare_business_review(delivery, tmp_path / "blind")["blind"])
    raw = path.read_text("utf8")
    first, second, last = json.loads(raw)["steps"]
    assert first["response"]["events"] == [
        dict(index=1, method="POST", transport="pending"),
        dict(index=2, method="GET", transport="pending", started_at="start"),
        dict(index=3, method="POST", transport="pending")]
    assert second["late_responses"][0]["response_at"] == "received"
    assert last["late_responses"] == [final]
    assert "private-" not in raw


def test_non_dispatch_of_followup_navigation_keeps_original_write_event(tmp_path):
    traffic = [dict(index=1, method="POST", http_status=202, accepted=True)]
    later = dict(dispatch_outcome="not-dispatched", actor="chrome-devtools-mcp",
                 action_receipt_ref="navigation.json", dispatched=False)
    engine, delivery = publish(tmp_path, interface_result=None, subactions=[later], write_state="unknown",
                               write=dict(traffic=traffic, outcome="unknown"))
    fact, = json.loads(Path(engine.prepare_business_review(delivery, tmp_path / "blind")["blind"]).read_bytes())["steps"]
    assert fact["response"]["events"] == traffic
    assert "tool_dispatch" not in fact and "unattributed_requests" not in fact


@pytest.mark.parametrize("picture", [
    dict(point="before", full_page=True),
    dict(point="pre_submit", full_page=True),
    dict(point="locator", full_page=False),
    dict(point="ordinary", support="context", full_page=True),
    dict(point="after", full_page=False),
    dict(point="final", full_page=True),
])
def test_result_requires_more_than_context_pictures(tmp_path, picture):
    import base64
    import hashlib

    engine = selected_suite().load_package("execution-report")
    folder = tmp_path / "source"
    folder.mkdir()
    source = folder / "context.png"
    source.write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="))
    image = dict(path=str(source), sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                 source_ref=source.name, **picture)
    step = dict(step_id="s", action="保存", expected_result="显示保存后的对象",
                status="passed", images=[image])
    cases = [dict(case_id="A", branch_id="main", attempt_ref="1", status="passed", steps=[step])]
    delivery = engine.publish_stage_report("midscene", "run", cases, folder)
    out = tmp_path / "audit"
    ref = engine.prepare_business_review(delivery, out)
    facts = json.loads(Path(ref["blind"]).read_bytes())
    first = opinion(ref["version"])
    for key in ("images", facts["steps"][0]["images"][0]["file"]):
        for row in first["cases"] + first["steps"]:
            row.update(verdict="passed", evidence=["case-1-step-1/" + key])
        if picture["point"] != "final":
            with pytest.raises(ValueError, match="E_BUSINESS_REVIEW_EVIDENCE"):
                engine.business_review.validate_opinion(facts, first)
            for row in first["cases"] + first["steps"]:
                row.update(verdict="insufficient")
        engine.business_review.validate_opinion(facts, first)
