"""Controlled host receipts only. No agents or browser actions in these tests."""
import json
from pathlib import Path

import pytest

from test_business_review import publish


@pytest.mark.parametrize("route", ["midscene", "explore-chrome"])
def test_first_delivery_requests_nothing_and_single_request_never_counts_as_two(tmp_path, route):
    engine, delivery = publish(tmp_path, route)
    stage = Path(delivery["stage_record"])
    page = Path(delivery["report_html"])
    state = engine.review_status(stage)
    assert state["states"] == dict(business="not_requested", appearance="not_requested")
    assert not state["pending"] and not state["requested"] and not state["qualified"]
    assert "业务判定未请求" in page.read_text("utf8") and "双检未通过" not in page.read_text("utf8")
    asked = engine.request_review(stage, ["appearance"])
    assert asked["pending"] == asked["requested"] == ["appearance"]
    assert "报告格式已请求未完成" in page.read_text("utf8")
    unavailable = engine.review_unavailable(stage, "appearance", reason="缺少可用上下文")
    assert unavailable["states"] == dict(business="not_requested", appearance="unavailable")
    before = page.read_bytes()
    assert unavailable == engine.refresh_status(stage) == engine.request_review(stage, ["appearance"])
    assert before == page.read_bytes()
    assert unavailable["version"] == state["version"]
    assert unavailable["effective_passed"] == state["effective_passed"]
    assert "缺少可用上下文" in before.decode()


def pair(tmp_path, engine, stage, *, label, cases=2):
    from test_appearance_review import fixture_opinion
    delivery = engine.review_delivery(stage)
    files = tmp_path / ("appearance-" + label)
    packet = engine.prepare_appearance_review(delivery, files)
    task = json.loads(Path(packet["input"]).read_bytes())
    look = fixture_opinion(task)
    directory = tmp_path / ("business-" + label)
    packet = engine.prepare_business_review(delivery, directory)
    facts = json.loads(Path(packet["blind"]).read_bytes())
    assert len(facts["cases"]) == len(task["cases"]) == cases
    first = dict(version=facts["version"])
    for kind in ("cases", "steps"):
        first[kind] = [dict(anchor=row["anchor"], basis="仅核已读回的本步对象", verdict="passed",
                            evidence=[row["anchor"].split("-step-")[0] + "-step-1/readback"])
                       for row in facts[kind]]
    context = "business-" + label
    seal = engine.seal_business_review(delivery, directory, first, reviewer=context)
    comparison = dict(seal=seal["seal"], version=facts["version"])
    for kind in ("cases", "steps"):
        comparison[kind] = [dict(anchor=r["anchor"], basis="已读回本步", difference="agree") for r in facts[kind]]
    partial = engine.receive_review(stage, "appearance", files, look, context="format-" + label,
                                    dispatch="dispatch-f-" + label)
    assert not partial["qualified"] and partial["pending"] == ["business"]
    return engine.receive_review(stage, "business", directory, comparison, context=context,
                                 dispatch="dispatch-b-" + label)


@pytest.mark.parametrize("route", ["midscene", "explore-chrome"])
def test_two_attempts_unchanged_scope_survives_and_only_changed_case_is_sent(tmp_path, route):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    rows = [sample(n, verdict=None) for n in (1, 2)]
    for i, row in enumerate(rows):
        row["steps"][0]["page_result"]["actual"] = f"对象{i}已受理"
    delivery = deliver(suite, tmp_path / "source", rows, route)
    stage = Path(delivery["stage_record"])
    engine.request_review(stage, ["business", "appearance"])
    first = pair(tmp_path, engine, stage, label="initial")
    assert first["states"] == {"business": "checked", "appearance": "checked"}
    engine.rebuild_daily(stage, amendment=dict(anchor="case-1-step-1", version=first["version"],
                                              expected_result="对象0已受理", basis="受控修订"))
    status = engine.review_status(stage)
    assert status["pending"] == ["business", "appearance"]
    for role in status["requested"]:
        assert status["retained"][role] == ["case-2", "case-2-step-1"]
        assert "case-1-step-1" in status["invalidated"][role]
        assert status["results"][role]["coverage"]["steps"] == 1
    assert "失效范围" in Path(delivery["report_html"]).read_text("utf8")
    current = pair(tmp_path, engine, stage, label="recheck", cases=1)
    assert current["states"] == first["states"] and not current["pending"]
    assert current["results"]["business"]["coverage"]["steps"] == 2
    assert current == engine.refresh_status(stage)


@pytest.mark.parametrize("route", ["midscene", "explore-chrome"])
def test_catalog_follows_registered_request_and_keeps_batch_answers_separate(tmp_path, route):
    from importlib import import_module
    from ui_test_core.suite import selected_suite
    from test_decisions import deliver, sample
    suite = selected_suite()
    report = suite.load_package("execution-report")
    project = tmp_path / "source"
    delivery = deliver(suite, project, [sample(1)], route)
    catalog = suite.load_package("run-catalog")
    lookup = import_module(catalog.__name__ + ".lookup").lookup
    before = lookup(project, stage="B1", read_only=True)["matches"][0]
    assert before["independent_review"]["requested"] == []
    stage = Path(delivery["stage_record"])
    report.request_review(stage, ["business"])
    report.review_unavailable(stage, "business", reason="等待原件", incomplete=True)
    state = report.review_status(stage)
    after = lookup(project, stage="B1", read_only=True)["matches"][0]
    assert after["review"] == before["review"]
    assert after["independent_review"]["states"] == state["states"]
    assert after["independent_review"]["version"] == state["version"]
    assert after["independent_review"]["pending"] == ["business"]
    catalog.refresh_catalog(project)
    assert "业务判定已请求未完成" in (project / "index.html").read_text("utf8")


def test_blind_input_binds_current_requirement_object_actor_and_typed_observation(tmp_path):
    from test_four_results import fixture, deliver
    from ui_test_core.suite import selected_suite
    (tmp_path / "source").mkdir()
    folder, batch, case = fixture(tmp_path / "source")
    step = case["steps"][0]
    step["object_id"] = "X-200"
    step["business_data"] = {"操作人": "林嘉〔07〕", "收件人": "林嘉〔08〕"}
    deliver(folder, batch)
    report = selected_suite().load_package("execution-report")
    stage = folder / "stage.json"
    report.request_review(stage, ["business"])
    task = report.prepare_business_review(report.review_delivery(stage), tmp_path / "blind")
    data = json.loads(Path(task["blind"]).read_bytes())
    fact = data["steps"][0]
    assert fact["object_id"] == "X-200" and fact["requirement_source"] == "approved.md#C1"
    assert fact["business_data"]["操作人"] != fact["business_data"]["收件人"]
    assert fact["action_actor"] == step["action_actor"]
    assert fact["assertions"][0]["actual"] == "Expected title"
    assert "status" not in fact["assertions"][0] and "business" not in fact


def test_unrequested_or_conflicting_review_cannot_change_business(tmp_path):
    from test_business_review import opinion
    from test_decisions import sample, deliver
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    report = suite.load_package("execution-report")
    row = sample(1, verdict=None)
    row["steps"][0].update(expected_result="已送达", page_result=dict(actual="仅已受理", status="passed"))
    delivery = deliver(suite, tmp_path / "source", [row], "midscene")
    stage = Path(delivery["stage_record"])
    before = report.review_status(stage)
    with pytest.raises(ValueError, match="NOT_REQUESTED"):
        report.review_unavailable(stage, "business", reason="未要求")
    report.request_review(stage, ["business"])
    folder = tmp_path / "independent"
    version = report.prepare_business_review(delivery, folder)["version"]
    seal = report.seal_business_review(delivery, folder, opinion(version), reviewer="independent")
    current = report.receive_review(stage, "business", folder, opinion(version, seal=seal["seal"]),
                                    context="independent", dispatch="dispatch-A")
    assert current["effective_passed"] == before["effective_passed"] == 1
    assert current["states"] == dict(business="issues", appearance="not_requested")
    assert current["groups"] and not current["qualified"]
    assert not current["verified_passed"]


def test_formal_rebuild_still_requires_both_does_not_change_v5(tmp_path):
    from ui_test_core.suite import selected_suite
    report = selected_suite().load_package("execution-report")
    rows = [dict(case_id="V5", node_id="V5", status="failed", run_result_hash="controlled",
                 steps=[dict(step_id="last", action="末步断言", status="failed")])]
    for name in ("first", "rebuilt"):
        delivery = report.publish_stage_report("playwright", "formal", rows, tmp_path / name)
        text = Path(delivery["report_html"]).read_text("utf8")
        assert "业务判定已请求未完成" in text and "报告格式已请求未完成" in text and "双检未完成" in text
        case, = json.loads(Path(delivery["execution_summary"]).read_bytes())["cases"]
        assert (case["status"], case["run_result_hash"]) == ("failed", "controlled")


def test_rebuild_copy_keeps_explicit_dual_request_and_prior_material(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    delivery = deliver(suite, tmp_path / "source", [sample(1, verdict=None)], "midscene")
    stage = Path(delivery["stage_record"])
    prior = engine.request_review(stage, ["business", "appearance"])
    engine.rebuild_daily(stage, amendment=dict(anchor="case-1-step-1", version=prior["version"],
                                              expected_result="对象已归档", basis="原稿修订"))
    page = Path(delivery["report_html"])
    before = page.read_bytes()
    rebuilt = engine.rebuild(delivery["observations"], None, tmp_path / "copy")
    text = Path(rebuilt["report_html"]).read_text("utf8")
    assert "双检未完成" in text and "对象已归档" in text
    assert page.read_bytes() == before


def test_notice_for_missing_reviewer_after_partial_invalidation_keeps_unchanged_coverage(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    rows = [sample(n, verdict=None) for n in (1, 2)]
    for row in rows:
        row["steps"][0]["page_result"]["actual"] = "已受理"
    delivery = deliver(suite, tmp_path / "project", rows, "midscene")
    stage = Path(delivery["stage_record"])
    engine.request_review(stage, ["business", "appearance"])
    first = pair(tmp_path, engine, stage, label="first")
    engine.rebuild_daily(stage, amendment=dict(anchor="case-1-step-1", version=first["version"],
                                              expected_result="已受理", basis="修订"))
    latest = engine.review_unavailable(stage, "appearance", reason="无法打开本次副本")
    assert latest["states"]["appearance"] == "unavailable" and not latest["qualified"]
    assert latest["results"]["appearance"]["coverage"]["cases"] == 1
    assert latest["retained"]["appearance"] == ["case-2", "case-2-step-1"]
