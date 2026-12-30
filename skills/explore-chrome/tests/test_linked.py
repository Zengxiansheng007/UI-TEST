import copy
import hashlib
import json

import pytest

from test_write_chain import case, publisher


def approved(plan):
    raw = json.dumps(plan).encode()
    return publisher["validate_plan"](raw, hashlib.sha256(raw).hexdigest())


def test_publish_accepts_the_original_cross_case_order_only():
    plan = case("link")["plan"]
    assert approved(plan) == plan
    for field in ("resume_step", "packet_id", "object", "permission", "state"):
        changed = copy.deepcopy(plan)
        call = changed["cases"][0]["linked_call"]
        if field in ("resume_step", "packet_id"):
            call[field] = "absent"
        else:
            call[field]["text"] = "other"
        with pytest.raises(ValueError, match="E_CHROME"):
            approved(changed)


def sample_receipt(mode, sample=None):
    sample = sample or case(mode)
    plan, result = sample["plan"], sample["result"]
    linked = result.pop("linked")
    trace = linked["trace"]
    rows, proofs = [], []
    for idx, (item, row) in enumerate(zip(plan["cases"], [result, linked["result"]])):
        ids = {k: item[k] for k in ("case_id", "branch_id", "attempt_ref")}
        rows.append(dict(row, **ids))
        events = [event for event in trace["timeline"] if not idx or event["packet_id"] == item["packet_id"]]
        begin = events[0]["started_at"] if events else "2099-01-01T00:00:00Z"
        end = events[-1]["ended_at"] if idx and events else "2099-01-01T00:00:00Z"
        proof = dict(ids, packet_id=item["packet_id"], started_at=begin, ended_at=end)
        if events:
            proof.update(actions_started_at=begin, actions_ended_at=end, login_verified=True,
                         login_retained=True, current=dict(row["binding"], windowId=3))
        if not idx:
            proof["linked_call"] = trace
        proofs.append(proof)
    return plan, dict(run_id=plan["run_id"], cases=rows, transfers=proofs, plan_sha256="sample",
                      started_at="2000-01-01T00:00:00Z", ended_at="2099-01-01T00:00:00Z")


@pytest.mark.parametrize("mode,count", [("link", 3), ("link-user", 1), ("link-revoke", 2)])
def test_timeline_and_attempts_come_from_the_actual_prefix(tmp_path, mode, count):
    plan, receipt = sample_receipt(mode)
    obs = publisher["build_batch"](tmp_path, approved(plan), "sample", receipt)
    assert [row["step_id"] for row in obs["timeline"]] == ["w0", "w1", "w2"][:count]
    assert len(obs["linked_calls"]) == 1 and len(obs["cases"]) == 2
    assert sum(c["dispatch_count"] for c in obs["cases"]) == count
    assert [s["sequence"] for s in obs["cases"][0]["steps"]] == ([1, 3] if count == 3 else [1])
    if count == 3:
        assert obs["summary"]["completed"] == 2
        for key in ["actual", "claims", "timeline"]:
            damaged = copy.deepcopy(receipt)
            trace = damaged["transfers"][0]["linked_call"]
            if key == "timeline":
                trace["timeline"].reverse()
            elif key == "actual":
                trace["returned"]["actual"]["object"] = "T-01"
            else:
                trace["returned"]["claims"].pop()
            with pytest.raises(ValueError, match="E_CHROME_LINK"):
                publisher["build_batch"](tmp_path, plan, "sample", damaged)


def test_late_rejection_crosses_call_with_the_same_step_id_and_stops_the_next_write(tmp_path):
    import subprocess
    from pathlib import Path
    data = json.loads(subprocess.check_output(
        ["node", str(Path(__file__).with_name("attribution.cjs")), str(tmp_path), "linked"], timeout=45))
    plan, receipt = sample_receipt("linked", dict(plan=data["plan"], result=data["receipt"]))
    obs = publisher["build_batch"](tmp_path, approved(plan), "sample", receipt)
    assert data["actions"] == ["approve", "read"]
    owner, observer = [c["steps"][0] for c in obs["cases"]]
    assert owner["step_id"] == observer["step_id"] == "approve"
    assert owner["interface_result"]["status"] == "insufficient"
    assert observer["status"] == owner["status"] == "passed"
    assert owner["monitoring"]["technical"]["status"] == "detected"
    assert observer["monitoring"]["technical"]["events"] == 1
    late, = [f for f in owner["findings"] if f.get("source") == "迟到自然响应"]
    assert late["observed_packet_id"] == "pb" and late["source_packet_id"] == "pa"
    assert late["request_index"] == 0 and late["status"] == "pending"
    assert not any(f.get("source") == "迟到自然响应" for f in observer.get("findings", []))
    assert obs["cases"][0]["stopped_before"] == "resume"
    assert obs["cases"][1]["stopped_before"] == "send"
    assert "confidential" not in json.dumps(obs)
    for field in ("attempt_ref", "packet_id", "action_receipt_ref", "case_id", "branch_id", "run_id"):
        damaged = copy.deepcopy(receipt)
        event, = damaged["cases"][1]["steps"][0]["technical"]["late_responses"]
        event["source_ref"][field] = "other"
        degraded = publisher["build_batch"](tmp_path, plan, "sample", damaged)
        source, current = [c["steps"][0] for c in degraded["cases"]]
        assert not any(f.get("source") == "迟到自然响应" for f in source.get("findings", []))
        assert any(f.get("source") == "跨例来源待查" for f in current.get("findings", []))


def test_guarded_write_accepts_only_verified_verbose_row_cells(tmp_path):
    sample = case("row")
    send = sample["result"]["steps"][-1]
    send["locator"]["snapshot_excerpt"] = '\n'.join([
        'uid=6 region "已审核"', '  uid=7 row', '    uid=8 cell "T-02"', '    uid=9 cell "会议"',
        '    uid=10 cell "已审核"', '    uid=11 cell "发送"', '      uid=14 button "发送"'])
    result = publisher["build_case"](tmp_path, sample["plan"], sample["result"], "run", require_origin=True)
    assert result["attempt_progress"] == "complete"
    send["locator"]["snapshot_excerpt"] = send["locator"]["snapshot_excerpt"].replace('T-02', 'T-01')
    with pytest.raises(ValueError, match="E_CHROME_STEP_TARGET"):
        publisher["build_case"](tmp_path, sample["plan"], sample["result"], "run", require_origin=True)


def test_sealed_capture_pause_publishes_without_lending_authority_to_a_note(tmp_path, monkeypatch):
    import subprocess
    from pathlib import Path

    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    output = ProjectLayout(tmp_path).reserve_run("explore-chrome", "late", exclusive=True)
    data = json.loads(subprocess.check_output(
        ["node", str(Path(__file__).with_name("attribution.cjs")), str(output), "linked-no-capture"], timeout=45))
    assert not data["actions"]
    plan, receipt = sample_receipt("linked", dict(plan=data["plan"], result=data["receipt"]))
    digest = hashlib.sha256((output / "chrome-plan.json").read_bytes()).hexdigest()
    receipt["plan_sha256"] = digest
    item = receipt["cases"][0]["steps"][0]
    assert item["dispatch_count"] == 0
    first = item["pages"][0]
    assert first["point"] == "pre_submit" and first["onsite"]["decision"] == "pause"
    with pytest.raises(ValueError, match="MATERIAL_REQUIRED"):
        publisher["build_batch"](output, plan, digest, receipt)
    for change in ("reason", "request_id", "binding"):
        fake = copy.deepcopy(receipt)
        if change == "binding":
            fake["cases"][0]["binding"]["pageId"] += 1
        else:
            fake["cases"][0]["steps"][0]["pages"][0][change] = "other"
        with pytest.raises(ValueError, match="MATERIAL_REQUIRED"):
            publisher["build_batch"](output, plan, digest, fake, check_observations=True)
    path = output / "chrome-receipt.json"
    path.write_bytes(json.dumps(receipt).encode())
    result = publisher["seal"](suite, tmp_path, path)
    source = Path(result["observations"])
    archived = source.read_bytes()
    a, b = json.loads(archived)["cases"]
    assert a["status"] == "blocked" and a["attempt_progress"] == "interrupted"
    assert b["steps"] == [] and not a["final_passed"] and not b["final_passed"]
    evidence = suite.load_package("evidence")
    assert b["linked_call"] == dict(index=0, role="callee")
    assert not evidence.chrome_case_attempted(b, "/cases/1/steps")
    for bad in (dict(index=0, role="other"), dict(index=False, role="callee"),
                dict(index=0, role="callee", dispatched=True)):
        with pytest.raises(ValueError, match="MATERIAL_REQUIRED"):
            evidence.chrome_case_attempted(dict(b, linked_call=bad), "/cases/1/steps")
    assert a["dispatch_count"] == b["dispatch_count"] == 0
    step, = a["steps"]
    assert step["capture_stop_ref"] == first["request_id"]
    assert step["images"][0]["missing_reason"] == first["missing_reason"]
    assert "报告质量未通过" in Path(result["report_html"]).read_text(encoding="utf8")
    assert publisher["seal"](suite, tmp_path, path)["observations"] == str(source)
    assert source.read_bytes() == archived
    invalid = copy.deepcopy(a)
    invalid["steps"][0]["capture_stop_ref"] = "another"
    with pytest.raises(ValueError, match="MATERIAL_REQUIRED"):
        suite.load_package("evidence").chrome_case_attempted(invalid, "/cases/0/steps")
