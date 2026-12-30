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
    rows, current = [], {}
    for number, item in enumerate(history, 1):
        anchor = item["anchor"]
        step = steps[anchor]
        step.setdefault("original_expectation", step.get("expected_result"))
        step["expected_result"] = item["expected_result"]
        label = escape(str(step.get("step_id") or anchor))
        value = step["original_expectation"]
        original = "未记录" if value is None else escape(str(value))
        expected, basis = escape(item["expected_result"]), escape(item["basis"])
        version = escape(item["version"][:12])
        rows.append(f'<li><a href="#{anchor}">{label} · 第 {number} 次修订</a> · 执行时预期 {original}'
                    f' · 复核预期 {expected}<br>依据 {basis} · 修订前版本 {version}</li>')
        current[anchor] = (f'<aside class="linked-call"><strong>本版复核预期</strong> · {expected}'
                           f'<br>执行时预期 · {original}<br>修订依据 · {basis}'
                           f'<br><a href="#expectation-history">查看修订记录</a> · 修订前版本 {version}</aside>')
    # A step may be nested in a filtered timeline or have its ordinary details collapsed.
    for anchor, note in current.items():
        start = document.index(f'<li id="{anchor}"')
        end = document.index('</span></div>', start) + len('</span></div>')
        head = document[start:end].replace('<span>', '<span>执行原判 · ', 1)
        document = document[:start] + head + note + document[end:]
    section = ('<section id="expectation-history"><h2>复核预期修订</h2>'
               '<p>按修订顺序列出。执行原判和当时的读值保持不变，补拍仅用于核对稳定结果。</p>'
               '<ol>' + ''.join(rows) + '</ol></section>')
    marker = '<section id="acceptance">'
    return document.replace(marker, section + marker, 1)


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
