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

