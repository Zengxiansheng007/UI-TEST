"""Public reader and report contracts for the two Web exploration routes."""

import json
import sqlite3
from pathlib import Path
from urllib.parse import unquote

from scripts.ui_test_core.artifact_layout import ProjectLayout
from scripts.ui_test_core.catalog_delivery import catalog_delivery
from scripts.ui_test_core.run_catalog import refresh_catalog, register_stage
from scripts.ui_test_core.stage_events import stage_started
from scripts.ui_test_core.stage_origin import recorded_origin
from scripts.ui_test_core.suite import selected_suite


def test_exploration_routes_share_chronological_catalog_category(tmp_path):
    layout = ProjectLayout(tmp_path)
    for stage_type, stage_id, actual_start in (
        ("midscene", "aaa-old-midscene", "2026-11-30T17:00:00+08:00"),
        ("explore-chrome", "zzz-new-chrome", "2026-11-30T10:00:00Z"),
    ):
        register_stage(layout.root, dict(stage_type=stage_type, stage_id=stage_id, started_at=actual_start,
                                         ended_at=actual_start, status="observed", cases=[]))

    with sqlite3.connect(layout.root / "runs.sqlite3") as db:
        assert db.execute("SELECT stage_type,stage_category,execution_method FROM stage_routes ORDER BY stage_id").fetchall() == [
            ("midscene", "探索", "explore-midscene"),
            ("explore-chrome", "探索", "explore-chrome"),
        ]
    index = refresh_catalog(layout.root).read_text(encoding="utf8")
    assert index.count('<option value="探索">') == 1
    assert 'id="stage-aaa-old-midscene"' in index
    assert index.index('id="stage-zzz-new-chrome"') < index.index('id="stage-aaa-old-midscene"')


def test_chrome_batch_and_separate_formal_report_link_exact_source_attempts(tmp_path, monkeypatch):
    layout = ProjectLayout(tmp_path)
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    exploration = layout.reserve_run("explore-chrome", "X1")
    steps = [dict(step_id="s1", action="读取配送方式", status="passed", expected_result="自取", actual_result="自取")]
    cases = [dict(case_id="CASE-A", branch_id="main", attempt_ref="1", run_id="X1", status="observed", steps=steps),
             dict(case_id="CASE-B", branch_id="retry", attempt_ref="3", run_id="X1", status="observed", steps=steps)]
    timestamp = "2026-11-30T10:00:00Z"
    result = engine.deliver_observations(
        suite, dict(stage="explore-chrome", run_id="X1", started_at=timestamp, ended_at=timestamp, cases=cases), exploration)
    assert list(tmp_path.glob("report/待归类/*.html")) == [Path(result["report_html"])]
    batch_report = Path(result["report_html"]).read_text("utf8")
    assert "2 条用例" in batch_report and "CASE-A" in batch_report and "CASE-B / retry" in batch_report
    assert "查看关联正式执行" in batch_report
    original = (exploration / "observations.json").read_bytes()

    monkeypatch.setenv("UI_TEST_EXPLORATION_RUN_ID", "X1")
    formal_cases = [dict(case_id="CASE-B", branch_id="retry", attempt_ref="1", status="passed", steps=[])]
    stage_started(tmp_path, "playwright", "P1", timestamp, formal_cases)
    formal = layout.run_dir("playwright", "P1")
    origin = recorded_origin(formal, "playwright", "P1")
    formal_delivery = engine.publish_stage_report("playwright", "P1", formal_cases, formal, origin=origin)
    catalog_delivery(tmp_path, "P1", "playwright", formal_cases, formal_delivery,
                     started_at=timestamp, ended_at=timestamp, status="passed")
    formal_report = Path(formal_delivery["report_html"]).read_text("utf8")
    assert Path(result["report_html"]).name + "#case-2" in unquote(formal_report)
    assert "CASE-B / retry / 3" in formal_report
    assert "explore-chrome" in formal_report
    assert "Playwright 正式执行报告" in formal_report
    assert (exploration / "observations.json").read_bytes() == original
    assert json.loads((formal / "stage.json").read_bytes())["origin"] == origin
    catalog = refresh_catalog(tmp_path).read_text("utf8")
    assert Path(formal_delivery["report_html"]).name + '">P1</a>' in unquote(catalog)
    assert result["observations"] == str(exploration / "observations.json")
