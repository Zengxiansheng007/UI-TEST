"""Approved local evidence only. Contract doubles do not certify a human or independent role."""
from pathlib import Path
import json

import pytest

from test_portable_report import published


def test_export_is_a_distinct_review_of_the_actual_embedded_edition(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, _ = published(project)
    target = tmp_path / "portable.html"
    stage = folder / "stage.json"
    exported = engine.export_portable(stage, target)
    daily = engine.review_status(stage)
    assert exported["review_version"] != daily["version"]
    assert exported["business_reused"] is False
    assert "便携格式待校验" in target.read_text("utf8")
    project.rename(tmp_path / "hidden")
    assert engine.inspect_portable(target)["review_version"] == exported["review_version"]
    ref = engine.prepare_portable_review(target, tmp_path / "review")
    task = json.loads(Path(ref["input"]).read_bytes())
    assert len(task["images"]) == 5 and len(task["steps"]) == 2 and not task["missing"]
    raw = target.read_bytes()
    target.write_bytes(raw.replace(b"data:image/gif;base64,", b"data:image/gif;base64,A", 1))
    with pytest.raises(ValueError, match="PORTABLE"):
        engine.inspect_portable(target)


def test_view_and_rebuild_keep_current_status_but_an_explicit_expectation_changes_both_packets(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    report = suite.load_package("execution-report")
    delivery = deliver(suite, tmp_path / "source", [sample(1, verdict=None)], "midscene")
    stage = Path(delivery["stage_record"])
    original = Path(delivery["observations"]).read_bytes()
    first = report.request_review(stage, ["business", "appearance"])
    assert first == report.refresh_status(stage)
    amendment = dict(version=first["version"], anchor="case-1-step-1", expected_result="已退回", basis="受控预期修订")
    latest = report.rebuild_daily(stage, amendment=amendment)
    assert latest["report_html"] == delivery["report_html"] and latest["review_version"] != first["version"]
    assert report.review_status(stage)["pending"] == ["business", "appearance"]
    assert report.rebuild_daily(stage)["review_version"] == latest["review_version"]
    assert Path(delivery["observations"]).read_bytes() == original
    assert "复核预期 已退回" in Path(delivery["report_html"]).read_text("utf8")
    with pytest.raises(ValueError, match="AMENDMENT"):
        report.rebuild_daily(stage, amendment=amendment)


def test_portable_uses_only_same_daily_business_and_requires_a_new_format_context(tmp_path):
    from test_appearance_review import fixture_opinion
    from test_business_review import opinion, publish

    engine, delivery = publish(tmp_path)
    stage = Path(delivery["stage_record"])
    engine.request_review(stage, ["business", "appearance"])
    folder = tmp_path / "business"
    version = engine.prepare_business_review(delivery, folder)["version"]
    verdict = opinion(version)
    for row in verdict["cases"] + verdict["steps"]:
        row["verdict"] = "passed"
    seal = engine.seal_business_review(delivery, folder, verdict, reviewer="blind")
    comparison = opinion(version, seal=seal["seal"])
    for row in comparison["cases"] + comparison["steps"]:
        row["difference"] = "agree"
    engine.receive_review(stage, "business", folder, comparison, context="blind", dispatch="host-B")
    daily = tmp_path / "format"
    ref = engine.prepare_appearance_review(delivery, daily)
    reply = fixture_opinion(json.loads(Path(ref["input"]).read_bytes()))
    engine.receive_review(stage, "appearance", daily, reply, context="daily", dispatch="host-D")
    target = tmp_path / "first.html"
    data = engine.export_portable(stage, target)
    assert data["business_reused"]
    assert "报告格式已通过" not in target.read_text("utf8")
    before = target.read_bytes()
    packet = tmp_path / "review"
    task = engine.prepare_portable_review(target, packet)
    assert task["version"] != version
    response = fixture_opinion(json.loads(Path(task["input"]).read_bytes()))
    final = tmp_path / "checked.html"

    def collect(ctx, opinion):
        return engine.receive_portable_review(target, packet, opinion, final, context=ctx, dispatch="host-P")

    with pytest.raises(ValueError, match="INDEPENDENT"):
        collect("daily", response)
    with pytest.raises(ValueError, match="APPEARANCE"):
        collect("other", reply)
    assert collect("other", response)["appearance_checked"]
    assert target.read_bytes() == before
    assert engine.inspect_portable(final)["daily_version"] == version
    assert "便携格式已校验" in final.read_text("utf8")


def test_partial_legacy_summary_is_read_only_and_conflicts_still_block(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    delivery = deliver(suite, tmp_path / "project", [sample(1, verdict=None)], "midscene")
    summary = Path(delivery["execution_summary"])
    raw = json.loads(summary.read_bytes())
    raw.pop("page_quality")
    raw["summary"] = {"completed": 1, "passed": 1}
    summary.write_text(json.dumps(raw), "utf8")
    before = summary.read_bytes()
    copied = engine.rebuild(delivery["observations"], None, tmp_path / "copy")
    assert json.loads(Path(copied["execution_summary"]).read_bytes())["summary"]["passed"] == 1
    assert summary.read_bytes() == before
    for n, conflict in enumerate([dict(raw, summary={"completed": 1, "passed": 0}),
                                  dict(raw, anomaly_review={"revision": 1}),
                                  dict(raw, cases=[dict(raw["cases"][0], final_passed=False)])]):
        summary.write_text(json.dumps(conflict), "utf8")
        with pytest.raises(ValueError, match="SYNC"):
            engine.rebuild(delivery["observations"], None, tmp_path / f"bad-{n}")


def test_missing_legacy_binding_is_explained_and_never_promoted(tmp_path):
    from test_business_review import publish
    engine, delivery = publish(tmp_path)
    index = Path(delivery["evidence_index"])
    data = json.loads(index.read_bytes())
    data.pop("review_material")
    index.write_text(json.dumps(data), "utf8")
    before = Path(delivery["report_html"]).read_bytes()
    with pytest.raises(ValueError, match="LEGACY_UNBOUND"):
        engine.review_status(delivery["stage_record"])
    assert Path(delivery["report_html"]).read_bytes() == before


def test_original_scope_and_same_link_survive_an_amended_reissue(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    first = sample(1, verdict=None)
    second = dict(sample(2, verdict=None), start_module="其他模块")
    delivery = deliver(suite, tmp_path / "source", [first, second], "midscene")
    stage = Path(delivery["stage_record"])
    page = Path(delivery["report_html"])
    alt = next((tmp_path / "source/report/其他模块").glob("*.html"))
    assert suite.load_package("review").review_anomalies(alt)["run_id"] == "B1"
    amendment = dict(version=delivery["review_version"], anchor="case-1-step-1", expected_result="未办理", basis="合成")
    revised = engine.rebuild_daily(stage, amendment=amendment)
    original = Path(delivery["observations"])
    retry = engine.deliver_observations(suite, json.loads(original.read_bytes()), stage.parent, archived=True)
    assert retry["review_version"] == revised["review_version"]
    assert retry["report_html"] == str(page) and "未办理" in page.read_text("utf8")
    assert suite.load_package("review").review_anomalies(alt)["run_id"] == "B1"


def test_relocated_daily_rebuild_never_uses_the_old_absolute_source(tmp_path):
    import shutil
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    old, new = tmp_path / "old-product", tmp_path / "restored-product"
    delivery = deliver(suite, old, [sample(1, verdict=None)], "midscene")
    shutil.copytree(old, new)
    old.rename(tmp_path / "retained")
    stage = new / Path(delivery["stage_record"]).relative_to(old)
    fresh = engine.rebuild_daily(stage)
    original = stage.with_name("observations.json")
    assert original.read_bytes() == (tmp_path / "retained" / original.relative_to(new)).read_bytes()
    data = json.loads(Path(fresh["evidence_index"]).read_bytes())
    assert Path(data["cases"][0]["source"]) == original
    assert "old-product" not in Path(fresh["report_html"]).read_text("utf8")
    engine.export_portable(stage, tmp_path / "packed.html")
    assert "restored-product" not in (tmp_path / "packed.html").read_text("utf8")


def test_export_retains_same_version_business_despite_original_auxiliary_gap(tmp_path):
    from test_business_review import opinion, publish

    engine, delivery = publish(tmp_path, images=[dict(point="locator", role="ordinary",
                                                      support="context", missing_reason="capture-timeout")])
    stage = Path(delivery["stage_record"])
    engine.request_review(stage, ["business"])
    folder = tmp_path / "business"
    version = engine.prepare_business_review(delivery, folder)["version"]
    verdict = opinion(version)
    for row in verdict["cases"] + verdict["steps"]:
        row["verdict"] = "passed"
    seal = engine.seal_business_review(delivery, folder, verdict, reviewer="reader")
    comparison = opinion(version, seal=seal["seal"])
    for row in comparison["cases"] + comparison["steps"]:
        row["difference"] = "agree"
    accepted = engine.receive_review(stage, "business", folder, comparison, context="reader", dispatch="host-B")
    assert accepted["states"]["business"] == "checked"
    before = Path(delivery["report_html"]).read_bytes()
    result = engine.export_portable(stage, tmp_path / "gap.html")
    assert result["business_reused"] and result["missing"] == 1
    data = engine.inspect_portable(result["report_html"])
    assert data["daily_version"] == data["business"]["version"] == version
    assert data["images"][0]["export_issue"] == "执行时缺图 · capture-timeout"
    assert "便携格式待校验" in Path(result["report_html"]).read_text("utf8")
    assert Path(delivery["report_html"]).read_bytes() == before
