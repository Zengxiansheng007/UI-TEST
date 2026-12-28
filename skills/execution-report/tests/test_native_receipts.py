"""Sealed native reads from an isolated fixture, without any browser or model calls."""
from hashlib import sha256
import json

import pytest
from ui_test_core.suite import selected_suite


@pytest.fixture
def assess():
    from importlib import import_module
    package = selected_suite().load_package("execution-report")
    return import_module(package.__name__ + ".four_results").assess_batch


def sample(project, stage, *, bad=None, actual=0):
    chrome = stage == "explore-chrome"
    verifier = "codex" if chrome else "midscene"
    actor = "chrome-devtools-mcp" if chrome else "midscene"
    tool = "take_snapshot" if chrome else "aiAssert"
    path = project / "运行" / "batch"
    path.mkdir(parents=True)
    spec = dict(id="count", area="review", target="Total", expected=0, source="C.md#total")
    source_step = dict(step_id="s", action="Add A", operation="click" if chrome else "aiTap",
                       expected_result="No vacancies", result_checks=[spec])
    case = dict(case_id="C", branch_id="main", attempt_ref="A", run_id="R", attempt_progress="complete",
                original_requirements=dict(version="1.3", case_id="C", source="C.md", steps=[source_step]))
    binding = dict(case_id="C", branch_id="business", object_id="row-a", plan_file="case.json")
    case["planned_steps"] = [dict(source_step, case_plan_sha256="a"*64, case_binding=binding)]
    assertion = dict(tool=tool, execution_ref="after-1", passed=actual == 0)
    step = dict(step_id="s", action="Add A", operation=source_step["operation"], status="passed",
                object_id="row-a", action_receipt_ref="act", action_actor=actor, verification_actor=verifier)
    fact = dict(id="count", value=actual, case_id="C", step_id="s", run_id="R", attempt_id="A",
                branch_id="main", source_branch_id="business", object_id="row-a", case_plan_sha256="a"*64,
                area="review", controls=1, label="Total", ready=True, strategy="explore-chrome" if chrome else "explore",
                verification_actor=verifier, assertion=assertion)
    if bad:
        fact.update(bad)
    f = project / "raw.json"
    f.write_text(json.dumps([fact]), "utf8")
    evidence = dict(file="raw.json", sha256=sha256(f.read_bytes()).hexdigest(), pointer="/0/value")
    row = dict(result_id="count", actual=actual, expected=0, status="passed" if actual == 0 else "mismatch",
               source=spec["source"], ownership="label", evidence=evidence, assertion=assertion, verification_actor=verifier)
    step["results"] = [row]
    case["steps"] = [step]
    return path, dict(stage=stage, run_id="R", cases=[case])


def outcome(assess, path, batch):
    name = ".chrome-projection.sha256" if batch["stage"] == "explore-chrome" else ".midscene-projection.sha256"
    (path/name).write_text(sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest(), "ascii")
    return assess(batch, path)[0]["assessment"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("actual, expected", [(0, "passed"), (1, "failed")])
def test_native_action_and_actual_assertion(assess, tmp_path, stage, actual, expected):
    path, batch = sample(tmp_path, stage, actual=actual)
    result = outcome(assess, path, batch)
    assert result["business"] == expected
    assert result["steps"][0]["checks"][0]["actual"] == actual
    (tmp_path / "raw.json").write_bytes(b"[]")
    assert assess(batch,path)[0]["assessment"]["business"] == "undetermined"


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("bad", [{"attempt_id":"B"}, {"branch_id":"business"}, {"source_branch_id":"main"},
    {"object_id":"other"}, {"step_id":"u"}, {"id":"same-amount"}, {"area":"outside"}, {"label":"Price"},
    {"ready":False}, {"value":False}, {"controls":2}, {"verification_actor":"script"}, {"assertion":{}}])
def test_same_value_wrong_proof(assess, tmp_path, stage, bad):
    path, batch = sample(tmp_path, stage, bad=bad)
    assert outcome(assess,path,batch)["business"] == "undetermined"


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_native_ignores_page_status_and_requires_original_actor(assess, tmp_path, stage):
    path, batch = sample(tmp_path, stage)
    step = batch["cases"][0]["steps"][0]
    step["page_result"] = dict(status="passed",actual=0)
    step["action_actor"] = "playwright"
    assert outcome(assess,path,batch)["business"] == "undetermined"
    step["action_actor"] = "midscene" if stage == "midscene" else "chrome-devtools-mcp"
    step.pop("results")
    assert outcome(assess,path,batch)["business"] == "undetermined"


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_unknown_dispatch_cannot_be_promoted_by_successful_display(assess, tmp_path, stage):
    path, batch = sample(tmp_path, stage)
    step = batch["cases"][0]["steps"][0]
    step.update(write_state="unknown", write_result=dict(object_id="row-a", acceptance="unknown"))
    result = outcome(assess, path, batch)
    assert result["business"] == "undetermined"
    assert result["steps"][0]["checks"][0]["status"] == "passed"


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("change,expected", [
    ("rejected", "undetermined"), ("rollback", "failed"), ("other-object", "passed"),
    ("late", "passed"), ("expected-rejection", "passed"), ("conflict", "undetermined"),
    ("unattributed", "passed"), ("disconnected", "undetermined"),
])
def test_business_result_uses_same_write_layer(assess, tmp_path, stage, change, expected):
    path, batch = sample(tmp_path, stage)
    case = batch["cases"][0]
    step = case["steps"][0]
    case["original_requirements"]["steps"][0]["result_checks"][0]["write_level"] = "effective"
    step.update(write_state="accepted", write_result=dict(object_id="row-a", acceptance="accepted"))
    if change == "rejected":
        step.update(write_state="rejected", write_result=dict(object_id="row-a", acceptance="rejected"))
    elif change == "disconnected":
        step.update(write_state="unknown")
    elif change == "rollback":
        # The approved after-action observation itself demonstrates the failed effect.
        path0 = tmp_path / "raw.json"
        facts = json.loads(path0.read_text("utf8"))
        facts[0].update(value=1, assertion=dict(facts[0]["assertion"], passed=False))
        path0.write_text(json.dumps(facts), "utf8")
        step["results"][0].update(actual=1, status="mismatch", assertion=facts[0]["assertion"])
        step["results"][0]["evidence"]["sha256"] = sha256(path0.read_bytes()).hexdigest()
    elif change == "other-object":
        step["write_result"].update(object_id="row-b", acceptance="rejected", sent="verified", delivered="verified")
    elif change == "late":
        step["signals"] = dict(late_responses=[dict(accepted=False, source_step_id="s")])
    elif change == "expected-rejection":
        step.update(write_state="rejected", write_result=dict(object_id="row-a", acceptance="rejected",
                                                               expected_rejection=True))
    else:
        step["write_result"].update(acceptance="unknown" if change == "unattributed" else "conflict")
    result = outcome(assess, path, batch)
    assert result["business"] == expected
    levels = result["steps"][0]["write_effect"]
    assert levels["dispatched"] == "verified"
    assert levels["effective"] == ("mismatch" if change=="rollback" else "passed")
    assert levels["sent"] == "unknown"
    assert levels["delivered"] == "unknown"


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("order,time,expected", [
    (True, True, "passed"), (False, None, "failed"), (True, None, "undetermined"),
])
def test_list_comparison_survives_reassessment(assess, tmp_path, stage, order, time, expected):
    path, batch = sample(tmp_path, stage)
    step = batch["cases"][0]["steps"][0]
    step["order_comparison"] = dict(assertions={"相对行序":order,"时间":time},
                                    observed={"page":1,"after":[["First row","12:04"]]})
    result = outcome(assess, path, batch)
    assert result["business"] == result["steps"][0]["business"] == expected
    assert result["steps"][0]["checks"][0]["actual"] == 0
    assert ("s / 列表 · 时间" in result["evidence"]["gaps"]) == (time is None)
    from importlib import import_module
    module = import_module(selected_suite().load_package("execution-report").__name__ + ".four_results")
    html = module.assessment_html(result)
    assert "首次返回" in html and "First row" in html and "相对行序" in html
    assert module.assessment_summary(assess(batch, path))[expected] == 1
    (tmp_path / "raw.json").write_text("[]", "utf8")
    assert assess(batch, path)[0]["assessment"]["business"] == "undetermined"


@pytest.mark.parametrize("level,receipt,state,verdict", [
    ("accepted", "rejected", None, "failed"), ("rejected", "accepted", None, "failed"),
    ("accepted", "accepted", None, "passed"), ("rejected", "rejected", None, "passed"),
    ("accepted", "conflict", None, "undetermined"),
    ("accepted", "unknown", "write_outcome_unknown", "undetermined"),
    ("accepted", "unknown", "write_unknown", "undetermined"),
    ("accepted", "unknown", "write_unconfirmed", "undetermined"),
])
def test_sealed_acceptance_layer(assess, tmp_path, level, receipt, state, verdict):
    path, batch = sample(tmp_path, "explore-chrome")
    step = batch["cases"][0]["steps"][0]
    result = dict(object_id="row-a", level=level, acceptance=receipt)
    if receipt in ("accepted", "rejected"):
        result["recheck"] = dict(result_id="count", execution_ref="second", actual=receipt)
    step.update(write_state=state, write_result=result)
    assessed = outcome(assess, path, batch)
    assert assessed["business"] == assessed["steps"][0]["business"] == verdict
    check = assessed["steps"][0]
    assert check["checks"][0]["status"] == "passed"
    if verdict == "failed":
        assert check["write_effect"]["recheck"]["actual"] == receipt
        result["object_id"] = "other"
        assert outcome(assess, path, batch)["business"] != "failed"


@pytest.mark.parametrize("stage,verdict", [("midscene", "undetermined"), ("explore-chrome", "failed")])
def test_returned_rows_reach_report_and_catalog(tmp_path, stage, verdict):
    deliver_list(tmp_path, stage, verdict)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("edit", [False, True])
@pytest.mark.parametrize("verdict", ["passed", "failed"])
def test_visible_first_return_reaches_both_deliveries(tmp_path, stage, edit, verdict):
    deliver_list(tmp_path, stage, verdict, visible=True, edit=edit)


def deliver_list(tmp_path, stage, verdict, *, visible=False, edit=False):
    from importlib import import_module
    from pathlib import Path
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.display_order import project_order

    _, batch = sample(tmp_path, stage)
    folder = ProjectLayout(tmp_path).reserve_run(stage, "R", exclusive=True)
    case, = batch["cases"]
    case.update(status="observed", browser_binding=dict(targetId="fixture", pageId=1))
    case["planned_steps"] = case["original_requirements"]["steps"]
    step, = case["steps"]
    spec, = case["planned_steps"]
    spec.update(operation="read", expected_result="First title")
    spec["result_checks"][0].update(id="heading", target="Title", expected="First")
    raw = tmp_path / "raw.json"
    fact, = json.loads(raw.read_bytes())
    del fact["source_branch_id"], fact["case_plan_sha256"]
    fact.update(id="heading", label="Title", value="First")
    raw.write_text(json.dumps([fact]), "utf8")
    step.update(operation="read", observation_actor=step["action_actor"], action_tool="read",
                expected_result="First title", actual_result="First")
    step["results"][0].update(result_id="heading", actual="First", expected="First")
    step["results"][0]["evidence"]["sha256"] = sha256(raw.read_bytes()).hexdigest()
    actor = step["verification_actor"]
    policy = dict(heading="heading", columns=["Title", "Time"], match=[], edit=False, page=1,
                  size=3, offset_minutes=480, tolerance_ms=60000, check_notice=False, filters={})
    peers = [["Second", "2026-01-01 12:03"], ["Third", "2026-01-01 12:01"]]
    after = [["First", "2026-01-01 12:05"], *(peers[::-1] if verdict == "failed" else peers)]
    row = dict(checks=[dict(phase="after", kind="native", id="heading", private=False, actor=actor, actual="First")],
               native_readback=dict(verification_actor=actor, results=step["results"]), stage=stage,
               object_ref="First", stop=None, display_order=dict(before=peers, after=after, page=1, size=3))
    if visible:
        stamp = "2025-01-01 08:00"
        baseline = [[title, stamp] for title in ("Second", "Same", "Other", "Same", "Last")]
        returned = [["First", stamp], *baseline[:4]]
        if edit:
            baseline[4] = ["Old", stamp]
            row["object_ref"] = "Old"
        if verdict == "failed":
            returned[3], returned[4] = returned[4], returned[3]
        row["checks"][0].update(expected="First", passed=True)
        row["display_order"].update(before=baseline, after=returned, size=5, capture="first-return",
            baseline=dict(page=1, size=5, filters={}), filters={}, server=1735689600000,
            original_time=stamp if edit else None, interference=False)
        policy.update(size=5, edit=edit, visible_order=dict(individual=False, peer="Second"))
    project_order(row, dict(display_order=policy), step)
    marker = ".chrome-projection.sha256" if stage == "explore-chrome" else ".midscene-projection.sha256"
    (folder / marker).write_text(sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest(), "ascii")
    suite = selected_suite()
    delivery = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    saved = json.loads(Path(delivery["execution_summary"]).read_bytes())
    html = Path(delivery["report_html"]).read_text("utf8")
    lookup = import_module(suite.load_package("run-catalog").__name__ + ".lookup").lookup
    match, = lookup(tmp_path, stage="R", read_only=True)["matches"]
    assert saved["assessment_summary"][verdict] == 1
    assert saved["assessment_summary"] == match["assessment_summary"]
    assert saved["cases"][0]["assessment"] == match["attempts"][0]["assessment"]
    assert "首次返回" in html and "相对行序" in html and "Second" in html
    if visible:
        projected = match["attempts"][0]["assessment"]["steps"][0]["order_comparison"]
        assert projected["observed"] == row["display_order"]
        assert projected["visible"]["groups"] == [dict(positions=[3, 5], count=2)]
        assert "组内个体先后不可辨" in html and "同显位置" in html
        assert ("差异位置" in html) == (verdict == "failed")
        assert "原行位置" in html if edit else "正常翻出" in html


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("kind", ["technical", "diagnostic", "business"])
@pytest.mark.parametrize("page_ok", [True, False])
def test_order_anchor_is_the_planned_heading_not_the_entire_original(assess, tmp_path, stage, kind, page_ok):
    path, batch = sample(tmp_path, stage)
    case, = batch["cases"]
    req, = case["original_requirements"]["steps"]
    req["result_checks"] = [dict(id="other", kind=kind, expected=7), *req["result_checks"]]
    step, = case["steps"]
    step["order_comparison"] = dict(assertions={"页码和条数": page_ok})
    row = outcome(assess, path, batch)
    expected = ("undetermined" if kind == "business" else "passed") if page_ok else "failed"
    assert row["business"] == expected
    assert row["evidence"]["technical"] == (["s / other"] if kind == "technical" else [])
    assert row["evidence"]["gaps"] == (["s / other"] if kind == "business" else [])
    if kind == "technical":
        case["planned_steps"][0]["result_checks"] = req["result_checks"]
        assert outcome(assess, path, batch)["business"] == expected
    step["order_comparison"]["heading"] = "other"
    assert outcome(assess, path, batch)["business"] == "undetermined"
    del step["order_comparison"]["heading"]
    case["planned_steps"][0]["result_checks"] = [req["result_checks"][0]]
    assert outcome(assess, path, batch)["business"] == "undetermined"
