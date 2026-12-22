"""Verify original evidence and delivered HTML independently from the JS adapter."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from test_write_result import publisher


def case(mode="valid", *reserved):
    return json.loads(subprocess.check_output(
        ["node", str(Path(__file__).with_name("chain_sample.cjs")), mode, *reserved], timeout=45))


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
    ready = publisher["prepare"](suite, tmp_path, source, digest)
    receipt = case("valid", ready["output"])["result"]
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


@pytest.mark.parametrize("mode", ["revoked", "rollback"])
def test_reserved_but_undispatched_write_requires_new_authority_and_verified_history(tmp_path, monkeypatch, mode):
    data = case(mode)
    plan, receipt = data["plan"], data["result"]
    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    source = tmp_path / "approved.json"
    source.write_bytes(json.dumps(plan).encode())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    output = Path(publisher["prepare"](suite, tmp_path, source, digest)["output"])
    receipt.update(run_id=plan["run_id"], plan_sha256=digest, started_at="2026-12-13T10:00:00Z",
                   ended_at="2026-12-13T10:00:05Z")
    path = output / "chrome-receipt.json"
    path.write_bytes(json.dumps(receipt).encode())
    original = Path(publisher["seal"](suite, tmp_path, path)["observations"])
    first, stopped = json.loads(original.read_bytes())["cases"][0]["steps"]
    assert first["status"] == "passed" and first["dispatch_count"] == 1
    assert stopped["claim"] and stopped["guard_before"]["changed"] and stopped["dispatch_count"] == 0
    assert not stopped.get("action_tool") and not stopped.get("dispatch_outcome")
    prior = [dict(step_id=s["step_id"], condition="ready", action=s["intent"], business_object=s["target"]["selector"],
                  expected_result=s["expected_result"]) for s in plan["steps"]]
    p0 = dict(id=plan["case_id"], branch_id=plan["branch_id"], attempt_ref="1", run_id=plan["run_id"],
              steps=prior, observations=str(original), observations_sha256=hashlib.sha256(original.read_bytes()).hexdigest())

    def prepare(run, n=1, approval="fresh", arrival=False, guarded=True):
        s = plan["steps"][n]
        verify = dict(s["verify"], visible=dict(selector="#state", text=s["expected_result"], require_change=True))
        chrome = dict(action="click", target=s["target"], risk_level=s["risk_level"], max_actions=1,
                      write_guard=s["write_guard"], verify=verify)
        if not guarded:
            chrome.pop("write_guard")
        steps = [dict(prior[n], chrome=chrome)]
        if arrival:
            steps.append(dict(step_id="read", action="Read", condition="ready", expected_result="done",
                              business_object="#state", requires=[s["step_id"]],
                              chrome=dict(action="read", verify=dict(visible=dict(selector="#state", text="done")))))
        request = dict(run_id=run, target_url=plan["target_url"], p0=p0, approval_ref=approval,
                       draft=dict(id="branch", version="1", status="complete", steps=steps),
                       branch_id="primary", attempt_ref="2", approved_step_ids=[item["step_id"] for item in steps])
        file = tmp_path / (run + ".json")
        file.write_bytes(json.dumps(request).encode())
        entry = Path(__file__).parents[1] / "scripts/p1_exploration.cjs"
        return json.loads(subprocess.check_output(
            ["node", str(entry), "prepare", str(file), "--project", str(tmp_path),
             "--approved-sha256", hashlib.sha256(file.read_bytes()).hexdigest()], timeout=60))

    assert prepare("success", n=0)["next_action"] == "review"
    assert prepare("consumed", approval=plan["approval_ref"])["next_action"] == "review"
    assert prepare("unguarded", guarded=False)["next_action"] == "review"
    assert prepare("unsafe", arrival=True)["next_action"] == "review"
    raw = path.read_bytes()
    path.write_bytes(b"{}")
    assert prepare("missing")["next_action"] == "review"
    path.write_bytes(raw)
    # Reconstruct the viewport gap from the receipt. It cannot be filled by a later image.
    sealed = original.read_bytes()
    record = json.loads(sealed)
    assert record["capture_gap_version"] == 1
    assert record["cases"][0]["steps"][1]["viewport_gap"]
    # w1 was reserved and never dispatched. w2 was not reached. Only w1 is requested below.
    assert record["cases"][0]["stopped_before"] == "w2"
    assert publisher["undispatched"](suite, tmp_path, output, digest) == [[0, "w1"], [0, "w2"]]
    record["cases"][0]["steps"][1]["viewport_gap"] = "substitute"
    original.write_bytes(json.dumps(record).encode())
    with pytest.raises(ValueError, match="E_CHROME_HISTORY_CONFLICT"):
        publisher["undispatched"](suite, tmp_path, output, digest)
    original.write_bytes(sealed)
    approved = prepare("fresh")
    assert approved["next_action"] == "explore"
    renewed = json.loads(Path(approved["chrome_plan"]).read_bytes())
    assert renewed["approval_ref"] == "fresh"
    assert [s["step_id"] for s in renewed["steps"]] == ["w1"]
    assert renewed["steps"][0]["write_guard"] == plan["steps"][1]["write_guard"]
