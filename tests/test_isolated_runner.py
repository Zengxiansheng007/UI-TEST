"""Exercise the public command on disposable synthetic tests, including a real failure."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_isolated_status_and_recovery(tmp_path):
    folder = tmp_path / "clean copy" / "tests"
    folder.mkdir(parents=True)
    runner = folder / "run_isolated.py"
    shutil.copyfile(Path(__file__).with_name(runner.name), runner)
    manifest = {"node-example": ["tests/sample.test.cjs"], "python-example": ["tests/test_sample.py"]}
    (folder / "isolated.json").write_text(json.dumps(manifest), encoding="utf8")
    node = folder / "sample.test.cjs"
    py = folder / "test_sample.py"
    node.write_text("require('node:test')('node fixture', () => {});", encoding="utf8")
    py.write_text("""def test_positive(tmp_path, pytestconfig):
    from pathlib import Path
    base = Path(pytestconfig.getoption("basetemp"))
    assert tmp_path.parent == base
    assert base.parent == Path(pytestconfig.getoption("xmlpath")).parent
    (tmp_path / "private-material").touch()
""", encoding="utf8")

    def check(expected, **extra):
        env = dict(os.environ, PYTEST_ADDOPTS="-k impossible")
        for key in ("CI", "GITHUB_ACTIONS", "UI_TEST_ISOLATED_FAILURES"):
            env.pop(key, None)
        proc = subprocess.run([sys.executable, str(runner)], cwd=tmp_path, capture_output=True,
                              env={**env, **extra},
                              timeout=120, encoding="utf8")
        assert proc.returncode == expected, proc
        assert "do not print" not in (proc.stdout + proc.stderr)
        assert str(tmp_path) not in (proc.stdout + proc.stderr)
        if expected == 2:
            assert not proc.stdout
            return
        return json.loads(proc.stdout)

    green = check(0)
    assert green["candidate"] is None  # The loose copy must not inherit a parent repository.
    assert green["exit"] == 0
    assert green["passed"] == 2
    assert all(row["timeout_seconds"] > 600 for row in green["results"])
    assert green["manifest_sha256"] == hashlib.sha256((folder / "isolated.json").read_bytes()).hexdigest()
    assert green["results"][0]["successes"] == ["node fixture"]
    assert green["not_run"] and green["scope"] == "isolated"
    node.write_text("require('node:test')('node failure', () => {throw Error('do not print')});",
                    encoding="utf8")
    py.write_text("""def test_counterexample(tmp_path):
    (tmp_path / "private-material").touch()
    assert False, "do not print"
""", encoding="utf8")
    red = check(1)
    assert red["exit"] == 1 and red["failed"] == 2
    assert red["results"][0]["failures"] == ["node failure"]
    assert red["results"][1]["failures"] == ["test_counterexample"]
    details = tmp_path / "private diagnostics"
    assert check(1, UI_TEST_ISOLATED_FAILURES=str(details)) == red
    for index, row in enumerate(red["results"], 1):
        saved = details / str(index)
        assert json.loads((saved / "result.json").read_bytes()) == row
        assert "do not print" in (saved / "tests.xml").read_text(encoding="utf8")
        assert b"do not print" in (saved / "output.log").read_bytes()
        assert {file.name for file in saved.iterdir()} == {"result.json", "tests.xml", "output.log"}
    public = tmp_path / "forbidden"
    assert check(1, CI="true", UI_TEST_ISOLATED_FAILURES=str(public)) == red
    assert not public.exists()
    check(2, UI_TEST_ISOLATED_FAILURES=str(details))
    check(2, UI_TEST_ISOLATED_FAILURES=str(folder / "forbidden"))
    assert not (folder / "forbidden").exists()
    node.write_text("require('node:test')('node fixture', () => {});", encoding="utf8")
    py.write_text("def test_positive(): assert True", encoding="utf8")
    clean = tmp_path / "recovered"
    assert check(0, UI_TEST_ISOLATED_FAILURES=str(clean)) == green
    assert not list(clean.iterdir())


def test_checked_selection():
    # A reduced manifest must not silently pass after a route or topic disappears.
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "tests/isolated.json").read_bytes())
    anchors = {
        "execution": ("test_exploration_navigation.py", "test_entry_parity.py", "stage_monitor.test.cjs"),
        "observation": ("test_monitoring.py", "technical.test.cjs"),
        "report": ("test_timeline.py", "test_dual_review.py"),
        "screenshots": ("test_page_evidence.py", "chrome_capture.test.cjs"),
        "linked": ("linked_stage.test.cjs", "linked.test.cjs"),
        "cross-route": ("p1_facts.test.cjs", "p1_consistency.test.cjs"),
        "preservation": ("test_first_delivery.py", "test_v5_cli.py", "test_evidence_history.py"),
    }
    latest = {
        "execution": ["skills/ui-test/tests/test_first_consent.py",
                      "skills/ui-test/tests/test_attempt_binding.py",
                      "skills/ui-test/tests/readback_guard.test.cjs",
                      "skills/ui-test/tests/test_readback_replay.py",
                      "skills/explore/tests/model_destination.test.cjs",
                      "skills/explore/tests/model_viewport.test.cjs",
                      "skills/explore/tests/model_egress.test.cjs",
                      "skills/explore/tests/serial_attempt.test.cjs",
                      "skills/explore/tests/local_enter.test.cjs"],
        "linked": ["skills/ui-test/tests/interactive_name_id.test.cjs"],
        "observation": ["skills/explore-chrome/tests/test_feedback.py"],
        "report": ["skills/execution-report/tests/test_business_review.py",
                   "skills/execution-report/tests/test_appearance_review.py"],
        "screenshots": ["skills/ui-test/tests/test_poc_evidence.py",
                        "skills/ui-test/tests/test_standard_originals.py",
                        "skills/explore-chrome/tests/scrollbar_capture.test.cjs",
                        "tests/test_offline_originals.py"],
        "preservation": ["skills/playwright-run/tests/test_formal_budget.py"],
    }
    for group, required in latest.items():
        assert set(required) <= set(manifest[group]), group
    # The three owners have colliding test file names. Check their full paths.
    assert {
        "skills/ui-test/tests/test_interactive.py",
        "skills/ui-test/tests/interactive.test.cjs",
        "skills/ui-test/tests/interactive_resume.test.cjs",
        "skills/explore/tests/interactive.test.cjs",
        "skills/explore-chrome/tests/interactive_actor.test.cjs",
        "skills/explore-chrome/tests/interactive_navigation.test.cjs",
        "skills/explore-chrome/tests/interactive.test.cjs",
        "skills/explore-chrome/tests/test_interactive.py",
    } <= set(manifest["execution"])
    assert "skills/ui-test/tests/test_interactive_publish.py" in manifest["report"]
    files = [file for group in manifest.values() for file in group]
    assert len(files) == len(set(files))
    for group, names in anchors.items():
        assert set(names) <= {Path(file).name for file in manifest[group]}, group


def test_pull_request_runs_the_unfiltered_command():
    import yaml
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/web-isolated.yml"
    data = yaml.load(workflow.read_text(encoding="utf8"), Loader=yaml.BaseLoader)
    assert data["on"] == "pull_request"
    job = data["jobs"]["isolated"]
    assert int(job["timeout-minutes"]) >= 90
    assert "if" not in job and "continue-on-error" not in job
    # UTC timestamps emitted by the actors use the ISO 8601 Z suffix.
    versions = {step.get("uses", "").split("@")[0]: step.get("with", {}) for step in job["steps"]}
    assert versions["actions/setup-python"]["python-version"] == "3.11"
    assert versions["actions/setup-node"]["node-version"] == "24"
    requirements = Path(__file__).with_name("isolated-requirements.txt").read_text(encoding="utf8")
    assert "rfc8785==0.1.4" in requirements.splitlines()
    assert job["steps"][-2] == {"run": "python -m pip install -r tests/isolated-requirements.txt"}
    assert job["steps"][-1] == {"run": "python tests/run_isolated.py"}


def test_current_web_selection():
    manifest = json.loads(Path(__file__).with_name("isolated.json").read_bytes())
    for group, entries in {
        "execution": ["skills/ui-test/tests/test_exploration_route.py",
                      "skills/explore/tests/native_results.test.cjs",
                      "skills/ui-test/tests/test_native_interactive.py",
                      "skills/ui-test/tests/native_stop.test.cjs",
                      "skills/ui-test/tests/native_order.test.cjs",
                      "skills/ui-test/tests/test_native_order.py",
                      "skills/explore-chrome/tests/semantic.test.cjs",
                      "skills/explore-chrome/tests/semantic_review.test.cjs",
                      "skills/explore-chrome/tests/test_semantic.py",
                      "skills/ui-test/tests/chrome_batch.test.cjs"],
        "observation": ["skills/ui-test/tests/feedback_outcomes.test.cjs"],
        "report": ["skills/execution-report/tests/test_native_receipts.py",
                   "skills/execution-report/tests/test_four_results.py",
                   "skills/ui-test/tests/test_snapshot_publication.py"],
        "cross-route": ["tests/test_native_p1.py", "tests/p1_native_binding.test.cjs",
                        "tests/test_route_observations.py"],
        "preservation": ["skills/ui-test/tests/test_dual_exploration_catalog.py",
                         "skills/ui-test/tests/write_reconciliation.test.cjs",
                         "skills/artifact-governance/tests/test_archive_review.py",
                         "skills/artifact-governance/tests/test_evidence_history.py"],
    }.items():
        assert set(entries) <= set(manifest[group]), group


def test_segment_checks_run_in_the_offline_suite():
    manifest = json.loads(Path(__file__).with_name("isolated.json").read_bytes())
    for group, names in {
        "execution": ["test_native_timing.py", "test_visible_order.py", "task_progress.test.cjs"],
        "linked": ["test_task_actor.py"],
        "report": ["test_task_progress.py", "test_task_report.py", "test_chrome_continuation.py"],
    }.items():
        expected = {"skills/ui-test/tests/" + name for name in names}
        assert expected <= set(manifest[group]), group
