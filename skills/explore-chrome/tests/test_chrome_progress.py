"""Publish the actual step adapter's controlled output. No browser or network."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import pytest


HERE = Path(__file__).parent
chrome = runpy.run_path(str(HERE.parent / "scripts/publish.py"))


def sample(scenario):
    pair = json.loads(subprocess.check_output(["node", str(HERE / "read_fixture.cjs"), scenario], timeout=15))
    plan = dict(pair["plan"], run_id="readonly", approval_ref="approved")
    receipt = dict(pair["receipt"], run_id="readonly", plan_sha256="approved",
                   started_at="2026-12-12T11:00:00+08:00", ended_at="2026-12-12T11:01:00+08:00")
    return plan, receipt


def run_prepared(output, scenario, index=None):
    command = ["node", str(HERE / "read_fixture.cjs"), scenario, str(output)]
    if index is not None:
        command.append(str(index))
    return json.loads(subprocess.check_output(command, input=b"{}", timeout=45))


def test_middle_failure_is_delivered_without_granting_formal_eligibility(tmp_path):
    plan, receipt = sample("middle")
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    assert case["progress"] == "complete" and not case["final_passed"]
    assert case["status"] == "blocked"  # Preserve the existing workflow's formal review boundary.
    assert case["steps"][1]["disposition"] == "continue"
    assert case["steps"][2]["page_result"]["actual"] == "Expected details"


@pytest.mark.parametrize("scenario,complete,passed", [
    ("middle", 1, 0), ("end", 1, 0), ("pass", 1, 1), ("lost", 0, 0), ("stop", 1, 0), ("stop-pass", 1, 1), ("early", 0, 0),
])
def test_report_counts_and_disposition(tmp_path, monkeypatch, scenario, complete, passed):
    main = HERE.parents[1] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = sample(scenario)
    source = tmp_path / "plan.json"
    source.write_bytes(json.dumps(plan).encode())
    receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    prepared = chrome["prepare"](suite, tmp_path, source, receipt["plan_sha256"])
    receipt.update(run_prepared(prepared["output"], scenario))
    proof = tmp_path / "receipt.json"
    proof.write_bytes(json.dumps(receipt).encode())
    delivery = chrome["seal"](suite, tmp_path, proof)
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    assert summary["summary"] == dict(completed=complete, passed=passed,
                                      interrupted=int(not complete and scenario != "early"),
                                      not_started=int(scenario == "early"), pending_groups=0,
                                      pending_occurrences=0, confirmed_defects=0, unknown_writes=0)
    assert f"执行完整 {complete} · 最终通过 {passed}" in html
    if complete and not passed:
        assert "执行完整，存在失败" in html
        assert "本步视口原图未获授权" in html
        assert "未提供同页整页采集能力" in html
    if scenario == "middle":
        assert "仅展示文字不符，同页对象 T-02 已复核" in html
        assert "Expected format" in html and "Actual #format" in html
        assert "snap-3" in html and "Expected details" in html
    if scenario in {"stop", "stop-pass", "early"}:
        case, = json.loads(Path(delivery["observations"]).read_bytes())["cases"]
        assert case["stopped_before"] == plan["stopped_before"] and case["status"] != "observed"
        assert case["dispatch_count"] == (0 if scenario == "early" else 2)
        assert "到达批准停点" in html
        assert ("0 次尝试" if scenario == "early" else "1 次尝试") in html
    if not complete or scenario in {"stop", "stop-pass"}:
        assert "not_executed · 未执行" in html and "snap-3" not in html
    assert chrome["seal"](suite, tmp_path, proof)["report_html"] == delivery["report_html"]
    if scenario == "stop-pass":
        # An older sealed run reported the approved prefix as interrupted. Do not rewrite it.
        original = Path(delivery["observations"])
        archive = json.loads(original.read_bytes())
        old = archive["cases"][0]
        old["steps"][-1].pop("decision_reason")
        old["steps"][-1]["disposition"] = "stop"
        old.update(progress="interrupted", attempt_progress="interrupted", final_passed=False)
        archive["summary"] = {"completed": 0, "passed": 0}
        raw = json.dumps(archive).encode()
        original.write_bytes(raw)
        assert chrome["seal"](suite, tmp_path, proof)["report_html"] == delivery["report_html"]
        assert original.read_bytes() == raw
        receipt["steps"][0]["action_receipt_ref"] = "changed"
        proof.write_bytes(json.dumps(receipt).encode())
        with pytest.raises(ValueError, match="E_CHROME_READ_EVIDENCE"):
            chrome["seal"](suite, tmp_path, proof)


def test_later_attempt_does_not_replace_failure(tmp_path):
    first, receipt = sample("middle")
    retry, retried = sample("pass")
    retry["attempt_ref"] = retried["attempt_ref"] = "2"
    for step in retried["steps"]:
        step["action_receipt_ref"] = step["locator"]["snapshot_receipt_ref"] = "retry-" + step["step_id"]
    plan = dict(run_id="readonly", cases=[first, retry])
    batch = chrome["build_batch"](tmp_path, plan, "approved", dict(receipt, cases=[receipt, retried]))
    assert batch["summary"] == {"completed": 1, "passed": 0}
    assert [row["status"] for row in batch["cases"]] == ["blocked", "observed"]
    assert not any(row["final_passed"] for row in batch["cases"])


def test_rejects_steps_outside_the_proven_sequence(tmp_path):
    import copy
    original, source = sample("middle")

    def rejected(change, code):
        plan, receipt = copy.deepcopy((original, source))
        change(plan, receipt["steps"])
        with pytest.raises(ValueError, match=code):
            chrome["build_batch"](tmp_path, plan, "approved", receipt)
    rejected(lambda p, rows: rows.reverse(), "E_CHROME_STEP_ORDER")
    rejected(lambda p, rows: p.update(stopped_before="details"), "E_CHROME_PLAN_STOP")
    rejected(lambda p, rows: p["steps"][1].pop("display_only"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: p.pop("read_guard"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: p["steps"][2].update(action="click"), "E_CHROME_READ_PLAN")
    rejected(lambda p, rows: rows[1].pop("guard_after"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: rows[2].pop("guard_before"), "E_CHROME_READ_PRECONDITION")
    rejected(lambda p, rows: rows[1]["readback"]["page_result"].update(cause="absent"), "E_CHROME_STEP_AFTER_FAILURE")
    rejected(lambda p, rows: rows[2]["readback"]["page_result"].update(actual="forged"), "E_CHROME_STEP_VERIFICATION")
    rejected(lambda p, rows: rows[2].pop("action_receipt_ref"), "E_CHROME_ACTION_RECEIPT")
    rejected(lambda p, rows: rows[2]["locator"].update(snapshot_excerpt="incorrect"), "E_CHROME_READ_EVIDENCE")
    rejected(lambda p, rows: rows[2].pop("readback"), "E_CHROME_STEP_VERIFICATION")

    def reused(_, rows):
        rows[2]["action_receipt_ref"] = rows[2]["locator"]["snapshot_receipt_ref"] = "snap-2"
    rejected(reused, "E_CHROME_READ_EVIDENCE")


def test_first_guard_failure_records_the_candidate_without_business_dispatch(tmp_path):
    plan, receipt = sample("wrong")
    case, = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    assert case["progress"] == "interrupted" and not case["final_passed"]
    assert case["steps"][0]["guard_before"]["actual"] == "T-01"
    assert case["steps"][0]["action_tool"] is None
    assert case["steps"][0]["images"][0]["missing_reason"]


def transfers(scenario="wrong"):
    first, a = sample(scenario)
    second, b = sample("pass")
    first.update(packet_id="first", depends_on=[], session_guard=dict(selector="#user", text="one"))
    second.update(packet_id="later", depends_on=[], session_guard=dict(selector="#user", text="two"))
    second["case_id"] = b["case_id"] = "other"
    b["binding"].update(pageId=8, targetId="two")
    for step in b["steps"]:
        step["readback"]["binding"] = b["binding"]
        step["locator"]["pageId"] = 8
        step["action_receipt_ref"] = step["locator"]["snapshot_receipt_ref"] = "later-" + step["step_id"]
    def proof(plan, row, second):
        def at(i):
            return f"2026-12-12T11:00:{second+i:02d}+08:00"
        return dict(packet_id=plan["packet_id"], case_id=row["case_id"], branch_id=row["branch_id"],
                    attempt_ref=row["attempt_ref"], current=dict(row["binding"], windowId=second),
                    login_verified=True, login_retained=True, started_at=at(0), actions_started_at=at(1),
                    actions_ended_at=at(2), ended_at=at(3))
    before, after = proof(first, a, 1), proof(second, b, 5)
    old = before["current"]
    after.update(original=old, retained=old, retained_after=old, blank=dict(after["current"], url="about:blank"),
                 opened=dict(original_window_id=1, window_id=5))
    return (dict(run_id="readonly", cases=[first, second]),
            dict(a, cases=[a, b], transfers=[before, after]))


def test_transfer_violations_block_only_affected_evidence(tmp_path):
    import copy
    base = transfers()
    def build(plan, receipt):
        return chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    first, last = build(*base)
    assert last["final_passed"]
    for change in ("missing", "depends", "retained", "window", "login", "time", "identity"):
        plan, receipt = copy.deepcopy(base)
        proof = receipt["transfers"][1]
        if change == "missing":
            receipt["transfers"].pop()
        elif change == "depends":
            plan["cases"][1]["depends_on"] = ["first"]
        elif change == "retained":
            del proof["retained_after"]
        elif change == "window":
            proof["current"]["windowId"] = 1
        elif change == "login":
            proof["login_verified"] = False
        elif change == "time":
            proof["started_at"] = receipt["started_at"]
        else:
            proof["packet_id"] = "other"
        prior, affected = build(plan, receipt)
        assert prior == first and affected["steps"][-1]["status"] == "passed"
        assert not affected["final_passed"] and affected["status"] == "blocked", change
        assert affected["steps"][0]["findings"][-1]["status"] == "failed"


@pytest.mark.parametrize("variant", ["transfer", "middle", "pass"])
def test_report_and_review_keep_the_same_attempt_totals(tmp_path, monkeypatch, variant):
    main = HERE.parents[1] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    plan, receipt = transfers("pass" if variant == "transfer" else variant)
    a, b = plan["cases"]
    before, after = receipt["transfers"]
    b["depends_on"] = ["first"]
    if variant != "transfer":
        b["case_id"] = receipt["cases"][1]["case_id"] = after["case_id"] = a["case_id"]
        b["attempt_ref"] = receipt["cases"][1]["attempt_ref"] = after["attempt_ref"] = "later"
    plan["approval_ref"] = "approved"
    source = tmp_path / "original.json"
    source.write_bytes(json.dumps(plan).encode())
    digest = receipt["plan_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    output = Path(chrome["prepare"](suite, tmp_path, source, digest)["output"])
    # Only the batch host is simulated. Collect each attempt via the approved adapter.
    (output / ".batch-start.json").write_text(json.dumps(dict(run_id=plan["run_id"], plan_sha256=digest)))
    initial = run_prepared(output, "middle" if variant == "middle" else "pass", 1)
    (output / "transfer-1.json").write_text(json.dumps(dict(proof=before, result=initial)))
    receipt["cases"] = [initial, run_prepared(output, "pass", 2)]
    (output / "transfer-2.json").write_text(json.dumps(dict(proof=after, result=receipt["cases"][1])))
    if variant == "transfer":
        # Corrupt only the second handoff after a valid dependency check.
        after["login_verified"] = False
    path = tmp_path / "receipt.json"
    path.write_bytes(json.dumps(receipt).encode())
    report = chrome["seal"](suite, tmp_path, path)
    original = Path(report["observations"])
    batch = json.loads(original.read_bytes())
    expected = dict(completed=2 if variant == "transfer" else 1, passed=int(variant != "middle"))
    view = suite.load_package("review").review_anomalies(original)
    assert batch["summary"] == expected == {k: view["summary"][k] for k in expected}
    assert batch["cases"][0]["final_passed"] == view["cases"][0]["final_passed"]
    if variant == "transfer":
        assert "批次交接" in Path(report["report_html"]).read_text(encoding="utf8")
        assert not view["cases"][1]["final_passed"] and not view["groups"]
    else:
        assert not batch["cases"][1]["steps"][0].get("findings")


@pytest.mark.parametrize("invalid,depends,ok", [(False, False, True), (False, True, False), (True, False, False)])
def test_new_window_may_recheck_an_unverified_but_not_expired_login(tmp_path, invalid, depends, ok):
    plan, receipt = transfers("pass")
    first, second = plan["cases"]
    second["session_guard"] = first["session_guard"]
    if depends:
        second["depends_on"] = ["first"]
    proof = receipt["transfers"][0]
    proof["login_retained"] = False
    if invalid:
        proof["session_invalid"] = True
    first, later = chrome["build_batch"](tmp_path, plan, "approved", receipt)["cases"]
    assert first["final_passed"]
    assert later["final_passed"] == ok
