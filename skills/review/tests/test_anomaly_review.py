"""Public review entry on isolated, synthetic Chrome observations."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]


def invoke(source):
    main = ROOT / "skills/ui-test"
    return subprocess.run([sys.executable, "-B", str(ROOT / "skills/review/scripts/inspect_steps.py"),
                           "--anomalies", str(source)], capture_output=True, text=True,
                          env={**os.environ, "UI_TEST_SUITE": str(main),
                               "PYTHONPATH": str(main / "scripts")})


def review(source):
    result = invoke(source)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def write(source, cases, run="B1"):
    source.write_text(json.dumps(dict(stage="explore-chrome", run_id=run, cases=cases)), "utf8")
    return source


def sample(number, run="B1", **attributes):
    item = dict(occurrence_id=f"E{number}", status="pending", source="sidebar",
                impact="refresh", recommendation="confirm", observed_step_id="Q1",
                source_step_id="Q1", image_missing_reason="transient")
    item.update(attributes)
    return dict(run_id=run, case_id=f"C{number}", branch_id="main", attempt_ref="1",
                status="blocked", dispatch_count=1, browser_binding=dict(pageId=1, targetId="controlled"),
                steps=[dict(step_id="Q1", status="passed", action_tool="click",
                page_result=dict(status="passed"), findings=[item])])


def test_open_successful_step_with_pending_event_without_writes(tmp_path):
    source = write(tmp_path / "observations.json", [sample(1)])
    before = source.read_bytes()
    result = review(source)
    assert (result["run_id"], result["group_count"], result["occurrence_count"]) == ("B1", 1, 1)
    group, = result["groups"]
    item, = group["members"]
    assert group["case_ids"] == ["C1"] and group["representative"] == item
    assert [item[k] for k in ("case_id", "branch_id", "attempt_ref", "step_id", "occurrence_id",
                              "source_pointer", "status", "page_status")] == [
        "C1", "main", "1", "Q1", "E1", "/cases/0/steps/0/findings/0", "pending", "passed"]
    assert item["evidence"][0]["image_missing_reason"] == "transient"
    assert review(tmp_path) == result
    assert list(tmp_path.iterdir()) == [source] and source.read_bytes() == before


def test_known_20_plus_one_and_distinct_advice_without_text_grouping(tmp_path):
    cases = [sample(i) for i in range(1, 21)]
    cases.append(sample(21, impact="save"))
    cases[0]["steps"][0]["findings"].append(sample(22, recommendation="defer")["steps"][0]["findings"][0])
    result = review(write(tmp_path / "observations.json", cases))
    assert (result["group_count"], result["occurrence_count"]) == (3, 22)
    summary = {g["recommendation"] + g["impact"]: g for g in result["groups"]}
    assert summary["confirmrefresh"]["count"] == 20
    assert summary["confirmrefresh"]["case_ids"] == [f"C{i}" for i in range(1, 21)]
    assert [m["occurrence_id"] for m in summary["confirmrefresh"]["members"]] == [f"E{i}" for i in range(1, 21)]
    assert summary["deferrefresh"]["case_ids"] == ["C1"]
    assert summary["confirmsave"]["case_ids"] == ["C21"]


def test_occurrence_identity_not_text_or_channel_count(tmp_path):
    case = sample(1, channels=["error", "pageerror"])
    rows = case["steps"][0]["findings"]
    rows.extend([{**rows[0], "channels": ["console"]}, {**rows[0], "occurrence_id": "E2"}])
    cases = [case, sample(3, status="note"), sample(4, status="failed"), sample(5, status="insufficient")]
    source = write(tmp_path / "observations.json", cases)
    result = review(source)
    group, = result["groups"]
    assert group["count"] == 2 and group["case_ids"] == ["C1"]
    assert [r["channels"] for r in group["members"][0]["evidence"]] == [["error", "pageerror"], ["console"]]
    assert [r["source_pointer"] for r in group["members"][0]["evidence"]] == [
        "/cases/0/steps/0/findings/0", "/cases/0/steps/0/findings/1"]
    assert group["members"][1]["source_pointer"].endswith("/findings/2")
    assert review(source) == result
    other = review(write(source, [sample(1, run="B2")], run="B2"))
    assert other["groups"][0]["group_id"] != group["group_id"]


def test_unknowns_and_unbound_toast_locations_stay_independent(tmp_path):
    cases = [sample(1), sample(2, source="other")]
    for key, value in [("source", None), ("source", "unknown"), ("impact", "影响待核"),
                       ("recommendation", "  ")]:
        cases.extend(sample(len(cases) + 1, **{key: value}) for _ in range(2))
    for source, owner in [(None, None), (None, None), ("a", "Q1"), ("b", "Q1"), ("b", "Q1")]:
        case = sample(len(cases) + 1, source="toast .toast", source_step_id=owner, event_index=0)
        case["steps"][0]["feedback"] = dict(events=[dict(source=source, text="same")])
        cases.append(case)
    result = review(write(tmp_path / "observations.json", cases))
    assert (result["group_count"], result["occurrence_count"]) == (14, 15)
    assert result["groups"][-1]["case_ids"] == ["C14", "C15"]
    assert result["groups"][-1]["representative"]["evidence"][0]["event_pointer"].endswith("/feedback/events/0")
    assert all(g["count"] == 1 for g in result["groups"][:-1])


def test_identity_conflicts_do_not_consume_other_occurrences(tmp_path):
    source = write(tmp_path / "observations.json", [sample(1), sample(2, occurrence_id="E1")])
    assert "E_REVIEW_OCCURRENCE_CONFLICT" in invoke(source).stderr
    write(source, [sample(1), sample(2, run="B2")])
    assert "E_STEP_IDENTITY" in invoke(source).stderr



def test_open_registered_report_only_when_bound_to_same_run(tmp_path):
    leaf = "x" + hashlib.sha256(b'["B1"]').hexdigest()[:16]
    folder = tmp_path / "运行" / leaf
    folder.mkdir(parents=True)
    report = tmp_path / "report" / "示例" / "batch.html"
    report.parent.mkdir(parents=True)
    report.write_text("<html>controlled-test</html>", "utf8")
    original = write(folder / "observations.json", [sample(1)])
    stage = folder / "stage.json"
    stage.write_text(json.dumps(dict(stage_id="B1", stage_type="explore-chrome",
                                     report_ref=report.relative_to(tmp_path).as_posix(),
                                     report_owner=dict(sha256=hashlib.sha256(report.read_bytes()).hexdigest()))), "utf8")
    assert review(original) == review(stage) == review(report)
    report.write_text("<html>tampered</html>", "utf8")
    assert "E_STAGE_REPORT_DIGEST" in invoke(report).stderr
    write(original, [sample(1, run="B2")], "B2")
    assert "E_REVIEW_STAGE_IDENTITY" in invoke(stage).stderr


def test_late_event_and_redacted_unverified_source(tmp_path):
    case = sample(1, observed_step_id="Q2", source="toast .toast", event_index=0,
                  impact="do-not-echo@example.invalid")
    case["dispatch_count"] = 2
    case["steps"].append(dict(step_id="Q2", action_tool="take_snapshot", status="passed", findings=[],
                              feedback=dict(events=[dict(source="QUERY-1", text="private-text")])))
    result = review(write(tmp_path / "observations.json", [case]))
    assert "do-not-echo" not in str(result) and "private-text" not in str(result)
    group, = result["groups"]
    assert group["mergeable"] is False
    member, = group["members"]
    assert (member["step_id"], member["observed_step_id"]) == ("Q1", "Q2")
    assert member["evidence"][0]["event_pointer"] == "/cases/0/steps/1/feedback/events/0"


def test_unknown_verdict_and_missing_identity_are_visible_gaps(tmp_path):
    cases = [sample(1), sample(2, status="legacy"), sample(3, occurrence_id=None)]
    result = review(write(tmp_path / "observations.json", cases))
    assert result["occurrence_count"] == 1
    assert [gap["pointer"] for gap in result["gaps"]] == ["/cases/1/steps/0/findings/0",
                                                          "/cases/2/steps/0/findings/0"]


def test_legacy_observer_and_conflicting_channel_verdict_do_not_merge(tmp_path):
    cases = [sample(1, source="toast .toast"), sample(2, source="toast .toast")]
    source = write(tmp_path / "observations.json", cases)
    assert review(source)["group_count"] == 2
    rows = cases[0]["steps"][0]["findings"]
    rows.append({**rows[0], "status": "note"})
    assert "E_REVIEW_OCCURRENCE_CONFLICT" in invoke(write(source, cases)).stderr


def test_different_attempts_and_unstarted_case_remain_distinguishable(tmp_path):
    first, second = sample(1), sample(2)
    second.update(case_id="C1", attempt_ref="2")
    unstarted = dict(run_id="B1", case_id="C3", branch_id="main", attempt_ref="reserved",
                     status="not-executed", reason="dependency", dispatch_count=0, steps=[])
    result = review(write(tmp_path / "observations.json", [first, second, unstarted]))
    group, = result["groups"]
    assert group["case_ids"] == ["C1"] and group["count"] == 2
    assert [r["attempt_ref"] for r in group["members"]] == ["1", "2"]


def test_delayed_response_in_another_packet_uses_its_actual_attempt(tmp_path):
    a = sample(1, source="迟到自然响应", source_packet_id="A", observed_packet_id="B",
               request_index=0, offset_ms=3)
    b = sample(2)
    # Deliberately identical step IDs, distinct receiving Packet and attempt.
    b["attempt_ref"] = "2"
    left, right = a["steps"][0], b["steps"][0]
    left.update(sequence=1, action_receipt_ref="mcp-1")
    right.update(sequence=2, findings=[])
    def side(case, packet):
        return {**{k: case[k] for k in ("case_id", "branch_id", "attempt_ref")}, "packet_id": packet}
    link = dict(caller=side(a, "A"), callee=side(b, "B"))
    a["linked_call"] = dict(index=0, role="caller")
    b["linked_call"] = dict(index=0, role="callee")
    ref = dict(link["caller"], run_id="B1", action_receipt_ref="mcp-1")
    right["technical"] = dict(late_responses=[dict(source_ref=ref, source_step_id="Q1", request_index=0, offset_ms=3)])
    document = dict(stage="explore-chrome", run_id="B1", cases=[a, b], linked_calls=[link])
    source = tmp_path / "observations.json"
    source.write_text(json.dumps(document), "utf8")
    member, = review(source)["groups"][0]["members"]
    assert member["case_id"] == "C1"
    basis, = member["evidence"]
    assert basis["observed_case_id"] == "C2" and basis["observed_attempt_ref"] == "2"
    assert basis["event_pointer"] == "/cases/1/steps/0/technical/late_responses/0"
    ref["action_receipt_ref"] = "other"
    source.write_text(json.dumps(document), "utf8")
    assert invoke(source).returncode != 0
