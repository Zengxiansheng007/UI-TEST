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
