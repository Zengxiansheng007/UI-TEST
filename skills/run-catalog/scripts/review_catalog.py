"""Index the batch once, keeping individual replies and business data out of SQLite."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3

from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite


COUNTS = ("completed", "interrupted", "not_started", "passed", "pending_groups",
          "pending_occurrences", "confirmed_defects", "unknown_writes")

SCHEMA = """
CREATE TABLE IF NOT EXISTS stage_reviews(
 stage_id TEXT PRIMARY KEY, review_state TEXT NOT NULL, revision INTEGER, source_sha256 TEXT,
 completed INTEGER, interrupted INTEGER, not_started INTEGER, passed INTEGER,
 pending_groups INTEGER, pending_occurrences INTEGER, confirmed_defects INTEGER, unknown_writes INTEGER,
 unsynced TEXT NOT NULL, modules TEXT NOT NULL, entries TEXT NOT NULL, outcomes TEXT NOT NULL);
"""


def insert_review(db, root, stage):
    if stage["stage_type"] not in ("explore-chrome", "midscene") or not stage.get("report_owner"):
        return
    folder = ProjectLayout(root).run_dir(stage["stage_type"], stage["stage_id"])
    owner = stage["report_owner"]
    try:
        modules = [owner["start_module"], *owner.get("modules", [])]
        entries = owner.get("entry_refs", [])
        if (not isinstance(entries, list) or not isinstance(owner.get("modules", []), list)
                or not all(isinstance(s, str) for s in [*modules, *entries])):
            raise ValueError("E_REVIEW_STAGE_IDENTITY")
        for ref in entries:
            path = Path(ref)
            if path.drive or path.is_absolute() or ".." in path.parts or ":" in ref:
                raise ValueError("E_REVIEW_REPORT_LINK")
        view = selected_suite().load_package("review").catalog_review(folder / "stage.json")
        if view is None:
            return  # Legacy observations without review facts.
        counts = view["summary"]
        state = "pending" if counts["pending_groups"] else "resolved"
    except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError) as exc:
        # A damaged batch cannot borrow current answers from a similar run.
        code = str(exc).split(":", 1)[0]
        if isinstance(exc, FileNotFoundError) and exc.filename:
            code = Path(exc.filename).name
        elif not code.startswith("E_") or not code.replace("_", "").isalnum():
            code = "E_REVIEW_MATERIAL_INVALID"
        view = dict(revision=None, source_sha256=None, unsynced=[code], cases=[])
        modules, entries, state = [], [], "unavailable"
        counts = dict.fromkeys(COUNTS)
    outcomes = view["cases"]
    if "total" in counts:
        outcomes = dict(cases=outcomes, additional={k: v for k, v in counts.items() if k not in COUNTS})
    db.execute("INSERT INTO stage_reviews VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (stage["stage_id"], state, view["revision"], view["source_sha256"],
                *(counts[k] for k in COUNTS), json.dumps(view["unsynced"]), json.dumps(modules),
                json.dumps(entries), json.dumps(outcomes)))


def review_rows(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='stage_reviews' AND type='table'").fetchone():
        return {}
    result = {}
    for row in db.execute("SELECT * FROM stage_reviews"):
        unsynced = json.loads(row["unsynced"])
        outcomes = json.loads(row["outcomes"])
        summary = {k: row[k] for k in COUNTS} if row["revision"] is not None else None
        if isinstance(outcomes, dict):
            summary.update(outcomes["additional"])
            outcomes = outcomes["cases"]
        result[row["stage_id"]] = dict(
            state=row["review_state"], revision=row["revision"], source_sha256=row["source_sha256"],
            summary=summary,
            modules=json.loads(row["modules"]),
            entry_refs=json.loads(row["entries"]), cases=outcomes,
            sync_required=bool(unsynced), unsynced=unsynced)
    return result


def compare_index(root, reviews):
    """A read-only query must not refresh the very index it is checking."""
    if not reviews:
        return
    database = root / "runs.sqlite3"
    saved = {}
    for suffix in ("", "-journal", "-wal", "-shm"):
        validate_existing_path_containment(root, root / (database.name + suffix))
    if database.is_file():
        try:
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
                db.row_factory = sqlite3.Row
                saved = review_rows(db)
        except (sqlite3.Error, ValueError, TypeError, IndexError):
            pass  # The original registrations and decisions still work.
    for key, review in reviews.items():
        if review != saved.get(key):
            review["sync_required"] = True
            review["unsynced"].append("runs.sqlite3")


def independent_review(root, stage, run_id):
    """Read the current registered edition, never a stale SQL summary or answer from another run."""
    folder = ProjectLayout(root).run_dir(stage, run_id)
    source = folder / "stage.json"
    if not source.is_file() or not (folder / "evidence-index.json").is_file():
        return None
    try:
        view = selected_suite().load_package("execution-report").review_status(source)
    except (ValueError, OSError, KeyError, IndexError, TypeError, AttributeError):
        return dict(unavailable=True, reason="独立复核版本或材料无法核实")
    fields = ("version", "requested", "states", "labels", "pending", "qualified", "totals",
              "retained", "invalidated", "group_count", "occurrence_count")
    receipts = {role: {k: result[k] for k in ("state", "version", "coverage") if k in result}
                for role, result in view["results"].items()}
    return dict(results=receipts, **{k: view[k] for k in fields})
