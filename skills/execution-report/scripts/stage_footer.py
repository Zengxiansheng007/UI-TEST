"""Offline navigation from a sealed stage to the precise execution originals."""
from html import escape
import os
from pathlib import Path
from urllib.parse import quote

from ui_test_core.artifact_layout import EXPLORATION_STAGES


def agent_footer(stage, run_id, cases, folder, origin, source_root=None, original_folder=None, stage_folder=None):
    stage_folder = stage_folder or folder
    project = stage_folder.parent.parent if stage_folder and stage_folder.parent.name == "运行" else None

    def link(path, title, *, fragment="", generated=False):
        if not folder or not path:
            return escape(title) + "未提供"
        path = Path(path)
        base = source_root if original_folder and not generated else project or folder
        target = path.resolve() if path.is_absolute() else (base / path).resolve()
        allowed = (source_root if source_root and not generated else None) or project or folder
        if not target.is_relative_to(allowed) or (not generated and not target.is_file()):
            return escape(title) + "缺件或超出项目范围"
        if target.drive != folder.drive:
            url = target.as_uri() + fragment
        else:
            ref = Path(os.path.relpath(target, folder))
            if project and folder != stage_folder and target.is_relative_to(project):
                ref = Path(os.path.relpath(project, folder)) / target.relative_to(project)
            url = "./" + quote(ref.as_posix(), safe="/") + fragment
        return f'<a href="{escape(url,quote=True)}">{escape(title)}</a>'

    parts = ['<footer id="agent"><h2>阶段运行与原件</h2><p>阶段运行号 <code>' + escape(run_id) + '</code></p>']
    if folder:
        parts.append('<p>' + link(stage_folder / "evidence-index.json", "本阶段证据索引", generated=True) + '</p>')
    if stage in EXPLORATION_STAGES and project:
        parts.append('<p>' + link(project / "index.html", "查看关联正式执行", fragment="#stage-" + quote(run_id, safe=""), generated=True) + '</p>')
    elif stage == "playwright":
        start = (original_folder or folder) / "start.json" if original_folder or folder else None
        if origin.get("kind") == "exploration":
            method = " · " + escape(origin["execution_method"]) if origin.get("execution_method") else ""
            parts.append('<p>来源探索 · ' + link(origin["report"], origin["stage_id"]) + method + ' · '
                         + link(origin["observations"], "探索观察原件") + ' · ' + link(start, "阶段来源记录") + '</p>')
            if origin.get("attempts"):
                parts.append("<ul>")
                for attempt in origin["attempts"]:
                    identity = " / ".join(attempt[key] for key in ("case_id", "branch_id", "attempt_ref"))
                    parts.append("<li>" + link(origin["report"], identity,
                                               fragment="#" + quote(attempt["report_anchor"], safe="")) + "</li>")
                parts.append("</ul>")
        else:
            status = "独立执行" if origin.get("kind") == "independent" else "来源未知"
            parts.append('<p>' + status + (' · ' + link(start, "阶段来源记录") if start and start.is_file() else '') + '</p>')
    for i, case in enumerate(cases, 1):
        fields = ("case_id", "branch_id", "node_id")
        reserved = stage == "explore-chrome" and case.get("attempt_progress") == "not_started"
        if not reserved:
            fields += ("attempt_ref",)
        identity = " / ".join(str(case[key]) for key in fields if case.get(key))
        if reserved:
            identity += " · 未启动 · 计划引用 " + str(case["attempt_ref"])
        binding = case.get("binding") or {}
        parts.append(f'<h3><a href="#case-{i}">{escape(identity)}</a></h3>')
        if case.get("stopped_before"):
            parts.append("<p>停止于 " + escape(case["stopped_before"]) + " 之前</p>")
        links = []
        for j, step in enumerate(case["steps"], 1):
            number = case.get("chronology", {}).get(j, {}).get("sequence")
            prefix = f"第 {number} 步 · " if number else ""
            name = escape(str(step.get("step_id") or step.get("action") or j))
            links.append(f'<a href="#case-{i}-step-{j}">{prefix}{name}</a>')
        if links:
            parts.append('<p>原步骤 · ' + '、'.join(links) + '</p>')
        if stage == "explore-chrome":
            run_folder = original_folder or stage_folder
            if run_folder:
                parts.append('<p>' + link(run_folder / "step-evidence.json", "本轮步骤证据") + '</p>')
        if binding:
            parts.append('<p>实际版本 <code>' + escape(binding["version"]) + '</code> · ' + link(binding["entry"], "执行时入口")
                         + ' · SHA-256 ' + escape(binding["sha256"]) + '</p>')
            for dep in binding["dependencies"]:
                parts.append('<p>项目依赖 ' + link(dep["entry"], dep["source"]) + ' · ' + escape(dep["sha256"]) + '</p>')
        else:
            parts.append('<p>' + ("未执行，无实际版本" if case.get("status") in {"not_executed","not-executed"} else "缺少执行时版本绑定") + '</p>')
        original = link(case.get("execution_source"), "执行原件")
        if stage == "midscene" and stage_folder and case.get("evidence_source") == case.get("execution_source"):
            original += ' · ' + link(stage_folder / "evidence-index.json", "证据索引", generated=True)
        elif stage != "explore-chrome" or case.get("evidence_source") != case.get("execution_source"):
            original += ' · ' + link(case.get("evidence_source"), "证据索引")
        parts.append('<p>' + original + '</p>')
    return "".join(parts) + "</footer>"
