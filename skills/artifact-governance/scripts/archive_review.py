"""Verify the exploration review at archive time from immutable package objects only."""
from pathlib import Path

from ui_test_core.suite import selected_suite
from .artifact_inventory import capture_key


def reassess(files, run, batch):
    """Use the same checks as live delivery, with only verified archive objects."""
    from tempfile import TemporaryDirectory
    from .evidence_history import assessment_inputs

    def read(name):
        row = files.row(run, name)
        return files.path(row["archived_ref"]).read_bytes()

    inputs = assessment_inputs(batch, run, read)
    if not inputs:
        return batch
    with TemporaryDirectory(prefix="assess-") as tmp:
        folder = Path(tmp) / run
        if run.anchor or len(run.parts) != 2 or run.parts[0] != "运行" or ".." in run.parts:
            raise ValueError("E_ARCHIVE_STAGE_SCOPE")
        for name, raw in inputs.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
        reports = selected_suite().load_package("execution-report")
        return dict(batch, cases=reports.assess_batch(batch, folder))


def verify_review(files, run, stage, summary, durable):
    source = (run / "observations.json").as_posix()
    journal = run / "anomaly-decisions.json"
    registration = stage.get("anomaly_review")
    if Path(source) not in files.keys and not registration:
        return {}, None
    batch = files.json(source)
    chrome = stage["stage_type"] == "explore-chrome"
    bound = any((a.get("binding") or {}).get("source") == "midscene-plan.json"
                for c in stage["cases"] for a in c["attempts"])
    if not (registration or journal in files.keys or bound or (batch.get("plan_sha256") if chrome else
            run / "step-evidence.json" in files.keys and "summary" in summary)):
        return {}, None
    suite = selected_suite()
    sid = stage["stage_id"]
    plans = {}
    if chrome or bound:
        plan = (run / ("chrome-plan.json" if chrome else "midscene-plan.json")).as_posix()
        plans = suite.load_package("run-catalog").exploration_plan_bindings(
            stage, batch, files.json(plan), files.row("", plan)["sha256"], Path(source))
        if not plans or len(plans) != len(batch["cases"]):
            raise ValueError(("E_ARCHIVE_CHROME_PLAN " if chrome else "E_ARCHIVE_MIDSCENE_PLAN ") + sid)
    if not all("attempt_progress" in c for c in batch["cases"]):
        if registration or journal in files.keys:
            raise ValueError("E_ARCHIVE_REVIEW_SOURCE " + sid)
        return plans, None  # Legacy scope has no review judgment.

    def image(ref, owner, item):
        key = capture_key(dict(owner, stage_id=sid), item)
        target = durable.get(key)
        # Check the original reference lexically even when the retained copy is content-addressed.
        path = Path(ref)
        if path.is_absolute():
            for root in files.roots:
                if path.is_relative_to(root / run):
                    path = path.relative_to(root / run)
                    break
        if path.anchor or ".." in path.parts or not path.parts:
            raise ValueError("E_ARCHIVE_IMAGE_SCOPE " + sid)
        row = files.row(run, str(target or path))
        return path.as_posix(), row["sha256"]

    raw = files.path(files.row("", source)["archived_ref"]).read_bytes()
    evidence = suite.load_package("evidence")
    expected = (evidence.archived_chrome_index if chrome else evidence.archived_midscene_index)(raw, image)
    steps = files.json((run / "step-evidence.json").as_posix())
    for row in steps["steps"]:
        if chrome:
            row.pop("row_order", None)  # Separate, optional locator projection.
    if steps != expected:
        raise ValueError("E_ARCHIVE_STEP_EVIDENCE " + sid)
    try:
        history = files.json(journal.as_posix()) if registration or journal in files.keys else []
        batch = reassess(files, run, batch)
        view = suite.load_package("review").archived_review(batch, expected, history, registration)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError(f"E_ARCHIVE_REVIEW_HISTORY {sid} {journal.as_posix()} 答复与原判无法核实") from exc
    if (summary.get("anomaly_review") != registration or summary.get("summary") != view["summary"]
            or view["run_id"] != sid):
        raise ValueError("E_ARCHIVE_REVIEW_SUMMARY " + sid)
    reports = suite.load_package("execution-report")
    if any("assessment" in c for c in batch["cases"]):
        reports.project_review(batch["cases"], view)
        if (summary.get("assessment_summary") != reports.assessment_summary(batch["cases"])
                or [c.get("assessment") for c in summary["cases"]] != [c.get("assessment") for c in batch["cases"]]):
            raise ValueError("E_ARCHIVE_ASSESSMENT " + sid)
    outcomes = {(c["case_id"], c["branch_id"]): c for c in view["cases"]}
    labels = []
    if len(summary["cases"]) != len(batch["cases"]):
        raise ValueError("E_ARCHIVE_REVIEW_CASES " + sid)
    for original, recorded in zip(batch["cases"], summary["cases"]):
        outcome = outcomes[original["case_id"], original["branch_id"]]
        if (any(original.get(k) != recorded.get(k) for k in
                ("case_id", "branch_id", "attempt_ref", "attempt_progress", "dispatch_count"))
                or recorded.get("final_passed") != outcome["final_passed"]
                or recorded.get("progress") != outcome["progress"]):
            raise ValueError("E_ARCHIVE_REVIEW_CASE " + sid + " " + original["case_id"])
        labels.append(reports.stage_report.attempt_label_for(original, view))
    groups = view["original_groups"]
    return plans, dict(labels=labels, revision=view["revision"], source_sha256=view["source_sha256"],
                       original_groups=len(groups), original_occurrences=sum(g["count"] for g in groups),
                       summary=view["summary"])
