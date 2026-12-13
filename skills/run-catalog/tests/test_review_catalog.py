"""T13 controlled cross-module observation, including a second similar batch."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

SUITE = Path(__file__).resolve().parents[2] / "ui-test"


def query(root, *args):
    command = SUITE.parent / "run-catalog/scripts/project_catalog.py"
    return json.loads(subprocess.check_output([sys.executable, "-B", command, root, *args]))


@pytest.fixture
def suite(monkeypatch):
    monkeypatch.setenv("UI_TEST_SUITE", str(SUITE))
    monkeypatch.setenv("PYTHONPATH", str(SUITE / "scripts"))
    sys.path.insert(0, str(SUITE / "scripts"))
    from ui_test_core.suite import selected_suite
    return selected_suite(SUITE)


def sample(suite, root, run):
    from ui_test_core.artifact_layout import ProjectLayout

    folder = ProjectLayout(root).reserve_run("explore-chrome", run)
    cases = []
    for name, module in (("A", "录入"), ("B", "查询")):
        findings = [dict(occurrence_id="E1", status="pending", source="sidebar",
                         impact="refresh", recommendation="confirm")] if name == "A" else []
        step = dict(step_id="Q1", status="passed", action="检查", action_tool="click",
                    page_result=dict(status="passed"), actual_result="成功", findings=findings)
        cases.append(dict(run_id=run, case_id=name, branch_id="main", attempt_ref="1",
                          browser_binding=dict(pageId=1, targetId="controlled"), dispatch_count=1,
                          start_module=module, attempt_progress="complete", progress="complete",
                          final_passed=not findings, status="blocked" if findings else "observed", steps=[step]))
    plan = folder / "chrome-plan.json"
    plan.write_text(json.dumps(dict(run_id=run, cases=cases)), encoding="utf8")
    batch = dict(stage="explore-chrome", run_id=run, cases=cases,
                 plan_sha256=hashlib.sha256(plan.read_bytes()).hexdigest())
    suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    return folder / "stage.json"


def test_read_only_candidate_selection_and_recovery(suite, tmp_path):
    stage = sample(suite, tmp_path, "B1")
    sample(suite, tmp_path, "B11")
    before = {f: f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()}
    result = query(tmp_path, "--read-only", "--review", "pending", "--case", "A")
    assert {f: f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()} == before
    assert result["status"] == "ambiguous"
    assert [r["stage_id"] for r in result["matches"]] == ["B1", "B11"]
    primary = query(tmp_path, "--stage", "B1", "--module", "录入")
    secondary = query(tmp_path, "--stage", "B1", "--module", "查询")
    assert primary == secondary and primary["status"] == "found"
    row, = primary["matches"]
    assert row["original"] == stage.relative_to(tmp_path).as_posix()
    assert row["review"]["summary"]["pending_groups"] == 1
    assert row["review"]["summary"]["passed"] == 1
    assert row["review"]["revision"] == 0
    assert row["review"]["sync_required"] is False
    assert "待确认 1 组" in (tmp_path / "index.html").read_text("utf8")
    with sqlite3.connect(tmp_path / "runs.sqlite3") as db:
        assert db.execute("SELECT stage_id, pending_groups, passed FROM stage_reviews ORDER BY stage_id").fetchall() == [
            ("B1", 1, 1), ("B11", 1, 1)]



def answer(view, action):
    group, = view["original_groups"]
    return dict(run_id=view["run_id"], source_sha256=view["source_sha256"], revision=view["revision"],
                reply_id="R" + str(view["revision"]), group_id=group["group_id"], displayed=["E1"],
                selected=["E1"], decision=action, revise=bool(view["revision"]), basis="controlled reply")


def test_interrupted_catalog_and_reissue(suite, tmp_path):
    stage = sample(suite, tmp_path, "B1")
    review = suite.load_package("review")
    initial = review.review_anomalies(stage)
    dbfile = tmp_path / "runs.sqlite3"
    dbfile.rename(tmp_path / "saved.sqlite3")
    dbfile.mkdir()
    current = review.decide_anomalies(stage, answer(initial, "defect"))
    assert current["sync_required"] and "runs.sqlite3" in current["unsynced"]
    match, = query(tmp_path, "--read-only", "--stage", "B1")["matches"]
    assert match["review"]["summary"]["confirmed_defects"] == 1
    assert match["review"]["sync_required"]
    dbfile.rmdir()
    for repeat in range(2):
        suite.load_package("run-catalog").refresh_catalog(tmp_path)
        row, = query(tmp_path, "--read-only", "--review", "resolved")["matches"]
        assert row["review"]["summary"] == current["summary"] and not row["review"]["sync_required"]
    updated = review.decide_anomalies(stage, answer(current, "unrelated"))
    assert updated["summary"]["passed"] == 2
    with sqlite3.connect(dbfile) as db:
        assert db.execute("SELECT revision, passed FROM stage_reviews").fetchall() == [(2, 2)]
        assert db.execute("SELECT count(*) FROM attempts").fetchone() == (2,)
    db.close()
    batch = json.loads(stage.with_name("observations.json").read_bytes())
    suite.load_package("execution-report").deliver_observations(suite, batch, stage.parent, archived=True)
    assert json.loads(stage.read_bytes())["anomaly_review"]["revision"] == 2
    assert review.review_anomalies(stage) == updated


def test_report_behind_journal_and_conflict(suite, tmp_path):
    stage = sample(suite, tmp_path, "B1")
    review = suite.load_package("review")
    view = review.review_anomalies(stage)
    journal = stage.with_name("anomaly-decisions.json")
    journal.write_text(json.dumps([answer(view, "defect")]), encoding="utf8")
    row, = query(tmp_path, "--read-only", "--stage", "B1")["matches"]
    assert row["review"]["summary"]["confirmed_defects"] == 1
    assert {"stage.json", "report", "runs.sqlite3"} <= set(row["review"]["unsynced"])
    assert query(tmp_path, "--read-only", "--review", "pending")["matches"] == []
    latest = review.sync_anomalies(stage)
    assert latest["summary"] == row["review"]["summary"]
    journal.write_text("[]", encoding="utf8")
    conflict = query(tmp_path, "--read-only", "--stage", "B1")
    assert conflict["status"] == "missing"
    assert any("E_REVIEW_JOURNAL_CONFLICT" in gap for gap in conflict["missing"])
    assert conflict["matches"][0]["review"]["summary"] is None
    stage.with_name("observations.json").rename(stage.with_name("similar-observations.json"))
    missing = query(tmp_path, "--stage", "B1")
    assert missing["status"] == "missing"
    assert any("observations.json" in gap for gap in missing["missing"])


def test_pending_case_and_effective_attempt_lookup(suite, tmp_path):
    from importlib import import_module
    stage = sample(suite, tmp_path, "B1")
    owner = suite.load_package("run-catalog")
    lookup = import_module(owner.__name__ + ".lookup").lookup
    assert not lookup(tmp_path, case="B", review="pending", read_only=True)["matches"]
    review = suite.load_package("review")
    view = review.review_anomalies(stage)
    review.decide_anomalies(stage, answer(view, "unrelated"))
    match, = lookup(tmp_path, case="A", read_only=True)["matches"]
    attempt, = match["attempts"]
    assert attempt["original_final_passed"] is False and attempt["final_passed"] is True
    entry = tmp_path / match["review"]["entry_refs"][0]
    entry.write_text("wrong report", encoding="utf8")
    broken, = lookup(tmp_path, stage="B1", read_only=True)["matches"]
    assert "E_REVIEW_REPORT_LINK" in broken["review"]["unsynced"]
