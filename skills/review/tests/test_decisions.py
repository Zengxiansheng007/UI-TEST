"""T11 controlled observations delivered using the selected suite, no browser."""
import json
from pathlib import Path
import sys

import pytest


def suite_at_checkout():
    root = Path(__file__).resolve().parents[2] / "ui-test"
    sys.path.insert(0, str(root / "scripts"))
    from ui_test_core.suite import selected_suite
    return selected_suite(root)


@pytest.fixture
def suite(monkeypatch):
    root = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.setenv("UI_TEST_SUITE", str(root))
    return suite_at_checkout()


def sample(number, impact="refresh", verdict="pending", *, unknown=False):
    pending = dict(status=verdict, occurrence_id=f"E{number}", source="sidebar",
                   impact=impact, recommendation="confirm", image_missing_reason="transient")
    step = dict(step_id="Q1", status="unknown" if unknown else "passed", action_tool="click",
                action="检查处理结果", page_result=dict(status="unknown" if unknown else "passed"),
                actual_result="结果未知" if unknown else "送审成功", findings=[pending] if verdict else [])
    if unknown:
        step.update(write_result=dict(object_id="S3", acceptance="unknown", sent="unknown", delivered="unknown"))
    progress = "interrupted" if unknown else "complete"
    return dict(run_id="B1", case_id=f"C{number}", branch_id="main", attempt_ref="1",
                status="blocked" if verdict or unknown else "observed", dispatch_count=1,
                browser_binding=dict(pageId=1, targetId="controlled"), start_module="样本",
                attempt_progress=progress, progress=progress, final_passed=not verdict and not unknown, steps=[step])


def deliver(suite, root, cases):
    from ui_test_core.artifact_layout import ProjectLayout
    root.mkdir(parents=True, exist_ok=True)
    folder = ProjectLayout(root).run_dir("explore-chrome", "B1")
    folder.mkdir(parents=True)
    batch = dict(stage="explore-chrome", run_id="B1", cases=cases)
    return suite.load_package("execution-report").deliver_observations(suite, batch, folder)


def reply(view, verdict="defect", *, which=0, ref="A1", members=None, revise=False):
    group = view["original_groups"][which]
    shown = [m["occurrence_id"] for m in group["members"]]
    return dict(run_id=view["run_id"], source_sha256=view["source_sha256"], revision=view["revision"],
                reply_id=ref, group_id=group["group_id"], displayed=shown, decision=verdict,
                selected=shown if members is None else members, revise=revise, basis="用户答复，按展示范围处理")


def four():
    return [sample(1, verdict="failed"), sample(2), sample(3, verdict=None, unknown=True),
            sample(4, verdict=None)]


def test_q008_decision_correction_and_reread(suite, tmp_path):
    delivery = deliver(suite, tmp_path, four())
    source = Path(delivery["observations"])
    before = source.read_bytes()
    review = suite.load_package("review")
    initial = review.review_anomalies(source)
    decision = reply(initial)
    defect = review.decide_anomalies(source, decision)
    assert defect["summary"] == dict(completed=3, interrupted=1, not_started=0, passed=1, pending_groups=0,
                                     pending_occurrences=0, confirmed_defects=1, unknown_writes=1)
    correction = reply(defect, "unrelated", ref="A2", revise=True)
    revised = review.decide_anomalies(source, correction)
    assert revised["summary"] == dict(defect["summary"], passed=2, confirmed_defects=0)
    assert review.decide_anomalies(source, decision) == revised == review.review_anomalies(source)
    assert revised["original_groups"] == initial["groups"]
    assert revised["history"] == [decision, correction] and revised["revision"] == 2
    assert revised["effective"]["E2"] == correction
    assert source.read_bytes() == before


def test_split_only_shown_members(suite, tmp_path):
    cases = [sample(i) for i in range(1, 21)] + [sample(21, "save")]
    cases[0]["steps"][0]["findings"].extend(sample(22, verdict="failed")["steps"][0]["findings"])
    source = deliver(suite, tmp_path, cases)["stage_record"]
    review = suite.load_package("review")
    first = review.review_anomalies(source)
    deferred = reply(first, "defer", members=["E20"])
    paused = review.decide_anomalies(source, deferred)
    assert paused["summary"]["passed"] == 0
    others = reply(paused, "unrelated", members=[f"E{i}" for i in range(1, 20)], ref="A2")
    partial = review.decide_anomalies(source, others)
    assert partial["summary"]["passed"] == 18
    assert [g["case_ids"] for g in partial["groups"]] == [["C20"], ["C21"]]
    assert partial["history"] == [deferred, others]
    request = reply(partial, "request_evidence", members=["E20"], ref="A3")
    request["displayed"] = ["E20"]
    current = review.decide_anomalies(source, request)
    assert current["summary"] == partial["summary"]
    assert current["effective"]["E20"]["decision"] == "request_evidence"
    assert current["original_groups"] == first["groups"]


def test_ambiguous_unshown_cross_run_and_implicit_reversal_denied(suite, tmp_path):
    source = deliver(suite, tmp_path, [sample(1), sample(2), sample(3, "save")])["stage_record"]
    review = suite.load_package("review")
    first = review.review_anomalies(source)
    choice = reply(first, members=["E1"])
    for change in [dict(selected=["E3"]), dict(selected=["E2"], displayed=["E1"]), dict(displayed=["E1", "E2", "E4"]),
                   dict(decision="maybe"), dict(selected=[]), dict(selected=["E1", "E1"]), dict(run_id="B2"),
                   dict(source_sha256="0" * 64), dict(approve_p1=True), dict(basis=""), dict(revision=False)]:
        with pytest.raises(ValueError):
            review.decide_anomalies(source, {**choice, **change})
    assert review.review_anomalies(source) == first
    now = review.decide_anomalies(source, choice)
    for invalid in [reply(now, "unrelated", members=["E1"], ref="A2"), dict(choice, decision="unrelated"),
                    reply(first, "defer", members=["E2"], ref="A2")]:
        with pytest.raises(ValueError):
            review.decide_anomalies(source, invalid)
    assert review.review_anomalies(source) == now


def test_same_case_pending_unknown_failure_and_missing_required_evidence(suite, tmp_path):
    cases = [sample(1, unknown=True), sample(2), sample(3), sample(4)]
    for case, verdict in zip(cases[1:], ("pending", "failed", "insufficient")):
        case["steps"][0]["findings"].extend(sample(case["case_id"], "save", verdict)["steps"][0]["findings"])
    source = deliver(suite, tmp_path, cases)["observations"]
    review = suite.load_package("review")
    view = review.review_anomalies(source)
    after = review.decide_anomalies(source, reply(view, "unrelated"))
    assert after["summary"]["passed"] == 0 and after["summary"]["unknown_writes"] == 1
    assert after["groups"][0]["case_ids"] == ["C2"]


def test_registered_report_and_immutable_snapshot(suite, tmp_path):
    cases = four()
    cases[3]["start_module"] = "查询"
    delivery = deliver(suite, tmp_path / "product", cases)
    stage = Path(delivery["stage_record"])
    original = json.loads(stage.read_bytes())
    page = Path(delivery["report_html"])
    entry = tmp_path / "product" / original["report_owner"]["entry_refs"][0]
    before = {key: Path(delivery[key]).read_bytes() for key in ("observations", "step_evidence")}
    snapshot = tmp_path / "snapshot.html"
    suite.load_package("execution-report").export_portable(stage, snapshot)
    saved = snapshot.read_bytes()
    review = suite.load_package("review")
    view = review.review_anomalies(entry)
    for action, title, total in [("defect", "确认缺陷", 1), ("unrelated", "确认无关", 2)]:
        answer = reply(view, action, ref=f'R{total}', revise=total == 2)
        view = review.decide_anomalies(entry, answer)
        assert review.review_anomalies(page) == view == review.review_anomalies(stage)
        html = page.read_text("utf8")
        assert f'执行完整 3 · 最终通过 {total}' in html
        assert "送审成功" in html and "明确失败" in html and "受理未知" in html
        assert "确认缺陷" in html and title in html.split('id="case-2-step-1"')[1].split("</li>")[0]
        registration = json.loads(stage.read_bytes())
        assert registration["stage_id"] == original["stage_id"] and registration["cases"] == original["cases"]
        assert registration["report_ref"] == original["report_ref"] and registration["anomaly_review"]["revision"] == total
        assert registration["anomaly_review"]["summary"] == view["summary"]
        summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
        assert summary["summary"] == view["summary"] and summary["cases"][1]["final_passed"] == (total == 2)
        assert snapshot.read_bytes() == saved and all(Path(delivery[k]).read_bytes() == b for k, b in before.items())
        assert review.sync_anomalies(stage) == view


def test_cli_rejects_conflicting_or_missing_history_and_retains_replies(suite, tmp_path):
    import os
    import subprocess

    delivery = deliver(suite, tmp_path, four())
    stage = Path(delivery["stage_record"])
    path = tmp_path / "reply.json"
    command = [sys.executable, "-B", str(suite.skill_path("review") / "scripts/inspect_steps.py"),
               "--anomalies", str(stage)]
    env = {**os.environ, "PYTHONPATH": str(suite.root / "scripts")}
    review = suite.load_package("review")
    view = review.review_anomalies(stage)
    path.write_text(json.dumps(reply(view)), encoding="utf8")
    after = json.loads(subprocess.check_output([*command, "--reply", str(path)], env=env))
    assert after == review.review_anomalies(stage) and after["revision"] == 1
    journal = stage.with_name("anomaly-decisions.json")
    saved = journal.read_bytes()
    journal.write_text("[]", "utf8")
    with pytest.raises(ValueError, match="E_REVIEW_JOURNAL_CONFLICT"):
        review.review_anomalies(stage)
    journal.write_bytes(saved)
    assert json.loads(subprocess.check_output([*command, "--sync"], env=env)) == after


def test_reject_unregistered_source_or_stage_conflict_before_saving(suite, tmp_path):
    delivery = deliver(suite, tmp_path, four())
    stage = Path(delivery["stage_record"])
    review = suite.load_package("review")
    view = review.review_anomalies(stage)
    original = json.loads(stage.read_bytes())
    for key in ("cases", "report_owner"):
        broken = dict(original)
        broken[key] = [] if key == "cases" else {}
        stage.write_text(json.dumps(broken), "utf8")
        with pytest.raises(ValueError):
            review.decide_anomalies(stage, reply(view))
        assert not stage.with_name("anomaly-decisions.json").exists()
    stage.write_text(json.dumps(original), "utf8")
    before = Path(delivery["observations"]).read_bytes()
    Path(delivery["observations"]).write_bytes(before + b" ")
    refreshed = review.review_anomalies(stage)
    with pytest.raises(ValueError, match="E_REVIEW_ORIGINAL_MISMATCH"):
        review.decide_anomalies(stage, reply(refreshed))
    assert not stage.with_name("anomaly-decisions.json").exists()


def test_prior_failed_attempt_and_note_only(suite, tmp_path):
    second = sample(2)
    second.update(attempt_ref="2", case_id="C1")
    cases = [sample(1, verdict="failed"), second, sample(3, verdict="note")]
    delivery = deliver(suite, tmp_path, cases)
    review = suite.load_package("review")
    view = review.review_anomalies(delivery["stage_record"])
    result = review.decide_anomalies(delivery["stage_record"], reply(view, "unrelated"))
    assert result["summary"]["completed"] == 2 and result["summary"]["passed"] == 1
    assert result["cases"][0]["final_passed"] is False
