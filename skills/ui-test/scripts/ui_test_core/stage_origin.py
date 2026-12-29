"""Resolve explicit project-local stage lineage before a formal run starts."""
import json
import os
from pathlib import Path

from .artifact_layout import EXPLORATION_METHODS, ProjectLayout
from .path_planner import validate_existing_path_containment


def report_path(folder, stage, run_id):
    """Resolve the sealed registration or the historical colocated report."""
    record = folder / "stage.json"
    root = folder.parent.parent
    validate_existing_path_containment(root, record)
    report = folder / "report.html"
    if record.is_file():
        saved = json.loads(record.read_text(encoding="utf-8"))
        if (saved["stage_type"], saved["stage_id"]) != (stage, run_id):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        ref = Path(saved["report_ref"])
        if ref.is_absolute() or ".." in ref.parts or ref.drive:
            raise ValueError("E_STAGE_REPORT_REFERENCE")
        report = root / ref
        validate_existing_path_containment(root, report)
        if report.is_file() and saved.get("report_owner"):
            import hashlib
            if hashlib.sha256(report.read_bytes()).hexdigest() != saved["report_owner"]["sha256"]:
                raise ValueError("E_STAGE_REPORT_DIGEST")
        if report != folder / "report.html" and (
                report.parent.parent != root / "report" or report.suffix != ".html"):
            raise ValueError("E_STAGE_REPORT_REFERENCE")
    validate_existing_path_containment(root, report)
    return report


def capture_origin(project):
    upstream = os.environ.get("UI_TEST_EXPLORATION_RUN_ID")
    mode = os.environ.get("UI_TEST_STAGE_ORIGIN")
    if mode not in (None, "", "independent") or (mode and upstream):
        raise ValueError("E_STAGE_ORIGIN_CONFLICT")
    if not upstream:
        return {"kind": "independent" if mode else "unknown"}
    candidates = [(stage, project.run_dir(stage, upstream)) for stage in EXPLORATION_METHODS]
    existing = [(stage, folder) for stage, folder in candidates if folder.is_dir()]
    if not existing:
        raise ValueError("E_STAGE_ORIGIN_MISSING")
    if len(existing) != 1:
        raise ValueError("E_STAGE_ORIGIN_IDENTITY")
    stage, folder = existing[0]
    files = {name: folder / name for name in ("observations.json", "report.html", "execution-summary.json")}
    files["report.html"] = report_path(folder, stage, upstream)
    for path in files.values():
        validate_existing_path_containment(project.root, path)
        if not path.is_file():
            raise ValueError("E_STAGE_ORIGIN_MISSING")
    observations = json.loads(files["observations.json"].read_text(encoding="utf-8"))
    summary = json.loads(files["execution-summary.json"].read_text(encoding="utf-8"))
    for data in (observations, summary):
        if (data.get("stage"), data.get("run_id")) != (stage, upstream):
            raise ValueError("E_STAGE_ORIGIN_IDENTITY")
    def identity(case):
        return case["case_id"], case.get("branch_id", case["case_id"]), case["attempt_ref"]

    cases = observations.get("cases", [])
    if [identity(case) for case in cases] != [identity(case) for case in summary.get("cases", [])]:
        raise ValueError("E_STAGE_ORIGIN_IDENTITY")
    if stage == "explore-chrome":
        from .suite import selected_suite
        evidence = selected_suite().load_package("evidence")
    seen, attempts = set(), []
    for index, case in enumerate(cases, 1):
        case_id, branch_id, attempt_ref = key = identity(case)
        if case.get("run_id", upstream) != upstream or key in seen:
            raise ValueError("E_STAGE_ORIGIN_IDENTITY")
        seen.add(key)
        attempted = (evidence.chrome_case_attempted(case, f"/cases/{index - 1}/steps")
                     if stage == "explore-chrome" else case.get("status") not in {"not_executed", "not-executed"})
        if attempted:
            attempts.append(dict(case_id=case_id, branch_id=branch_id, attempt_ref=attempt_ref,
                                 report_anchor=f"case-{index}"))
    return dict(kind="exploration", stage_id=upstream, stage_type=stage, execution_method=EXPLORATION_METHODS[stage],
                report=files["report.html"].relative_to(project.root).as_posix(),
                observations=files["observations.json"].relative_to(project.root).as_posix(),
                attempts=attempts)


def recorded_origin(folder, stage, stage_id):
    start = Path(folder) / "start.json"
    if not start.is_file():
        return {"kind": "unknown"}
    validate_existing_path_containment(start.parent, start)
    record = json.loads(start.read_text(encoding="utf-8"))
    if (record["stage_type"],record["stage_id"]) != (stage,stage_id):
        raise ValueError("E_STAGE_ORIGIN_IDENTITY")
    return record.get("origin", {"kind": "unknown"})
