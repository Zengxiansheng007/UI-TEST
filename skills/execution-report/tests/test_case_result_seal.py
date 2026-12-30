"""The shared publisher must reject incomplete results before creating the archive."""
import json
import os
from pathlib import Path
import subprocess
import sys


def test_success_requires_all_results(tmp_path):
    skills = Path(__file__).resolve().parents[2]
    folder = tmp_path / "recovery"
    folder.mkdir()
    plan = dict(step_id="step", action="Read stock", result_checks=[dict(id="stock", expected=False)])
    case = dict(run_id="recovery", case_id="stock", attempt_ref="first", status="observed",
                planned_steps=[plan], steps=[dict(step_id="step",action="Read stock",status="passed")])
    result = subprocess.run([sys.executable, "-B", str(skills/"explore/scripts/publish_observations.py"),str(folder)],
        input=json.dumps(dict(stage="midscene",run_id="recovery",cases=[case])), encoding="utf8",
        capture_output=True, env=dict(os.environ,UI_TEST_SUITE=str(skills/"ui-test")))
    assert result.returncode and "E_CASE_RESULT" in result.stderr
    assert not (folder/"observations.json").exists()


def test_same_value_cannot_borrow_a_sibling_reference(tmp_path):
    import hashlib
    import runpy
    import pytest
    module = Path(__file__).resolve().parents[2] / "ui-test/scripts/ui_test_core/case_results.py"
    check = runpy.run_path(str(module))["validate_results"]
    f = tmp_path / "case-facts-1.json"
    f.write_text(json.dumps([dict(id="sibling", value=False)]))
    ref = dict(file=f.name, pointer="/0/value", sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    result = dict(result_id="stock", status="passed", expected=False, actual=False, evidence=ref, ownership="label")
    plan = dict(step_id="s",case_plan_sha256="a"*64,result_checks=[dict(id="stock",expected=False)])
    with pytest.raises(ValueError, match="E_CASE_RESULT"):
        check(plan, dict(status="passed", results=[result]), tmp_path)


def test_exploration_shows_independent_expectations_outside_diagnostics():
    from ui_test_core.suite import selected_suite
    reporter = selected_suite().load_package("execution-report")
    import importlib
    render = importlib.import_module(reporter.__name__ + ".stage_report").render_step
    step = dict(step_id="one", action="Read", status="failed", phase="test", results=[
        dict(result_id="stock<one>", expected=False, actual=False, status="passed"),
        dict(result_id="total", expected=3, actual=0, status="mismatch"),
        dict(result_id="notice", expected="saved", status="unreadable")])
    for chrome in (False, True):
        _, html, _ = render(step, "one", [], {}, exploration=True, chrome=chrome)
        visible, technical = html.split('<details class="step-technical">')
        assert "stock&lt;one&gt;" in visible and "stock<one>" not in html
        assert "预期 false" in visible and "实际 false" in visible
        assert "预期 3" in visible and "实际 0" in visible and "mismatch" in visible
        assert "未取得读值" in visible and "逐项实测" not in technical
