"""Find the original records and version-bound artifacts for a project run."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite
from .run_catalog import STAGE_ORDER, checked_ref, refresh_catalog, rebuild_database, project_zone
from .review_catalog import compare_index, independent_review, review_rows


def exploration_attempt(root, stage_id, row, missing):
    """Enrich the catalog's verified exploration plan binding with actual attempt evidence."""
    execution_ref = row["execution_ref"]
    result = {}
    if not execution_ref:
        return result
    source = root / checked_ref(root, execution_ref)
    if source.name != "observations.json" or not source.is_file():
        return result
    try:
        batch = json.loads(source.read_bytes())
    except (ValueError, OSError):
        missing.add(execution_ref + ": E_REVIEW_MATERIAL_INVALID")
        return result
    keys = ("case_id", "branch_id", "attempt_ref")
    actual = [(i, case) for i, case in enumerate(batch.get("cases", []))
              if all(case.get(key) == row[key] for key in keys)]
    if len(actual) != 1:
        missing.add(execution_ref + ": E_STEP_IDENTITY")
        return result
    index, case = actual[0]
    prefix = f"/cases/{index}"
    try:
        attempted = (selected_suite().load_package("evidence").chrome_case_attempted(case, prefix + "/steps")
                     if row["stage_type"] == "explore-chrome" else case.get("attempt_progress") != "not_started")
    except ValueError as exc:
        missing.add(execution_ref + ": " + str(exc))
        return result
    if not attempted or case.get("run_id") != stage_id:
        missing.add(execution_ref + ": E_STEP_IDENTITY " + prefix)
        return result
    result["source_pointer"] = prefix
    for field in ("dispatch_count", "attempt_progress", "progress", "final_passed"):
        if field in case:
            result[field] = case[field]
    return result


def lookup(project, *, stage=None, case=None, branch=None, attempt=None, original=None,
           date=None, category=None, method=None, status=None, version=None,
           review=None, module=None, read_only=False):
    root = Path(project).resolve()
    layout = ProjectLayout(root)
    missing = set()
    if original:
        path = Path(original)
        path = path if path.is_absolute() else root / path
        relative = path.resolve().relative_to(root).as_posix()
        checked_ref(root, relative)
        if not path.is_file():
            return dict(status="missing", matches=[], missing=[relative])
        if path.name not in {"stage.json", "start.json"}:
            raise ValueError("E_CATALOG_EXPECTED_STAGE_ORIGINAL")
        identity = json.loads(path.read_text(encoding="utf8"))
        folder = layout.run_dir(identity["stage_type"], identity["stage_id"])
        if path.resolve().parent != folder or (stage is not None and identity["stage_id"] != stage):
            raise ValueError("E_CATALOG_STAGE_IDENTITY")
        stage = identity["stage_id"]
    checked_ref(root, 'catalog-settings.json')
    if not read_only:
        try:
            refresh_catalog(root)
        except (sqlite3.Error, OSError):
            read_only = True  # Replay originals in memory instead of opening a stale snapshot.
    sql = """SELECT records.*, stage_routes.stage_category, stage_routes.execution_method
             FROM (SELECT * FROM run_attempts LEFT JOIN version_bindings USING(stage_id,case_id,branch_id,attempt_ref))
             AS records JOIN stage_routes USING(stage_id)"""
    selectors = {
        "records.stage_id": stage, "records.case_id": case, "records.branch_id": branch,
        "records.attempt_ref": attempt, "records.local_date": date, "records.status": status,
        "records.version": version, "stage_routes.stage_category": category,
        "stage_routes.execution_method": method,
    }
    filters = {column: value for column, value in selectors.items() if value is not None}
    if filters:
        sql += " WHERE " + " AND ".join(column + "=?" for column in filters)
    from .assessments import assessments, task_progress
    assessments_by_stage = {}
    matches = {}
    pending = {}

    def require(ref, label, digest=None):
        if not ref:
            missing.add(label)
            return
        target = root / checked_ref(root, ref)
        if not target.is_file():
            missing.add(ref)
        elif digest and hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            missing.add(ref + " (sha256 mismatch)")

    database = ":memory:" if read_only else (root / "runs.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(database, uri=True)) as db:
        db.row_factory = sqlite3.Row
        if read_only:
            rebuild_database(root, db, project_zone(root))
        reviews = review_rows(db)
        if read_only:
            compare_index(root, reviews)
        order = STAGE_ORDER.replace("julianday(started_at)", "julianday(records.started_at)")
        order = order.replace("WHEN stage_type", "WHEN records.stage_type")
        for row in db.execute(sql + " ORDER BY " + order, tuple(filters.values())):
            sid = row["stage_id"]
            current = reviews.get(sid)
            if review is not None and (not current or current["state"] != review):
                continue
            if module is not None and (not current or module not in current["modules"]):
                continue
            # A pending batch may contain unrelated cases or earlier attempts.
            if review == "pending" and any(v is not None for v in (case, branch, attempt)):
                if sid not in pending:
                    source = layout.run_dir(row["stage_type"], sid) / "stage.json"
                    view = selected_suite().load_package("review").review_anomalies(source)
                    if (view["revision"], view["source_sha256"]) != (current["revision"], current["source_sha256"]):
                        raise ValueError("E_REVIEW_SYNC_REQUIRED")
                    pending[sid] = {(m["case_id"], m["branch_id"], m["attempt_ref"])
                                    for group in view["groups"] for m in group["members"]}
                if (row["case_id"], row["branch_id"], row["attempt_ref"]) not in pending[sid]:
                    continue
            if sid not in matches:
                folder = layout.run_dir(row["stage_type"], sid)
                filename = "stage.json" if (folder / "stage.json").exists() else "start.json"
                source = (folder / filename).relative_to(root).as_posix()
                require(source, "stage original")
                require(row["report_ref"], sid + ": report_ref")
                matches[sid] = dict(stage_id=sid, stage_type=row["stage_type"], original=source,
                                    stage_category=row["stage_category"], execution_method=row["execution_method"],
                                    local_date=row["local_date"], started_at=row["started_at"],
                                    report_ref=row["report_ref"], cases=[], attempts=[])
                result = assessments_by_stage[sid] = assessments(root, row["stage_type"], sid, current)
                if result:
                    matches[sid]["assessment_summary"] = result["summary"]
                if task := task_progress(root, row["stage_type"], sid, result):
                    matches[sid]["task_progress"] = task
                if status_view := independent_review(root, row["stage_type"], sid):
                    matches[sid]["independent_review"] = status_view
                if current:
                    matches[sid]["review"] = current
                    if current["state"] == "unavailable":
                        missing.update(source + ": " + reason for reason in current["unsynced"])
                if (root / source).is_file():
                    origin = json.loads((root / source).read_text(encoding="utf8")).get("origin")
                    if origin:
                        matches[sid]["origin"] = origin
            result = assessments_by_stage[sid]
            key = (row["case_id"], row["branch_id"])
            cases = matches[sid]["cases"]
            if row["case_id"] is not None:
                owner = {k: row[k] for k in ("case_id", "branch_id", "case_status")}
                if result and key in result["owners"]:
                    assessment = result["owners"][key]
                    owner["business"] = assessment["case_business"]
                    if row["attempt_ref"] is None:
                        owner["assessment"] = assessment
                if owner not in cases:  # Different attempts may be interleaved.
                    cases.append(owner)
            if row["attempt_ref"] is None:
                continue  # A reserved case or empty stage contributes zero attempts.
            fields = ("case_id","branch_id","case_status","attempt_ref","status","version","entry","node_id",
                      "execution_ref","evidence_ref","sha256")
            item = {key: row[key] for key in fields}
            item["dependencies"] = json.loads(row["dependencies"] or "[]")
            key = "/".join(str(row[k]) for k in ("stage_id","case_id","branch_id","attempt_ref"))
            require(row["entry"], key + ": version binding", row["sha256"])
            if row["source"] in {"chrome-plan.json", "midscene-plan.json"} and row["stage_type"] in {"explore-chrome", "midscene"}:
                item.update(plan_entry=row["entry"], plan_sha256=row["sha256"])
                item.update(exploration_attempt(root, sid, row, missing))
                if current and current["revision"] and "final_passed" in item:
                    reviewed = next(c for c in current["cases"] if (c["case_id"], c["branch_id"]) ==
                                  (item["case_id"], item["branch_id"]))
                    item.update(original_final_passed=item["final_passed"], final_passed=reviewed["final_passed"])
            for dep in item["dependencies"]:
                require(dep["entry"], key + ": dependency", dep["sha256"])
            for field in ("execution_ref", "evidence_ref"):
                require(row[field], key + ": " + field)
            identity = row["case_id"], row["branch_id"], row["attempt_ref"]
            if result and identity in result["attempts"]:
                item["assessment"] = result["attempts"][identity]
                if "final_passed" in item:
                    item.setdefault("original_final_passed", item["final_passed"])
                    item["final_passed"] = item["assessment"]["case_business"] == "passed"
            matches[sid]["attempts"].append(item)
    outcome = "not_found"
    if not matches and stage is not None:
        folder = layout.run_dir("explore-chrome", stage)
        if folder.is_dir() and not (folder / "stage.json").is_file():
            missing.add((folder / "stage.json").relative_to(root).as_posix())
            outcome = "missing"
    if matches:
        outcome = "ambiguous" if len(matches) > 1 else ("missing" if missing else "found")
    return dict(status=outcome, matches=list(matches.values()), missing=sorted(missing))
