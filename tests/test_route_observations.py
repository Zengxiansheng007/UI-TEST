"""Both native routes, synthetic input only. The delivered report and catalog are real."""
from functools import cache
from tempfile import TemporaryDirectory
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path

import pytest
from test_native_receipts import sample
from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite


ROUTES = ("midscene", "explore-chrome")
# Requirements W013, W015, W016 and W019. A tool reply alone says nothing about the value.
EXPECTED = {"normal": "passed", "mismatch": "failed", "receipt-only": "undetermined",
            "auxiliary": "passed", "required-image": "undetermined"}
LABELS = {"passed": "通过", "failed": "失败", "undetermined": "未判定"}


def emit(project, stage, scenario):
    _, batch = sample(project, stage, actual=int(scenario == "mismatch"))
    folder = ProjectLayout(project).reserve_run(stage, "R", exclusive=True)
    case, = batch["cases"]
    case.update(status="observed", browser_binding=dict(targetId="fixture", pageId=1))
    # Use the fixture as a standalone, unbound plan. There is no external case repository.
    case["planned_steps"] = case["original_requirements"]["steps"]
    step, = case["steps"]
    step.update(action_tool="click" if stage == "explore-chrome" else "aiTap",
                expected_result="No vacancies", actual_result="Tool replied")
    raw = project / "raw.json"
    fact, = json.loads(raw.read_bytes())
    del fact["source_branch_id"], fact["case_plan_sha256"]
    raw.write_bytes(json.dumps([fact]).encode())
    step["results"][0]["evidence"]["sha256"] = sha256(raw.read_bytes()).hexdigest()
    if scenario == "receipt-only":
        del step["results"]
    if scenario in {"auxiliary", "required-image"}:
        step["images"] = [dict(point="ordinary", missing_reason="Synthetic capture failed")]
        if scenario == "required-image":
            case["planned_steps"][0]["evidence_required"] = "original-page"
    # Synthetic projection for reader testing only. No live actor attestation.
    name = ".chrome-projection.sha256" if stage == "explore-chrome" else ".midscene-projection.sha256"
    (folder / name).write_text(sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest(), "ascii")
    suite = selected_suite()
    delivery = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    assessment = summary["cases"][0]["assessment"]
    reader = import_module(suite.load_package("run-catalog").__name__ + ".lookup")
    match, = reader.lookup(project, stage="R", read_only=True)["matches"]
    assert match["attempts"][0]["assessment"] == assessment, (stage, scenario)
    assert match["assessment_summary"] == summary["assessment_summary"], (stage, scenario)
    html = Path(delivery["report_html"]).read_text("utf8")
    assert "业务结果 · " + LABELS[EXPECTED[scenario]] in html, (stage, scenario)
    return assessment


def check_pair(scenario, rows):
    for stage, action, verifier in (("midscene", "midscene", "midscene"),
                                    ("explore-chrome", "chrome-devtools-mcp", "codex")):
        where = f"{scenario} / {stage} / C / s"
        assert stage in rows, f"{where}: missing route"
        assessment = rows[stage]
        expected = EXPECTED[scenario]
        assert assessment["business"] == expected, (where, assessment["business"], expected)
        step, = assessment["steps"]
        assert (step["step_id"], step["object_ref"], step["action_actor"], step["verification_actor"]) == (
            "s", "row-a", action, verifier), where
        assert step["business"] == expected and step["receipt"] == "act", where
        assert assessment["progress"] == "complete", where
        assert assessment["review"]["pending_occurrences"] == 0, where
        assert assessment["evidence"]["missing_auxiliary_images"] == int(scenario == "auxiliary"), where
        check, = step["checks"]
        if scenario == "receipt-only":
            assert "actual" not in check and assessment["evidence"]["gaps"], where
        else:
            assert check["actual"] == int(scenario == "mismatch"), where
            assert check["evidence"]["file"] == "raw.json", where


@cache
def observe(stage, scenario):
    with TemporaryDirectory() as tmp:
        return emit(Path(tmp), stage, scenario)


@pytest.mark.parametrize("scenario", EXPECTED)
def test_delivered_pair(scenario):
    rows = {route: observe(route, scenario) for route in ROUTES}
    check_pair(scenario, rows)


@pytest.mark.parametrize("scenario,route,mutation", [
    ("normal", "explore-chrome", "missing"),
    ("auxiliary", "midscene", "failed"),
    ("receipt-only", "explore-chrome", "passed"),
])
def test_reject_bad_comparison(scenario, route, mutation):
    rows = {key: observe(key, scenario) for key in ROUTES}
    check_pair(scenario, rows)
    if mutation == "missing":
        del rows[route]
    else:
        rows[route] = dict(rows[route], business=mutation)
    with pytest.raises(AssertionError, match=f"{scenario} / {route} / C / s"):
        check_pair(scenario, rows)
