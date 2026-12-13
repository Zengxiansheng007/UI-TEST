"""Rebuild a registered exploration from the sealed projection and explicit review changes."""
from html import escape
from pathlib import Path

from ui_test_core.file_lock import exclusive_file_lock
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.suite import selected_suite
from .business_review import digest, write_new
from .dual_review import _read, _update, review_delivery
from .generate_report import scan_sensitive
from .module_report import stage_location
from .review_report import refresh_review


def refresh_status(stage):
    """No collection or dispatch. A current status projection is already up to date."""
    return _update(stage, lambda *_: False)


def with_expectations(document, index):
    history = index.get("expectation_history", [])
    if not history:
        return document
    steps = {row["anchor"]: row for row in index["review_material"]["steps"]}
    rows = []
    for item in history:
        anchor = item["anchor"]
        step = steps[anchor]
        step.setdefault("original_expectation", step.get("expected_result"))
        step["expected_result"] = item["expected_result"]
        rows.append(f'<li><a href="#{anchor}">{anchor}</a> · 原预期 {escape(str(step["original_expectation"]))}'
                    f' · 复核预期 {escape(item["expected_result"])} · {escape(item["basis"])}</li>')
    section = '<section><h2>复核预期修订 · 执行原判保留</h2><ol>' + ''.join(rows) + '</ol></section>'
    return document.replace("</header><nav", section + "</header><nav", 1)


def rebuild_daily(source, *, amendment=None):
    """No execution controller. Keep all earlier deliveries and original attempts."""
    stage = Path(source).absolute()
    folder, root = stage_location(stage)
    lock = folder / ".report.lock"
    validate_existing_path_containment(root, lock)
    with exclusive_file_lock(lock):
        delivery, state, record, doc, summary, index, _ = _read(stage)
        if record["stage_type"] not in {"midscene", "explore-chrome"}:
            raise ValueError("E_REVIEW_EXPLORATION_REQUIRED")
        view = selected_suite().load_package("review").catalog_review(stage)
        if not view or view["unsynced"]:
            raise ValueError("E_REVIEW_SYNC_REQUIRED")
        if index["review_material"].get("observation_sha256") != view["source_sha256"]:
            raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
        if amendment is not None:
            required = {"version", "anchor", "expected_result", "basis"}
            anchors = {row["anchor"] for row in index["review_material"]["steps"]}
            if (not isinstance(amendment, dict) or set(amendment) != required or scan_sensitive(amendment)
                    or not all(isinstance(v, str) and v.strip() for v in amendment.values())
                    or amendment["version"] != state["version"] or amendment["anchor"] not in anchors):
                raise ValueError("E_REVIEW_AMENDMENT")
        for name in ("execution-summary.json", "evidence-index.json", "stage.json"):
            raw = (folder / name).read_bytes()
            path = folder / ("prior-" + name + "-" + digest(raw)[:24] + ".snapshot")
            validate_existing_path_containment(folder, path)
            try:
                write_new(path, raw)
            except FileExistsError:
                if path.read_bytes() != raw:
                    raise ValueError("E_DUAL_REVIEW_HISTORY") from None
        refresh_review(folder / "observations.json", view, record.get("anomaly_review"), amendment=amendment)
        return review_delivery(stage)
