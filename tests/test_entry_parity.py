"""Paired offline effects from the selected suite's two documented routes."""
import hashlib
import json
from pathlib import Path
import subprocess

import pytest
from test_feedback import chrome, sample
from ui_test_core.suite import selected_suite


@pytest.mark.parametrize("mode", ["observe", "interactive"], ids=["standard", "interactive"])
def test_chrome_check_flash_and_readback_are_both_reported(mode, tmp_path):
    suite = selected_suite()
    plan, receipt = sample(mode)
    source = tmp_path / "plan.json"
    source.write_bytes(json.dumps(plan).encode())
    digest = receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    ready = chrome["prepare"](suite, tmp_path, source, digest)
    receipt["steps"] = sample(mode, ready["output"], digest)[1]["steps"]
    raw, = receipt["steps"]
    assert raw["action_receipt_ref"] == "once"
    assert [event["change"] for event in raw["feedback"]["events"]] == ["changed", "removed"]
    assert bool(raw["locator"].get("choice")) == (mode == "interactive")
    proof = tmp_path / "receipt.json"
    proof.write_bytes(json.dumps(receipt).encode())
    delivery = chrome["seal"](suite, tmp_path, proof)
    batch = json.loads(Path(delivery["observations"]).read_bytes())
    case, = batch["cases"]
    step, = case["steps"]
    assert step["step_id"] == "check" and step["status"] == "passed"
    assert step["action_actor"] == "chrome-devtools-mcp" and step["verification_actor"] == "playwright"
    assert step["monitoring"]["feedback"]["status"] == "detected"
    assert step["monitoring"]["technical"]["status"] == "clear"
    assert batch["summary"] == {"completed": 1, "passed": 0}
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    for label in ("T-02 completed", "flash", "待确认", "执行完整 1 · 最终通过 0"):
        assert label in html


def test_midscene_check_discriminates_clean_flash_and_gap_with_either_selection(tmp_path):
    fixture = Path(__file__).with_name("fixtures") / "paired_stage.cjs"
    evidence = tmp_path / "sample.json"
    subprocess.run(["node", str(fixture), str(tmp_path), str(evidence)], check=True, timeout=300)
    sample_result = json.loads(evidence.read_bytes())
    assert sample_result["choices"] == 3 and sample_result["listeners"] == []
    batch = sample_result["actual"]
    assert batch["summary"] == {"total": 6, "completed": 6, "passed": 2}
    for case, call in zip(batch["cases"], sample_result["calls"], strict=True):
        effect = call["effect"]
        assert call == dict(effect=effect, target="Check T-02", observed=effect != "gap", technical=1)
        step, = case["steps"]
        assert step["step_id"] == "check" and step["status"] == "passed"
        assert step["action_actor"] == "midscene-substitute" and step["verification_actor"] == "playwright"
        assert step["readback"]["document"]["before"]["timeOrigin"] == 7
        assert step["monitoring"]["technical"]["status"] == "clear"
        expected = {"clean": "clear", "gap": "missing", "flash": "detected"}[effect]
        assert step["monitoring"]["feedback"]["status"] == expected, case["case_id"]
        assert case["final_passed"] == (effect == "clean")
        if effect == "flash":
            assert step["findings"][0]["duration_ms"] == 300
            assert step["findings"][0]["status"] == "failed"
    html = Path(sample_result["report"]).read_text(encoding="utf8")
    assert "flash" in html and "执行完整 6 · 最终通过 2" in html
