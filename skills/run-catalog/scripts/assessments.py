"""Recover versioned conclusions from immutable observations, without indexing business values."""
from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.strict_json import load_strict_json
from ui_test_core.suite import selected_suite
from ui_test_core.path_planner import validate_existing_path_containment


def task_progress(root, stage, stage_id, results):
    if stage not in ("explore-chrome", "midscene"):
        return None
    folder = ProjectLayout(root).run_dir(stage, stage_id)
    source = folder / "observations.json"
    validate_existing_path_containment(root, source)
    if not source.is_file():
        return None
    try:
        batch = load_strict_json(source)
    except (ValueError, OSError):
        return None
    if not isinstance(batch, dict) or not batch.get("task_progress"):
        return None
    if batch["run_id"] != stage_id or batch["stage"] != stage:
        raise ValueError("E_CATALOG_STAGE_IDENTITY")
    reports = selected_suite().load_package("execution-report")
    cases = [{"assessment": a} for a in results.get("attempts", {}).values()]
    return reports.task_edition(batch, folder, cases)


def assessments(root, stage, stage_id, review):
    if not review or not any("business" in c for c in review["cases"]):
        return {}
    source = ProjectLayout(root).run_dir(stage, stage_id) / "observations.json"
    validate_existing_path_containment(root, source)
    batch = load_strict_json(source)
    if batch["run_id"] != stage_id or batch["stage"] != stage:
        raise ValueError("E_CATALOG_STAGE_IDENTITY")
    reports = selected_suite().load_package("execution-report")
    rows = reports.assess_batch(batch, source.parent)
    view = selected_suite().load_package("review").review_anomalies(source)
    if (view["source_sha256"], view["revision"]) != (review["source_sha256"], review["revision"]):
        raise ValueError("E_REVIEW_SYNC_REQUIRED")
    reports.project_review(rows, view)
    attempts = {(r["case_id"], r["branch_id"], r["attempt_ref"]): r["assessment"]
                for r in rows if "assessment" in r}
    owners = {k[:2]: v for k, v in attempts.items()}
    return dict(owners=owners, attempts=attempts, summary=reports.assessment_summary(rows))
