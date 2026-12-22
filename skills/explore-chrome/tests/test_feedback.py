"""A controlled, network-free run through the Chrome publisher and the daily report."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import pytest


HERE = Path(__file__).parent
chrome = runpy.run_path(str(HERE.parent / "scripts/publish.py"))


def sample(variant="observe", *reserved):
    pair = json.loads(subprocess.check_output(["node", str(HERE / "feedback.test.cjs"), variant, *reserved], timeout=20))
    plan = dict(run_id="feedback", approval_ref="test", target_url=pair["binding"]["url"],
                case_id="C", branch_id="A", attempt_ref="one", steps=[pair["step"]])
    receipt = dict(run_id="feedback", binding=pair["binding"], steps=[pair["row"]],
                   plan_sha256="approved", started_at="2026-12-12T12:10:01+08:00",
                   ended_at="2026-12-12T12:12:01+08:00")
    return plan, receipt


@pytest.mark.parametrize("variant,status,label", [("observe", "pending", "待确认"), ("strict", "failed", "明确失败")])
def test_flash_is_separate_from_business_and_survives_reissue(tmp_path, monkeypatch, variant, status, label):
    main = HERE.parents[1] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = sample(variant)
    source = tmp_path / "plan.json"
    source.write_bytes(json.dumps(plan).encode())
    receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    ready = chrome["prepare"](suite, tmp_path, source, receipt["plan_sha256"])
    receipt["steps"] = sample(variant, ready["output"], receipt["plan_sha256"])[1]["steps"]
    proof = tmp_path / "receipt.json"
    proof.write_bytes(json.dumps(receipt).encode())
    delivery = chrome["seal"](suite, tmp_path, proof)
    batch = json.loads(Path(delivery["observations"]).read_bytes())
    assert batch["summary"] == {"completed": 1, "passed": 0}
    case, = batch["cases"]
    assert case["status"] == "blocked"
    step, = case["steps"]
    assert step["status"] == "passed"
    finding, = step["findings"]
    assert finding["status"] == status and finding["duration_ms"] >= 0
    assert finding["source_step_id"] == "check" and finding["image_missing_reason"]
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    for line in ("T-02 completed", "flash", "移除", label, "执行完整 1 · 最终通过 0", finding["occurrence_id"]):
        assert line in html
    assert "private hidden" not in html
    assert chrome["seal"](suite, tmp_path, proof)["report_html"] == delivery["report_html"]


def test_only_verified_prior_action_can_explain_a_late_signal(tmp_path):
    import copy
    plan, receipt = sample("strict")
    current, row = plan["steps"][0], receipt["steps"][0]
    current["feedback"]["source"] = "current"
    earlier, prior = copy.deepcopy((current, row))
    earlier["step_id"] = prior["step_id"] = prior["feedback"]["step_id"] = "earlier"
    earlier["feedback"]["source"] = "origin"
    prior["action_receipt_ref"] = "first"
    prior["feedback"]["events"] = []
    plan["steps"].insert(0, earlier)
    receipt["steps"].insert(0, prior)
    late = row["feedback"]
    for item in [late["coverage"], *late["events"], *late["actions"]]:
        for key in [k for k in item if k.endswith("_ms")]:
            item[key] += 1000
    batch = chrome["build_batch"](tmp_path, plan, "approved", receipt)
    original, next_step = batch["cases"][0]["steps"]
    assert not next_step.get("findings")
    late_item, = original["findings"]
    assert late_item["source_step_id"] == "earlier" and late_item["observed_step_id"] == "check"
    assert late_item["status"] == "pending"  # Never repair or change an expired assertion.
    assert original["status"] == next_step["status"] == "passed"


def test_publish_checks_trigger_scope_and_order_and_never_trusts_verdict(tmp_path):
    import copy
    plan, receipt = sample("strict")

    def change(mutate):
        altered = copy.deepcopy(receipt)
        mutate(altered["steps"][0])
        with pytest.raises(ValueError, match="E_CHROME_FEEDBACK"):
            chrome["build_batch"](tmp_path, plan, "approved", altered)
    absent = copy.deepcopy(receipt)
    absent["steps"][0].pop("feedback")
    case, = chrome["build_batch"](tmp_path, plan, "approved", absent)["cases"]
    assert not case["final_passed"]
    assert case["steps"][0]["monitoring"]["feedback"]["status"] == "missing"
    change(lambda row: row.update(findings=[]))
    change(lambda row: row["feedback"]["binding"].update(pageId=1))
    change(lambda row: row["feedback"]["document"].update(timeOrigin=111))
    change(lambda row: row["feedback"]["channels"][0].update(severity="info"))
    change(lambda row: row["feedback"]["events"][0].update(at_ms=-1))
    change(lambda row: row["feedback"]["events"][0].update(change="added"))
    change(lambda row: row["feedback"]["events"].reverse())
    change(lambda row: row["feedback"]["baseline"][1].update(text="hidden"))
    change(lambda row: row["feedback"]["actions"].clear())
    change(lambda row: row["feedback"]["actions"][0].update(tool="fill"))
    change(lambda row: row["feedback"]["coverage"].update(ended_ms=None))
    plan["steps"][0]["feedback"]["expectation"] = "pass"
    with pytest.raises(ValueError, match="E_CHROME_FEEDBACK"):
        chrome["validate_case"](plan)


@pytest.mark.parametrize("variant,expected", [("observe", "note"), ("strict", "insufficient")])
def test_unavailable_monitor_has_its_own_verdict(tmp_path, variant, expected):
    plan, receipt = sample(variant)
    feedback = receipt["steps"][0]["feedback"]
    feedback.update(events=[], baseline=[], actions=[], coverage=dict(started_ms=None, ended_ms=None, gap="unavailable", termination="complete"))
    batch = chrome["build_batch"](tmp_path, plan, "approved", receipt)
    case, = batch["cases"]
    assert case["final_passed"] == (expected == "note")
    finding, = case["steps"][0]["findings"]
    assert finding["status"] == expected and "unavailable" in finding["impact"]

@pytest.mark.parametrize("variant,verdicts", [
    ("success", ["note"]),
    ("success-other", ["note", "pending"]),
    ("success-flash", ["pending", "note"]),
])
def test_only_the_same_verified_status_node_is_expected(tmp_path, variant, verdicts):
    plan, receipt = sample(variant)
    batch = chrome["build_batch"](tmp_path, plan, "approved", receipt)
    case, = batch["cases"]
    assert [f["status"] for f in case["steps"][0]["findings"]] == verdicts
    assert case["final_passed"] == (variant == "success")


@pytest.mark.parametrize("source,expected", [("origin", "pending"), (None, "failed")])
def test_missing_event_source_does_not_prove_a_scoped_violation(tmp_path, source, expected):
    plan, receipt = sample("strict")
    if not source:
        plan["steps"][0]["feedback"].pop("source")
    for event in receipt["steps"][0]["feedback"]["events"]:
        event["source"] = None
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    item, = case["steps"][0]["findings"]
    assert item["status"] == expected and item["source_step_id"] is None


@pytest.mark.parametrize("variant", ["long", "recovery"])
def test_approved_poc_publishes_the_whole_message_or_a_safe_stop(tmp_path, monkeypatch, variant):
    main = HERE.parents[1] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = sample(variant)
    source = tmp_path / "plan.json"
    source.write_bytes(json.dumps(plan).encode())
    receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    poc = dict(project_group="demo", product="sample", system="review",
               environment="test", source="confirmed-test-data")
    ready = chrome["prepare"](suite, tmp_path, source, receipt["plan_sha256"], poc=poc)
    receipt["steps"] = sample(variant, ready["output"], receipt["plan_sha256"])[1]["steps"]
    proof = tmp_path / "receipt.json"
    proof.write_bytes(json.dumps(receipt).encode())
    delivery = chrome["seal"](suite, tmp_path, proof)
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    step, = json.loads(Path(delivery["observations"]).read_bytes())["cases"][0]["steps"]
    if variant == "long":
        assert step["status"] == "passed" and "原文结尾 037" in step["feedback"]["events"][0]["text"]
        assert "原文结尾 037" in html
    else:
        assert not step.get("action_receipt_ref") and step["status"] == "blocked"
        assert "凭据" in html and "flash" not in html
        assert all(not image.get("path") for image in step["images"])
        assert step["dispatch_count"] == 0
        case, = json.loads(Path(delivery["observations"]).read_bytes())["cases"]
        case["steps"][0].pop("poc_stop")
        with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
            suite.load_package("evidence").chrome_case_attempted(case, "/cases/0/steps")


def test_legacy_feedback_does_not_accept_invented_full_text(tmp_path):
    plan, receipt = sample()
    receipt["steps"][0]["feedback"]["events"][0]["text"] = "A" * 513
    with pytest.raises(ValueError, match="E_CHROME_FEEDBACK"):
        chrome["build_batch"](tmp_path, plan, "approved", receipt)


def test_reissue_keeps_initial_pending_without_a_human_journal(tmp_path, monkeypatch):
    main = HERE.parents[1] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = sample("observe")
    plan["original_case"] = dict(version="1.3", case_id="C", source="approved.md#C",
        steps=[dict(step_id="check", action="check", operation="click", expected_result="完成",
                    result_checks=[dict(id="page_result", selector="#result", expected="T-02 completed")])])
    source = tmp_path / "plan.json"
    source.write_bytes(json.dumps(plan).encode())
    receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    ready = chrome["prepare"](suite, tmp_path, source, receipt["plan_sha256"])
    receipt["steps"] = sample("observe", ready["output"], receipt["plan_sha256"])[1]["steps"]
    proof = tmp_path / "receipt.json"
    proof.write_bytes(json.dumps(receipt).encode())
    original = chrome["seal"](suite, tmp_path, proof)
    files = [Path(original[key]) for key in ("report_html", "observations", "stage_record", "step_evidence")]
    before = [p.read_bytes() for p in files]
    assert original["assessment_summary"]["pending_occurrences"] == 1
    assert original["assessment_summary"]["passed"] == 1
    assert "anomaly_review" not in json.loads(files[2].read_bytes())
    replay = chrome["seal"](suite, tmp_path, proof)
    assert replay["assessment_summary"] == original["assessment_summary"]
    assert [p.read_bytes() for p in files] == before
    assert replay["review_summary"] == original["review_summary"]
    assert replay["review_handoff"] == original["review_handoff"]
