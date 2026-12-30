"""Outcome and evidence from a sealed, controlled plan receipt."""
import pytest

from test_four_results import fixture, deliver


@pytest.mark.parametrize("state,expected", [
    ("omitted", "undetermined"), ("missing", "undetermined"), ("failed", "failed"), ("clear", "passed")])
def test_no_error_from_original_is_not_just_a_review_flag(tmp_path, state, expected):
    folder, batch, case = fixture(tmp_path)
    case["original_requirements"]["expected_result"] = "全程无报错"
    for step in case["steps"]:
        step["monitoring"] = dict(source="standard", kind="action", required=True, basis="全程无报错",
                                  feedback=dict(status="clear", events=0, reason=""),
                                  technical=dict(status="clear", events=0, reason=""))
    first = case["steps"][0]
    if state != "clear":
        first["monitoring"]["technical"].update(status="missing", events=None, reason="连接断开")
    if state == "omitted":
        del first["monitoring"]
    if state == "failed":
        first["monitoring"]["feedback"].update(status="partial", events=1, reason="连接断开")
        first["findings"] = [dict(source="message .error", impact="保存异常", status="failed", event_index=0,
                                  occurrence_id="f1", recommendation="违反无报错", observed_step_id=first["step_id"])]
    summary, html = deliver(folder, batch)
    assert summary["cases"][0]["assessment"]["business"] == expected


@pytest.mark.parametrize("strict,expected", [(True, "failed"), (False, "passed")])
def test_success_and_an_extra_error_with_one_missing_channel(tmp_path, strict, expected):
    from test_feedback import chrome, sample
    from ui_test_core.artifact_layout import ProjectLayout
    plan, receipt = sample("success-flash")
    step, = plan["steps"]
    row, = receipt["steps"]
    feedback = row["feedback"]
    feedback["channels"].append(dict(kind="toast", severity="error", selector=".extra-error"))
    step["feedback"] = dict(channels=feedback["channels"])
    if not strict:
        step["feedback"]["expectation"] = "no-error"  # Extra plan constraint cannot rewrite original case.
    feedback["events"][0]["channel"] = 4
    feedback["coverage"]["gap"] = "断线"
    row.pop("technical")
    plan["original_case"] = dict(version="1.3", case_id="C", source="approved.md#C",
        steps=[dict(step_id="check", action="check", operation="click",
                    expected_result="完成且全程禁错" if strict else "完成",
                    result_checks=[dict(id="page_result", selector="#result", expected="T-02 completed")])])
    folder = ProjectLayout(tmp_path).reserve_run("explore-chrome", "feedback", exclusive=True)
    batch = chrome["build_batch"](folder, plan, "approved", receipt)
    current = batch["cases"][0]["steps"][0]
    assert [f["status"] for f in current["findings"] if "event_index" in f] == [
        "failed" if strict else "pending", "note"]
    summary, html = deliver(folder, batch)
    assert summary["cases"][0]["assessment"]["business"] == expected
    assert summary["assessment_summary"]["pending_occurrences"] == (0 if strict else 1)
    assert "unexpected failure" in html and "T-02 completed" in html


@pytest.mark.parametrize("actor", ["codex", "midscene"])
def test_bound_native_notice_uses_current_receipt_without_auxiliary_image(actor):
    from observer.feedback import collect_feedback, DEFAULTS
    owner = dict(run_id="R1", case_id="Q", branch_id="B1", attempt_ref="T1")
    binding = dict(page_ref="page", url="about:blank", timeOrigin=8)
    raw = dict(step_id="save", binding=binding, document=dict(url="about:blank", timeOrigin=8),
               frame=None, channels=DEFAULTS, baseline=[],
               coverage=dict(started_ms=1, ended_ms=340, termination="complete"),
               actions=[dict(tool="click", at_ms=3)], events=[
                   dict(node=1, channel=2, change="added", visible=True, source=None, at_ms=7, text="Saved Q"),
                   dict(node=2, channel=2, change="added", visible=True, source=None, at_ms=8, text="Saved Z")])
    row = dict(action_tool="click", action_receipt_ref="new", feedback=raw)
    plan = dict(step_id="save", verify={}, result_checks=[dict(id="msg", expected="Saved Q")])
    for receipt in ("new", "old"):
        step = dict(step_id="save", status="passed", verification_actor=actor, action_receipt_ref=receipt,
                    results=[dict(result_id="msg", expected="Saved Q", actual="Saved Q", status="passed",
                                  verification_actor=actor, evidence={"pointer":"/0/value"})])
        collect_feedback([plan], [row], [step], binding, owner)
        assert [f["status"] for f in step["findings"]] == ["note" if receipt == "new" else "pending", "pending"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("path_kind", ["plan", "interactive"])
def test_route_native_proof_survives_incidental_review_and_loses_to_forbidden_error(tmp_path, stage, path_kind):
    from importlib import import_module
    from test_native_receipts import sample, outcome
    from ui_test_core.suite import selected_suite

    package = selected_suite().load_package("execution-report")
    assess = import_module(package.__name__ + ".four_results").assess_batch
    path, batch = sample(tmp_path, stage)
    case = batch["cases"][0]
    step = case["steps"][0]
    event = "event_index" if path_kind == "plan" else "frame_event_index"
    step.update(monitoring=dict(source="standard", required=False,
                                feedback=dict(status="detected"), technical=dict(status="clear")),
                findings=[dict(status="pending", impact="Unexpected error", **{event: 0})])
    assert outcome(assess, path, batch)["business"] == "passed"
    case["original_requirements"]["expected_result"] = "全程无报错"
    step["monitoring"].update(required=True, basis="全程无报错", technical=dict(status="missing"))
    assert outcome(assess, path, batch)["business"] == "undetermined"
    step["findings"][0]["status"] = "failed"
    result = outcome(assess, path, batch)
    assert result["business"] == "failed"
    assert result["steps"][0]["checks"][0]["actual"] == 0
    assert result["steps"][0]["checks"][1]["actual"] == ["Unexpected error"]
