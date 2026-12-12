"""Verify original evidence and delivered HTML independently from the JS adapter."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from test_write_result import publisher


def case(mode="valid"):
    return json.loads(subprocess.check_output(
        ["node", str(Path(__file__).with_name("chain_sample.cjs")), mode], timeout=45))


def publish(tmp_path, sample):
    publisher["validate_case"](sample["plan"])
    return publisher["build_case"](tmp_path, sample["plan"], sample["result"], "run", require_origin=True)


def test_display_failure_and_approved_progress_reach_same_report(tmp_path, monkeypatch):
    data = case()
    plan, receipt = data["plan"], data["result"]
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "ui-test/scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(Path(__file__).resolve().parents[2] / "ui-test")
    source = tmp_path / "plan.json"
    source.write_bytes(json.dumps(plan).encode())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    publisher["prepare"](suite, tmp_path, source, digest)
    receipt.update(run_id="run", plan_sha256=digest, started_at="2026-12-13T10:00:00+00:00",
                   ended_at="2026-12-13T10:00:05+00:00")
    file = tmp_path / "receipt.json"
    file.write_bytes(json.dumps(receipt).encode())
    delivery = publisher["seal"](suite, tmp_path, file)
    obs = json.loads(Path(delivery["observations"]).read_bytes())
    assert obs["summary"]["completed"] == 1
    assert obs["summary"]["passed"] == 0
    first, middle, last = obs["cases"][0]["steps"]
    assert first["write_result"]["acceptance"] == "accepted"
    assert first["disposition"] == middle["disposition"] == "continue"
    assert first["findings"][0]["status"] == "failed"
    assert last["disposition"] == "finish"
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    assert all(s in html for s in ("展示", "受众", "授权", "剩余", "已发送"))


@pytest.mark.parametrize("mode,word", [
    ("double", "重复落库"), ("other", "错改"), ("cached", "状态"),
    ("rollback", "状态"), ("expired", "授权"), ("lost", "前序记录"), ("reuse", "次数"),
])
def test_each_stop_preserves_prior_assertions(tmp_path, mode, word):
    data = case(mode)
    result = publish(tmp_path, data)
    assert result["attempt_progress"] == "interrupted"
    assert result["steps"][-1]["disposition"] == "stop"
    assert word in result["steps"][-1]["decision_reason"]
    if mode != "reuse":
        assert result["steps"][0]["write_result"]["acceptance"] == "accepted"


def test_approved_endpoint_counts_without_claiming_more(tmp_path):
    result = publish(tmp_path, case("stop"))
    assert result["attempt_progress"] == "complete"
    assert result["dispatch_count"] == 1 and result["stopped_before"] == "w1"


def test_invalid_plan_and_disallowed_continuation_cannot_pass(tmp_path):
    original = case()
    for change in ("audience", "claim", "missing", "state", "permission", "target", "history"):
        data = copy.deepcopy(original)
        a, b, c = data["result"]["steps"]
        if change == "claim":
            b["claim"] = a["claim"]
        elif change == "missing":
            del b["guard_before"]
        elif change == "state":
            a["guard_after"]["actual"]["state"] = "草稿"
            a["guard_after"]["changed"] = ["state"]
        elif change == "target":
            b["locator"]["snapshot_excerpt"] = a["locator"]["snapshot_excerpt"]
        elif change == "history":
            c["guard_before"]["actual"]["prior_0"] = "其他"
        else:
            b["guard_before"]["actual"][change] = "其他"
            b["guard_before"]["changed"] = [change]
        with pytest.raises(ValueError, match="E_CHROME"):
            publish(tmp_path, data)
    for key in ("object", "audience", "permission", "content"):
        data = copy.deepcopy(original)
        del data["plan"]["steps"][1]["write_guard"][key]
        with pytest.raises(ValueError, match="E_CHROME"):
            publish(tmp_path, data)


@pytest.mark.parametrize("mode", ["mixed", "ordinary", "unsafeRead"])
def test_read_only_steps_keep_their_own_authority_and_evidence(tmp_path, mode):
    sample = case(mode)
    result = publish(tmp_path, sample)
    if mode == "unsafeRead":
        assert result["attempt_progress"] == "interrupted"
        assert result["steps"][-1]["disposition"] == "stop"
        return
    assert result["attempt_progress"] == "complete"
    assert result["steps"][-1]["step_id"] == "end"
    if mode == "mixed":
        assert result["status"] == "blocked"
        mismatch = result["steps"][2]
        assert mismatch["status"] == "failed" and mismatch["disposition"] == "continue"
        assert mismatch["read_verified"]
        del sample["result"]["steps"][2]["guard_after"]
        with pytest.raises(ValueError, match="E_CHROME"):
            publish(tmp_path, sample)
    else:
        assert result["status"] == "observed"


def test_reordered_send_row_needs_same_id_status_and_latest_same_row_button(tmp_path):
    data = case("row")
    assert data["clicks"] == ["送审", "审核", "发送"]
    result = publish(tmp_path, data)
    assert result["attempt_progress"] == "complete"
    last = data["result"]["steps"][-1]
    assert last["locator"]["uid"] == "14"
    for key, value in [("snapshot_excerpt", 'uid=11 row "T-01 会议 已审核 发送"\\nuid=14 button "发送"'),
                       ("actual", ["T-01", "会议", "已审核"])]:
        damaged = copy.deepcopy(data)
        damaged["result"]["steps"][-1]["locator"][key] = value
        with pytest.raises(ValueError, match="E_CHROME"):
            publish(tmp_path, damaged)
    changed = case("row-shift")
    assert changed["clicks"] == ["送审", "审核"]
    assert publish(tmp_path, changed)["attempt_progress"] == "interrupted"
