"""Offline Chrome review lifecycle with a controlled two-case batch."""
import hashlib
import json
from pathlib import Path

import pytest


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf8")


def answer(view, decision):
    group, = view["original_groups"]
    return dict(run_id=view["run_id"], source_sha256=view["source_sha256"], revision=view["revision"],
                reply_id="R" + str(view["revision"]), group_id=group["group_id"], displayed=["E1"],
                selected=["E1"], decision=decision, revise=bool(view["revision"]), basis="controlled reply")


@pytest.fixture
def sample(tmp_path, monkeypatch, request):
    route = getattr(request, "param", "explore-chrome")
    suite_path = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.setenv("UI_TEST_SUITE", str(suite_path))
    monkeypatch.syspath_prepend(str(suite_path / "scripts"))
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.suite import selected_suite

    suite = selected_suite()
    root = tmp_path / "project"
    root.mkdir()
    write(root / "governance-settings.json", dict(retention_days=0, recent_per_branch=0,
                                                  archive_destination=str(tmp_path / "media")))
    folder = ProjectLayout(root).reserve_run(route, "B1")
    cases = []
    for name, module in (("A", "录入"), ("B", "查询")):
        findings = [dict(occurrence_id="E1", status="pending", source="sidebar",
                         impact="refresh", recommendation="confirm")] if name == "A" else []
        step = dict(step_id="Q1", status="passed", action="检查", action_tool="click",
                    page_result=dict(status="passed"), actual_result="成功", findings=findings)
        cases.append(dict(run_id="B1", case_id=name, branch_id="main", attempt_ref="1",
                          browser_binding=dict(pageId=1, targetId="controlled"), dispatch_count=1,
                          start_module=module, attempt_progress="complete", progress="complete",
                          final_passed=not findings, status="blocked" if findings else "observed", steps=[step]))
    plan = folder / ("chrome-plan.json" if route == "explore-chrome" else "midscene-plan.json")
    write(plan, dict(run_id="B1", cases=cases))
    stamp = "2020-01-01T00:00:00Z"
    batch = dict(stage=route, run_id="B1", cases=cases, started_at=stamp, ended_at=stamp,
                 plan_sha256=hashlib.sha256(plan.read_bytes()).hexdigest())
    suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    review = suite.load_package("review")
    view = review.review_anomalies(folder)
    first = review.decide_anomalies(folder, answer(view, "defect"))
    return root, folder, review, first


def test_inventory_requires_review_originals(sample):
    from ui_test_core.retention_preview import build_preview

    root, folder, _, _ = sample
    stage = build_preview(root)["stages"]["B1"]
    assert stage["decision"] == "candidate", stage["reasons"]
    assert {"chrome-plan.json", "step-evidence.json", "anomaly-decisions.json", "observations.json"} <= {
        Path(path).name for path in stage["files"]}
    (folder / "anomaly-decisions.json").rename(folder / "unbound.json")
    blocked = build_preview(root)["stages"]["B1"]
    assert blocked["decision"] == "review"
    assert any(reason.get("stage_id") == "B1" and reason.get("path", "").endswith("anomaly-decisions.json")
               and "答复" in reason["reason"] for reason in blocked["reasons"])


@pytest.mark.parametrize("sample", ["explore-chrome", "midscene"], indirect=True)
def test_isolated_restore_keeps_historical_verdict(sample, tmp_path):
    from ui_test_core.retention_preview import publish_preview
    from ui_test_core.stage_archive import approve, archive, verify_archive
    from ui_test_core.archive_history import restore_stage
    from ui_test_core.stage_release import release

    root, folder, review, first = sample
    aid = approve(root, publish_preview(root).stem, ["B1"]).stem
    row = json.loads(archive(root, aid).read_bytes())["stages"]["B1"]
    assert row["status"] == "verified", row["reasons"]
    package = Path(row["archive_dir"])
    manifest = verify_archive(package)
    assert manifest["verification"]["review"]["summary"] == first["summary"]
    assert manifest["verification"]["review"]["original_groups"] == 1
    assert manifest["verification"]["review"]["original_occurrences"] == 1
    assert json.loads(release(root, aid).read_bytes())["stages"]["B1"]["status"] == "released"
    assert not (folder / "observations.json").exists()
    restored = restore_stage(root, "B1", tmp_path / "restored")
    assert restore_stage(root, "B1", tmp_path / "restored") == restored
    assert verify_archive(restored.parent) == manifest
    assert "答复历史" in restored.read_text("utf8")


def test_revised_live_answer_cannot_mutate_sealed_package(sample):
    from ui_test_core.retention_preview import publish_preview
    from ui_test_core.stage_archive import approve, archive, verify_archive
    from ui_test_core.stage_release import release

    root, folder, review, first = sample
    aid = approve(root, publish_preview(root).stem, ["B1"]).stem
    row = json.loads(archive(root, aid).read_bytes())["stages"]["B1"]
    assert row["status"] == "verified", row["reasons"]
    package = Path(row["archive_dir"])
    original = {p: p.read_bytes() for p in package.rglob("*") if p.is_file()}
    later = review.decide_anomalies(folder, answer(first, "unrelated"))
    assert later["summary"]["passed"] == 2
    assert later["revision"] == 2
    assert json.loads(release(root, aid).read_bytes())["stages"]["B1"]["status"] == "blocked"
    assert (folder / "anomaly-decisions.json").is_file()
    assert {p: p.read_bytes() for p in package.rglob("*") if p.is_file()} == original
    saved = verify_archive(package)["verification"]["review"]
    assert saved["summary"]["confirmed_defects"] == 1 and saved["summary"]["passed"] == 1
    assert saved["revision"] == 1


@pytest.mark.parametrize("name", ["chrome-plan.json", "step-evidence.json", "anomaly-decisions.json",
                                  "observations.json", "execution-summary.json", "evidence-index.json"])
def test_missing_review_dependencies_retain_stage(sample, name):
    from ui_test_core.retention_preview import build_preview

    root, folder, _, _ = sample
    (folder / name).rename(folder / "unbound.json")
    (root / "report/portable.html").write_text("unrelated copy", encoding="utf8")
    stage = build_preview(root)["stages"]["B1"]
    assert stage["decision"] == "review"
    assert any(r.get("stage_id") == "B1" and r.get("path", "").endswith(name)
               and "无法核实" in r["reason"] for r in stage["reasons"])


@pytest.mark.parametrize("name", ["chrome-plan.json", "step-evidence.json", "anomaly-decisions.json",
                                  "execution-summary.json"])
def test_edited_material_cannot_replace_review_evidence(sample, name):
    from ui_test_core.retention_preview import build_preview, publish_preview
    from ui_test_core.stage_archive import approve, archive

    root, folder, _, _ = sample
    path = folder / name
    data = json.loads(path.read_bytes())
    if name == "chrome-plan.json":
        data["run_id"] = "B2"
    if name == "step-evidence.json":
        data["steps"][0]["step_id"] = "B2"
    if name == "anomaly-decisions.json":
        data[0]["decision"] = "unrelated"
    if name == "execution-summary.json":
        data["summary"]["passed"] = 2
    write(path, data)
    if build_preview(root)["stages"]["B1"]["decision"] == "candidate":
        aid = approve(root, publish_preview(root).stem, ["B1"]).stem
        row = json.loads(archive(root, aid).read_bytes())["stages"]["B1"]
        assert row["status"] == "blocked" and not row["release_paths"]
        assert "B1" in str(row["reasons"])


@pytest.mark.parametrize("sample", ["midscene"], indirect=True)
def test_midscene_review_retains_exact_observation_plan(sample):
    from ui_test_core.retention_preview import build_preview

    root, folder, _, _ = sample
    stage = build_preview(root)["stages"]["B1"]
    assert stage["decision"] == "candidate", stage["reasons"]
    plan = folder / "midscene-plan.json"
    assert plan.relative_to(root).as_posix() in stage["files"]
    plan.rename(folder / "unbound.json")
    blocked = build_preview(root)["stages"]["B1"]
    assert blocked["decision"] == "review"
    assert any(r.get("path", "").endswith(plan.name) and "无法核实当时计划" in r["reason"]
               for r in blocked["reasons"])
