"""Exercise the normal report and catalog boundary with isolated stage originals."""
import hashlib
import json
from pathlib import Path
from urllib.parse import unquote

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite


def chrome_delivery(root, run="delivery"):
    suite = selected_suite()
    folder = ProjectLayout(root).reserve_run("explore-chrome", run)
    owners = [dict(case_id="same", branch_id=b, attempt_ref="first") for b in ("a", "b")]
    plan = folder / "chrome-plan.json"
    plan.write_bytes(json.dumps(dict(run_id=run, cases=owners)).encode())
    digest = hashlib.sha256(plan.read_bytes()).hexdigest()
    steps = [dict(step_id="read", status="passed", action="读取", actual_result="相同")]
    cases = [dict(owner, run_id=run, steps=steps, status="observed") for owner in owners]
    batch = dict(stage="explore-chrome", run_id=run, started_at="2026-12-13T10:00:00Z",
                 ended_at="2026-12-13T10:01:00Z", plan_sha256=digest, cases=cases)
    delivery = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    return delivery, plan, digest


def test_first_delivery_records_both_attempts_before_refresh(tmp_path):
    delivery, plan, digest = chrome_delivery(tmp_path)
    stage = json.loads(Path(delivery["stage_record"]).read_bytes())
    assert tmp_path / stage["report_ref"] == Path(delivery["report_html"])
    html = unquote(Path(delivery["report_html"]).read_text("utf8"))
    assert html.count("sha256:" + digest) == 2
    assert html.count('chrome-plan.json">执行时入口') == 2
    assert [case["branch_id"] for case in stage["cases"]] == ["a", "b"]
    for case in stage["cases"]:
        attempt, = case["attempts"]
        assert attempt["attempt_ref"] == "first"
        assert attempt["version"] == "sha256:" + digest
        assert tmp_path / attempt["binding"]["entry"] == plan
        assert tmp_path / attempt["execution_ref"] == Path(delivery["observations"])


def query(root, **filters):
    from importlib import import_module
    owner = selected_suite().load_package("run-catalog")
    return import_module(owner.__name__ + ".lookup").lookup(root, read_only=True, **filters)


def test_recovery_reissue_and_module_correction_keep_identity(tmp_path):
    suite = selected_suite()
    catalog = suite.load_package("run-catalog")
    reports = suite.load_package("execution-report")
    database = tmp_path / "runs.sqlite3"
    database.mkdir()  # Local directory makes the SQLite target unavailable.
    delivery, plan, digest = chrome_delivery(tmp_path)
    assert delivery["catalog_error"] == "OperationalError"
    stage = Path(delivery["stage_record"])
    observation = Path(delivery["observations"])
    original = observation.read_bytes()
    assert stage.is_file() and Path(delivery["report_html"]).is_file()
    database.rename(tmp_path / "offline")
    first = query(tmp_path, original=stage)
    assert first["status"] == "found"
    match, = first["matches"]
    assert len(match["cases"]) == 2
    assert [(a["branch_id"], a["attempt_ref"], a["plan_sha256"]) for a in match["attempts"]] == [
        ("a", "first", digest), ("b", "first", digest)]
    for _ in range(2):
        catalog.refresh_catalog(tmp_path)
        assert query(tmp_path, stage="delivery") == first
    database.rename(tmp_path / "lost.sqlite3")
    (tmp_path / "index.html").rename(tmp_path / "lost.html")
    catalog.refresh_catalog(tmp_path)
    assert query(tmp_path, stage="delivery") == first
    corrected = reports.correct_module(stage, "查询")
    reissued = reports.deliver_observations(suite, json.loads(original), stage.parent, archived=True)
    assert observation.read_bytes() == original
    assert reissued["report_html"] == corrected["report_html"]
    updated, = query(tmp_path, original=stage)["matches"]
    assert tmp_path / updated["report_ref"] == Path(corrected["report_html"])
    assert updated["attempts"] == match["attempts"]
    assert updated["stage_id"] == "delivery"
    second, _, _ = chrome_delivery(tmp_path, "second")
    assert second["report_html"] != corrected["report_html"]
    assert query(tmp_path, case="same")["status"] == "ambiguous"
    row, = query(tmp_path, stage="delivery", case="same", branch="b", attempt="first")["matches"]
    assert row["attempts"] == match["attempts"][1:]


def test_unverified_plan_never_borrows_current_version(tmp_path):
    suite = selected_suite()
    folder = ProjectLayout(tmp_path).reserve_run("explore-chrome", "legacy")
    owner = dict(run_id="legacy", case_id="same", branch_id="a", attempt_ref="1")
    plan = folder / "chrome-plan.json"
    plan.write_bytes(json.dumps(dict(owner, branch_id="other")).encode())
    digest = hashlib.sha256(plan.read_bytes()).hexdigest()
    batch = dict(stage="explore-chrome", run_id="legacy", plan_sha256=digest,
                 cases=[dict(owner, status="observed", steps=[dict(step_id="S", action="读取", status="passed", actual_result="同名")])])
    delivery = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    html = Path(delivery["report_html"]).read_text("utf8")
    assert "缺少执行时版本绑定" in html and "执行时入口" not in html
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    found = query(tmp_path, stage="legacy")
    assert found["status"] == "missing"
    assert "legacy/same/a/1: version binding" in found["missing"]
    assert found["matches"][0]["attempts"][0]["entry"] is None
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_rebuilt_index_cannot_borrow_another_runs_binding(tmp_path):
    delivery, plan, _ = chrome_delivery(tmp_path)
    other, _, _ = chrome_delivery(tmp_path, "other")
    source = Path(delivery["stage_record"])
    stage = json.loads(source.read_bytes())
    borrowed = json.loads(Path(other["stage_record"]).read_bytes())["cases"][0]["attempts"][0]
    stage["cases"][0]["attempts"][0].update(binding=borrowed["binding"], version=borrowed["version"])
    source.write_text(json.dumps(stage), encoding="utf8")
    result = query(tmp_path, stage="delivery")
    assert result["status"] == "missing"
    first, second = result["matches"][0]["attempts"]
    assert first["entry"] is None
    assert tmp_path / second["entry"] == plan


def test_detached_reissue_links_original_plan_without_dispatch(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    delivery, plan, digest = chrome_delivery(root)
    reports = selected_suite().load_package("execution-report")
    source = Path(delivery["observations"])
    original = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    regenerated = reports.rebuild(source, None, tmp_path / "copy")
    html = unquote(Path(regenerated["report_html"]).read_text("utf8"))
    assert html.count("sha256:" + digest) == 2
    assert html.count('chrome-plan.json">执行时入口') == 2
    assert html.count('step-evidence.json">本轮步骤证据') == 2
    assert original == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_midscene_first_delivery_indexes_invocation_order_without_retroactive_binding(tmp_path):
    suite = selected_suite()
    catalog = suite.load_package("run-catalog")
    folder = ProjectLayout(tmp_path).reserve_run("midscene", "multi")
    owners = [dict(case_id=c, branch_id="main", attempt_ref=a)
              for c, a in (("Z", "first"), ("A", "other"), ("Z", "retry"))]
    plan = folder / "midscene-plan.json"
    plan.write_bytes(json.dumps(dict(run_id="multi", executor="midscene", cases=owners)).encode())
    digest = hashlib.sha256(plan.read_bytes()).hexdigest()
    cases = [dict(owner, run_id="multi", status="observed",
                  steps=[dict(step_id="read", action="读取", status="passed", actual_result="同意")])
             for owner in owners]
    batch = dict(stage="midscene", run_id="multi", plan_sha256=digest, cases=cases)
    database = tmp_path / "runs.sqlite3"
    database.mkdir()
    delivery = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    assert delivery["catalog_error"] == "OperationalError"
    stage = Path(delivery["stage_record"])
    document = unquote(Path(delivery["report_html"]).read_text("utf8"))
    assert document.count('midscene-plan.json">执行时入口') == 3
    assert document.count("sha256:" + digest) == 3
    database.rename(tmp_path / "offline")
    for _ in range(2):
        catalog.refresh_catalog(tmp_path)
        found = query(tmp_path, stage="multi")
        assert found["status"] == "found"
        row, = found["matches"]
        assert len(row["cases"]) == 2
        assert [a["attempt_ref"] for a in row["attempts"]] == ["first", "other", "retry"]
        assert all(a["plan_sha256"] == digest and tmp_path / a["entry"] == plan for a in row["attempts"])
        assert [a["source_pointer"] for a in row["attempts"]] == ["/cases/0", "/cases/1", "/cases/2"]
        assert len(list((tmp_path / "report").rglob("*.html"))) == 1
    filtered, = query(tmp_path, case="Z", attempt="retry")["matches"]
    assert filtered["attempts"] == row["attempts"][2:]
    legacy = json.loads(stage.read_bytes())
    attempt = legacy["cases"][0]["attempts"][0]
    attempt.update(version=None, binding=None)
    stage.write_bytes(json.dumps(legacy).encode())
    found = query(tmp_path, stage="multi")
    assert found["status"] == "missing"
    assert "multi/Z/main/first: version binding" in found["missing"]
