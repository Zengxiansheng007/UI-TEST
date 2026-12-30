"""Display recorded judgments separately from monitoring and later human decisions."""
from collections import Counter
from html import escape

from .coverage_view import kind, projection


def source_label(step):
    source = projection(step)["source"]
    return {"manual": "事后整理（人工）", "external": "事后整理（外部）", "conflict": "来源冲突，待查证",
            "historical": "历史原件，来源待查证", "standard": "标准自动监测"}[source]


def acceptance(stage, cases, review):
    totals, origins, issues = Counter(), Counter(), {}
    progress, passed, unknown = {}, set(), set()
    for i, case in enumerate(cases, 1):
        owner = (case.get("case_id") or case["node_id"], case.get("branch_id"))
        if "progress" in case:
            progress[owner] = case["progress"]
            if case.get("final_passed"):
                passed.add(owner)
        for j, step in enumerate(case["steps"], 1):
            if step.get("recorded") is False or step.get("reference_only"):
                continue
            status = step.get("status") or "unknown"
            totals[status] += 1
            if stage != "playwright" and kind(step) in ("read", "action"):
                origins[source_label(step)] += 1
            problems = []
            if status in ("unknown", "error", "blocked", "failed"):
                problems.append({"unknown": "结果未知", "error": "错误", "blocked": "受阻", "failed": "失败"}[status])
            if step.get("write_state") or step.get("write_result"):
                from ui_test_core.suite import selected_suite
                if selected_suite().load_package("review").write_outcome_unknown(step):
                    unknown.add(owner)
                    problems.append("写入未知")
            findings = step.get("findings", [])
            if not review:
                if any(f["status"] == "pending" for f in findings):
                    problems.append("待确认")
                if any(f["status"] == "insufficient" for f in findings):
                    problems.append("证据不足")
            if problems:
                label = " / ".join(escape(str(x)) for x in (*owner, case.get("attempt_ref") or case.get("run_id"),
                                                            step.get("step_id") or j) if x)
                issues.setdefault("、".join(problems), []).append(f'<a href="#case-{i}-step-{j}">{label}</a>')

    parts = ['<section id="acceptance"><header><h2>验收概览</h2>'
             '<strong id="validation-status">业务判定待校验 · 报告格式待校验</strong></header>']
    if any("待查证" in source or "事后整理" in source for source in origins):
        parts.append('<p class="evidence-limit">保留原件判定。待查证或事后整理的记录不证明标准自动监测覆盖。</p>')
    if progress and not all("assessment" in c for c in cases):
        states = Counter(progress.values())
        parts.append(f'<p>执行完整 {states["complete"]} · 中断 {states["interrupted"]} · 未启动 {states["not_started"]}'
                     f' · 最终通过 {len(passed)} · 写入未知 {len(unknown)} 条用例</p>')
    if stage != "playwright":
        from .four_results import assessment_summary
        if counts := assessment_summary(cases):
            parts.append(f'<p>执行完成 {counts["completed"]}/{counts["total"]} · 中断 {counts["interrupted"]} · '
                         f'未启动 {counts["not_started"]} · 写入未知 {counts["unknown_writes"]} 条用例</p>')
            parts.append(f'<p>v1.3 业务结果 · 通过 {counts["passed"]} · 失败 {counts["failed"]} · '
                         f'未判定 {counts["undetermined"]} · 未启动 {counts["not_started"]} · '
                         f'辅助图待补 {counts["missing_auxiliary_images"]} 张 · 业务缺口 {counts["business_gaps"]} 项 · 指定技术检查未满足 {counts["technical_gaps"]} 项</p>')
    if stage == "playwright":
        parts.append(f'<p>正式结果依本次 RunResult V5 · 已封存 {sum(bool(c.get("run_result")) for c in cases)} 次尝试</p>')
    if totals:
        passed_label = "执行回执成功" if any("assessment" in c for c in cases) else "符合预期"
        labels = {"passed": passed_label, "failed": "失败", "blocked": "受阻", "unknown": "结果未知",
                  "error": "错误", "skipped": "跳过", "not_executed": "未执行", "not-executed": "未执行"}
        parts.append('<p>步骤原判 · ' + " · ".join(f'{escape(labels.get(k, k))} {v}' for k, v in totals.items()) + "</p>")
    if origins:
        parts.append("<p>监测来源 · " + " · ".join(f"{k} {v} 步" for k, v in origins.items()) + "</p>")
    if not review and stage != "playwright":
        pending = sum(f.get("status") == "pending" for c in cases for s in c["steps"] for f in s.get("findings", []))
        if pending:
            parts.append(f'<p>原记录待确认 {pending} 次 · 未提供原异常答复</p>')
    if review:
        summary = review["summary"]
        parts.append(f'<p><a href="#anomaly-review">待确认 {summary["pending_occurrences"]} 次</a>'
                     f' · 原异常答复 {len(review["history"])} 次</p>')
    parts.extend(f'<p>{label} · {"、".join(refs)}</p>' for label, refs in issues.items())
    return "".join(parts) + "</section>"
