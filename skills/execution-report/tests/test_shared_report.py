"""Follow daily module links from the approved business cases to their original stage."""
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import unquote

import pytest

from scripts.ui_test_core.artifact_layout import ProjectLayout
from scripts.ui_test_core.stage_events import stage_started
from scripts.ui_test_core.suite import selected_suite


def follow(path):
    text = path.read_text("utf8")
    assert "2 条用例" not in text
    href, = re.findall(r'<a href="([^"]+)"', text)
    return (path.parent / unquote(href)).resolve()


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("first_status,reverse", [("failed", False), ("observed", True)])
def test_approved_order_controls_primary_and_secondary_entries(tmp_path, stage, first_status, reverse):
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    stamp = "2026-12-12T00:00:00Z"
    run = "dispatch-A"
    rows = [dict(case_id="C", branch_id=branch, attempt_ref="1", run_id=run,
                 start_module=module, status=status, steps=[dict(step_id="s1", action="公共登录", status="passed")],
                 reason="合成样本")
            for branch, module, status in [("A", "消息 管理#", first_status), ("B", "公告管理", "observed")]]
    if stage == "explore-chrome":
        for row in rows:
            row.update(browser_binding=dict(pageId=1, targetId="synthetic-login"), dispatch_count=1)
            row["steps"][0].update(action_tool="take_snapshot", action_receipt_ref="snapshot-" + row["branch_id"])
    stage_started(tmp_path, stage, run, stamp, rows)
    folder = ProjectLayout(tmp_path).run_dir(stage, run)
    batch = dict(stage=stage, run_id=run, started_at=stamp, ended_at=stamp,
                 cases=rows[::-1] if reverse else rows)
    delivery = engine.deliver_observations(suite, batch, folder)
    report = Path(delivery["report_html"])
    assert report.parent == tmp_path / "report/消息 管理#"
    entry, = (tmp_path / "report/公告管理").glob("*.html")
    assert follow(entry) == report
    html = report.read_text("utf8")
    assert all(value in html for value in ("2 条用例", "C / A", "C / B", first_status, run))
    record = json.loads((folder / "stage.json").read_bytes())
    assert record["report_owner"]["entry_refs"] == [entry.relative_to(tmp_path).as_posix()]
    with sqlite3.connect(tmp_path / "runs.sqlite3") as db:
        assert db.execute("select stage_id, report_ref from stages").fetchall() == [
            (run, report.relative_to(tmp_path).as_posix())]


@pytest.mark.parametrize("confirmed", ["消息管理", "公告管理"])
def test_other_module_follows_pending_switch_and_retry(tmp_path, confirmed):
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    folder = ProjectLayout(tmp_path).reserve_run("midscene", "pending")
    stamp = "2026-12-12T00:00:00Z"
    rows = [dict(case_id=case, branch_id="main", attempt_ref="1", run_id="pending",
                 status="blocked", steps=[], reason="无法登录") for case in ("A", "B")]
    (tmp_path / "report-owner.json").write_text(json.dumps(dict(cases=[
        dict(case_id="A", branch_id="other", start_module="无关模块"),
        dict(case_id="B", branch_id="main", start_module="公告管理")])))
    batch = dict(stage="midscene", run_id="pending", started_at=stamp, ended_at=stamp, cases=rows)
    pending = Path(engine.deliver_observations(suite, batch, folder)["report_html"])
    assert pending.parent.name == "待归类"
    entry, = (tmp_path / "report/公告管理").glob("*.html")
    assert follow(entry) == pending and not (tmp_path / "report/无关模块").exists()
    original = entry.read_bytes()
    entry.write_text("历史文件", "utf8")
    with pytest.raises(ValueError, match="E_STAGE_REPORT_COLLISION"):
        engine.correct_module(folder / "stage.json", confirmed)
    assert entry.read_text("utf8") == "历史文件"
    assert "2 条用例" in pending.read_text("utf8")
    entry.write_bytes(original)
    for _ in range(2):
        report = Path(engine.correct_module(folder / "stage.json", confirmed)["report_html"])
        assert report.parent.name == confirmed
        assert follow(pending) == report
        if confirmed == "公告管理":
            assert entry == report
        else:
            assert follow(entry) == report
        assert "2 条用例" in report.read_text("utf8")
        assert sum("2 条用例" in file.read_text("utf8") for file in tmp_path.glob("report/*/*.html")) == 1


def test_formal_dispatch_uses_manifest_even_without_milestones(tmp_path):
    from scripts.ui_test_core.case_contracts import canonical_hash
    from scripts.ui_test_core.stage_delivery import publish_batch

    (tmp_path / "ui-test.project.yaml").touch()
    (tmp_path / "report-owner.json").write_text(json.dumps(dict(cases=[
        dict(case_id="A", branch_id="main", start_module="消息管理"),
        dict(case_id="B", branch_id="main", start_module="公告管理")])))
    folder = tmp_path / "evidence/sessions"
    folder.mkdir(parents=True)
    runs = []
    for case in ("B", "A"):
        session_id = "SESSION-" + case
        node = "test_" + case
        session = dict(schema_version="ui-test.pytest-session-result.v2", session_id=session_id,
                       batch_id="batch", expected_nodes=[node], execution_origin="cli",
                       selected_cases={node: dict(case_id=case, branch_id="main")},
                       origin_evidence_digest="sha256:" + "1" * 64, all_required_nodes_committed=False,
                       pytest_exitstatus=1, session_status="failed", recorded_at="2026-12-12T00:00:00Z",
                       nodes=[dict(node_id=node, finalization_status="missing", disposition="not_executed",
                                   missing_reason="stopped before execution")])
        digest = canonical_hash(session)
        source = folder / (session_id + ".json")
        source.write_text(json.dumps(dict(session, session_result_hash=digest)))
        runs.append(dict(node_id=node, run_id="reserved-" + case, session_ref=str(source), session_hash=digest,
                         disposition="not_executed"))
    batch = dict(nodes=["test_A", "test_B"], runs=runs, status="failed", project=str(tmp_path))
    delivery = publish_batch(tmp_path / "task.json", "batch", batch)
    report = Path(delivery["report_html"])
    assert report.parent.name == "消息管理"
    entry, = (tmp_path / "report/公告管理").glob("*.html")
    assert follow(entry) == report
    assert "来源未知" in report.read_text("utf8")
    assert "未执行，无实际版本" in report.read_text("utf8")
