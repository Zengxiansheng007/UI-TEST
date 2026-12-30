"""Replay only the original step's supplemental observations, never business actions."""
from math import isfinite
from .interactive_flow import require, present
from .interactive_projection import same, within


def phase_allowed(rule, step_id, chrome):
    if (not isinstance(rule, dict) or not all(present(rule.get(k)) for k in ("account", "recipient"))
            or rule.get("review_only") or rule.get("reopened")):
        return False
    answers = rule.get("decisions")
    selected = isinstance(answers, dict) and answers.get(step_id) == "approve"
    if answers is not None and not selected:
        return False
    phase = rule.get("phase")
    if phase == "p0":
        return True
    if type(rule.get("limit")) is not int or rule["limit"] <= 0:
        return False
    if phase == "p1-before":
        return present(rule.get("plan_ref"))
    return (phase == "p1-after" and present(rule.get("project_ref")) and
            (not chrome and not rule.get("new_target") or selected and present(rule.get("selection_ref"))))


def geometry(data, visible):
    return (isinstance(data, dict) and data.get("visible") is visible
            and all(type(data.get(k)) in (float, int) and isfinite(data[k])
                    for k in ("timeOrigin", "top", "left", "width", "height"))
            and data["width"] > 0 and data["height"] > 0)


def project_reads(row, step, scope, state, result):
    events = row["limited_reads"]
    require(isinstance(events, list) and len(events) == 1 and not step.get("autosave")
            and not step.get("display_order") and not step.get("credential_entry")
            and not any(c.get("wait") == "receipt" for c in step["result_checks"]), "LIMITED_READ")
    event = events[0]
    rid = event["result_id"]
    check = next((c for c in step["result_checks"] if c["id"] == rid), None)
    chrome = row["stage"] == "explore-chrome"
    rule = scope["limited_read"]
    require(check and check["wait"] == "direct" and check.get("kind", "business") == "business"
            and not check.get("require_change") and row["object_ref"] == event["object_ref"]
            and event["approval_ref"] == scope["approval_ref"]
            and event["actor"] == ("chrome-devtools-mcp" if chrome else "midscene"), "LIMITED_READ")
    start = within(row["started_at"], event["at"], row["ended_at"])
    outcome = event["outcome"]
    reason = {"outside": "必要读值移出视口，已有观察和自然反馈不足", "unsafe": "无法确认无副作用与披露范围",
              "permission": "当前授权或页面绑定未证实", "scope": "超出范围或未获准",
              "unprotected": "首次返回或瞬时现场未保护，无法追补", "limit": "次数不足或已核实"}
    require(outcome in ("denied", "attempted", "restored") and event["reason"] in reason, "LIMITED_READ")
    require(set(event) <= {"actor", "approval_ref", "at", "outcome", "reason", "object_ref", "result_id",
                           "observation_ref", "before", "after", "ordinal", "tool_ref", "ended_at"},
            "LIMITED_READ")
    proof = dict(event)
    if outcome != "denied":
        count = state.get("limited_read_count", 0) + 1
        require(phase_allowed(rule, row["step_id"], chrome) and type(rule["limit"]) is int and count <= rule["limit"]
                and type(event["ordinal"]) is int and event["ordinal"] == count and geometry(event["before"], False)
                and event["reason"] == "outside" and present(event["observation_ref"]), "LIMITED_READ")
        state["limited_read_count"] = count
    else:
        require("ordinal" not in event and "before" not in event and "tool_ref" not in event
                and event["reason"] != "outside", "LIMITED_READ")
    if row.get("stop") and not row["actions"]:
        # Keep the actual guard result when permission forbids even a stop image.
        result["guard_before"] = dict(authorized=outcome != "denied", step_id=row["step_id"], result_id=rid,
                                      approval_ref=scope["approval_ref"], reason=reason[event["reason"]],
                                      checked_at=start)
    actual, source, impact = "未取得", "无新原生读值", "保留缺项"
    if outcome == "restored":
        end = within(start, event["ended_at"], row["ended_at"])
        require(geometry(event["after"], True) and event["before"]["timeOrigin"] == event["after"]["timeOrigin"]
                and (present(event.get("tool_ref")) if chrome else "tool_ref" not in event), "LIMITED_READ")
        native = row.get("native_readback", {})
        reading = next((r for r in native.get("results", []) if r["result_id"] == rid), None)
        if reading and reading["status"] in ("passed", "mismatch"):
            observed = next((c for c in row["checks"] if c["phase"] == "after" and c["id"] == rid), None)
            require(observed and native.get("object_id") == row["object_ref"]
                    and same(observed["actual"], reading["actual"]) and reading["actual"] is not None
                    and observed["passed"] is (reading["status"] == "passed"), "LIMITED_READ")
            within(end, observed["at"], row["ended_at"])
            ref = reading["evidence"]
            source = ref["file"] + "#" + ref["pointer"]
            actual = str(reading["actual"])
            impact = "符合" if observed["passed"] else "不符"
            proof.update(actual=reading["actual"], evidence=ref, observed_at=observed["at"])
    else:
        require(row.get("stop") and "native_readback" not in row and "after" not in event
                and "ended_at" not in event, "LIMITED_READ")
    proof.update(impact=impact)
    if isinstance(rule, dict):
        proof.update({k: rule[k] for k in ("phase", "plan_ref", "selection_ref", "project_ref") if k in rule})
    result["limited_reads"] = [proof]
    return (f"临场只读 · 缺项 {check['area']}/{check['target']} · {reason[event['reason']]} · "
            f"许可 {scope['approval_ref']} · 对象 {row['object_ref']} · {start} · "
            f"{event['actor']} {event.get('tool_ref', '')} · 原观察 {event.get('observation_ref', '未取得')} · "
            f"所见 {actual} · 来源 {source} · {impact}")
