"""Find the original records and version-bound artifacts for a project run."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from ui_test_core.artifact_layout import ProjectLayout
from .run_catalog import STAGE_ORDER, checked_ref, refresh_catalog


def chrome_attempt(root, stage_id, row, missing):
    """Enrich the catalog's verified Chrome plan binding with actual attempt evidence."""
    execution_ref = row["execution_ref"]
    result = {}
    if not execution_ref:
        return result
    source = root / checked_ref(root, execution_ref)
    if source.name != "observations.json" or not source.is_file():
        return result
    batch = json.loads(source.read_bytes())
    keys = ("case_id", "branch_id", "attempt_ref")
    from ui_test_core.suite import selected_suite
    actual = [(i, case) for i, case in enumerate(batch.get("cases", []))
              if all(case.get(key) == row[key] for key in keys)]
    if len(actual) != 1:
        missing.add(execution_ref + ": E_STEP_IDENTITY")
        return result
    index, case = actual[0]
    prefix = f"/cases/{index}"
    try:
        attempted = selected_suite().load_package("evidence").chrome_case_attempted(case, prefix + "/steps")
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
           date=None, category=None, method=None, status=None, version=None):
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
    refresh_catalog(root)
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
    matches = {}

    def require(ref, label, digest=None):
        if not ref:
            missing.add(label)
            return
        target = root / checked_ref(root, ref)
        if not target.is_file():
            missing.add(ref)
        elif digest and hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            missing.add(ref + " (sha256 mismatch)")

    with closing(sqlite3.connect((root / "runs.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        order = STAGE_ORDER.replace("julianday(started_at)", "julianday(records.started_at)")
        for row in db.execute(sql + " ORDER BY " + order, tuple(filters.values())):
            sid = row["stage_id"]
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
                if (root / source).is_file():
                    origin = json.loads((root / source).read_text(encoding="utf8")).get("origin")
                    if origin:
                        matches[sid]["origin"] = origin
            cases = matches[sid]["cases"]
            if row["case_id"] is not None:
                owner = {k: row[k] for k in ("case_id", "branch_id", "case_status")}
                if not cases or cases[-1] != owner:  # Rows are ordered by case and branch.
                    cases.append(owner)
            if row["attempt_ref"] is None:
                continue  # A reserved case or empty stage contributes zero attempts.
            fields = ("case_id","branch_id","case_status","attempt_ref","status","version","entry","node_id",
                      "execution_ref","evidence_ref","sha256")
            item = {key: row[key] for key in fields}
            item["dependencies"] = json.loads(row["dependencies"] or "[]")
            key = "/".join(str(row[k]) for k in ("stage_id","case_id","branch_id","attempt_ref"))
            require(row["entry"], key + ": version binding", row["sha256"])
            if row["stage_type"] == "explore-chrome" and row["source"] == "chrome-plan.json":
                item.update(plan_entry=row["entry"], plan_sha256=row["sha256"])
                item.update(chrome_attempt(root, sid, row, missing))
            for dep in item["dependencies"]:
                require(dep["entry"], key + ": dependency", dep["sha256"])
            for field in ("execution_ref", "evidence_ref"):
                require(row[field], key + ": " + field)
            matches[sid]["attempts"].append(item)
    outcome = "not_found"
    if matches:
        outcome = "ambiguous" if len(matches) > 1 else ("missing" if missing else "found")
    return dict(status=outcome, matches=list(matches.values()), missing=sorted(missing))
