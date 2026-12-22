"""Controlled same-tab adapter and publisher. No browser, network or business writes."""
import json
import subprocess
from pathlib import Path

import pytest

from test_write_result import publisher


def replay(tmp_path, mode):
    # Each synthetic project owns its own effect reservations above the run.
    tmp_path = tmp_path / "run"
    tmp_path.mkdir()
    script = Path(__file__).with_name("attribution.cjs")
    data = json.loads(subprocess.check_output(["node", str(script), str(tmp_path), mode], timeout=30))
    plan, receipt = data["plan"], data["receipt"]
    publisher["validate_case"](plan)
    return tmp_path, plan, receipt, data["actions"]


@pytest.mark.parametrize("mode", ["late", "interactive"])
def test_closed_request_returns_in_later_window_without_rewriting_either_step(tmp_path, mode):
    output, plan, receipt, actions = replay(tmp_path, mode)
    assert actions == ["approve", "read"]
    original, observed, halted = receipt["steps"]
    assert halted["status"] == "blocked" and "action_tool" not in halted
    first = original["readback"]["interface_result"]
    assert first["status"] == "insufficient" and first["events"][0]["transport"] == "pending"
    item, = observed["technical"]["late_responses"]
    assert (item["source_step_id"], item["request_index"], item["http_status"]) == ("approve", 0, 200)
    assert item["accepted"] is False
    assert "confidential" not in json.dumps(receipt)
    result = publisher["build_case"](output, plan, receipt, "late", require_origin=True)
    original, current, stopped = result["steps"]
    assert original["status"] == current["status"] == "passed"
    assert result["status"] == "blocked" and stopped["status"] == "blocked"
    late, = [f for f in original["findings"] if f.get("observed_step_id") == "read"]
    assert late["source_step_id"] == "approve" and late["status"] == "pending"
    assert original["monitoring"]["technical"]["status"] == "detected"
    assert current["monitoring"]["technical"]["events"] == 1
    assert not any(f["status"] != "note" for f in current.get("findings", []))
    item["source_step_id"] = "read"
    with pytest.raises(ValueError, match="TECHNICAL"):
        publisher["build_case"](output, plan, receipt, "late", require_origin=True)


@pytest.mark.parametrize("mode,status,expected", [
    ("reject", "observed", ["note"]),
    ("reject-other", "blocked", ["note", "pending"]),
    ("reject-changed", "blocked", ["pending"]),
])
def test_only_matching_negative_notice_is_explained_by_verified_no_write(tmp_path, mode, status, expected):
    output, plan, receipt, actions = replay(tmp_path, mode)
    assert actions == ["approve"]
    result = publisher["build_case"](output, plan, receipt, "late", require_origin=True)
    assert result["status"] == status
    step, = result["steps"]
    assert [f["status"] for f in step["findings"] if "event_index" in f] == expected
