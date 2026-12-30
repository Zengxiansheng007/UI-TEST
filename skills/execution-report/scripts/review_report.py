"""Refresh the registered exploration report without creating another run or attempt."""
import hashlib
from html import escape

from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json, loads_strict

from .business_review import review_version
from .daily_images import DailyImages
from .module_report import owner_label, registered_report, stage_location
from .observations import observation_cases
from .stage_report import atomic_text, render_stage_html


LABELS = {"confirm_fail": "可靠反证改判失败", "reopen": "重开待审", "unrelated": "确认无关", "defect": "确认缺陷", "defer": "暂缓", "request_evidence": "请求补证"}


def review_section(view, cases):
    if not view:
        return ""
    from ui_test_core.suite import selected_suite
    review = selected_suite().load_package("review")
    summary = view["summary"]
    steps = {}
    issues = {}
    for i, case in enumerate(cases, 1):
        assessed = {s["step_id"]: s for s in case.get("assessment", {}).get("steps", [])}
        for j, step in enumerate(case["steps"], 1):
            if step.get("recorded") is False:
                continue
            key = (case["case_id"], case["branch_id"], case["attempt_ref"], step["step_id"])
            anchor = f"case-{i}-step-{j}"
            label = " / ".join(escape(x) for x in key)
            link = steps[key] = f'<a href="#{anchor}">{label}</a>'
            statuses = {f["status"] for f in step.get("findings", [])}
            if any(view["effective"].get(f.get("occurrence_id"), {}).get("decision") == "defect"
                   for f in step.get("findings", [])):
                issues.setdefault("已确认额外缺陷", []).append(link)
            result = assessed.get(step["step_id"], {})
            if result.get("missing_auxiliary_images"):
                issues.setdefault("辅助图待补", []).append(link)
            if result.get("business") == "undetermined":
                issues.setdefault("业务未判定", []).append(link)
            if (result.get("business") == "failed" or step["status"] == "failed" or "failed" in statuses
                    or any(view["effective"].get(f.get("occurrence_id"), {}).get("decision") == "confirm_fail"
                           for f in step.get("findings", []))):
                issues.setdefault("明确失败", []).append(link)
            if "insufficient" in statuses:
                issues.setdefault("必验证据不足", []).append(link)
            if review.write_outcome_unknown(step):
                issues.setdefault("写入未知", []).append(link)
            if ((step.get("feedback") or {}).get("coverage", {}).get("gap")
                    or "unavailable" in (step.get("technical") or {}).get("coverage", {}).values()):
                issues.setdefault("监测缺口", []).append(link)
    links = [f'<p>{kind} · {"、".join(refs)}</p>' for kind, refs in issues.items()]
    for number, group in enumerate(view["groups"], 1):
        labels = [escape(group.get(k) or "未明确") for k in ("source", "impact", "recommendation")]
        refs = []
        for member in group["members"]:
            key = tuple(member[k] for k in ("case_id", "branch_id", "attempt_ref", "step_id"))
            refs.append(f'{steps[key]} · {escape(member["occurrence_id"])}')
        links.append(f'<p>待审组 {number}（{group["count"]} 次） · {" · ".join(labels)}</p>'
                     f'<p>代表现场及全部发生项 · {"、".join(refs)}</p>')
    route = ("请用 $review 按本批报告复核待审组。" if view["groups"] else "本批无待审组。")
    heading = f'人工复核 · 第 {view["revision"]} 版' if view["history"] else "批次初判"
    rows = []
    verdict = "业务通过" if "total" in summary else "最终通过"
    anchors = {m["occurrence_id"]: steps[m["case_id"], m["branch_id"], m["attempt_ref"], m["step_id"]]
               for g in view["original_groups"] for m in g["members"]}
    for number, answer in enumerate(view["history"], 1):
        selected = "、".join(f"{anchors[k]} · {escape(k)}" for k in answer["selected"])
        reuse = answer.get("reuse")
        prior = (f' · 沿用 {escape(reuse["run_id"])} / {escape(reuse["reply_id"])} · '
                 f'{escape(reuse["request_ref"])}' if reuse else "")
        displayed = "、".join(answer["displayed"])
        before, after = view["summary_history"][number - 1:number + 1]
        rows.append(f'<li>第 {number} 次 · {LABELS[answer["decision"]]} · {escape(answer["basis"])}'
                    f'<br>{verdict} {before["passed"]} → {after["passed"]} · 待确认次数 '
                    f'{before["pending_occurrences"]} → {after["pending_occurrences"]}'
                    f'<br>本次答复 {escape(answer["reply_id"])}{prior} · {selected} · 当时展示 {escape(displayed)}</li>')
    history = (f'<details><summary>历次答复与当时范围</summary><ol>{"".join(rows)}</ol></details>' if rows else "")
    return (f'<section id="anomaly-review"><h2>{heading}</h2>'
            f'<p>中断 {summary["interrupted"]} · 未启动 {summary["not_started"]}'
            f' · 待审 {summary["pending_groups"]} 组，共 {summary["pending_occurrences"]} 次'
            f' · 已确认额外缺陷 {summary["confirmed_defects"]} · 写入未知 {summary["unknown_writes"]}</p>'
            f'<p>{route} 同一用例可有多类问题。下列链接依次标注用例、分支、尝试与步骤。</p>'
            f'{"".join(links)}{history}</section>')


def project_review(cases, view):
    """Decorate display copies only. Keep step statuses, evidence, and attempt outcomes intact."""
    if "groups" in view:
        from .four_results import review_details
        review_details(cases, view)
    progress = {(c["case_id"], c["branch_id"]): c for c in view["cases"]}
    for case in cases:
        result = progress[(case["case_id"], case["branch_id"])]
        case.update(final_passed=result["final_passed"], progress=result["progress"])


def registered_review_version(original, registration):
    """Read the same evidence-bound version as the first delivery after a human correction."""
    from ui_test_core.stage_origin import report_path

    folder, root = stage_location(original.parent / "stage.json")
    summary = folder / "execution-summary.json"
    index = folder / "evidence-index.json"
    for path in (summary, index):
        validate_existing_path_containment(root, path)
    saved = load_strict_json(summary)
    if saved.get("anomaly_review") != registration or saved.get("summary") != registration["summary"]:
        raise ValueError("E_REVIEW_SYNC_REQUIRED")
    report = report_path(folder, saved["stage"], saved["run_id"])
    return review_version(report.read_bytes().decode("utf8"), load_strict_json(index), saved)


def refresh_review(original, view, registration, *, amendment=None):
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
    if (record["stage_type"], record["stage_id"]) != (view["stage"], view["run_id"]):
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    cases = observation_cases(batch, folder)
    project_review(cases, view)
    images = DailyImages(target.parent, folder, folder)
    from .task_edition import task_edition
    task = task_edition(batch, folder, cases)
    document = render_stage_html(view["stage"], view["run_id"], cases, task_progress=task, folder=target.parent, stage_folder=folder,
                                 source_root=root, images=images, original_folder=folder, anomaly_review=view)
    document = document.replace("</header><nav", owner_label(owner) + "</header><nav", 1)
    summary = load_strict_json(folder / "execution-summary.json")
    if (summary["stage"], summary["run_id"]) != (view["stage"], view["run_id"]) or len(summary["cases"]) != len(cases):
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    for row, case in zip(summary["cases"], cases):
        if any(row.get(k) != case[k] for k in ("case_id", "branch_id", "attempt_ref")):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        row.update(progress=case["progress"], final_passed=case["final_passed"])
        if "assessment" in case:
            row["assessment"] = case["assessment"]
    from .four_results import assessment_summary
    if counts := assessment_summary(cases):
        summary["assessment_summary"] = counts
    if task:
        summary["task_progress"] = task
    else:
        summary.pop("task_progress", None)
    summary.update(summary=view["summary"], page_quality=images.page_quality)
    if registration:
        summary["anomaly_review"] = registration
    index = load_strict_json(folder / "evidence-index.json")
    from .daily_lifecycle import with_expectations
    if amendment:
        index.setdefault("expectation_history", []).append(amendment)
    document = with_expectations(document, index)
    # A restored project can be on a different volume. Match the actual observation
    # used to render this edition, not a stale diagnostic path from the former host.
    index["cases"] = [case["evidence_index"] for case in cases]
    index["images"] = images.entries
    from .review_panel import correction_constraints
    summary.pop("correctable_steps", None)
    if constraints := correction_constraints(cases, view):
        summary["correctable_steps"] = constraints
    from .dual_review import render_registered
    document = render_registered(document, folder, target, index, summary)
    digest = hashlib.sha256(document.encode("utf8")).hexdigest()
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() not in (owner["sha256"], digest):
        raise ValueError("E_STAGE_REPORT_DIGEST")
    if load_strict_json(folder / "evidence-index.json") != index:
        publish(folder / "evidence-index.json", index)
    publish(folder / "execution-summary.json", summary)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_text(target, document)
    owner["sha256"] = digest
    if registration:
        record["anomaly_review"] = registration
    publish(stage, record)
    return review_version(document, load_strict_json(folder / "evidence-index.json"), summary)
