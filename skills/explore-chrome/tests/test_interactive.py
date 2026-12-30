"""T03 local delivery boundary, offline samples only."""
import json
from pathlib import Path

from test_monitoring import monitored, deliver


def test_after_the_fact_receipt_cannot_grant_monitoring(tmp_path):
    plan, rows = monitored()
    rows["steps"][0]["evidence_source"] = "standard"
    delivery = deliver(tmp_path, plan, rows)
    case, = json.loads(Path(delivery["observations"]).read_bytes())["cases"]
    assert not case["final_passed"]
    for row in case["steps"]:
        assert row["monitoring"]["feedback"]["status"] == "missing"
        assert row["monitoring"]["technical"]["status"] == "missing"
        assert row["monitoring"]["source"] != "standard"
        assert row["page_result"]["status"] == "passed"



def test_interactive_proof_ties_both_snapshots_and_monitoring_to_the_real_row(tmp_path):
    from test_feedback import sample
    from ui_test_core.suite import selected_suite
    import hashlib
    from test_monitoring import chrome
    suite = selected_suite()
    for change in ("intact", "added", "removed", "different choice"):
        project = tmp_path / change
        project.mkdir()
        plan, receipt = sample("interactive")
        source = project / "plan.json"
        source.write_bytes(json.dumps(plan).encode())
        digest = receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
        ready = chrome["prepare"](suite, project, source, digest)
        receipt["steps"] = sample("interactive", ready["output"], digest)[1]["steps"]
        row, = receipt["steps"]
        assert row["locator"]["uid"] == "1_2" and row["locator"]["choice"]["uid"] == "1_1"
        if change == "added":
            row["feedback"]["events"][0]["text"] = "later change"
        elif change == "removed":
            row["feedback"]["events"].clear()
        elif change == "different choice":
            row["locator"]["choice"]["basis"] = "rewritten"
        path = project / "receipt.json"
        path.write_bytes(json.dumps(receipt).encode())
        delivery = chrome["seal"](suite, project, path)
        step = json.loads(Path(delivery["observations"]).read_bytes())["cases"][0]["steps"][0]
        html = Path(delivery["report_html"]).read_text(encoding="utf8")
        if change == "intact":
            assert step["monitoring"]["feedback"]["status"] == "detected"
            assert step["action_actor"] == "chrome-devtools-mcp"
            assert step["verification_actor"] == "playwright"
            assert "flash" in html and "Current task T-02" in html
            again = suite.load_package("execution-report").rebuild(
                delivery["observations"], None, tmp_path / "reissued")
            assert "标准步骤回执" in Path(again["report_html"]).read_text(encoding="utf8")
        else:
            assert step["monitoring"]["source"] == "conflict"
            assert "标准步骤回执" not in html and "later change" not in html


def test_unlabelled_success_without_either_channel_is_imported(tmp_path):
    from test_coverage import sample
    plan, receipt = sample("pass")
    delivery = deliver(tmp_path, plan, receipt)
    case, = json.loads(Path(delivery["observations"]).read_bytes())["cases"]
    assert not case["final_passed"]
    for row in case["steps"]:
        assert row["page_result"]["status"] == "passed"
        assert row["monitoring"]["source"] == "external"
        assert row["monitoring"]["feedback"]["status"] == row["monitoring"]["technical"]["status"] == "missing"
    assert "外部整理" in Path(delivery["report_html"]).read_text(encoding="utf8")
