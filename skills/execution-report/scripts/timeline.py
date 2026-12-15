"""Bind the stage chronology to stable, attempt-local HTML anchors."""
from html import escape


def identity(row):
    return row["case_id"], row.get("branch_id", row["case_id"]), row["attempt_ref"]


def bind_timeline(batch, cases):
    """Use only the batch index. A linked trace's sequence is local to its call."""
    for case in cases:
        case.pop("chronology", None)
        case.pop("relation", None)
    if "timeline" not in batch:
        return
    try:
        lookup = {}
        for i, raw in enumerate(batch["cases"]):
            cases[i]["chronology"] = {}
            for j, step in enumerate(raw["steps"], 1):
                key = identity(raw), step["step_id"]
                if key in lookup:
                    raise ValueError("E_STAGE_TIMELINE")
                lookup[key] = i, j, step
        for n, event in enumerate(batch["timeline"], 1):
            i, j, step = lookup.pop((identity(event), event["step_id"]))
            if (type(event["sequence"]) is not int or event["sequence"] != n
                    or step.get("sequence", n) != n
                    or any(event[k] != step.get(k) for k in ("action_receipt_ref", "claim") if k in event)):
                raise ValueError("E_STAGE_TIMELINE")
            cases[i]["chronology"][j] = {k: event[k] for k in ("sequence", "started_at", "ended_at") if k in event}
        if lookup:
            raise ValueError("E_STAGE_TIMELINE")
        owners = {identity(c): c for c in cases}
        for i, trace in enumerate(batch.get("linked_calls", [])):
            caller = owners[identity(trace["caller"])]
            callee = owners[identity(trace["callee"])]
            for role, case in (("caller", caller), ("callee", callee)):
                if case.get("linked_call") != {"index": i, "role": role}:
                    raise ValueError("E_STAGE_LINKED_CALL")
            # The local return sequence may differ from the batch sequence after earlier cases.
            actual = [event for event in batch["timeline"]
                      if identity(event) in (identity(caller), identity(callee))]
            events = trace["timeline"]
            if len(events) != len(actual) or any(
                    event["sequence"] != j or identity(event) != identity(row) or event["step_id"] != row["step_id"]
                    for j, (event, row) in enumerate(zip(events, actual), 1)):
                raise ValueError("E_STAGE_LINKED_CALL")
            for key, owner in (("call", caller), ("returned", callee)):
                if key not in trace:
                    continue
                n = trace[key]["source_sequence"]
                if (type(n) is not int or not 0 < n <= len(events) or identity(events[n-1]) != identity(owner)
                        or key == "call" and events[n-1]["step_id"] != trace["source_step"]
                        or key == "returned" and n < len(events) and events[n]["step_id"] != trace["resume_step"]):
                    raise ValueError("E_STAGE_LINKED_CALL")
            caller["relation"] = trace
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("E_STAGE_TIMELINE") from exc


def relation_note(trace, anchors):
    def point(owner, step):
        target = anchors.get((identity(trace[owner]), step))
        label = escape(str(step))
        return f'<a href="#{target}">{label}</a>' if target else label

    def facts(boundary):
        actual = boundary.get("actual") or {}
        return " · ".join(escape(str(actual[k])) for k in ("object", "state") if actual.get(k))

    call, back = trace.get("call") or {}, trace.get("returned") or {}
    source = point("caller", trace["source_step"])
    resume = point("caller", trace["resume_step"])
    start, end = [escape(" / ".join(identity(trace[key]))) for key in ("caller", "callee")]
    detail = f'{start} · {source} → {end} · {facts(call)}'
    if not call.get("authorized"):
        detail += f' · 未进入关联用例，计划接续 {resume}'
    elif not back:
        detail += f' · 未记录返回，计划接续 {resume}'
    else:
        sequence = back["source_sequence"]
        event = trace["timeline"][sequence - 1]
        last = point("callee", event["step_id"])
        resumed = (identity(trace["caller"]), trace["resume_step"]) in anchors and back.get("authorized")
        action = "返回并接续" if resumed else "未接续，计划返回"
        detail += f' · {last} → {action} {resume} · {facts(back)}'
    for audit in trace.get("reconciliations", []):
        n = audit.get("after_sequence")
        if type(n) is not int or not 0 < n <= len(trace["timeline"]):
            continue
        event = trace["timeline"][n - 1]
        role = "caller" if identity(event) == identity(trace["caller"]) else "callee"
        origin = point(role, event["step_id"])
        actor = escape(str(audit.get("verification_actor") or "未核实"))
        outcome = "允许接续" if audit.get("can_continue") is True else "停止依赖动作，禁止重提"
        detail += f' · {origin} 中断后只读核对 · {actor} · {facts(audit) or "无法核实"} · {outcome}'
    return f'<p class="linked-call"><strong>关联调用</strong> · {detail}</p>'


def filters(cases, labels):
    owners = {}
    for i, case in enumerate(cases, 1):
        owner = case.get("case_id") or case["node_id"], case.get("branch_id")
        owners.setdefault(owner, []).append(f"case-{i}")
    options = ""
    for owner, refs in owners.items():
        if len(refs) > 1:
            name = escape(" / ".join(x for x in owner if x))
            options += f'<option value="{" ".join(refs)}">{name} · 全部尝试</option>'
    options += "".join(f'<option value="case-{i}">{name}</option>' for i, name in enumerate(labels, 1))
    return ('<label class="case-switch">筛选用例与尝试 <select id="case-filter">'
            '<option value="">全部用例</option>' + options + '</select></label>')


def render_timeline(cases, labels, bodies):
    rows, pending, anchors = [], [], {}
    for i, (case, label, body) in enumerate(zip(cases, labels, bodies), 1):
        for j, row in enumerate(body, 1):
            step = case["steps"][j-1]
            anchor = f"case-{i}-step-{j}"
            event = case["chronology"].get(j)
            if event:
                anchors[identity(case), step["step_id"]] = anchor
                n = event["sequence"]
                when = " → ".join(escape(str(event[k])) for k in ("started_at", "ended_at") if event.get(k))
                context = f'第 {n} 步 · {label}' + (f' · {when}' if when else "")
                attributes = f' data-sequence="{n}"'
            else:
                context, attributes = label, ""
            item = row.replace(f'<li id="{anchor}">', f'<li id="{anchor}" data-owner="case-{i}"{attributes}>'
                               f'<p class="sequence">{context}</p>', 1)
            if event:
                rows.append((n, item))
            else:
                pending.append(item)
    notes = "".join(relation_note(c["relation"], anchors) for c in cases if "relation" in c)
    tail = ('<h3>未执行、仅引用或缺少记录的计划项</h3><ol class="steps">' + "".join(pending) + '</ol>'
            if pending else "")
    return ('<section id="timeline"><h2>实际时间线</h2>' + filters(cases, labels) + notes + '<ol class="steps">'
            + "".join(row for _, row in sorted(rows)) + '</ol>' + tail + '</section>')
