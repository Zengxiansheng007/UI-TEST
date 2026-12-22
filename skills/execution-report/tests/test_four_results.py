"""Controlled sealed adapter samples. No live browser, customer or network."""
from hashlib import sha256
import json
from pathlib import Path

from test_chrome_progress import sample, chrome
from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite


def fixture(project, scenario="pass", *, versioned=True):
    plan, receipt = sample(scenario)
    folder = ProjectLayout(project).reserve_run("explore-chrome", "readonly", exclusive=True)
    batch = chrome["build_batch"](folder, plan, "approved", receipt)
    case, = batch["cases"]
    if versioned:
        case["original_requirements"] = dict(
            version="1.3", source="approved.md#C1", case_id=case["case_id"],
            steps=[dict(step_id=s["step_id"], action=s["intent"], operation=s["action"],
                        expected_result=s["expected_result"],
                        result_checks=[dict(id="page_result", selector=s["verify"]["visible"]["selector"],
                                            expected=s["verify"]["visible"]["text"])]) for s in plan["steps"]])
    return folder, batch, case


def deliver(folder, batch, *, trusted=True):
    suite = selected_suite()
    if trusted:
        digest = sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()
        (folder / ".chrome-projection.sha256").write_text(digest, encoding="ascii")
    delivery = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    assert summary.get("assessment_summary") == delivery.get("assessment_summary")
    return summary, Path(delivery["report_html"]).read_text("utf8")


def test_approved_assertions_and_real_reads(tmp_path):
    folder, batch, case = fixture(tmp_path)
    summary, html = deliver(folder, batch)
    assessment = summary["cases"][0]["assessment"]
    assert assessment["progress"] == "complete"
    assert assessment["business"] == "passed"
    assert summary["assessment_summary"]["passed"] == 1
    assert "approved.md#C1" in html and "业务结果 · 通过" in html
    assert assessment["steps"][0]["checks"][0]["actual"] == "Expected title"


def lookup(project):
    from importlib import import_module

    api = selected_suite().load_package("run-catalog")
    result = import_module(api.__name__ + ".lookup").lookup(project, stage="readonly", read_only=True)
    match, = result["matches"]
    return match


def test_omissions_failure_technical_and_directory(tmp_path):
    folder, batch, case = fixture(tmp_path, "middle")
    checks = case["original_requirements"]["steps"][-1]["result_checks"]
    checks.extend([dict(id="required", expected=False), dict(id="timing", kind="technical", expected=20),
                   dict(id="debug", kind="diagnostic", expected=True)])
    summary, html = deliver(folder, batch)
    assessment = summary["cases"][0]["assessment"]
    assert assessment["business"] == "failed"
    assert assessment["evidence"]["gaps"] == ["details / required"]
    assert assessment["evidence"]["technical"] == ["details / timing"]
    assert "未取得" in html and "指定技术检查" in html and "按需诊断" in html
    match = lookup(tmp_path)
    assert match["assessment_summary"] == summary["assessment_summary"]
    assert match["attempts"][0]["assessment"] == assessment
    assert match["cases"][0]["business"] == "failed"
    assert match["review"]["summary"]["passed"] == 0


def test_end_with_missing_result_and_untrusted_import(tmp_path):
    folder, batch, case = fixture(tmp_path)
    case["original_requirements"]["steps"][-1]["result_checks"].append(dict(id="required", expected=False))
    summary, html = deliver(folder, batch)
    assert summary["summary"]["passed"] == 0
    assert summary["assessment_summary"]["undetermined"] == 1
    assert "业务结果 · 未判定" in html
    assert lookup(tmp_path)["attempts"][0]["assessment"]["progress"] == "complete"
    (folder / ".chrome-projection.sha256").write_text("broken", encoding="ascii")
    assert lookup(tmp_path)["attempts"][0]["assessment"]["steps"][0]["checks"][0]["status"] == "unreadable"


def test_old_original_rebuild_preserves_judgment(tmp_path):
    folder, batch, case = fixture(tmp_path, versioned=False)
    summary, html = deliver(folder, batch)
    before = (folder / "observations.json").read_bytes()
    rebuilt = selected_suite().load_package("execution-report").rebuild(folder / "observations.json", None, tmp_path / "copy")
    after = json.loads(Path(rebuilt["execution_summary"]).read_bytes())
    assert summary["summary"]["passed"] == after["summary"]["passed"] == 1
    assert "assessment_summary" not in after and "assessment_summary" not in lookup(tmp_path)
    assert (folder / "observations.json").read_bytes() == before


def test_false_and_zero_not_replaced_by_planned_values(tmp_path):
    folder, batch, case = fixture(tmp_path)
    original = case["original_requirements"]["steps"][0]
    original["result_checks"] = [dict(id="inactive", expected=False), dict(id="count", expected=0),
                                 dict(id="timing", expected=10, kind="technical")]
    step = case["steps"][0]
    step["results"] = [dict(result_id="inactive", actual=False, expected=False, status="passed", evidence="first"),
                       dict(result_id="count", actual=0, expected=0, status="passed", evidence="second")]
    summary, html = deliver(folder, batch)
    assert summary["assessment_summary"]["passed"] == 1
    assert "实际 false" in html and "实际 0" in html
    assert html.count("inactive") == 1
    assert "指定技术检查未满足 title / timing" in html
    assert "业务结果 · 通过" in (tmp_path / "index.html").read_text("utf8")
    rebuilt = selected_suite().load_package("execution-report").rebuild(folder / "observations.json", None, tmp_path / "new")
    assert json.loads(Path(rebuilt["execution_summary"]).read_bytes())["cases"] == summary["cases"]


def test_retry_and_interruption_keep_failed_attempt(tmp_path):
    folder, batch, case = fixture(tmp_path, "middle")
    plan, receipt = sample("pass")
    retry, = chrome["build_batch"](folder, plan, "approved", receipt)["cases"]
    retry.update(attempt_ref="retry", original_requirements=case["original_requirements"])
    batch["cases"].append(retry)
    summary, html = deliver(folder, batch)
    assert "1 条用例 · 2 次尝试" in html
    assert summary["assessment_summary"]["failed"] == 1
    assert [a["assessment"]["business"] for a in summary["cases"]] == ["failed", "passed"]
    assert len(lookup(tmp_path)["cases"]) == 1


def test_no_attempt_has_no_synthesized_facts(tmp_path):
    folder, batch, case = fixture(tmp_path, "early")
    summary, html = deliver(folder, batch)
    assert summary["assessment_summary"]["not_started"] == 1
    match = lookup(tmp_path)
    assert not match["attempts"]
    assert match["cases"][0]["assessment"]["business"] == "not_started"
    assert all(s["checks"][0]["status"] == "not-run" for s in match["cases"][0]["assessment"]["steps"])


def test_interrupted_after_proven_failure(tmp_path):
    folder, batch, case = fixture(tmp_path, "lost")
    summary, html = deliver(folder, batch)
    assert summary["assessment_summary"]["interrupted"] == 1
    assert summary["assessment_summary"]["failed"] == 1
    assert "业务结果 · 失败" in html


def test_interrupted_before_first_assertion(tmp_path):
    folder, batch, case = fixture(tmp_path, "wrong")
    summary, html = deliver(folder, batch)
    assert summary["assessment_summary"]["interrupted"] == 1
    assert summary["assessment_summary"]["undetermined"] == 1
    assert "业务结果 · 未判定" in html


def test_success_claim_alone_cannot_be_upgraded(tmp_path):
    folder, batch, case = fixture(tmp_path)
    summary, html = deliver(folder, batch, trusted=False)
    assert summary["assessment_summary"]["undetermined"] == 1
    assert "符合预期" not in html.split('id="acceptance">')[1].split("</section>")[0]
    assert "passed · 符合预期" not in html


def test_technical_only_cannot_prove_explicit_business_expectation(tmp_path):
    folder, batch, case = fixture(tmp_path)
    for step in case["original_requirements"]["steps"]:
        step["expected_result"] = "The title must match"
        step["result_checks"] = [dict(id="timing", expected=3, kind="technical")]
    summary, _ = deliver(folder, batch)
    assert summary["assessment_summary"]["undetermined"] == 1
    assert summary["assessment_summary"]["passed"] == 0


def test_invalid_receipt_does_not_earn_a_pass(tmp_path):
    folder, batch, case = fixture(tmp_path)
    case["steps"][0]["action_receipt_ref"] = " "
    case["steps"][1]["verification_actor"] = "external"
    summary, _ = deliver(folder, batch)
    assert summary["assessment_summary"]["undetermined"] == 1
    assert summary["assessment_summary"]["business_gaps"] == 2


def test_extra_pending_review_does_not_block_established_business(tmp_path):
    folder, batch, case = fixture(tmp_path)
    case["steps"][0]["findings"] = [
        dict(occurrence_id="E1", status="pending", source="sidebar", impact="refresh",
             recommendation="confirm", observed_step_id="title", source_step_id="title",
             image_missing_reason="transient")]
    summary, html = deliver(folder, batch)
    assert summary["assessment_summary"]["passed"] == 1
    assert summary["assessment_summary"]["pending_occurrences"] == 1
    assert lookup(tmp_path)["assessment_summary"] == summary["assessment_summary"]
