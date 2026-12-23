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
            and isinstance(p, dict) and set(p) - {"local_clock"} == {
                "heading", "columns", "edit", "match", "page", "size", "filters",
                "offset_minutes", "tolerance_ms", "check_notice"}):
        return False
    labels, match, filters = p["columns"], p["match"], p["filters"]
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


def compare(row, p, facts):
    checks = dict.fromkeys(["相对行序", "筛选条件", "页码和条数", "时间"])
    if p["check_notice"]:
        checks["提示"] = None
    if facts is None:
        return checks
    require(isinstance(facts, dict) and set(facts) <= {
        "before", "after", "page", "size", "filters", "original_time", "server", "notice"})

    def rows(name):
        data = facts.get(name, [])
        require(isinstance(data, list) and all(isinstance(r, list) and len(r) == len(p["columns"])
                and all(v is None or isinstance(v, str) for v in r) for r in data))
        return [tuple(r) for r in data]

    before, after = rows("before"), rows("after")
    heading = next((c for c in row.get("checks", []) if c["phase"] == "after" and c["id"] == p["heading"]), None)
    if not heading or not text(heading.get("actual")):
        return checks
    require(heading["private"] is False)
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
    filters = facts.get("filters", {})
    require(isinstance(filters, dict) and filters.keys() <= p["filters"].keys())
    states = []
    for key, choices in p["filters"].items():
        value = filters.get(key)
        values = value if isinstance(value, list) else [value]
        require(all(v is None or isinstance(v, str) for v in values))
        states.append(all(v in choices for v in values) if values and None not in values else None)
    checks["筛选条件"] = False if False in states else None if None in states else True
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
    fields = dict(title=0, published=1, **local["fields"])
    for q in queries:
        if (q["step_id"] != ids[-1] or q["title"] != title or len(q["rows"]) != 1 or q.get("complete") is not True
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
    if row["stop"]:
        return
    policy, facts = step["display_order"], row.get("display_order")
    page = result.get("page_result")
    has_page = isinstance(page, dict) and text(page.get("actual"))
    # Native projection keeps its own original results. Do not invent a Playwright page_result.
    native = row.get("native_readback")
    has_native = (isinstance(native, dict) and result.get("verification_actor") in ("midscene", "codex")
                  and result["verification_actor"] == native.get("verification_actor")
                  and result.get("results") == native.get("results") and bool(native.get("results")))
    observed = has_native if native is not None else has_page
    checks = compare(row, policy, facts if observed else None)
    timing = None
    if observed and policy.get("local_clock") and facts and facts.get("server") is None:
        timing = local_timing(row, policy, facts, pending)
        if timing:
            checks["时间"] = max(timing["deltas_ms"]) <= policy["tolerance_ms"]
    failed = [k for k, v in checks.items() if v is False]
    unknown = [k for k, v in checks.items() if v is None]
    status = "failed" if failed else "blocked" if unknown else "passed"
    result["order_comparison"] = dict(status=status, assertions=checks, observed=facts, heading=policy["heading"])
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
