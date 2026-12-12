"""Exercise the public lookup and legacy rebuild against immutable project originals."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

SKILLS = Path(__file__).resolve().parents[2]
CMD = SKILLS / "run-catalog/scripts/project_catalog.py"
LEGACY = SKILLS / "ui-test/scripts/project_catalog.py"


def cli(project, *args, command=CMD):
    env = dict(os.environ, UI_TEST_SUITE=str(SKILLS / "ui-test"), PYTHONPATH=str(SKILLS / "ui-test/scripts"),
               PYTHONIOENCODING="utf8")
    return subprocess.check_output([sys.executable, command, project, *args], env=env, encoding="utf8").strip()


def seed(root, stage):
    sys.path.insert(0, str(SKILLS / "ui-test/scripts"))
    from ui_test_core.artifact_layout import ProjectLayout
    folder = ProjectLayout(root).reserve_run("playwright", stage)
    script = root / "versions/v1.py"
    script.parent.mkdir(exist_ok=True)
    script.write_bytes(b"print(1)")
    (root / "active.py").write_bytes(b"print(2)")
    (folder / "report.html").write_text("Stage report")
    binding = dict(entry="versions/v1.py", source="active.py", node_id="test_one",
                   sha256=hashlib.sha256(script.read_bytes()).hexdigest(), dependencies=[])
    attempt = dict(attempt_ref="try1", status="passed", version="V1", binding=binding)
    case = dict(case_id="C1", branch_id="main", status="passed", attempts=[attempt])
    record = dict(stage_id=stage, stage_type="playwright", status="passed", cases=[case],
                  report_ref=(folder / "report.html").relative_to(root).as_posix())
    file = folder / "stage.json"
    file.write_text(json.dumps(record), encoding="utf8")
    return file


def test_real_entries_and_historical_selection(tmp_path):
    first = seed(tmp_path, "one")
    cli(tmp_path, command=LEGACY)
    direct = json.loads(cli(tmp_path, "--original", str(first)))
    by_id = json.loads(cli(tmp_path, "--stage", "one"))
    assert direct == by_id
    row = by_id["matches"][0]["attempts"][0]
    assert (row["version"], row["entry"]) == ("V1", "versions/v1.py")
    assert (tmp_path / row["entry"]).read_bytes() == b"print(1)"
    seed(tmp_path, "two")
    ambiguous = json.loads(cli(tmp_path, "--case", "C1"))
    assert ambiguous["status"] == "ambiguous"
    assert [match["stage_id"] for match in ambiguous["matches"]] == ["one", "two"]
    (tmp_path / row["entry"]).unlink()
    missing = json.loads(cli(tmp_path, "--stage", "one"))
    assert "versions/v1.py" in missing["missing"]
    assert "active.py" not in missing["missing"]
    assert json.loads(cli(tmp_path, "--stage", "unknown"))["status"] == "not_found"
    with sqlite3.connect(tmp_path / "runs.sqlite3") as db:
        assert db.execute("SELECT stage_id, case_id, version FROM run_attempts ORDER BY stage_id").fetchall() == [
            ("one", "C1", "V1"), ("two", "C1", "V1")]
    assert "C1" in (tmp_path / "index.html").read_text(encoding="utf8")


def test_lookup_preserves_unexecuted_branch_without_counting_an_attempt(tmp_path):
    original = seed(tmp_path, "partial")
    doc = json.loads(original.read_bytes())
    doc["cases"].append(dict(case_id="C2", branch_id="reserved", status="not-executed", attempts=[]))
    original.write_text(json.dumps(doc), encoding="utf8")

    case = json.loads(cli(tmp_path, "--case", "C2"))["matches"][0]
    assert case["attempts"] == []
    expected = dict(case_id="C2", branch_id="reserved", case_status="not-executed")
    assert case["cases"] == [expected]
    stage = json.loads(cli(tmp_path, "--stage", "partial"))["matches"][0]
    assert stage["cases"] == [dict(case_id="C1", branch_id="main", case_status="passed"), expected]
    assert [attempt["attempt_ref"] for attempt in stage["attempts"]] == ["try1"]


def test_query_combines_project_day_route_and_reverse_version_lookup(tmp_path):
    (tmp_path / "catalog-settings.json").write_text('{"project_timezone":"-05:00"}')
    for stage, start in [("late", "2026-03-05T04:59:00Z"), ("new", "2026-03-05T05:05:00Z")]:
        file = seed(tmp_path, stage)
        doc = json.loads(file.read_bytes())
        doc.update(started_at=start, ended_at="2026-03-05T05:10:00Z")
        file.write_text(json.dumps(doc), encoding="utf8")
    filters = ("--date", "2026-03-04", "--category", "playwright", "--method", "playwright",
               "--case", "C1", "--branch", "main", "--status", "passed", "--version", "V1")
    result = json.loads(cli(tmp_path, *filters))
    match, = result["matches"]
    assert (match["stage_id"], match["local_date"], match["started_at"]) == (
        "late", "2026-03-04", "2026-03-05T04:59:00Z")
    assert match["attempts"][0]["entry"] == "versions/v1.py"
    assert [item["stage_id"] for item in json.loads(cli(tmp_path, "--version", "V1"))["matches"]] == ["new", "late"]
    for flag, wrong in [("--category", "探索"), ("--method", "explore-chrome"),
                        ("--status", "failed"), ("--version", "V2")]:
        assert json.loads(cli(tmp_path, flag, wrong))["status"] == "not_found"


def test_dual_route_queries_use_only_the_bound_chrome_plan(tmp_path):
    sys.path.insert(0, str(SKILLS / "ui-test/scripts"))
    from ui_test_core.artifact_layout import ProjectLayout
    layout = ProjectLayout(tmp_path)
    owner = dict(case_id="C1", branch_id="main")
    for kind, run, start in [("midscene", "old", "2026-03-04T16:30:00+08:00"),
                             ("explore-chrome", "new", "2026-03-04T09:30:00Z")]:
        folder = layout.reserve_run(kind, run)
        plan = folder / "chrome-plan.json"
        ref = plan.relative_to(tmp_path).as_posix()
        observation = folder / "observations.json"
        attempt = dict(attempt_ref="1", status="observed",
                       execution_ref=observation.relative_to(tmp_path).as_posix(),
                       evidence_ref=observation.relative_to(tmp_path).as_posix())
        identity = dict(**owner, run_id=run, attempt_ref="1")
        batch = dict(stage=kind, run_id=run, cases=[identity])
        if kind == "explore-chrome":
            plan.write_text(json.dumps(dict(**identity, value="do-not-index-form-input")), "utf8")
            digest = hashlib.sha256(plan.read_bytes()).hexdigest()
            batch["plan_sha256"] = digest
        observation.write_text(json.dumps(batch), "utf8")
        (folder / "stage.json").write_text(json.dumps(dict(
            stage_type=kind, stage_id=run, started_at=start, status="observed",
            cases=[dict(**owner, status="observed", attempts=[attempt])])), "utf8")

    results = json.loads(cli(tmp_path, "--category", "探索", "--case", "C1", "--branch", "main"))["matches"]
    assert [r["execution_method"] for r in results] == ["explore-chrome", "explore-midscene"]
    version = "sha256:" + digest
    match, = json.loads(cli(tmp_path, "--version", version))["matches"]
    attempt, = match["attempts"]
    assert (attempt["plan_entry"], attempt["plan_sha256"]) == (ref, digest)
    assert version in (tmp_path / "index.html").read_text("utf8")
    with sqlite3.connect(tmp_path / "runs.sqlite3") as db:
        assert db.execute("SELECT stage_id FROM run_attempts WHERE version=?", (version,)).fetchall() == [("new",)]
    assert b"do-not-index-form-input" not in (tmp_path / "runs.sqlite3").read_bytes()
    plan.write_bytes(b"{}")
    assert json.loads(cli(tmp_path, "--version", version))["status"] == "not_found"
    batch["plan_sha256"] = hashlib.sha256(plan.read_bytes()).hexdigest()
    observation.write_text(json.dumps(batch), "utf8")
    mismatch = json.loads(cli(tmp_path, "--stage", "new"))["matches"][0]["attempts"][0]
    assert mismatch["version"] is None and "plan_entry" not in mismatch


def test_unavailable_catalog_keeps_attempts_separate_from_missing_evidence(tmp_path):
    sys.path.insert(0, str(SKILLS / "ui-test/scripts"))
    from ui_test_core.suite import selected_suite
    catalog = selected_suite().load_package("run-catalog")
    args = (tmp_path, "midscene", "interrupted")
    first = dict(case_id="C1", branch_id="main")
    other = dict(case_id="C1", branch_id="reserved")
    catalog.stage_started(*args, "2026-03-04T15:50:00Z", [first, other])
    database = tmp_path / "runs.sqlite3"
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT stage_status FROM stages").fetchone() == ("running",)
        assert db.execute("SELECT count(*) FROM attempts").fetchone() == (0,)
    db.close()
    (tmp_path / "observation.json").write_text("{}")
    failed = dict(attempt_ref="1", status="failed", execution_ref="observation.json")
    retry = dict(attempt_ref="2", status="observed", execution_ref="observation.json", evidence_ref="observation.json")
    catalog.record_attempt(*args, first, failed)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT attempt_ref,status FROM attempts").fetchall() == [("1", "failed")]
    db.close()
    saved = database.rename(tmp_path / "before-interruption.sqlite3")
    database.mkdir()
    assert catalog.record_attempt(*args, first, retry) == "OperationalError"
    assert len(list(tmp_path.glob("运行/*/events/*.json"))) == 2
    database.rmdir()
    saved.rename(database)
    catalog.refresh_catalog(tmp_path)
    catalog.register_stage(tmp_path, dict(
        stage_id="interrupted", stage_type="midscene", started_at="2026-03-04T15:50:00Z",
        ended_at="2026-03-04T16:20:00Z", status="observed",
        cases=[dict(**first, status="observed", attempts=[failed, retry]),
               dict(**other, status="not_executed", attempts=[])]))
    result = json.loads(cli(tmp_path, "--stage", "interrupted"))
    match, = result["matches"]
    assert [item["status"] for item in match["attempts"]] == ["failed", "observed"]
    assert [item["case_status"] for item in match["cases"]] == ["observed", "not_executed"]
    assert "interrupted/C1/main/1: evidence_ref" in result["missing"]
    assert not any("reserved" in item for item in result["missing"])
    assert "阶段收尾" in (tmp_path / "index.html").read_text("utf8")
