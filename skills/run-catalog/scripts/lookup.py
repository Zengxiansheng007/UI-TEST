"""Find the original records and version-bound artifacts for a project run."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from ui_test_core.artifact_layout import ProjectLayout
from .run_catalog import STAGE_ORDER, checked_ref, refresh_catalog


def chrome_plan(root, stage_id, row, missing):
    """Resolve the plan link for sealed Chrome records with no script binding."""
    execution_ref = row["execution_ref"]
    if not execution_ref:
        return None
    source = root / checked_ref(root, execution_ref)
    if source.name != "observations.json" or not source.is_file():
        return None
    batch = json.loads(source.read_bytes())
    digest = batch.get("plan_sha256")
    if not digest or (batch.get("stage"), batch.get("run_id")) != ("explore-chrome", stage_id):
        return None
    plan_ref = source.with_name("chrome-plan.json").relative_to(root).as_posix()
    plan = root / checked_ref(root, plan_ref)
    if plan.is_file():
        raw = plan.read_bytes()
        if hashlib.sha256(raw).hexdigest() == digest:
            identity = json.loads(raw)
            keys = ("case_id", "branch_id", "attempt_ref")
            candidates = identity.get("cases", [identity])
            if (identity.get("run_id") == stage_id and isinstance(candidates, list) and
                    sum(isinstance(case, dict) and all(case.get(key) == row[key] for key in keys)
                        for case in candidates) == 1):
                from ui_test_core.suite import selected_suite
                result = {"plan_entry": plan_ref, "plan_sha256": digest}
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
    return None


def lookup(project, *, stage=None, case=None, branch=None, attempt=None, original=None):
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
    filters = {key: value for key, value in (("stage_id", stage), ("case_id", case),
               ("branch_id", branch), ("attempt_ref", attempt)) if value is not None}
    if filters:
        sql += " WHERE " + " AND ".join("records." + key + "=?" for key in filters)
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
            plan = chrome_plan(root, sid, row, missing) if row["stage_type"] == "explore-chrome" and not row["entry"] else None
            if plan:
                item.update(plan)
            else:
                require(row["entry"], key + ": version binding", row["sha256"])
            for dep in item["dependencies"]:
                require(dep["entry"], key + ": dependency", dep["sha256"])
            for field in ("execution_ref", "evidence_ref"):
                if row[field]:
                    require(row[field], key + ": " + field)
            matches[sid]["attempts"].append(item)
    status = "not_found"
    if matches:
        status = "ambiguous" if len(matches) > 1 else ("missing" if missing else "found")
    return dict(status=status, matches=list(matches.values()), missing=sorted(missing))
