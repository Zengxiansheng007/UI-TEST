"""Mandatory visual facts are different from independent business checks."""
from test_monitoring import deliver, monitored, original

import json
from pathlib import Path


def test_missing_only_required_picture_cannot_pass_even_when_the_label_was_read(tmp_path):
    plan, receipt = monitored()
    original(plan)
    plan["original_case"]["expected_result"] = "All readings"
    plan["original_case"]["steps"][0]["evidence_required"] = "original-page"
    delivery = deliver(tmp_path, plan, receipt, run_sample=True)
    batch = json.loads(Path(delivery["observations"]).read_bytes())
    case, = batch["cases"]
    assert case["steps"][0]["page_result"]["status"] == "passed"
    assert not case["final_passed"] and batch["summary"]["passed"] == 0
    assert any(f["status"] == "insufficient" and f["source"] == "原时点整页"
               for f in case["steps"][0]["findings"])
    assert "缺少唯一必验整页" in Path(delivery["report_html"]).read_text("utf8")
