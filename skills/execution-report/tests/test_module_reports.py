"""Project publication through the selected suite with synthetic observation originals."""
import json
from pathlib import Path
import sqlite3

import pytest

from scripts.ui_test_core.artifact_layout import ProjectLayout
from scripts.ui_test_core.suite import selected_suite


def explore(root, stage="midscene", run="branch-1", **fields):
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    folder = ProjectLayout(root).reserve_run(stage, run)
    stamp = "2026-12-11T20:00:00Z"
    rows = [dict(case_id=case, branch_id="main", attempt_ref="1", run_id=run,
                 status="not_executed" if stage == "explore-chrome" else "blocked",
                 steps=[], reason="无法登录", **fields) for case in ("甲", "乙")]
    result = engine.deliver_observations(suite, dict(stage=stage, run_id=run, started_at=stamp,
                                         ended_at=stamp, cases=rows), folder)
    return folder, Path(result["report_html"])


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_normal_delivery(tmp_path, stage):
    folder, report = explore(tmp_path, stage, start_module="消息管理", topic="同名用例")
    assert report.parent == tmp_path / "report/消息管理"
    assert report.name.startswith("2026-12-12-同名用例-") and "探索" in report.name
    assert "2 条用例" in report.read_text("utf8")
    assert not list(folder.glob("*.html"))
    record = json.loads((folder / "stage.json").read_bytes())
    assert tmp_path / record["report_ref"] == report
    assert record["status"] == "blocked"
    if stage == "explore-chrome":
        assert all(not case["attempts"] for case in record["cases"])
        assert "0 次尝试" in report.read_text("utf8")
    with sqlite3.connect(tmp_path / "runs.sqlite3") as db:
        assert db.execute("SELECT report_ref FROM stages").fetchall() == [(record["report_ref"],)]



def test_conflict_correction_and_missing_image_stays_pending(tmp_path):
    (tmp_path / "report-owner.json").write_text(json.dumps(dict(start_module="模块乙")))
    folder, pending = explore(tmp_path, start_module="模块甲", topic="中文😀" * 100)
    assert pending.parent.name == "待归类"
    assert "业务起步模块冲突" in pending.read_text("utf8")
    engine = selected_suite().load_package("execution-report")
    stage = folder / "stage.json"
    original = stage.read_bytes()
    index = folder / "evidence-index.json"
    before = index.read_bytes()
    index.write_text(json.dumps(dict(json.loads(before), images=[dict(href="./missing.png")])))
    with pytest.raises(ValueError):
        engine.correct_module(stage, "业务模块")
    assert stage.read_bytes() == original and pending.is_file()
    index.write_bytes(before)
    for _ in range(2):
        delivery = engine.correct_module(stage, "业务模块")
        target = Path(delivery["report_html"])
        assert target.is_file() and target.parent.name == "业务模块"
        assert "业务起步模块冲突" not in target.read_text("utf8")
        assert "2 条用例" in target.read_text("utf8")
        assert len(str(target).encode("utf-16-le")) <= 440
        assert "2 条用例" not in pending.read_text("utf8")
        with sqlite3.connect(tmp_path / "runs.sqlite3") as db:
            assert db.execute("SELECT stage_id,report_ref FROM stages").fetchall() == [
                ("branch-1", target.relative_to(tmp_path).as_posix())]
    _, other = explore(tmp_path, run="branch-2", topic="中文😀" * 100)
    assert other != pending and other.is_file()


def test_product_missing_keeps_original(tmp_path):
    run = "detached"
    folder = tmp_path / run
    folder.mkdir()
    row = dict(case_id="A", branch_id="main", attempt_ref="1", run_id=run,
               status="not_executed", steps=[], reason="未启动")
    batch = dict(stage="midscene", run_id=run, cases=[row])
    suite = selected_suite()
    owner = suite.load_package("execution-report")
    with pytest.raises(ValueError, match="E_STAGE_PRODUCT_REQUIRED"):
        owner.deliver_observations(suite, batch, folder)
    assert json.loads((folder / "observations.json").read_bytes()) == batch
    assert not list(tmp_path.rglob("*.html"))
