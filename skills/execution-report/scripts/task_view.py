"""Business view of one real stage, with references to distinct, already published runs."""
from html import escape
import os
from pathlib import Path
from urllib.parse import quote

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json
from ui_test_core.workflow import digest
from .four_results import BUSINESS, PROGRESS
from .module_report import registered_report


def _text(value):
    return escape(str(value))


def _link(base, target, label, anchor=""):
    try:
        path = quote(Path(os.path.relpath(target, base)).as_posix())
    except ValueError:
        return _text(label) + "（原件另查）"
    return f'<a href="{path}{anchor}">{_text(label)}</a>'


def task_label(view):
    return (f'任务已核 {len(view["checked"])}/{len(view["required"])} · 剩余 {len(view["remaining"])} · '
            f'任务业务 · {BUSINESS[view["business"]]} · 单次连续完成 · {"是" if view["continuous"] else "否"}'
            f' · 累计写入 · {len(view["writes"])} 次')


def _segment_rows(cases, gaps):
    rows = []
    for i, case in enumerate(cases, 1):
        key = case["case_id"], case["branch_id"]
        result = case.get("assessment", {})
        quality = result.get("evidence", {})
        review = result.get("review", {})
        findings = review.get("findings", [f for s in case["steps"] for f in s.get("findings", [])])
        progress = result.get("progress", case.get("attempt_progress"))
        status = BUSINESS.get(result.get("case_business"), "无新版判据")
        rows.append(f'<tr><td><a href="#case-{i}">{_text(key[0])} / {_text(key[1])}</a></td>'
                    f'<td>{PROGRESS.get(progress, "未记录")}</td><td>{status}</td>'
                    f'<td>发现 {len(findings)} · 待审 {_text(review.get("pending_occurrences", "未核"))}</td>'
                    f'<td>业务缺口 {len(quality.get("gaps", []))} 项 · 辅助图待补 '
                    f'{quality.get("missing_auxiliary_images", "未核")} 张 · 整页待补 {len(gaps.get(key, []))} 步</td></tr>')
    return ('<section id="segment-results"><h2>本段结果</h2><table><thead><tr><th>用例 / 分支</th>'
            '<th>执行</th><th>业务</th><th>异常与复核</th><th>证据质量</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></section>')


def _references(segment, kind, root, base, current):
    run, stage = segment["run_id"], segment["stage"]
    folder = ProjectLayout(root).run_dir(stage, run)
    stage_file = folder / "stage.json"
    source = folder / "observations.json"
    available = True
    if current:
        report = None
        title = f'<a href="#segment-results">{_text(run)}</a>'
    else:
        report, _, owner = registered_report(stage_file, folder, root)
        available = report.is_file() and digest(report.read_bytes()) == owner["sha256"]
        title = (_link(base, report, "原报告 " + run) if available else _text(run) + " · 原报告缺失或摘要不符")
    batch = load_strict_json(source)
    anchors = {(c["case_id"], c["branch_id"], c["attempt_ref"], step["step_id"]): (f"#case-{i}-step-{j}", step)
               for i, c in enumerate(batch["cases"], 1) for j, step in enumerate(c["steps"], 1)}
    links = []
    for row in segment["steps"]:
        key = tuple(row[k] for k in ("case_id", "branch_id", "attempt_ref", "step_id"))
        anchor, observed = anchors[key]
        label = f'{key[0]} / {key[1]} · 版本 {row["case_version"]} · 尝试 {key[2]} · 原步骤 {key[3]}'
        ref = row["source_record"]
        evidence = folder / ref["file"]
        validate_existing_path_containment(folder, evidence)
        if not evidence.is_relative_to(folder) or not evidence.is_file() or digest(evidence.read_bytes()) != ref["sha256"]:
            raise ValueError("E_TASK_STEP_SOURCE")
        step = (f'<a href="{anchor}">{_text(label)}</a>' if current else
                _link(base, report, label, anchor) if available else _text(label))
        proofs = []
        for event in segment["writes"]:
            if event["step_id"] == row["step_id"] and event.get("receipt"):
                from .task_edition import _source
                receipt = event["receipt"]
                path = _source(folder, receipt["file"], receipt["sha256"])
                proofs.append(_link(base, path, "原写入回执"))
        from .task_edition import native_source
        for result in observed.get("results", []):
            proof = result.get("evidence")
            if not isinstance(proof, dict):
                continue
            label = "原生读值 " + result["result_id"]
            try:
                path = native_source(root, folder, proof)
                proofs.append(_link(base, path, label) + " " + _text(proof["pointer"]))
            except (ValueError, OSError, KeyError, TypeError):
                proofs.append(_text(label) + " · 读值原件缺失或冲突")
        verdict = "历史判定见原报告" if segment.get("historical") else "原判 " + BUSINESS[row["business"]]
        links.append(f'<li>{step} · {_link(base, evidence, ref["file"])} · {verdict}'
                     + "".join(" · " + proof for proof in proofs) + "</li>")
    stop = f'中断 · 停点 {_text(segment["stop"])}' if segment["stop"] else "无中断"
    if segment["stop"] and segment["steps"] and not segment.get("external"):
        stop += " · " + _text(segment["steps"][-1]["step_id"])
    candidate = "历史未记录" if segment.get("historical") else _text(segment["candidate"])
    return (f'<h3>{kind} · {title}</h3><p>{stop} · {_text(stage)} · '
            f'{_link(base, stage_file, "运行登记")} · {_link(base, source, "观察原件")} · '
            f'{_link(base, folder / Path(segment["plan"]).name, "当时计划")} · 候选 {candidate}</p>'
            f'<ul>{"".join(links)}</ul>')


def task_html(view, run_id, cases, gaps, root, base):
    if not view:
        return "", ""
    parts = [_segment_rows(cases, gaps), '<section id="task-progress"><h2>任务进度</h2>',
             f'<p><strong>{task_label(view)}</strong></p>']
    for key, label in [("checked", "已核"), ("remaining", "剩余")]:
        values = "、".join(_text(sid) for sid in view[key]) or "无"
        parts.append(f'<p id="task-{key}">{label} · {values}</p>')
    parts.append('<p>本路线独立核齐 · ' + ("是" if view["independent"] else "否") +
                 ' · <a href="#task-sources">查原段、尝试与停点</a></p>')
    for reason in view["limitations"]:
        parts.append(f'<p class="evidence-limit">{_text(reason)}</p>')
    for row in view.get("reviewed_failures", []):
        parts.append(f'<p>可靠反证改判失败 · {_text(row["run_id"])} · 第 {_text(row["revision"])} 版 · '
                     f'{_text(row["case_id"])} / {_text(row["branch_id"])} · 尝试 {_text(row["attempt_ref"])} · '
                     f'原步骤 {_text(row["step_id"])}</p>')
    sources = []
    for segment in view["segments"]:
        current = segment["run_id"] == run_id
        kind = "本段实际记录" if current else "他方代办" if segment.get("external") else "原段引用"
        if segment.get("historical"):
            kind += " · 历史创建"
        elif segment["candidate"] != view["candidate"]:
            kind += " · 换候选"
        if segment.get("external") or segment["candidate"] != view["candidate"]:
            kind += "（不计独立覆盖）"
        if not current or segment["stop"]:
            parts.append(f'<p>{kind} · {_text(segment["run_id"])} · '
                         f'{("中断 · " + _text(segment["stop"])) if segment["stop"] else "无中断"}</p>')
        try:
            sources.append(_references(segment, kind, root, base, current))
        except (OSError, ValueError, IndexError, KeyError, TypeError):
            sources.append(f'<p>{kind} · {_text(segment["run_id"])} · 分段原件缺失或冲突</p>')
    parts.append('<div id="task-writes"><h3>各次写入</h3>')
    for w in view["writes"]:
        state = {"unknown": "未知，停止依赖项", "accepted": "已受理", "rejected": "已拒绝"}.get(w["state"], w["state"])
        if w.get("readback_run"):
            state += (f'（原段未知，后续只读核实 · {w["readback_run"]} / {w["readback_step"]} · '
                      f'{w["observed_at"]} · 候选 {w["readback_candidate"]} · 依据 {w["evidence_ref"]["file"]}）')
        parts.append('<p>' + ' · '.join(_text(x) for x in
                     (w["run_id"], w["step_id"], w["actor"], w["object"], w["effect"], state)) + '</p>')
    for unknown in view.get("unverified_effects", []):
        parts.append(f'<p>写入未知 · {_text(unknown["object"])} · {_text(unknown["effect"])}</p>')
    parts.append('</div></section>')
    return "".join(parts), ('<section id="task-sources"><h2>分段来源</h2>'
                            f'<p>任务 {_text(view["task_id"])} · 原段仅引用，不增加本段执行和写入。</p>'
                            + "".join(sources) + '</section>')
