"""#198. Read the actual delivery and its relocated copy, using only offline receipts."""
from pathlib import Path
import runpy
import shutil

import pytest

from ui_test_core.suite import selected_suite

actors = runpy.run_path(str(Path(__file__).with_name("test_task_actor.py")))
load = actors["load"]


@pytest.mark.parametrize("route,other", [("chrome", "midscene"), ("midscene", "chrome")])
def test_task_delivery_retains_stop_and_external_writes_after_relocation(tmp_path, monkeypatch, route, other):
    project = tmp_path / "project"
    project.mkdir()
    folder, _, _, _ = actors["prepare"](project, monkeypatch, route, other)
    record = load(folder / "stage.json")
    daily = project / record["report_ref"]
    original = daily.read_text("utf8")
    assert original.index('id="segment-results"') < original.index('id="acceptance"')
    assert 'id="task-progress"' in original and "单次连续完成 · 否" in original
    assert "累计写入 · 0 次" in original
    sealed = (folder / "observations.json").read_bytes()
    clone = tmp_path / "copy"
    shutil.copytree(project, clone)
    folder = clone / folder.relative_to(project)
    stage = folder / "stage.json"
    reports = selected_suite().load_package("execution-report")
    reports.rebuild_daily(stage)
    doc = (clone / record["report_ref"]).read_text("utf8")
    assert "累计写入 · 6 次" in doc and "他方代办" in doc
    assert "单次连续完成 · 否" in doc and "E_TEST_STOP" in doc
    assert 'id="task-writes"' in doc and 'id="task-sources"' in doc
    progress = load(folder / "execution-summary.json")["task_progress"]
    assert len(progress["writes"]) == 6 and not progress["independent"]
    assert progress["segments"][1]["external"] is True
    assert (folder / "observations.json").read_bytes() == sealed
    assert daily.read_text("utf8") == original
    from ui_test_core.workflow import owned
    catalog = selected_suite().load_package("run-catalog")
    lookup = owned(selected_suite(), "run-catalog", "lookup").lookup
    for _ in range(2):
        catalog.refresh_catalog(clone)
        result = lookup(clone, stage="owner", read_only=True)
        assert result["matches"][0]["task_progress"] == progress
    portable = tmp_path / "offline.html"
    reports.export_portable(stage, portable)
    offline = portable.read_text("utf8")
    assert "累计写入 · 6 次" in offline and "他方代办" in offline
    assert "interactive-" in offline and 'href="../' not in offline


def test_prior_adverse_review_updates_tail_report_and_index(tmp_path):
    """Controlled two-stage projections, real review journal, report refresh and catalog."""
    import json
    from hashlib import sha256
    from ui_test_core.task_progress import summarize
    from ui_test_core.workflow import owned
    from ui_test_core.artifact_layout import ProjectLayout

    helpers = runpy.run_path(str(Path(__file__).parents[2] / "review/tests/test_decisions.py"))
    suite = selected_suite()
    reports = suite.load_package("execution-report")
    review = suite.load_package("review")
    lookup = owned(suite, "run-catalog", "lookup").lookup
    stage = "explore-chrome"
    binding = dict(task_id="task", candidate="a" * 64)
    owner = dict(case_id="C2", branch_id="main", case_version="v1")
    required = dict(first=owner, last=owner)
    segments = []

    def deliver(run):
        folder = ProjectLayout(tmp_path).reserve_run(stage, run, exclusive=True)
        def store(path, content):
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = json.dumps(content).encode()
            path.write_bytes(raw)
            return sha256(raw).hexdigest()
        store(tmp_path / "临时/workflow" / run / "task-binding.json", binding)
        case = helpers["sample"](2, verdict="pending" if run == "first" else None)
        case.update(run_id=run, attempt_ref=run)
        step = case["steps"][0]
        step.update(step_id=run, operation="click", action_actor="chrome-devtools-mcp",
                    verification_actor="playwright", action_receipt_ref="receipt-" + run,
                    object_id="B", results=[dict(result_id="page_result", expected="Submitted",
                    actual="Submitted", selector="#status", status="passed", evidence="banner"),
                    dict(result_id="verified", expected="Submitted", actual="Rolled back", selector="#status",
                         status="mismatch", evidence="readonly-status")])
        step["page_result"]["actual"] = "Submitted"
        check = dict(id="page_result", expected="Submitted", selector="#status", write_level="effective")
        req = dict(step_id=run, action=step["action"], operation="click", expected_result="Submitted",
                   result_checks=[check, dict(check, id="verified", kind="diagnostic")])
        case["original_requirements"] = dict(version="1.3", source="approved.md", case_id="C2", steps=[req])
        source = dict(file="record.json", sha256=store(folder / "record.json", step))
        plan_sha = store(folder / "chrome-plan.json", dict(cases=[dict(steps=[dict(req, actions=[])])]))
        identity = dict(stage=stage, run_id=run, plan_sha256=plan_sha, request_sha256="b"*64)
        h = dict(identity, task_binding=binding, scope=dict(task_id="task", write_targets={}))
        files = {"interactive-reservation.json": store(folder / "interactive-reservation.json", h),
                 "record.json": source["sha256"]}
        row = dict(owner, step_id=run, attempt_ref=run, source_record=source, business="passed", covered=True)
        segments.append(dict(identity, candidate=binding["candidate"], plan="chrome-plan.json", steps=[row],
                             writes=[], stop="E_TEST_STOP" if run == "first" else None))
        view = summarize(binding, "chrome", required, segments.copy(), [])
        batch = dict(identity, cases=[case], task_progress=view, source_files=files)
        (folder / ".chrome-projection.sha256").write_text(sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest())
        return reports.deliver_observations(suite, batch, folder)

    first, last = deliver("first"), deliver("last")
    source = Path(first["observations"])
    original = source.read_bytes()
    tail = Path(last["stage_record"])
    assert load(tail.parent / "execution-summary.json")["task_progress"]["business"] == "passed"
    state = review.review_anomalies(source)
    for n, decision in enumerate(("defer", "defect", "confirm_fail", "reopen"), 1):
        answer = helpers["reply"](state, decision, ref="answer" + str(n), revise=n > 1)
        if decision == "confirm_fail":
            answer["counterevidence"] = dict(required_id="page_result", observed_id="verified")
        state = review.decide_anomalies(source, answer)
        expected = "failed" if decision == "confirm_fail" else "passed"
        assert state["cases"][0]["business"] == expected
        reports.rebuild_daily(tail)
        task = load(tail.parent / "execution-summary.json")["task_progress"]
        assert task["business"] == expected and task["complete"]
        assert task["segments"][0]["steps"][0]["business"] == "passed"
        assert source.read_bytes() == original and state["original_cases"][0]["business"] == "passed"
        suite.load_package("run-catalog").refresh_catalog(tmp_path)
        assert lookup(tmp_path, stage="last", read_only=True)["matches"][0]["task_progress"] == task
        if expected == "failed":
            assert "可靠反证" in Path(last["report_html"]).read_text("utf8")
