"""Count each current attempt step once, without promoting legacy or referenced facts."""
from collections import Counter
from html import escape


CHANNELS = {"feedback": "网页反馈", "technical": "技术异常"}
STATES = {"clear": "已监测未发现", "detected": "已监测有异常", "partial": "部分监测", "missing": "未监测"}
SOURCES = {"standard": "标准步骤回执", "manual": "人工整理", "external": "外部整理",
           "conflict": "来源冲突", "historical": "历史原件，未核实自动覆盖"}


def kind(step):
    if step.get("reference_only") or step.get("status") == "referenced":
        return "reference"
    if step.get("status") in {"not_executed", "not-executed"}:
        return "unexecuted"
    if step.get("recorded") is False:
        return "unknown"
    if step.get("operation") == "read":
        return "read"
    return (step.get("monitoring") or {}).get("kind", "action")


def projection(step):
    data = step.get("monitoring")
    if data:
        return data
    # Old, unversioned materials cannot supply a verified new interval or an event count.
    missing = dict(status="missing", events=None, reason="无本版覆盖回执，历史覆盖未知")
    return dict(source="historical", feedback=missing, technical=missing)


def late_findings(step):
    """Only use attributed findings, never infer a source from a status or a shared step name."""
    if projection(step)["source"] != "standard":
        return []
    return [item for item in step.get("findings", []) if item.get("source") == "迟到自然响应"
            and item.get("source_step_id") == step.get("step_id") and item.get("observed_step_id")]


def coverage_facts(step):
    category = kind(step)
    if category not in ("read", "action"):
        yield "监测范围", {"reference": "只引用，未新执行", "unexecuted": "未执行", "unknown": "执行情况未知"}[category]
        return
    data = projection(step)
    yield "证据来源", SOURCES[data["source"]]
    if data.get("required"):
        yield "必验依据", data["basis"]
    for name, label in CHANNELS.items():
        item = data[name]
        events = "事件数未知" if item["events"] is None else f'事件 {item["events"]}'
        if name == "technical" and data["source"] == "standard":
            late = (step.get("technical") or {}).get("late_responses", [])
            attributed = late_findings(step)
            if (attributed or late) and item["events"] is not None:
                events = f'本步观察窗口 {item["events"]} 条'
                if late:
                    events += f' · 其中迟到响应 {len(late)} 条，按来源归属'
                if attributed:
                    positions = [" / ".join(filter(None, (f.get("observed_packet_id"), f["observed_step_id"])))
                                 for f in attributed]
                    events += " · 迟到响应记录在 " + "、".join(positions)
        yield label, " · ".join(filter(None, (STATES[item["status"]], events, item["reason"])))
    if data["source"] == "standard":
        yield from observation_windows(step, data)
    if data.get("verdict"):
        yield "覆盖判定", "必验证据不足" if data["verdict"] == "insufficient" else "辅助观察受限，保留附注"


def coverage_overview(cases):
    counts = Counter()
    totals = {name: Counter() for name in CHANNELS}
    links = []
    for i, case in enumerate(cases, 1):
        for j, step in enumerate(case["steps"], 1):
            category = kind(step)
            counts[category] += 1
            if category not in ("read", "action"):
                continue
            data = projection(step)
            gaps = []
            for name, label in CHANNELS.items():
                item = data[name]
                totals[name][item["status"]] += 1
                if item["status"] in {"partial", "missing"}:
                    gaps.append(label + " " + STATES[item["status"]] + " · " + item["reason"])
            if gaps:
                desc = " / ".join((case["case_id"], case["attempt_ref"], step["step_id"]))
                links.append(f'<li><a href="#case-{i}-step-{j}">{escape(desc)}</a> · {escape("；".join(gaps))}</li>')
    rows = [f'动作 {counts["action"]} · 纯读 {counts["read"]} · 未执行 {counts["unexecuted"]}'
            f' · 只引用 {counts["reference"]} · 执行情况未知 {counts["unknown"]}']
    for name, label in CHANNELS.items():
        rows.append(label + " · " + " · ".join(f"{text} {totals[name][key]}" for key, text in STATES.items()))
    return ("<section><h2>按实际步骤统计监测覆盖</h2>"
            "<p>事件数按实际观察时段统计。迟到事件在观察步骤计数，异常归到有证据的来源步骤，原断言保持不变。</p>"
            + "".join(f"<p>{row}</p>" for row in rows)
            + (f'<h3>监测覆盖缺口 · {len(links)} 步</h3><ul>{"".join(links)}</ul>' if links else "")
            + "</section>")


def observation_windows(step, data):
    """Document-local clocks remain separate from the host signal offsets."""
    signals = step.get("signals") or {}
    for index, frame in enumerate(signals.get("feedback", []), 1):
        span = frame["coverage"]
        start, end = span.get("started_ms"), span.get("ended_ms")
        origin = (frame.get("document") or {}).get("timeOrigin", "未记录")
        finish = "中断" if end is None else f"{end} ms"
        window = "未观察" if start is None else f"{start} ms 至 {finish}"
        yield "网页观察时段", f"框架 {index} · 文档 {origin} · {window}"
        for event in frame.get("baseline", []) + frame["events"]:
            stamp = f'{event["at_ms"]} ms' if "at_ms" in event else "动作前"
            kind = frame["channels"][event["channel"]]["kind"]
            value = event.get("text", "") if event["visible"] else "已消失"
            yield f'框架 {index} · {kind} · 节点 {event["node"]}', f'{stamp} · {value}'
    tech = signals.get("technical") or step.get("technical")
    if tech and data["technical"]["status"] != "missing":
        elapsed = tech.get("elapsed_ms")
        if elapsed is not None:
            yield "技术观察时段", f'监听起点 0 至 {elapsed:.1f} ms · 各信号按相对时间记录'
        if signals and not step.get("technical"):
            for signal in tech["signals"]:
                yield "技术信号", " · ".join(f"{key} {offset} ms" for key, offset in
                                             zip(signal["channels"], signal["offsets_ms"]))
    if signals.get("native"):
        dialog = signals["native"]
        yield "原生弹框", f'{dialog["type"]} · {dialog["at"]}'
