"""N03: isolated Chrome adapter and first delivery. No page or model calls."""
import hashlib
import json
from pathlib import Path

import pytest

from test_coverage import chrome, sample


def original(plan):
    plan["original_case"] = {
        "case_id": plan["case_id"], "expected_result": "全程无报错",
        "steps": [{"step_id": s["step_id"], "expected_result": s["expected_result"]} for s in plan["steps"]],
    }


@pytest.mark.parametrize("mode", ["missing", "manual"])
def test_missing_plan_configuration_cannot_override_original_case(tmp_path, mode):
    plan, receipt = sample("pass")
    original(plan)
    if mode == "manual":
        receipt["evidence_source"] = "manual"
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    assert not case["final_passed"], (mode, case["final_passed"])
    for step in case["steps"]:
        assert step["page_result"]["status"] == "passed"
        observed = step["monitoring"]
        assert observed["required"] and observed["kind"] == "read"
        assert observed["feedback"]["status"] == observed["technical"]["status"] == "missing"
        assert any(f["status"] == "insufficient" for f in step["findings"])



def monitored():
    plan, receipt = sample("pass")
    for step, row in zip(plan["steps"], receipt["steps"]):
        row["feedback"] = dict(step_id=row["step_id"], binding=receipt["binding"], frame=None,
            channels=chrome["feedback"]["DEFAULTS"], baseline=[], events=[],
            actions=[dict(tool="take_snapshot", at_ms=2)],
            document={k: receipt["binding"][k] for k in ("url", "timeOrigin")},
            coverage=dict(started_ms=1, ended_ms=4, termination="complete"))
        row["technical"] = dict(coverage=dict(script="page", network="status-only"), signals=[], elapsed_ms=3)
    return plan, receipt


def deliver(root, plan, receipt, *, run_sample=False):
    from ui_test_core.suite import selected_suite
    suite = selected_suite(Path(__file__).resolve().parents[2] / "ui-test")
    source = root / "plan.json"
    source.write_bytes(json.dumps(plan, ensure_ascii=False).encode())
    receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    ready = chrome["prepare"](suite, root, source, receipt["plan_sha256"])
    if run_sample:
        from test_coverage import observed_read_sample
        observed_read_sample(ready["output"], receipt)
    proof = root / "receipt.json"
    proof.write_bytes(json.dumps(receipt, ensure_ascii=False).encode())
    return chrome["seal"](suite, root, proof)


def mixed():
    plan, receipt = monitored()
    original(plan)
    _, partial, absent = receipt["steps"]
    partial["feedback"]["coverage"]["gap"] = "文档断线"
    partial["feedback"]["events"].append(dict(node=1, channel=0, visible=True, source=None,
                                            text="异常样本", at_ms=3, change="added"))
    partial["technical"]["coverage"]["network"] = "unavailable"
    partial["technical"]["signals"].append(dict(channels=["error"], linked=False, offsets_ms=[1]))
    absent.pop("feedback")
    absent.pop("technical")
    return plan, receipt


def test_initial_report_distinguishes_zero_events_partial_missing_and_pure_reads(tmp_path):
    delivery = deliver(tmp_path, *mixed(), run_sample=True)
    case, = json.loads(Path(delivery["observations"]).read_bytes())["cases"]
    assert not case["final_passed"]
    report = Path(delivery["report_html"]).read_text(encoding="utf8")
    for term in ("全程无报错", "异常样本", "文档断线", "纯读 3", "动作 0", "事件 0", "事件 1",
                 "网页反馈 · 已监测未发现 1 · 已监测有异常 0 · 部分监测 1 · 未监测 1",
                 "技术异常 · 已监测未发现 1 · 已监测有异常 0 · 部分监测 1 · 未监测 1"):
        assert term in report, term


def test_original_case_changes_rejected_and_each_missing_channel_is_independent(tmp_path):
    import copy
    plan, receipt = monitored()
    original(plan)
    assert chrome["build_batch"](tmp_path, plan, "approved", receipt)["summary"]["passed"] == 1
    for name in ("technical", "feedback"):
        reduced = copy.deepcopy(receipt)
        del reduced["steps"][1][name]
        case, = chrome["build_batch"](tmp_path, plan, "approved", reduced)["cases"]
        assert not case["final_passed"]
        assert case["steps"][1]["monitoring"][name]["status"] == "missing"
        ordinary = {k: v for k, v in plan.items() if k != "original_case"}
        case, = chrome["build_batch"](tmp_path, ordinary, "approved", reduced)["cases"]
        assert case["final_passed"] and case["steps"][1]["monitoring"]["verdict"] == "note"
    plan["original_case"]["steps"].pop()
    with pytest.raises(ValueError, match="E_CHROME_ORIGINAL_CASE"):
        chrome["build_batch"](tmp_path, plan, "approved", receipt)


def test_mixed_sources_never_upgrade_to_standard_coverage(tmp_path):
    plan, receipt = monitored()
    receipt["evidence_source"] = "manual"
    receipt["steps"][0]["evidence_source"] = "standard"
    delivery = deliver(tmp_path, plan, receipt)
    case, = json.loads(Path(delivery["observations"]).read_bytes())["cases"]
    assert not case["final_passed"]
    assert all("feedback" not in step and "technical" not in step for step in case["steps"])
    report = Path(delivery["report_html"]).read_text(encoding="utf8")
    for term in ("来源冲突", "人工整理", "Expected format", "未监测 3"):
        assert term in report


def test_historical_report_keeps_reference_stop_and_actual_read_separate(tmp_path):
    from ui_test_core.suite import selected_suite
    suite = selected_suite(Path(__file__).resolve().parents[2] / "ui-test")
    plan, receipt = sample("stop-pass")
    batch = chrome["build_batch"](tmp_path, plan, "approved", receipt)
    case, = batch["cases"]
    for step in case["steps"]:
        step.pop("monitoring")
    case["planned_steps"].append(dict(step_id="history", action="过去的字段", reference_only=True))
    source = tmp_path / batch["run_id"] / "observations.json"
    source.parent.mkdir()
    raw = json.dumps(batch, ensure_ascii=False).encode()
    source.write_bytes(raw)
    report = suite.load_package("execution-report").rebuild(source, None, tmp_path / "rebuilt")
    assert source.read_bytes() == raw
    html = Path(report["report_html"]).read_text(encoding="utf8")
    for term in ("纯读 2", "未执行 1", "只引用 1", "历史覆盖未知", "Expected title"):
        assert term in html, term


def test_default_adapter_keeps_both_channels_without_plan_monitoring(tmp_path):
    from test_feedback import sample as action
    plan, receipt = action("ordinary")
    assert "feedback" not in plan["steps"][0]
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    step, = case["steps"]
    assert any(e["text"] == "flash" for e in step["feedback"]["events"])
    assert step["monitoring"]["feedback"]["status"] == "detected"
    assert step["monitoring"]["technical"]["status"] == "clear"
    assert step["monitoring"]["technical"]["events"] == 0


@pytest.mark.parametrize("basis", ["全程无错", "全程不出现报错", "全程无任何错误"])
def test_original_scope_bound_to_preparation_and_all_steps(tmp_path, basis):
    plan, receipt = monitored()
    original(plan)
    plan["original_case"]["expected_result"] = ""
    plan["original_case"]["steps"][2]["expected_result"] = basis
    plan["steps"][0]["feedback"] = {"expectation": "observe"}
    approved = hashlib.sha256(json.dumps(plan).encode()).hexdigest()
    altered = {k: v for k, v in plan.items() if k != "original_case"}
    with pytest.raises(ValueError, match="E_CHROME_PLAN_APPROVAL"):
        chrome["validate_plan"](json.dumps(altered).encode(), approved)
    del receipt["steps"][0]["technical"]
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    assert not case["final_passed"]
    assert case["steps"][0]["monitoring"]["basis"] == basis
