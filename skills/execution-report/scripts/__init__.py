"""Public report interface for stage producers and read-only offline rebuilds."""
from pathlib import Path
from .generate_report import scan_sensitive
from .appearance_review import prepare_appearance_recheck, complete_appearance_review, prepare_appearance_review
from .business_review import complete_business_review, prepare_business_review, seal_business_review
from .module_report import correct_module
from .dual_review import request_review, review_status, review_delivery, review_unavailable, receive_review, decide_review
from .review_report import project_review, refresh_review, registered_review_version
from .portable_report import export_portable
from .portable_review import inspect_portable, prepare_portable_review, receive_portable_review
from .daily_lifecycle import rebuild_daily, refresh_status
from .four_results import apply_counterevidence, assess_batch, assessment_summary, assessment_html
from .observations import deliver_observations, observation_cases
from .stage_report import publish_stage_report
from .task_edition import task_edition
from .task_view import task_label
from ui_test_core.strict_json import load_strict_json


def verify_order_source(index, original):
    """Independently rederive the optional report excerpts before comparing a submitted index."""
    import hashlib
    from .chrome_order import add_order_evidence, project_orders
    from ui_test_core.strict_json import loads_strict

    raw = original.read_bytes()
    if hashlib.sha256(raw).hexdigest() != index["source_sha256"]:
        raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
    batch = loads_strict(raw.decode("utf8"))
    if batch.get("stage") != "explore-chrome":
        raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
    cases = batch["cases"]
    project_orders(cases, original.resolve().parent)
    add_order_evidence(index, cases)


def rebuild_batch(task, batch_id, destination):
    """Read a terminal dispatch journal without reserving runs or invoking its controller."""
    from ui_test_core.stage_delivery import batch_location, formal_batch_cases
    task = Path(task).resolve(strict=True)
    journal = load_strict_json(task)
    batch = journal["batches"].get(batch_id)
    if (not batch or journal.get("active") == batch_id or batch["status"] not in {"passed", "failed"}
            or not batch.get("runs")):
        raise ValueError("E_STAGE_BATCH_NOT_SEALED")
    destination = Path(destination).resolve()
    evidence = Path(batch["evidence_root"]).resolve(strict=True)
    if any(Path(row["session_ref"]).resolve().parent != evidence / "sessions" for row in batch["runs"]):
        raise ValueError("E_STAGE_BATCH_SESSION_ROOT")
    project, stage_id = batch_location(task, batch_id, batch)
    original = project.run_dir("playwright", stage_id)
    if any(destination.is_relative_to(root) for root in (project.root, evidence, task.parent)):
        raise ValueError("E_STAGE_OUTPUT_OVERLAPS_ORIGINAL: " + str(destination))
    record = load_strict_json(original / "stage.json")
    if (record["stage_type"], record["stage_id"], record["status"]) != ("playwright", stage_id, batch["status"]):
        raise ValueError("E_STAGE_BATCH_IDENTITY")
    # Legacy records bound their attempts in dispatch journal order, including parallel groups.
    legacy_order = "entry_refs" not in record.get("report_owner", {})
    cases = formal_batch_cases(batch_id, batch, journal_order=legacy_order)
    # The published stage independently binds every selected case and its original attempts.
    attempts = {}
    for case in cases:
        case_id = case.get("case_id") or case["node_id"]
        branch = case.get("branch_id") or case.get("node_id") or case_id
        refs = attempts.setdefault((case_id, branch), [])
        identity = case.get("attempt_ref") or case.get("run_id")
        if identity and (case["status"] not in {"not-executed", "not_executed"} or case.get("run_result")):
            refs.append((identity, case["status"]))
    expected = [((case["case_id"], case["branch_id"]), [(a["attempt_ref"], a["status"]) for a in case["attempts"]])
                for case in record["cases"]]
    if list(attempts.items()) != expected:
        raise ValueError("E_STAGE_BATCH_IDENTITY")
    destination.mkdir(parents=True, exist_ok=False)
    return publish_stage_report("playwright", stage_id, cases, destination, origin=record["origin"],
                                source_root=project.root, original_folder=original)


def rebuild(observations, session, destination):
    if (observations is None) == (session is None):
        raise ValueError("E_STAGE_SELECT_ONE_SOURCE")
    from ui_test_core.artifact_layout import ProjectLayout
    source = Path(observations or session).resolve(strict=True)
    project = view = None
    destination = Path(destination).resolve()
    if observations is not None:
        if source.name != "observations.json":
            raise ValueError("E_EXPLORATION_ARCHIVE: expected observations.json")
        batch = load_strict_json(source)
        cases = observation_cases(batch, source.parent)
        stage, run_id, evidence_root = batch["stage"], batch["run_id"], source.parent
        if evidence_root.parent.name == "运行":
            layout = ProjectLayout(evidence_root.parent.parent)
            if layout.run_dir(stage, run_id) == evidence_root:
                project = layout
                if (evidence_root / "stage.json").is_file() and all("attempt_progress" in c for c in batch["cases"]):
                    from ui_test_core.suite import selected_suite
                    view = selected_suite().load_package("review").catalog_review(evidence_root / "stage.json")
                    if view["unsynced"]:
                        raise ValueError("E_REVIEW_SYNC_REQUIRED")
                    if view["history"]:
                        view["registration"] = load_strict_json(evidence_root / "stage.json")["anomaly_review"]
                    project_review(cases, view)
    else:
        from ui_test_core.stage_delivery import formal_cases
        cases = formal_cases(source)
        project = ProjectLayout.from_evidence(source)
        stage, run_id, evidence_root = "playwright", source.stem, source.parent.parent
    if destination.is_relative_to(evidence_root):
        raise ValueError("E_STAGE_OUTPUT_OVERLAPS_ORIGINAL: " + str(destination))
    destination.mkdir(parents=True, exist_ok=False)
    # Version entries are relative to the original project. Captures belong to the stage.
    return publish_stage_report(stage, run_id, cases, destination,
                                anomaly_review=view, observation_source=source if observations is not None else None,
                                source_root=project.root if project else evidence_root,
                                original_folder=project.run_dir(stage, run_id) if project else None)
