"""T57 through the selected $ui-test workflow, with a local synthetic emitter."""
import json
from pathlib import Path
import runpy
import subprocess

import pytest
from ui_test_core.suite import selected_suite
from ui_test_core.task_progress import current_segment, summarize

chrome = runpy.run_path(str(Path(__file__).with_name("test_chrome_continuation.py")))


def test_two_sealed_runs_keep_one_spent_creation_and_original_stop(tmp_path_factory):
    root = tmp_path_factory.mktemp("segments")
    folder, items = chrome["source"](root)
    first = json.loads((folder / "observations.json").read_bytes())["task_progress"]
    assert not first["complete"] and not first["continuous"]
    assert first["writes"][0]["id"] == "create-A"
    assert first["writes"][0]["state"] == "accepted"
    pending = chrome["follow"](root, folder, items)
    result = chrome["submit"](root, pending)
    current = Path(result["exploration_handoff"]["output"])
    host = Path(__file__).with_name("interactive_non_dispatch.cjs")
    subprocess.run(["node", str(host), str(current), "serial-read-ok", "continuation"], check=True, timeout=90)
    for _ in range(2):
        result = chrome["submit"](root, pending)
        assert "explore" in result["deliveries"], result
        now = json.loads((current / "observations.json").read_bytes())["task_progress"]
        assert now["writes"] == first["writes"] and now["task_id"] == first["task_id"]
        assert now["segments"][0] == first["segments"][0]
        assert [s["run_id"] for s in now["segments"]] == ["unit-run", "next"]
        assert now["segments"][0]["stop"] and not now["continuous"]
        assert "D03" in now["remaining"] and not now["complete"]
        assert now["business"] == "undetermined"


BINDING = dict(candidate="v1", task_id="task")
OWNER = dict(case_id="A", branch_id="main", case_version="v1")
REQUIRED = {"save": OWNER, "verify": OWNER}


def assessment(root, executor, sid, *, missing=False, expected="Draft", candidate="v1"):
    """Controlled originals for each route. Exercise the actual raw-value owner and assessment."""
    stage, actor, strategy, tool = (("midscene", "midscene", "explore", "aiAssert") if executor == "midscene"
                                    else ("explore-chrome", "codex", "explore-chrome", "take_snapshot"))
    run = "part-" + sid
    folder = root / "运行" / run
    folder.mkdir(parents=True, exist_ok=True)
    h = dict(scope={}, run_id=run, stage=stage, task_binding=dict(BINDING, candidate=candidate),
             request_sha256="q", plan_sha256="p", plan="plan.json")
    spec = dict(id="title", expected=expected, target="Title", area="Form")
    req = dict(step_id=sid, operation="read", action="Read title", expected_result="title",
               result_checks=[spec])
    case = dict(OWNER, run_id=run, attempt_ref=run, planned_steps=[req], attempt_progress="complete",
                original_requirements=dict(version="1.3", source="approved", steps=[req]))
    assertion = dict(tool=tool, execution_ref="record", passed=expected == "Draft")
    fact = dict(step_id=sid, case_id="A", branch_id="main", attempt_id=run, run_id=run, id="title",
                area="Form", label="Title", ready=True, controls=1, verification_actor=actor,
                strategy=strategy, value="Draft", assertion=assertion)
    path = root / (sid + ".json")
    chrome["emit"](path, [fact])
    row = dict(status="passed" if assertion["passed"] else "mismatch", result_id="title", expected=expected,
               actual="Draft", ownership="label", assertion=assertion, verification_actor=actor,
               evidence=dict(pointer="/0/value", file=path.name, sha256=chrome["digest"](path)))
    case["steps"] = [dict(req, action_actor="none", observation_actor="midscene" if executor == "midscene"
                          else "chrome-devtools-mcp", verification_actor=actor, results=[] if missing else [row],
                          phase="test", status="passed", sequence=1, images=[], source_record={},
                          monitoring=dict(source="standard"))]
    batch = dict(stage=stage, run_id=run, cases=[case], stop="E_INTERRUPTED" if sid == "save" else None)
    return current_segment(selected_suite(), folder, h, {}, batch)


@pytest.mark.parametrize("executor", ["midscene", "chrome"])
def test_only_reverified_native_business_values_count(tmp_path, executor):
    first = assessment(tmp_path, executor, "save")
    tail = assessment(tmp_path, executor, "verify")
    def result(*segments):
        return summarize(BINDING, executor, REQUIRED, list(segments), [])
    split = result(first, tail)
    assert split["complete"] and split["independent"] and not split["continuous"]
    assert split["business"] == "passed" and split["checked"] == list(REQUIRED)
    single = result(dict(first, stop=None, steps=first["steps"] + tail["steps"]))
    assert single["continuous"] and single["checked"] == split["checked"]
    failure = assessment(tmp_path, executor, "save", expected="Published")
    failed = result(failure, tail)
    assert failed["complete"] and failed["business"] == "failed"
    gap = assessment(tmp_path, executor, "verify", missing=True)
    assert result(failure, gap)["business"] == "failed" and not result(failure, gap)["complete"]
    assert result(first, gap)["business"] == "undetermined" and result(first, gap)["remaining"] == ["verify"]
    assert not result(dict(first, candidate="old"), tail)["independent"]
    with pytest.raises(ValueError, match="TASK_STEP"):
        result(dict(first, steps=[dict(first["steps"][0], branch_id="other")]), tail)


def test_edit_only_tail_does_not_require_or_authorize_deletion(tmp_path_factory):
    root = tmp_path_factory.mktemp("edit")
    folder, items = chrome["source"](root, edit_only=True)
    follow = chrome["follow"](root, folder, items)
    result = chrome["submit"](root, follow)
    assert result["exploration_handoff"]["scope"]["writes"] == ["edit-A"], result


def test_reopen_cannot_adopt_a_replaced_candidate(tmp_path):
    pub = runpy.run_path(str(Path(__file__).with_name("test_interactive_publish.py")))
    items, folder = pub["complete"](tmp_path, "chrome", serial=True)
    reservation = folder / "interactive-reservation.json"
    saved = pub["load"](reservation)
    saved["task_binding"]["candidate"] = "0" * 64
    chrome["emit"](reservation, saved)
    result = pub["execute"](tmp_path, items)
    assert "explore" not in result["deliveries"] and "exploration_handoff" not in result
    assert not (folder / "observations.json").exists()


@pytest.mark.parametrize("route", ["explore", "explore-chrome"])
def test_report_judgment_changes_candidate_on_both_routes(tmp_path, route):
    from ui_test_core.task_progress import candidate
    from ui_test_core.suite import Suite

    for name in ("ui-test", route, "execution-report"):
        base = tmp_path / name
        (base / "scripts").mkdir(parents=True)
        (base / "SKILL.md").write_text(name)
        (base / "scripts/main.py").write_text("# initial")
    root = tmp_path / "ui-test"
    (root / "references").mkdir()
    (root / "references/capabilities.json").write_text(json.dumps(
        dict(schema_version=1, entries=[dict(name="execution-report")])))
    (root / "references/suite-layout.json").write_text("{}")
    report = tmp_path / "execution-report/scripts"
    verdict = report / "four_results.py"
    verdict.write_text("# first")
    suite = Suite(root)
    def verify_dispatch(stamp):
        # The real Node dispatch guard must agree with Python on both routes.
        js = Path(__file__).resolve().parents[1] / "scripts/interactive.cjs"
        handoff = dict(suite=str(root), child_skill=str(tmp_path / route),
                       task_binding=dict(candidate=stamp))
        return subprocess.run(["node", "-e", "require(process.argv[1]).verifyCandidate("
                               "JSON.parse(require('node:fs').readFileSync(0,'utf8')))", str(js)],
                              input=json.dumps(handoff), text=True, capture_output=True, timeout=45)

    from ui_test_core.interactive_publish import finish
    command = dict(child_skill=str(tmp_path / route), request_sha256="q", scope={})
    before = candidate(suite, tmp_path / route)
    command["task_binding"] = dict(candidate=before, task_id="q")
    (tmp_path / "interactive-reservation.json").write_text(json.dumps(command))
    assert verify_dispatch(before).returncode == 0
    verdict.write_text("# revised")
    current = candidate(suite, tmp_path / route)
    assert before != current
    # Reject a changed evaluator before interpreting even the first raw row.
    with pytest.raises(ValueError, match="E_INTERACTIVE_TASK_CANDIDATE"):
        finish(suite, tmp_path, tmp_path, {}, {}, route, {}, {})
    rejected = verify_dispatch(before)
    assert rejected.returncode and "E_INTERACTIVE_TASK_CANDIDATE" in rejected.stderr
    assert verify_dispatch(current).returncode == 0
    (report / "page_proof.py").write_text("# coverage rules")
    other = candidate(suite, tmp_path / route)
    assert other != current
    (report / "notes.md").write_text("unrelated")
    assert candidate(suite, tmp_path / route) == other


def test_first_seal_checks_installed_assessment_without_redispatch(tmp_path, monkeypatch):
    pub = runpy.run_path(str(Path(__file__).with_name("test_interactive_publish.py")))
    items, folder = pub["complete"](tmp_path, "chrome", serial=True)
    originals = {p: p.read_bytes() for p in folder.glob("interactive-*.json")}
    verdict = selected_suite().skill_path("execution-report") / "scripts/four_results.py"
    original = Path.read_bytes
    assert verdict.is_file() and (folder / "interactive-end.json") in originals

    # Simulate a package update between the final action and first delivery.
    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", lambda p: original(p) + (b"\n# new policy" if p == verdict else b""))
        blocked = pub["execute"](tmp_path, items)
        assert "explore" not in blocked["deliveries"] and "exploration_handoff" not in blocked
        assert not (folder / "observations.json").exists()
        assert not list(folder.glob(".*-projection.sha256"))
    for _ in range(2):
        result = pub["execute"](tmp_path, items)
        assert "explore" in result["deliveries"] and "exploration_handoff" not in result
        assert {p: p.read_bytes() for p in folder.glob("interactive-*.json")} == originals


@pytest.mark.parametrize("fault", [None, "stamp-only", "observations-only", "changed-stamp",
                                   "changed-observations", "source-conflict", "report-conflict"])
def test_registered_retry_needs_both_originals_after_candidate_change(tmp_path, monkeypatch, fault):
    from ui_test_core import catalog_delivery, task_progress
    pub = runpy.run_path(str(Path(__file__).with_name("test_interactive_publish.py")))
    items, folder = pub["complete"](tmp_path, "chrome", serial=True)

    def unavailable(*args, **kwargs):
        raise ValueError("E_TEST_CATALOG_OFFLINE")

    with monkeypatch.context() as patch:
        patch.setattr(catalog_delivery, "catalog_delivery", unavailable)
        assert pub["execute"](tmp_path, items)["reason"] == "E_TEST_CATALOG_OFFLINE"
    stamp, source = folder / ".chrome-projection.sha256", folder / "observations.json"
    stage = folder / "stage.json"
    assert stamp.is_file() and source.is_file() and not stage.exists()
    report, = (tmp_path / "report").rglob("*.html")
    if fault == "stamp-only":
        source.unlink()
    elif fault == "observations-only":
        stamp.unlink()
    elif fault == "changed-stamp":
        stamp.write_bytes(b"0" * 64)
    elif fault == "changed-observations":
        altered = pub["load"](source)
        altered["task_progress"]["candidate"] = "f" * 64
        pub["emit"](folder, source.name, altered)
    elif fault == "source-conflict":
        row = folder / "interactive-01.json"
        row.write_bytes(row.read_bytes() + b" ")
    elif fault == "report-conflict":
        report.write_bytes(b"Another report")
    retained = {p: p.read_bytes() for p in [stamp, source, report, *folder.glob("interactive-*.json")] if p.is_file()}
    monkeypatch.setattr(task_progress, "candidate", lambda *args: "f" * 64)
    for _ in range(2):
        result = pub["execute"](tmp_path, items)
        assert "exploration_handoff" not in result
        assert all(p.read_bytes() == data for p, data in retained.items())
        if fault:
            assert "explore" not in result["deliveries"] and not stage.exists()
            if fault == "report-conflict":
                assert result["reason"] == "E_STAGE_REPORT_COLLISION"
            if fault in ("stamp-only", "observations-only"):
                assert result["reason"] == "E_INTERACTIVE_TASK_CANDIDATE"
                assert not (source if fault == "stamp-only" else stamp).exists()
        else:
            assert "explore" in result["deliveries"], result
            assert stage.is_file()
            assert pub["load"](folder / "execution-summary.json")["task_progress"] == pub["load"](source)["task_progress"]
