"""Exercise the daily publication surface with controlled observations only."""
import json
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ui-test/scripts"))
from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite


def sample(name, verdict="note", *, unknown=False):
    finding = dict(status=verdict, occurrence_id=f"E-{name}", source="消息区",
                   impact="送审出现红框", recommendation="核对业务影响", image_missing_reason="提示已消失")
    step = dict(step_id="confirm", status="unknown" if unknown else "passed", action_tool="click",
                action="送审", page_result=dict(status="unknown" if unknown else "passed"),
                actual_result="结果未知" if unknown else "送审成功", findings=[finding] if verdict else [])
    if unknown:
        step.update(write_result=dict(object_id="X", acceptance="unknown", sent="unknown", delivered="unknown"))
    progress = "interrupted" if unknown else "complete"
    passed = verdict in {None, "note"} and not unknown
    return dict(run_id="B1", case_id=name, branch_id="main", attempt_ref="1", steps=[step],
                status="observed" if passed else "blocked", dispatch_count=1,
                browser_binding=dict(pageId=1, targetId="controlled"), start_module="样本",
                attempt_progress=progress, progress=progress, final_passed=passed)


def deliver(root, cases):
    suite = selected_suite()
    folder = ProjectLayout(root).run_dir("explore-chrome", "B1")
    folder.mkdir(parents=True)
    batch = dict(stage="explore-chrome", run_id="B1", cases=cases)
    return suite.load_package("execution-report").deliver_observations(suite, batch, folder)


def test_daily_report_hands_pending_groups_to_review_before_any_answer(tmp_path):
    delivery = deliver(tmp_path, [sample("A", "failed"), sample("B", "pending"),
                                  sample("C", None, unknown=True), sample("D")])
    page = Path(delivery["report_html"])
    assert list(tmp_path.glob("report/*/*.html")) == [page]
    html = page.read_text("utf8")
    assert "执行完整 3 · 最终通过 1" in html
    assert "中断 1 · 未启动 0" in html and "待审 1 组，共 1 次" in html
    assert "已确认额外缺陷 0 · 写入未知 1" in html
    group = html.split('id="anomaly-review"')[1].split("</section>")[0]
    assert "消息区" in group and "送审出现红框" in group and "核对业务影响" in group
    assert "$review" in group and 'href="#case-2-step-1"' in group
    assert 'href="#case-1-step-1"' in html and 'href="#case-3-step-1"' in html
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    view = selected_suite().load_package("review").review_anomalies(page)
    assert summary["summary"] == view["summary"] and view["revision"] == 0
    assert "anomaly_review" not in json.loads(Path(delivery["stage_record"]).read_bytes())


def test_overlapping_issues_notes_required_gaps_and_attempts(tmp_path):
    failed = sample("A", "failed", unknown=True)
    retry = dict(sample("A", None), attempt_ref="2")
    note = sample("B")
    note["steps"][0]["technical"] = dict(coverage=dict(script="unavailable", network="status-only"),
                                         elapsed_ms=37, signals=[])
    empty = dict(sample("D", None), status="not_executed", browser_binding=None, steps=[], dispatch_count=0, reason="共享登录失效",
                 progress="not_started", attempt_progress="not_started", final_passed=False)
    result = deliver(tmp_path, [failed, retry, note, sample("C", "insufficient"), empty])
    html = Path(result["report_html"]).read_text("utf8")
    assert "4 条用例 · 4 次尝试 · 执行完整 3 · 最终通过 1" in html
    assert "中断 0 · 未启动 1" in html and "无待审组" in html and "$review" not in html
    region = html.split('id="anomaly-review"')[1].split("</section>")[0]
    for label, number in (("明确失败", 1), ("写入未知", 1), ("监测缺口", 3), ("必验证据不足", 4)):
        assert f'{label} · <a href="#case-{number}-step-1"' in region
    assert 'href="#case-2-step-1"' not in region
    assert "共享登录失效" in html


def test_verified_send_does_not_need_a_separate_acceptance_receipt(tmp_path):
    sent = sample("A", None)
    delivered = sample("B", None)
    unknown = sample("C", None, unknown=True)
    conflict = sample("D", None, unknown=True)
    for row, level in ((sent, "sent"), (delivered, "delivered"), (conflict, "sent")):
        write = dict(object_id=row["case_id"], level=level, acceptance="unknown", sent="unknown", delivered="unknown")
        write[level] = "verified"
        row["steps"][0]["write_result"] = write
    conflict["steps"][0]["write_result"]["acceptance"] = "conflict"
    result = deliver(tmp_path, [sent, delivered, unknown, conflict])
    summary = json.loads(Path(result["execution_summary"]).read_bytes())["summary"]
    assert summary["unknown_writes"] == 2 and summary["passed"] == 2
    region = Path(result["report_html"]).read_text("utf8").split('id="anomaly-review"')[1].split("</section>")[0]
    assert 'href="#case-1-step-1"' not in region and 'href="#case-2-step-1"' not in region
    assert 'href="#case-3-step-1"' in region and 'href="#case-4-step-1"' in region


def test_verified_layer_does_not_erase_explicit_or_required_unknowns(tmp_path):
    cases = [sample(k, None) for k in ("A", "B", "C", "D")]
    for case in cases:
        case["steps"][0].update(write_result=dict(object_id=case["case_id"], level="sent",
                                                sent="verified", acceptance="unknown", delivered="unknown"))
    cases[0]["steps"][0]["write_state"] = "write_outcome_unknown"
    cases[1]["steps"][0]["write_result"]["required"] = {"audience": "unknown"}
    cases[2]["steps"][0]["write_result"]["level"] = "delivered"
    cases[3]["steps"][0]["write_result"]["required"] = {"audience": "failed"}
    result = deliver(tmp_path, cases)
    summary = json.loads(Path(result["execution_summary"]).read_bytes())["summary"]
    assert summary["unknown_writes"] == 3 and summary["passed"] == 0


def test_resolved_case_does_not_present_the_original_review_prompt_as_current(tmp_path):
    prompt = "请复核该提示是否为额外缺陷"
    case = dict(sample("B", "pending"), reason=prompt)
    case["steps"][0]["findings"][0]["recommendation"] = prompt
    other = dict(sample("C", None, unknown=True), reason="保留失联停点")
    delivery = deliver(tmp_path, [case, other])
    report = Path(delivery["report_html"])
    source = Path(delivery["observations"])
    original = source.read_bytes()
    review = selected_suite().load_package("review")
    view = review.review_anomalies(source)
    assert prompt in report.read_text("utf8")
    for ref, decision, label in [("R1", "defect", "确认缺陷"), ("R2", "unrelated", "确认无关")]:
        reply = dict(run_id=view["run_id"], source_sha256=view["source_sha256"], revision=view["revision"],
                     reply_id=ref, group_id=view["original_groups"][0]["group_id"], displayed=["E-B"],
                     selected=["E-B"], decision=decision, revise=ref == "R2", basis="本次额外提示的答复")
        view = review.decide_anomalies(source, reply)
        html = report.read_text("utf8")
        heading = html.split('<section id="case-1">', 1)[1].split('<ol class="steps">', 1)[0]
        assert "当前复核 · " + label in heading and prompt not in heading
        assert "原始建议 · " + prompt in html and "保留失联停点" in html
        assert ("整例通过" in heading) == (decision == "unrelated")
        assert source.read_bytes() == original
