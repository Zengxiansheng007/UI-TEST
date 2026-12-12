"""Controlled browser doubles, real Chrome preparation, validation and publication."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import pytest

publisher = runpy.run_path(str(Path(__file__).parents[1] / "scripts/publish.py"))


def sample(mode):
    script = Path(__file__).with_name("write_sample.cjs")
    data = subprocess.check_output(["node", str(script), mode], timeout=45)
    row = json.loads(data)
    plan = dict(run_id="write-check", case_id="case", branch_id="main", attempt_ref="1",
                approval_ref="controlled", target_url=row["binding"]["url"], steps=[row["step"]])
    return plan, row["row"], row["binding"]


@pytest.mark.parametrize("mode,status", [
    ("accepted", "passed"), ("refused", "passed"), ("contradiction", "unknown"),
    ("denied", "failed"), ("missing", "unknown"), ("blocked", "blocked"), ("feedback", "unknown"),
])
def test_write_rows_round_trip_without_inventing_a_page_assertion(tmp_path, mode, status):
    plan, row, binding = sample(mode)
    publisher["validate_case"](plan)
    step = plan["steps"][0]
    actual = publisher["recorded_step"](step, row, binding, tmp_path, plan, require_origin=True)
    assert actual["status"] == status
    assert actual["dispatch_count"] == (0 if mode == "blocked" else 1)
    if mode != "blocked":
        assert actual["write_result"]["delivered"] == "unknown"
    if status == "unknown":
        assert actual["write_state"] == "write_outcome_unknown"
        plan["steps"].append(dict(step, step_id="A13"))
        with pytest.raises(ValueError, match="E_CHROME_STEP_AFTER_FAILURE"):
            publisher["build_case"](tmp_path, plan, dict(steps=[row, dict(row, step_id="A13")]),
                                    "write-check", require_origin=True)


@pytest.mark.parametrize("mode,raw", [("stringFlag", "true"), ("numericFlag", 1), ("nullFlag", None)])
def test_non_boolean_write_flag_publishes_unknown_once(tmp_path, mode, raw):
    plan, row, binding = sample(mode)
    publisher["validate_case"](plan)
    step = plan["steps"][0]
    actual = publisher["recorded_step"](step, row, binding, tmp_path, plan, require_origin=True)
    assert actual["dispatch_count"] == 1
    assert actual["status"] == actual["write_result"]["acceptance"] == "unknown"
    assert actual["write_state"] == "write_outcome_unknown"
    receipt = actual["interface_result"]
    assert receipt["status"] == "insufficient"
    assert receipt["response_object"] == "T-02"
    assert type(receipt["actual"]) is type(raw) and receipt["actual"] == raw


@pytest.mark.parametrize("mode", ["lostRefusal", "lostStrict", "priorRefusal"])
def test_new_refusal_is_terminal_but_the_baseline_is_not(tmp_path, mode):
    plan, row, binding = sample(mode)
    publisher["validate_case"](plan)
    actual = publisher["recorded_step"](plan["steps"][0], row, binding, tmp_path, plan, require_origin=True)
    assert actual["dispatch_count"] == 1
    assert actual["interface_result"]["actual"] is True
    if mode == "priorRefusal":
        assert actual["status"] == "passed"
        assert actual["page_result"]["actual"] == "T-02 已受理"
        assert actual["write_result"]["acceptance"] == "accepted"
    else:
        assert actual["status"] == "unknown"
        assert actual["page_result"]["actual"] == "T-02 已拒绝"
        assert actual["write_result"]["acceptance"] == "conflict"
        assert actual["write_state"] == "write_outcome_unknown"


def test_receipt_only_requires_authority_and_matching_identity(tmp_path):
    plan, row, binding = sample("accepted")
    step = plan["steps"][0]
    step["verify"]["write"]["allow_receipt_only"] = False
    with pytest.raises(ValueError, match="E_CHROME_PLAN"):
        publisher["validate_case"](plan)
    step["verify"]["write"]["allow_receipt_only"] = True
    row["readback"]["interface_result"]["response_object"] = "T-01"
    with pytest.raises(ValueError, match="E_CHROME_STEP"):
        publisher["recorded_step"](step, row, binding, tmp_path, plan, require_origin=True)


@pytest.mark.parametrize("mode,count,status", [("hostRefused", 0, "blocked"), ("replyLost", 1, "unknown")])
def test_dispatch_uncertainty_and_host_refusal_remain_distinct_in_evidence(tmp_path, monkeypatch, mode, count, status):
    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, row, binding = sample(mode)
    plan.update(start_module="申请", topic="受控回执")
    case = publisher["build_case"](tmp_path, plan, dict(binding=binding, steps=[row]),
                                   plan["run_id"], require_origin=True)
    assert case["dispatch_count"] == case["steps"][0]["dispatch_count"] == count
    assert case["steps"][0]["status"] == status
    assert case["attempt_progress"] == "interrupted"
    assert case["start_module"] == "申请" and case["topic"] == "受控回执"
    evidence = suite.load_package("evidence")
    assert evidence.chrome_case_attempted(case, "/cases/0/steps")
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
        evidence.chrome_case_attempted(dict(case, dispatch_count=1-count), "/cases/0/steps")


def test_retry_publication_only_preserves_the_single_original(tmp_path, monkeypatch):
    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, row, binding = sample("accepted")
    source = tmp_path / "approved.json"
    source.write_bytes(json.dumps(plan).encode())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    output = Path(publisher["prepare"](suite, tmp_path, source, digest)["output"])
    receipt = dict(run_id=plan["run_id"], plan_sha256=digest, binding=binding,
                   started_at="2026-12-12T10:00:00+00:00", ended_at="2026-12-12T10:00:01+00:00",
                   steps=[row])
    path = tmp_path / "receipt.json"
    path.write_bytes(json.dumps(receipt).encode())
    result = publisher["seal"](suite, tmp_path, path)
    report = Path(result["report_html"])
    original = (output / "observations.json").read_bytes()
    assert json.loads(original)["cases"][0]["steps"][0]["dispatch_count"] == 1
    report.unlink()
    restored = publisher["seal"](suite, tmp_path, path)
    assert Path(restored["report_html"]).is_file()
    assert (output / "observations.json").read_bytes() == original
