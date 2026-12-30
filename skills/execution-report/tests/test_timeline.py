"""Verify step identity and order through the standard report reader."""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ui-test/scripts"))
from ui_test_core.suite import selected_suite


def linked():
    cases, timeline = [], []
    for cid, steps in (("A", ["C01", "A09", "A10"]), ("B", ["B01", "B03"])):
        cases.append(dict(case_id=cid, branch_id="main", attempt_ref="1", run_id="run",
                          status="observed", steps=[dict(step_id=s, status="passed", action=s, actual_result="已读") for s in steps],
                          linked_call=dict(index=0, role="caller" if cid == "A" else "callee")))
    caller, callee = [dict(case_id=c["case_id"], branch_id="main", attempt_ref="1") for c in cases]
    for n, (i, j) in enumerate([(0, 0), (0, 1), (1, 0), (1, 1), (0, 2)], 1):
        step = cases[i]["steps"][j]
        step["sequence"] = n
        timeline.append(dict(**[caller, callee][i], step_id=step["step_id"], sequence=n))
    call = dict(caller=caller, callee=callee, source_step="A09", resume_step="A10", timeline=timeline,
                call=dict(source_sequence=2, authorized=True, actual=dict(object="T-02", state="待审核")),
                returned=dict(source_sequence=4, authorized=True, actual=dict(object="T-02", state="已审核")))
    return dict(stage="explore-chrome", run_id="run", cases=cases, timeline=timeline, linked_calls=[call])


def rebuild(root, batch):
    original = root / "run/observations.json"
    original.parent.mkdir(parents=True)
    original.write_text(json.dumps(batch), encoding="utf8")
    result = selected_suite().load_package("execution-report").rebuild(original, None, root / "out")
    return Path(result["report_html"]).read_text("utf8")


def test_one_copy_in_recorded_order_with_cross_case_anchors(tmp_path):
    html = rebuild(tmp_path, linked())
    assert re.findall('id="(case-.-step-.)"', html) == [
        "case-1-step-1", "case-1-step-2", "case-2-step-1", "case-2-step-2", "case-1-step-3"]
    assert re.findall('data-sequence="(.*?)"', html) == list("12345")
    assert 'id="case-filter"' in html
    relation = html.split('class="linked-call">')[1].split("</p>")[0]
    assert "T-02" in relation and "A09" in relation and "B03" in relation and "A10" in relation
    assert "未核实自动覆盖" in html


def test_rebuild_separates_historical_findings_stops_and_execution_status(tmp_path):
    batch = linked()
    batch.pop("timeline")
    batch.pop("linked_calls")
    case = batch["cases"][0]
    case["steps"][2].update(status="unknown", write_result=dict(acceptance="unknown", object_id="T-02",
                            sent="unknown", delivered="unknown"), findings=[
                                dict(occurrence_id="e1", status="pending", impact="状态不明", recommendation="需复核")])
    case.update(stopped_before="A12", reason="未见最终状态")
    html = rebuild(tmp_path, batch)
    summary = html.split('id="acceptance"')[1].split("</section>")[0]
    assert "历史原件" in summary and "待查证" in summary and "写入未知" in summary
    assert 'href="#case-1-step-3"' in summary and "自动检出" not in summary
    assert "停止于 A12 之前" in html.split('id="agent"')[1]
    assert "业务判定未请求" in summary


def test_conflicting_and_duplicate_indices_never_reorder_other_attempts(tmp_path):
    import pytest
    for i, fields in enumerate([{"attempt_ref": "other"}, {"step_id": "A09"}, {"sequence": True}]):
        batch = linked()
        batch["timeline"][0].update(fields)
        with pytest.raises(ValueError, match="E_STAGE_TIMELINE"):
            rebuild(tmp_path / str(i), batch)


def test_filter_by_case_includes_retries_and_retains_original_issue_target(tmp_path):
    batch = linked()
    batch.pop("timeline")
    batch.pop("linked_calls")
    for c in batch["cases"]:
        c.pop("linked_call")
    batch["cases"].append(dict(batch["cases"][0], attempt_ref="2", steps=[
        dict(step_id="C01", action="检查", actual_result="失败现场", status="failed")]))
    html = rebuild(tmp_path, batch)
    assert '<option value="case-1 case-3">A / main · 全部尝试</option>' in html
    assert 'href="#case-3-step-1">A / main / 2 / C01</a>' in html


def test_conflicting_return_point_is_not_a_valid_review_link(tmp_path):
    import pytest
    batch = linked()
    batch["linked_calls"][0]["returned"]["source_sequence"] = 3
    with pytest.raises(ValueError, match="E_STAGE_LINKED_CALL"):
        rebuild(tmp_path, batch)


def test_later_refusal_shows_original_verdict_and_actual_observation_window(tmp_path):
    engine = selected_suite().load_package("execution-report")
    missing = dict(status="clear", events=0, reason="")
    findings = [dict(source="迟到自然响应", impact="HTTP 200 · 拒绝", status="pending", occurrence_id="late",
                     recommendation="核实当前前提", source_step_id="A09", observed_step_id="B01",
                     source_packet_id="P-A", observed_packet_id="P-B")]
    source = dict(step_id="A09", status="passed", actual_result="已受理", action="创建送审", disposition="stop",
                  findings=findings, monitoring=dict(source="standard", feedback=missing,
                                                     technical=dict(status="detected", events=0, reason="")))
    later = dict(step_id="B01", status="blocked", action="准备审核", monitoring=dict(
        source="standard", feedback=missing, technical=dict(status="clear", events=1, reason="")),
        technical=dict(coverage=dict(script="page", network="status-only"), signals=[], elapsed_ms=12,
                       late_responses=[dict(source_step_id="A09", http_status=200, accepted=False)]))
    cases = [dict(case_id=k, branch_id="main", attempt_ref="1", run_id="r", steps=[s], status="blocked")
             for k, s in (("A", source), ("B", later))]
    result = engine.publish_stage_report("explore-chrome", "r", cases, tmp_path)
    html = Path(result["report_html"]).read_text("utf8")
    first = html.split('id="case-1-step-1"')[1].split("</li>")[0]
    second = html.split('id="case-2-step-1"')[1].split("</li>")[0]
    assert "步骤原判 · passed" in first and "已受理" in first
    assert "本步观察窗口 0 条" in first and "P-B / B01" in first and "HTTP 200 · 拒绝" in first
    assert "已停止后续依赖写入" in first and "本步观察窗口 1 条" in second
    assert "迟到响应 1 条" in second and "本步观察窗口 1 条" not in first


def test_linked_sdk_receipts_remain_read_only_in_report():
    from importlib import import_module

    owner = selected_suite().load_package("execution-report")
    facts = import_module(owner.__name__ + ".stage_report").chrome_facts
    batch = linked()
    batch["stage"] = "midscene"
    review = batch["cases"][1]["steps"][0]
    review["subactions"] = [dict(target="approve", action_actor="midscene-substitute",
                                 action_tool="aiTap", action_receipt_ref="tap-first", dispatch_outcome="returned"),
                            dict(target="confirm", action_actor="midscene-substitute",
                                 action_tool="aiTap", action_receipt_ref="tap-second", dispatch_outcome="unconfirmed")]
    channel = dict(status="partial", events=0, reason="interrupted")
    review.update(monitoring=dict(source="standard", feedback=channel, technical=channel))
    before = json.dumps(review)
    details = str(list(facts(review)))
    assert "tap-first" in details and "tap-second" in details and "unconfirmed" in details
    assert json.dumps(review) == before
    review["monitoring"]["source"] = "conflict"
    assert "tap-first" not in str(list(facts(review)))


def test_post_action_guard_preserves_unknown_and_requires_the_same_binding():
    from importlib import import_module

    owner = selected_suite().load_package("execution-report")
    facts = import_module(owner.__name__ + ".stage_report").chrome_facts
    channel = dict(status="partial", events=0, reason="cancelled")
    binding = dict(page_ref="p", timeOrigin=10)
    step = dict(step_id="B02", operation="aiTap", status="unknown", verification_actor="none",
                readback=dict(binding=binding), monitoring=dict(source="standard", feedback=channel, technical=channel),
                guard_after=dict(binding=binding, verification_actor="playwright", actual=dict(object="T-02", state="已审核")))
    details = dict(facts(step))
    assert details["事后只读对账"] == "Playwright · T-02 · 已审核 · 原动作结果未知，禁止重提"
    assert step["verification_actor"] == "none" and step["status"] == "unknown"
    step["guard_after"]["binding"] = dict(page_ref="different", timeOrigin=10)
    assert "事后只读对账" not in dict(facts(step))


def test_monitoring_without_clock_values_never_renders_a_fictitious_interval():
    from importlib import import_module

    owner = selected_suite().load_package("execution-report")
    facts = import_module(owner.__name__ + ".stage_report").chrome_facts
    coverage = dict(started_ms=None, ended_ms=None, termination="complete", gap="unavailable")
    feedback = dict(binding=dict(page_ref="p"), frame=None, document=dict(timeOrigin=7),
                    actions=[], baseline=[], events=[], coverage=coverage, expectation="no-error")
    step = dict(step_id="Q", status="passed", feedback=feedback)
    details = dict(facts(step))
    assert "时段未记录" in details["网页提示观察"] and "None" not in details["网页提示观察"]
    coverage.update(started_ms=0, ended_ms=None)
    assert "0 ms" in dict(facts(step))["网页提示观察"] and "结束时间未记录" in dict(facts(step))["网页提示观察"]
    coverage.update(started_ms=0, ended_ms=125, gap=None)
    assert "0 至 125 ms" in dict(facts(step))["网页提示观察"]
