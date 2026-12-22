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
