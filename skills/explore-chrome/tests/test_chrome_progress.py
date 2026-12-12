"""Publish the actual step adapter's controlled output. No browser or network."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import pytest


HERE = Path(__file__).parent
chrome = runpy.run_path(str(HERE.parent / "scripts/publish.py"))


def sample(scenario):
    pair = json.loads(subprocess.check_output(["node", str(HERE / "read_fixture.cjs"), scenario], timeout=15))
    plan = dict(pair["plan"], run_id="readonly", approval_ref="approved")
    receipt = dict(pair["receipt"], run_id="readonly", plan_sha256="approved",
                   started_at="2026-12-12T11:00:00+08:00", ended_at="2026-12-12T11:01:00+08:00")
    return plan, receipt


def test_middle_failure_is_delivered_without_granting_formal_eligibility(tmp_path):
    plan, receipt = sample("middle")
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    assert case["progress"] == "complete" and not case["final_passed"]
    assert case["status"] == "blocked"  # Preserve the existing workflow's formal review boundary.
    assert case["steps"][1]["disposition"] == "continue"
    assert case["steps"][2]["page_result"]["actual"] == "Expected details"


@pytest.mark.parametrize("scenario,complete,passed", [
    ("middle", 1, 0), ("end", 1, 0), ("pass", 1, 1), ("lost", 0, 0), ("stop", 1, 0), ("stop-pass", 1, 1), ("early", 0, 0),
])
def test_report_counts_and_disposition(tmp_path, monkeypatch, scenario, complete, passed):
    main = HERE.parents[1] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = sample(scenario)
    source = tmp_path / "plan.json"
    source.write_bytes(json.dumps(plan).encode())
    receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    chrome["prepare"](suite, tmp_path, source, receipt["plan_sha256"])
    proof = tmp_path / "receipt.json"
    proof.write_bytes(json.dumps(receipt).encode())
    delivery = chrome["seal"](suite, tmp_path, proof)
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    assert summary["summary"] == dict(completed=complete, passed=passed,
                                      interrupted=int(not complete and scenario != "early"),
                                      not_started=int(scenario == "early"), pending_groups=0,
                                      pending_occurrences=0, confirmed_defects=0, unknown_writes=0)
    assert f"执行完整 {complete} · 最终通过 {passed}" in html
    if complete and not passed:
        assert "执行完整，存在失败" in html
        assert "本步视口原图未获授权" in html
    if scenario == "middle":
        assert "仅展示文字不符，同页对象 T-02 已复核" in html
        assert "Expected format" in html and "Actual #format" in html
        assert "snap-3" in html and "Expected details" in html
    if scenario in {"stop", "stop-pass", "early"}:
        case, = json.loads(Path(delivery["observations"]).read_bytes())["cases"]
        assert case["stopped_before"] == plan["stopped_before"] and case["status"] != "observed"
        assert case["dispatch_count"] == (0 if scenario == "early" else 2)
        assert "到达批准停点" in html
        assert ("0 次尝试" if scenario == "early" else "1 次尝试") in html
    if not complete or scenario in {"stop", "stop-pass"}:
        assert "not_executed · 未执行" in html and "snap-3" not in html
    assert chrome["seal"](suite, tmp_path, proof)["report_html"] == delivery["report_html"]
    if scenario == "stop-pass":
        # An older sealed run reported the approved prefix as interrupted. Do not rewrite it.
        original = Path(delivery["observations"])
        archive = json.loads(original.read_bytes())
        old = archive["cases"][0]
        old["steps"][-1].pop("decision_reason")
        old["steps"][-1]["disposition"] = "stop"
        old.update(progress="interrupted", attempt_progress="interrupted", final_passed=False)
        archive["summary"] = {"completed": 0, "passed": 0}
        raw = json.dumps(archive).encode()
        original.write_bytes(raw)
        assert chrome["seal"](suite, tmp_path, proof)["report_html"] == delivery["report_html"]
        assert original.read_bytes() == raw
        receipt["steps"][0]["action_receipt_ref"] = "changed"
        proof.write_bytes(json.dumps(receipt).encode())
        with pytest.raises(ValueError, match="E_CHROME_READ_EVIDENCE"):
            chrome["seal"](suite, tmp_path, proof)


def test_later_attempt_does_not_replace_failure(tmp_path):
    first, receipt = sample("middle")
    retry, retried = sample("pass")
    retry["attempt_ref"] = retried["attempt_ref"] = "2"
    for step in retried["steps"]:
        step["action_receipt_ref"] = step["locator"]["snapshot_receipt_ref"] = "retry-" + step["step_id"]
    plan = dict(run_id="readonly", cases=[first, retry])
    batch = chrome["build_batch"](tmp_path, plan, "approved", dict(receipt, cases=[receipt, retried]))
    assert batch["summary"] == {"completed": 1, "passed": 0}
    assert [row["status"] for row in batch["cases"]] == ["blocked", "observed"]
    assert not any(row["final_passed"] for row in batch["cases"])


def test_rejects_steps_outside_the_proven_sequence(tmp_path):
    import copy
    original, source = sample("middle")

    def rejected(change, code):
        plan, receipt = copy.deepcopy((original, source))
        change(plan, receipt["steps"])
        with pytest.raises(ValueError, match=code):
            chrome["build_batch"](tmp_path, plan, "approved", receipt)
    rejected(lambda p, rows: rows.reverse(), "E_CHROME_STEP_ORDER")
    rejected(lambda p, rows: p.update(stopped_before="details"), "E_CHROME_PLAN_STOP")
    rejected(lambda p, rows: p["steps"][1].pop("display_only"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: p.pop("read_guard"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: p["steps"][2].update(action="click"), "E_CHROME_READ_PLAN")
    rejected(lambda p, rows: rows[1].pop("guard_after"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: rows[2].pop("guard_before"), "E_CHROME_READ_PRECONDITION")
    rejected(lambda p, rows: rows[1]["readback"]["page_result"].update(cause="absent"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: rows[2]["readback"]["page_result"].update(actual="forged"), "E_CHROME_STEP_VERIFICATION")
    rejected(lambda p, rows: rows[2].pop("action_receipt_ref"), "E_CHROME_ACTION_RECEIPT")
    rejected(lambda p, rows: rows[2]["locator"].update(snapshot_excerpt="incorrect"), "E_CHROME_READ_EVIDENCE")
    rejected(lambda p, rows: rows[2].pop("readback"), "E_CHROME_STEP_VERIFICATION")

    def reused(_, rows):
        rows[2]["action_receipt_ref"] = rows[2]["locator"]["snapshot_receipt_ref"] = "snap-2"
    rejected(reused, "E_CHROME_READ_EVIDENCE")


def test_first_guard_failure_records_the_candidate_without_business_dispatch(tmp_path):
    plan, receipt = sample("wrong")
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    assert case["progress"] == "interrupted" and not case["final_passed"]
    assert case["steps"][0]["guard_before"]["actual"] == "T-01"
    assert case["steps"][0]["action_tool"] is None
    assert case["steps"][0]["images"][0]["missing_reason"]
