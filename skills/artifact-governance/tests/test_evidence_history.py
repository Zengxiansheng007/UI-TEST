"""Read-only review and recapture dependencies of a recoverable synthetic stage."""
import json
from pathlib import Path

import pytest


def read(file):
    return json.loads(file.read_bytes())


@pytest.fixture
def revised(tmp_path, monkeypatch):
    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.setenv("UI_TEST_SUITE", str(main))
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.execution_version import bind_exploration
    from ui_test_core.suite import selected_suite

    root = tmp_path / "project"
    root.mkdir()
    settings = dict(recent_per_branch=0, retention_days=0, archive_destination=str(tmp_path / "media"))
    (root / "governance-settings.json").write_text(json.dumps(settings), encoding="utf8")
    suite = selected_suite()
    report = suite.load_package("execution-report")
    review = suite.load_package("review")
    folder = ProjectLayout(root).reserve_run("midscene", "H2")
    step = dict(step_id="S1", action="核对详情", expected_result="已完成", operation="read", status="passed",
                page_result=dict(status="passed", actual="已完成"), actual_result="已完成", images=[],
                findings=[dict(status="pending", occurrence_id="F1", source="侧栏", impact="可能延迟",
                               recommendation="核实是否影响结果")])
    case = dict(run_id="H2", case_id="Read", branch_id="main", attempt_ref="one", steps=[step],
                start_module="详情", status="observed", dispatch_count=0,
                final_passed=False, progress="complete", attempt_progress="complete")
    case["binding"] = bind_exploration(root, dict(node_id="Read", selected_plan={"check": "details"}))
    case["version"] = case["binding"]["version"]
    stamp = "2024-01-01T00:00:00Z"
    batch = dict(run_id="H2", stage="midscene", cases=[case], started_at=stamp, ended_at=stamp)
    report.deliver_observations(suite, batch, folder)
    state = review.review_anomalies(folder)
    group, = state["groups"]
    reply = dict(run_id="H2", source_sha256=state["source_sha256"], revision=0,
                 group_id=group["group_id"], displayed=["F1"], selected=["F1"],
                 decision="unrelated", reply_id="local-a", basis="独立样本复核", revise=False)
    review.decide_anomalies(folder, reply)
    assert (folder / "step-evidence.json").is_file()
    assert list(folder.glob("review-*.snapshot"))
    return root, folder


def preview(root):
    from ui_test_core.retention_preview import build_preview
    return build_preview(root)["stages"]["H2"]


def test_history_reachable_from_sealed_stage(revised):
    from ui_test_core.retention_preview import publish_preview
    from ui_test_core.stage_archive import approve, archive, verify_archive

    root, folder = revised
    row = preview(root)
    assert row["decision"] == "candidate"
    held = {root / key for key in row["files"]}
    for path in [folder / "step-evidence.json", folder / "anomaly-decisions.json", *folder.glob("review-*.snapshot")]:
        assert path in held, path.name
    ticket = approve(root, publish_preview(root).stem, ["H2"])
    plan = read(archive(root, ticket.stem))["stages"]["H2"]
    assert plan["status"] == "verified", plan["reasons"]
    manifest = verify_archive(Path(plan["archive_dir"]))
    assert manifest["verification"]["review"]["revision"] == 1
    assert manifest["verification"]["review"]["summary"]["passed"] == 1


@pytest.mark.parametrize("defect", ["lost-decision", "altered-history", "broken-revisit", "wrong-steps"])
def test_unverified_history_is_not_eligible(revised, defect):
    root, folder = revised
    if defect == "lost-decision":
        (folder / "anomaly-decisions.json").rename(root / "withheld")
    elif defect == "altered-history":
        next(folder.glob("review-*.snapshot")).write_bytes(b"unrelated")
    elif defect == "broken-revisit":
        (folder / ("revisit-" + "a"*36 + ".json")).write_text("{}", encoding="utf8")
    else:
        (folder / "step-evidence.json").write_text("{}", encoding="utf8")
    row = preview(root)
    assert row["decision"] == "review" and not row["proposed_release"]
    assert any(reason["code"] == "unverified" for reason in row["reasons"])


def test_restore_archived_revision_outside_the_source_project(revised):
    """Exercise the fixture's own approval in pytest's new, disposable directory."""
    from ui_test_core.retention_preview import publish_preview
    from ui_test_core.stage_archive import approve, archive, verify_archive
    from ui_test_core.stage_release import release
    from ui_test_core.archive_history import restore_stage

    from ui_test_core.suite import selected_suite

    root, folder = revised
    report = selected_suite().load_package("execution-report")
    stage = folder / "stage.json"
    original = (folder / "observations.json").read_bytes()
    report.request_review(stage, ["business", "appearance"])
    first = report.review_delivery(stage)
    portable = root.parent / "before.html"
    report.export_portable(stage, portable)
    old_copy = portable.read_bytes()
    updated = report.rebuild_daily(stage, amendment={
        "version": first["review_version"], "anchor": "case-1-step-1", "expected_result": "办理完毕",
        "basis": "隔离审阅预期修订"
    })
    assert updated["review_version"] != first["review_version"]
    assert updated["report_html"] == first["report_html"]
    assert report.review_status(stage)["pending"] == ["business", "appearance"]
    assert (folder / "observations.json").read_bytes() == original
    record = read(stage)
    snapshots = {p.name: p.read_bytes() for p in folder.glob("*.snapshot")}
    journal = (folder / "anomaly-decisions.json").read_bytes()
    assert any(k.startswith("prior-") for k in snapshots)
    preview_id = publish_preview(root).stem
    aid = approve(root, preview_id, ["H2"]).stem
    package = read(archive(root, aid))["stages"]["H2"]
    assert package["status"] == "verified"
    manifest = verify_archive(Path(package["archive_dir"]))
    assert sorted(snapshots) == manifest["verification"]["evidence_history"]
    assert read(release(root, aid))["stages"]["H2"]["status"] == "released"
    assert not (folder / "stage.json").exists()
    target = root.parent / "reader"
    restored = restore_stage(root, "H2", target)
    assert restore_stage(root, "H2", target) == restored
    assert verify_archive(restored.parent) == manifest
    entry = restored.parent / record["report_ref"]
    assert "../../index.html" in entry.read_text("utf8")
    assert "答复历史 1 次" in restored.read_text("utf8")
    assert "隔离审阅预期修订" in restored.read_text("utf8")
    assert portable.read_bytes() == old_copy
    assert not stage.exists()
    for name, content in {**snapshots, "anomaly-decisions.json": journal}.items():
        ref = (folder / name).relative_to(root).as_posix()
        packed = manifest["files"][ref]["archived_ref"]
        assert (restored.parent / packed).read_bytes() == content
        assert not (folder / name).exists()


@pytest.mark.parametrize("wrong", ["prefix", "body", "route"])
def test_snapshot_belongs_to_the_exact_stage_header(revised, wrong):
    from hashlib import sha256
    root, folder = revised
    original = next(folder.glob("review-*.snapshot")).read_text("utf8")
    if wrong == "route":
        changed = original.replace("Midscene 探索报告", "Chrome DevTools MCP 探索报告")
    else:
        changed = original.replace("H2", "H20" if wrong == "prefix" else "B9")
        if wrong == "body":
            changed = changed.replace("</body>", "<aside>H2</aside></body>")
    assert changed != original
    data = changed.encode()
    (folder / ("review-" + sha256(data).hexdigest()[:24] + ".snapshot")).write_bytes(data)
    assert preview(root)["decision"] == "review"
