"""Refresh the registered Chrome report without creating another run or attempt."""
import hashlib
from html import escape

from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json, loads_strict

from .daily_images import DailyImages
from .module_report import owner_label, registered_report, stage_location
from .observations import observation_cases
from .stage_report import atomic_text, render_stage_html


LABELS = {"unrelated": "确认无关", "defect": "确认缺陷", "defer": "暂缓", "request_evidence": "请求补证"}


def review_section(view):
    if not view or not view["history"]:
        return ""
    summary = view["summary"]
    rows = []
    for number, answer in enumerate(view["history"], 1):
        selected = "、".join(answer["selected"])
        displayed = "、".join(answer["displayed"])
        rows.append(f'<li>第 {number} 次 · {LABELS[answer["decision"]]} · {escape(answer["basis"])}'
                    f'<br>本次答复 {escape(selected)} · 当时展示 {escape(displayed)}</li>')
    return (f'<section id="anomaly-review"><h2>人工复核 · 第 {view["revision"]} 版</h2>'
            f'<p>待审 {summary["pending_groups"]} 组，共 {summary["pending_occurrences"]} 次'
            f' · 已确认额外缺陷 {summary["confirmed_defects"]} · 写入未知 {summary["unknown_writes"]}</p>'
            f'<details><summary>历次答复与当时范围</summary><ol>{"".join(rows)}</ol></details></section>')


def project_review(cases, view):
    """Decorate display copies only. Keep step statuses, evidence, and attempt outcomes intact."""
    progress = {(c["case_id"], c["branch_id"]): c for c in view["cases"]}
    for case in cases:
        result = progress[(case["case_id"], case["branch_id"])]
        case.update(final_passed=result["final_passed"], progress=result["progress"])


def refresh_review(original, view, registration):
    """Caller holds .report.lock. A retry may see the newly rendered bytes before stage.json."""
    from ui_test_core.codex_dispatch_state import publish

    stage = original.parent / "stage.json"
    folder, root = stage_location(stage)
    target, record, owner = registered_report(stage, folder, root)
    for path in (folder / "execution-summary.json", folder / "evidence-index.json", folder / "step-evidence.json"):
        validate_existing_path_containment(root, path)
    raw = original.read_bytes()
    if hashlib.sha256(raw).hexdigest() != view["source_sha256"]:
        raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
    batch = loads_strict(raw.decode("utf8"))
    if (record["stage_type"], record["stage_id"]) != ("explore-chrome", view["run_id"]):
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    cases = observation_cases(batch, folder)
    project_review(cases, view)
    images = DailyImages(target.parent, folder, folder)
    document = render_stage_html("explore-chrome", view["run_id"], cases, folder=target.parent, stage_folder=folder,
                                 source_root=root, images=images, original_folder=folder, anomaly_review=view)
    document = document.replace("</header><nav", owner_label(owner) + "</header><nav", 1)
    digest = hashlib.sha256(document.encode("utf8")).hexdigest()
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() not in (owner["sha256"], digest):
        raise ValueError("E_STAGE_REPORT_DIGEST")
    summary = load_strict_json(folder / "execution-summary.json")
    if (summary["stage"], summary["run_id"]) != ("explore-chrome", view["run_id"]) or len(summary["cases"]) != len(cases):
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    for row, case in zip(summary["cases"], cases):
        if any(row.get(k) != case[k] for k in ("case_id", "branch_id", "attempt_ref")):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        row.update(progress=case["progress"], final_passed=case["final_passed"])
    summary.update(summary=view["summary"], anomaly_review=registration)
    publish(folder / "execution-summary.json", summary)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_text(target, document)
    owner["sha256"] = digest
    record["anomaly_review"] = registration
    publish(stage, record)
