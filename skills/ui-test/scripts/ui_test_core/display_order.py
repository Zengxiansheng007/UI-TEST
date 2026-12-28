"""Opt-in comparisons of returned list values, independent of dispatch and receipt checks."""
from datetime import datetime, timedelta, timezone
import re


def text(value):
    return isinstance(value, str) and bool(value.strip())


def require(ok):
    if not ok:
        raise ValueError("E_INTERACTIVE_ORDER_FACTS")


def _heading_checks(step, heading):
    ids = step.get("checks")
    items = step.get("result_checks")
    if items is None:
        return ids == [heading]
    if not isinstance(items, list) or not all(isinstance(c, dict) and text(c.get("id")) for c in items):
        return False
    # The adapter validates the frozen packet. Auxiliary fields cannot provide a heading.
    return (ids == [c["id"] for c in items] and len(set(ids)) == len(ids)
            and (len(ids) == 1 or bool(step.get("case_binding")))
            and heading in ids
            and all(c.get("kind", "business") == ("business" if c["id"] == heading else "technical")
                    for c in items))


def allowed(step, scope):
    """A frozen, non-login POC read with a single, mandatory text heading."""
    p = step["display_order"]
    if not (scope.get("poc") and not step["actions"] and not step.get("credential_entry")
            and isinstance(p, dict) and set(p) - {"local_clock", "visible_order"} == {
                "heading", "columns", "edit", "match", "page", "size", "filters",
                "offset_minutes", "tolerance_ms", "check_notice"}):
        return False
    labels, match, filters = p["columns"], p["match"], p["filters"]
    if "visible_order" in p:
        rule = p["visible_order"]
        if not (step.get("operation") == "read" and step.get("result_checks") and p["page"] == 1
                and isinstance(rule, dict) and type(rule.get("individual")) is bool
                and set(rule) <= {"individual", "peer", "original_title"}
                and ("peer" not in rule or text(rule["peer"]))
                and ("original_title" not in rule or p["edit"] and text(rule["original_title"]))):
            return False
    if "local_clock" in p:
        local = p["local_clock"]
        if not (not p["edit"] and p["check_notice"] and isinstance(labels, list)
                and isinstance(local, dict) and set(local) == {"queries", "fields"}
                and type(local["queries"]) is int and local["queries"] > 0
                and isinstance(local["fields"], dict) and {"type", "source"} <= local["fields"].keys()
                and all(text(k) and k not in ("title", "published") and type(i) is int and 2 <= i < len(labels)
                        for k, i in local["fields"].items())
                and len(set(local["fields"].values())) == len(local["fields"])):
            return False
    return (text(p["heading"]) and _heading_checks(step, p["heading"])
            and [p["heading"]] == step.get("required_for_next")
            and type(p["edit"]) is bool and type(p["check_notice"]) is bool
            and isinstance(labels, list) and len(labels) >= 2 and all(map(text, labels))
            and len(set(labels)) == len(labels) and isinstance(match, list)
            and all(type(i) is int and 2 <= i < len(labels) for i in match)
            and len(set(match)) == len(match)
            and type(p["page"]) is int and p["page"] > 0
            and type(p["size"]) is int and p["size"] >= 3
            and type(p["offset_minutes"]) is int and abs(p["offset_minutes"]) < 1440
            and type(p["tolerance_ms"]) is int and p["tolerance_ms"] >= 0
            and isinstance(filters, dict) and all(text(k) and isinstance(v, list) and v
                and all(isinstance(s, str) for s in v) for k, v in filters.items()))


def clock(stamp, offset):
    if not text(stamp):
        return None
    stamp = " ".join(stamp.split()).replace("/", "-")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}(:[0-9]{2})?", stamp):
        return None
    try:
        when = datetime.fromisoformat(stamp).replace(tzinfo=timezone(timedelta(minutes=offset)))
        return round(when.timestamp() * 1000)
    except (OverflowError, ValueError, OSError):
        return None


def relative(before, after, p, subject, prior):
    if not before or not after or max(len(before), len(after)) > p["size"]:
        return None
    if any(not text(r[0]) or clock(r[1], p["offset_minutes"]) is None
           or any(not text(r[i]) for i in p["match"]) for r in before + after):
        return None
    if len(set(before)) != len(before) or len(set(after)) != len(after):
        return None
    if p["edit"]:
        hits = [r for r in before if r[:2] == (subject, prior)
                and all(r[i] == after[0][i] for i in p["match"])]
        if len(hits) != 1:
            return None
        before = [r for r in before if r != hits[0]]
    peers = after[1:]
    if after[0] in before or min(len(peers), len(before)) < 2:
        return None
    positions = {r: i for i, r in enumerate(before)}
    matched = [positions[r] for r in peers if r in positions]
    if matched != sorted(matched):
        return False
    return True if peers == before[:p["size"]-1] else None


def filter_state(p, values):
    require(isinstance(values, dict) and values.keys() <= p["filters"].keys())
    states = []
    for key, choices in p["filters"].items():
        value = values.get(key)
        parts = value if isinstance(value, list) else [value]
        require(all(v is None or isinstance(v, str) for v in parts))
        states.append(all(v in choices for v in parts) if parts and None not in parts else None)
    return False if False in states else None if None in states else True


def visible_positions(before, after, p, facts, detail, subject, expected, edited_id=None):
    """Compare complete cells and stable identities without using either list as a write selector."""
    from collections import defaultdict
    rule = p["visible_order"]
    baseline = facts.get("baseline", {})
    require(isinstance(baseline, dict) and set(baseline) <= {"page", "size", "filters"})
    detail.update(groups=[], differences=[], limitation="")
    if ("before" not in facts or len(before) > p["size"]
            or any(type(baseline.get(k)) is not int or baseline[k] != p[k] for k in ("page", "size"))
            or filter_state(p, baseline.get("filters", {})) is not True):
        detail["limitation"] = "缺少有效的操作前默认首页"
        return None
    if facts.get("interference") is not False:
        detail["limitation"] = "无法排除同期变动对行序的干扰"
        return None

    def identified(rows, name):
        ids = facts.get(name, [None] * len(rows))
        require(isinstance(ids, list) and len(ids) == len(rows) and all(i is None or text(i) for i in ids))
        known = [i for i in ids if i is not None]
        require(len(set(known)) == len(known))
        return list(zip(rows, ids))

    peers = identified(before, "before_ids")
    actual = identified(after, "after_ids")
    prior = rule.get("original_title", subject)
    top = None
    if p["edit"]:
        hits = [index for index, (cells, _) in enumerate(peers)
                if cells[0] == prior and cells[1] == facts.get("original_time")]
        # The prior edit receipt outranks a coincidentally similar promoted row.
        # A unique renamed row also identifies its own visible move, never a write target.
        identity = edited_id
        if len(hits) > 1 and not identity and text(expected) and expected != prior:
            renamed = [key for cells, key in actual if cells[0] == expected]
            if len(renamed) == 1:
                identity = renamed[0]
        if identity and any(peers[i][1] is not None for i in hits):
            hits = [i for i in hits if peers[i][1] == identity]
        if len(hits) != 1:
            detail["limitation"] = "无法唯一确定基准中的原行"
            return None
        top = peers.pop(hits[0])
        detail["removed_position"] = hits[0] + 1
    if not text(expected) or any(cells[0] == expected for cells, _ in peers):
        detail["limitation"] = "无法唯一确定置顶对象"
        return None
    if "peer" in rule and sum(cells[0] == rule["peer"] for cells, _ in peers) != 1:
        detail["limitation"] = "基准中的对照对象缺失或不唯一"
        return None

    # A full page loses only its final position on insertion. Never collapse duplicates.
    visible = peers[:p["size"] - 1]
    if len(peers) > len(visible):
        detail["off_page"] = len(before)
    groups = defaultdict(list)
    unknown = []
    for pos, (cells, identity) in enumerate(visible, 2):
        if identity is None and None not in cells:
            groups[cells].append(pos)
    for cells, indices in groups.items():
        # If only one copy remains on the page, we still cannot tell which copy left.
        if len(indices) > 1 or (cells, None) in peers[len(visible):]:
            detail["groups"].append(dict(positions=indices, count=len(indices)))
    if detail["groups"]:
        detail["limitation"] = "同显背景行仅核对可见内容、位置与次数，组内个体先后不可辨"
        if rule["individual"]:
            unknown.extend(i for g in detail["groups"] for i in g["positions"])
    differences = detail["differences"]
    for pos in range(1, max(len(actual), len(visible) + 1) + 1):
        if pos > len(actual) or pos > len(visible) + 1:
            differences.append(pos)
            continue
        seen, identifier = actual[pos - 1]
        incomplete = None in seen
        if pos == 1:
            expected_cells = [(expected, seen[0])]
            if top:
                expected_cells.extend((top[0][i], seen[i]) for i in [1, *p["match"]])
                expected_cells.append((top[1], identifier))
                if edited_id and identifier:
                    expected_cells.append((edited_id, identifier))
            elif identifier is not None and any(i == identifier for _, i in peers):
                differences.append(pos)
                continue
        else:
            original, stable = visible[pos - 2]
            incomplete |= None in original
            expected_cells = list(zip(original, seen))
            expected_cells.append((stable, identifier))
        if any(a is not None and b is not None and a != b for a, b in expected_cells):
            differences.append(pos)
        elif incomplete or any((a is None) != (b is None) for a, b in expected_cells):
            unknown.append(pos)
    if unknown:
        detail["unresolved"] = sorted(set(unknown))
    return False if differences else None if unknown else True


def compare(row, p, facts, *, detail=None, edited_id=None):
    checks = dict.fromkeys(["相对行序", "筛选条件", "页码和条数", "时间"])
    if p["check_notice"]:
        checks["提示"] = None
    if facts is None:
        return checks
    extra = {"baseline", "capture", "interference", "before_ids", "after_ids"} if "visible_order" in p else set()
    require(isinstance(facts, dict) and set(facts) - extra <= {
        "before", "after", "page", "size", "filters", "original_time", "server", "notice"})

    def rows(name):
        data = facts.get(name, [])
        require(isinstance(data, list) and all(isinstance(r, list) and len(r) == len(p["columns"])
                and all(v is None or isinstance(v, str) for v in r) for r in data))
        return [tuple(r) for r in data]

    before, after = rows("before"), rows("after")
    if "visible_order" in p:
        require(type(facts.get("interference", False)) is bool)
        if facts.get("capture") != "first-return" or "after" not in facts:
            if detail is not None:
                detail["limitation"] = "未记录查询、刷新或重置前的首次返回"
            return checks
    heading = next((c for c in row.get("checks", []) if c["phase"] == "after" and c["id"] == p["heading"]), None)
    if not heading or not text(heading.get("actual")):
        return checks
    require(heading["private"] is False)
    if "visible_order" in p and heading["kind"] != "native":
        return checks
    if heading["kind"] == "native":
        native = row.get("native_readback") or {}
        actor = {"midscene": "midscene", "explore-chrome": "codex"}.get(row.get("stage"))
        require(actor and heading.get("actor") == actor == native.get("verification_actor"))
        matches = [r for r in native.get("results", []) if r.get("result_id") == p["heading"]]
        require(len(matches) == 1 and matches[0].get("actual") == heading["actual"])
    else:
        require(heading["kind"] == "text" and "native_readback" not in row)
    prior, server, notice = (facts.get(k) for k in ("original_time", "server", "notice"))
    require((prior is None or isinstance(prior, str)) and (server is None or type(server) is int)
            and (notice is None or type(notice) is bool))
    if after and text(after[0][0]):
        require(heading["actual"] == after[0][0])
        if "visible_order" not in p:
            checks["相对行序"] = relative(before, after, p, row["object_ref"], prior)
        current = clock(after[0][1], p["offset_minutes"])
        if current is not None:
            if p["edit"]:
                if clock(prior, p["offset_minutes"]) is not None:
                    checks["时间"] = prior == after[0][1]
            elif server is not None and server > 0:
                checks["时间"] = abs(current - server) <= p["tolerance_ms"]
    if p["check_notice"]:
        checks["提示"] = notice
    page, size = facts.get("page"), facts.get("size")
    require(all(v is None or type(v) is int for v in (page, size)))
    if page is not None and size is not None:
        checks["页码和条数"] = page == p["page"] and size == p["size"]
    checks["筛选条件"] = filter_state(p, facts.get("filters", {}))
    if "visible_order" in p and after and text(after[0][0]):
        if checks["页码和条数"] and checks["筛选条件"]:
            checks["相对行序"] = visible_positions(
                before, after, p, facts, detail if detail is not None else {},
                row["object_ref"], heading.get("expected"), edited_id)
        elif detail is not None:
            detail["limitation"] = "首次列表未确认处于默认筛选和首页"
    return checks


def display_values(policy, facts):
    """Only original values, also used for the blind reader."""
    def value(v):
        if isinstance(v, list):
            return "、".join(value(part) for part in v) or "空列表"
        return "未记录" if v is None else "空值" if v == "" else str(v)

    if facts is None:
        return "列表原值未记录"
    filters = facts.get("filters", {})
    lines = [f"列表对照　页码 {value(facts.get('page'))}　每页 {value(facts.get('size'))} 条",
             "筛选　" + "　".join(k + " " + value(filters.get(k)) for k in policy["filters"]),
             "原时间 " + value(facts.get("original_time")) + "　服务时钟（毫秒） " + value(facts.get("server"))
             + "　提示 " + value(facts.get("notice")), "序号 ｜ " + " ｜ ".join(policy["columns"])]
    for label, name in (("基准", "before"), ("首次返回", "after")):
        for i, r in enumerate(facts.get(name, []), 1):
            lines.append(f"{label} {i} ｜ " + " ｜ ".join(map(value, r)))
    return "\n".join(lines)


def local_timing(row, policy, facts, pending):
    """Compare only the first read of a reconciled creation with its own final query rows."""
    if not pending or pending["target"]["effect"] != "create" or facts.get("notice") is not True:
        return
    source, observed = pending["source"], pending.get("clock")
    request = source["write"]["pending_readback"]
    ids, title = request["steps"], request["title"]
    local, queries = policy["local_clock"], pending.get("queries") or []
    if (not observed or not source.get("reconciliation") or len(ids) < 2 or row["step_id"] != ids[0]
            or len(queries) != local["queries"] or not facts.get("after")
            or not any(c["phase"] == "after" and c["id"] == policy["heading"] and c["passed"]
                       and c["actual"] == c["expected"] == title for c in row["checks"])):
        return
    top = facts["after"][0]
    current = clock(top[1], policy["offset_minutes"])
    if current is None or top[0] != title or observed["identity"] != top[1]:
        return
    # A single lookup step may contain multiple searches. With separate steps,
    # the readback must cover each declared search in order, without substitutions.
    sequence = ids[1:] if len(ids) > 2 else [ids[-1]] * local["queries"]
    declared = request.get("expected", {}).get("query_steps")
    if (len(set(ids)) != len(ids) or [q["step_id"] for q in queries] != sequence
            or (len(ids) > 2 or declared is not None) and declared != sequence):
        return
    fields = dict(title=0, published=1, **local["fields"])
    for q in queries:
        if (q["title"] != title or len(q["rows"]) != 1 or q.get("complete") is not True
                or q.get("ids") != [source["reconciliation"]["object_id"]]
                or any(not text(top[i]) or q["rows"][0].get(k) != top[i] for k, i in fields.items())):
            return
    submit, returned = observed["submit_ms"], observed["return_ms"]
    return dict(submit_ms=submit, return_ms=returned, deltas_ms=[abs(current-submit), abs(current-returned)],
                source_step=source["step_id"], readback_step=ids[-1])


def project_order(row, step, result, pending=None):
    if "display_order" not in step:
        require("display_order" not in row)
        return
    # A guard can stop after the host read and before committing the ordinary check.
    policy, facts = step["display_order"], row.get("display_order")
    if row["stop"] and not ("visible_order" in policy and row["stop"] == "E_INTERACTIVE_DEPENDENCY"
                            and row.get("native_readback") and facts):
        return
    page = result.get("page_result")
    has_page = isinstance(page, dict) and text(page.get("actual"))
    # Native projection keeps its own original results. Do not invent a Playwright page_result.
    native = row.get("native_readback")
    has_native = (isinstance(native, dict) and result.get("verification_actor") in ("midscene", "codex")
                  and result["verification_actor"] == native.get("verification_actor")
                  and result.get("results") == native.get("results") and bool(native.get("results")))
    observed = has_native if native is not None or "visible_order" in policy else has_page
    detail = {}
    edited_id = None
    if policy.get("edit") and (pending or {}).get("target", {}).get("effect") == "edit":
        request = pending["source"]["write"]["pending_readback"]
        if request["steps"][0] == row["step_id"] and text(request.get("object_id")):
            edited_id = request["object_id"]
    checks = compare(row, policy, facts if observed else None, detail=detail, edited_id=edited_id)
    timing = None
    if (observed and policy.get("local_clock") and facts and facts.get("server") is None
            and ("visible_order" not in policy or facts.get("capture") == "first-return")):
        timing = local_timing(row, policy, facts, pending)
        if timing:
            checks["时间"] = max(timing["deltas_ms"]) <= policy["tolerance_ms"]
    failed = [k for k, v in checks.items() if v is False]
    unknown = [k for k, v in checks.items() if v is None]
    status = "failed" if failed else "blocked" if unknown else "passed"
    result["order_comparison"] = dict(status=status, assertions=checks, observed=facts, heading=policy["heading"])
    if "visible_order" in policy:
        detail.update(columns=policy["columns"])
        result["order_comparison"]["visible"] = detail
    if timing:
        result["order_comparison"]["local_clock"] = timing
    if has_page:
        page["actual"] += "\n" + display_values(policy, facts)
        if timing:
            page["actual"] += f'\n本机时钟（毫秒）　本机提交 {timing["submit_ms"]}　首次返回 {timing["return_ms"]}'
    labels = (["失败 " + "、".join(failed)] if failed else []) + (
        ["证据不足 " + "、".join(unknown)] if unknown else [])
    result["decision_reason"] = result.get("decision_reason", "") + " · 列表业务断言 " + ("；".join(labels) or "通过")
    if result["status"] == "passed":
        result["status"] = status
    if has_page and page.get("status") == "passed":
        page["status"] = status
