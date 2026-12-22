"""Classify scoped Chrome feedback from the original plan, never an executor verdict."""
import math
import re
from uuid import NAMESPACE_URL, uuid5

DEFAULTS = [
    dict(kind="toast", selector=".toast", severity="unknown"),
    dict(kind="message", selector='.message,[role="alert"]', severity="unknown"),
    dict(kind="notification", selector='.notification,[role="status"]', severity="unknown"),
    dict(kind="modal", selector='dialog,[role="dialog"],[role="alertdialog"]', severity="unknown"),
]


def require(valid):
    if not valid:
        raise ValueError("E_CHROME_FEEDBACK")


def code(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value)


def validate_spec(spec):
    require(isinstance(spec, dict) and not set(spec) - {"channels", "expectation", "source"}
            and spec.get("expectation", "observe") in ("observe", "no-error")
            and ("source" not in spec or code(spec["source"])))
    channels = spec.get("channels", DEFAULTS)
    require(isinstance(channels, list) and channels)
    for ch in channels:
        require(isinstance(ch, dict) and set(ch) == {"selector", "kind", "severity"}
                and ch["kind"] in ("toast", "message", "notification", "modal")
                and ch["severity"] in ("error", "info", "unknown")
                and isinstance(ch["selector"], str) and ch["selector"].strip())
    require(len({ch["selector"] for ch in channels}) == len(channels))


def stamp(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def verify_events(data, *, original_business=False):
    """Replay the node transitions to reject invented disappearances or duplicate notices."""
    channels = data["channels"]
    state = {}
    previous = data["coverage"]["started_ms"]
    end = data["coverage"]["ended_ms"]
    for group in ("baseline", "events"):
        require(isinstance(data[group], list))
        keys = {"node", "channel", "text", "visible", "source"}
        if group == "events":
            keys |= {"at_ms", "change"}
        for item in data[group]:
            require(isinstance(item, dict) and set(item) == keys
                    and type(item["channel"]) is int and 0 <= item["channel"] < len(channels)
                    and type(item["node"]) is int and item["node"] > 0
                    and isinstance(item["text"], str) and (original_business or len(item["text"]) <= 512)
                    and (item["source"] is None or code(item["source"]))
                    and type(item["visible"]) is bool
                    and (item["visible"] or not item["text"] and not item["source"]))
            node = item["node"]
            old = state.get(node)
            if group == "baseline":
                require(old is None)
            else:
                at = item["at_ms"]
                require(stamp(at) and previous is not None and previous <= at and (end is None or at <= end))
                previous = at
                change = item["change"]
                if change in ("removed", "unmatched"):
                    require(old and not item["visible"] and old["channel"] == item["channel"])
                    del state[node]
                    continue
                if not old:
                    require(change == "added")
                elif old["visible"] != item["visible"]:
                    require(change == ("shown" if item["visible"] else "hidden"))
                else:
                    require(change == "changed" and any(item[k] != old[k] for k in ("channel", "source", "text")))
            state[node] = item
    return state


LIMITS = {
    "canvas": "画布像素未覆盖",
    "frame": "未绑定的子框架内容未覆盖",
    "cross-origin-frame": "跨域框架或不可读框架内容未覆盖",
    "dynamic-frame": "动态框架需重新绑定",
    "detached-frame": "框架已移除或重挂，原观察不能延续",
    "document": "换文档或导航后需要重核绑定",
    "popup": "新页面未绑定，未覆盖其内容",
}


def verify_scope(plan, row, binding, data):
    spec = plan.get("feedback", {})
    validate_spec(spec)
    required = {"step_id", "binding", "frame", "document", "channels", "coverage", "baseline", "events", "actions"}
    require(isinstance(data, dict) and required <= set(data) <= required | {"image_ms", "image_end_ms", "status_target", "alert_target"}
            and data["step_id"] == plan["step_id"] and data["binding"] == binding and binding
            and data["channels"] == spec.get("channels", DEFAULTS))
    readback = row.get("readback") or {}
    document = (readback.get("document") or {}).get("before", {k: binding[k] for k in ("url", "timeOrigin")})
    frame = readback.get("frame") or (row.get("locator") or {}).get("frame")
    require(data["document"] == document and data["frame"] == frame)
    cov = data["coverage"]
    require(isinstance(cov, dict) and {"started_ms", "ended_ms"} <= set(cov)
            and not set(cov) - {"started_ms", "ended_ms", "gap", "termination", "limits"}
            and cov.get("termination") in ("cancelled", "complete", "timeout"))
    limits = cov.get("limits", [])
    require(isinstance(limits, list) and all(isinstance(k, str) and k in LIMITS for k in limits)
            and len(set(limits)) == len(limits))
    start, end = cov["started_ms"], cov["ended_ms"]
    gap = cov.get("gap")
    require("gap" not in cov or isinstance(gap, str) and gap.strip())
    require((stamp(start) or gap and start is None) and
            (stamp(start) and stamp(end) and start <= end or gap and end is None))
    expected = ([c["tool"] for c in row["subactions"] if c.get("claim")] if "subactions" in row
                else [row.get("action_tool") or "take_snapshot"])
    actions = data["actions"]
    require(isinstance(actions, list) and len(actions) <= len(expected) and (gap or len(actions) == len(expected)))
    last = start
    for action, tool in zip(actions, expected):
        require(isinstance(action, dict) and set(action) == {"tool", "at_ms"} and action["tool"] == tool
                and stamp(action["at_ms"]) and last is not None and last <= action["at_ms"]
                and (end is None or action["at_ms"] <= end))
        last = action["at_ms"]
    if "image_ms" in data:
        require(plan.get("capture_viewport") and stamp(data["image_ms"]) and last is not None
                and data["image_ms"] >= last and (end is None or data["image_ms"] <= end))
    if "image_end_ms" in data:
        require("image_ms" in data and stamp(data["image_end_ms"]) and data["image_end_ms"] >= data["image_ms"]
                and (end is None or data["image_end_ms"] <= end))
    # New test-data runs have an original-page request on the same sealed row.
    # Do not reinterpret a historical summary as an original.
    original = any(image.get("poc") and image.get("request_id") and image["step_id"] == plan["step_id"]
                   for image in row.get("pages", row.get("images", [])))
    state = verify_events(data, original_business=original)
    require(not ("status_target" in data and "alert_target" in data))
    target = data.get("status_target", data.get("alert_target"))
    if target is not None:
        require(isinstance(target, dict) and set(target) == {"node", "selector"}
                and type(target["node"]) is int and state.get(target["node"], {}).get("visible")
                and target["selector"] == plan["verify"].get("visible", {}).get("selector"))
        return state[target["node"]]


def findings_pass(step):
    return step["status"] == "passed" and all(f["status"] == "note" for f in step.get("findings", []))


def finding(identity, step, event, status, source, impact, recommendation, **fields):
    owner = [identity[k] for k in ("run_id", "case_id", "branch_id", "attempt_ref")]
    key = "/".join([*owner, step["step_id"], event])
    return dict(occurrence_id=str(uuid5(NAMESPACE_URL, key)), status=status, source=source, impact=impact,
                recommendation=recommendation, observed_step_id=step["step_id"], **fields)


def native_notice(plan, row, step, event, data):
    """Only the current, unambiguous message may match the route's own observed result."""
    actor = step.get("verification_actor")
    if (actor not in ("midscene", "codex") or not step.get("action_receipt_ref")
            or step["action_receipt_ref"] != row.get("action_receipt_ref")
            or row.get("dispatch_outcome") == "not-dispatched" or event["at_ms"] <= data["actions"][-1]["at_ms"]
            or event["source"] not in (None, plan.get("feedback", {}).get("source"))):
        return False
    matches = [e for e in data["events"] if e["visible"] and e["text"] == event["text"]
               and e["at_ms"] > data["actions"][-1]["at_ms"]]
    if len(matches) != 1:
        return False
    expected = {c["id"] for c in plan.get("result_checks", [])
                if c.get("kind", "business") == "business" and c.get("expected") == event["text"]}
    return any(r.get("result_id") in expected and r.get("actual") == event["text"] == r.get("expected")
               and r.get("verification_actor") == actor and r.get("status") == "passed" and r.get("evidence")
               for r in step.get("results", []))


def collect_feedback(planned, rows, steps, binding, identity):
    previous = {}
    for plan, row, step in zip(planned, rows, steps):
        require("findings" not in row)
        if "feedback" not in row:
            # Absence is a visible coverage gap, never evidence of a quiet page.
            continue
        status_target = verify_scope(plan, row, binding, row["feedback"])
        spec = plan.get("feedback", {})
        expectation = spec.get("expectation", "observe")
        data = step["feedback"] = {**row["feedback"], "expectation": expectation}
        findings = step.setdefault("findings", [])
        cov = data["coverage"]
        gap = "；".join(filter(None, [cov.get("gap"), *(LIMITS[k] for k in cov.get("limits", []))]))
        if gap:
            status = "insufficient" if expectation == "no-error" else "note"
            findings.append(finding(identity, step, "feedback/gap", status, "网页提示观察", gap,
                                    "无报错依据不足" if status == "insufficient" else "辅助观察受限"))
        active = {}
        for seq, event in enumerate(data["events"]):
            at = event["at_ms"]
            old = active.pop(event["node"], None)
            if old is not None:
                old.update(end_ms=at, duration_ms=round(at-old["at_ms"], 3))
            if not event["visible"] or not event["text"]:
                continue
            # A mutation before dispatch belongs to the baseline, not the action.
            actions = [a for a in data["actions"] if a["at_ms"] <= at]
            if not actions:
                continue
            channel = data["channels"][event["channel"]]
            severity = channel["severity"]
            status, advice = "pending", "请复核该提示是否为额外缺陷"
            page = step.get("page_result", {})
            visible = plan["verify"].get("visible", {})
            write = step.get("write_result") or {}
            rejection = (step["status"] == "passed" and write.get("level") == "rejected"
                         and write.get("acceptance") == "rejected"
                         and write.get("required", {}).get("unchanged") == "passed")
            if (event is status_target
                    and (rejection or "status_target" in data and severity == "unknown")
                    and page.get("status") == "passed" and page.get("selector") == visible.get("selector")
                    and event["text"] == page.get("actual") == visible.get("text")
                    and event["source"] in (None, spec.get("source"))):
                status = "note"
                advice = "同一对象按预期拒绝且已核实未写入" if rejection else "同一状态节点与独立回读均符合原预期"
            elif (severity == "unknown" and native_notice(plan, row, step, event, data)
                  and write.get("acceptance") not in ("rejected", "unknown", "conflict")):
                status, advice = "note", "本次原生断言与唯一新提示一致"
            elif (channel["kind"] == "modal" and severity == "unknown"
                  and (step.get("confirmation") or {}).get("identity_verified") is True
                  and step["confirmation"].get("actual") == event["text"] == step["confirmation"].get("expected")):
                status, advice = "note", "已核对本次预期确认内容，未代为确认"
            elif severity == "info":
                status, advice = "note", "保留信息类提示"
            elif severity == "error" and expectation == "no-error":
                status, advice = "failed", "违反原用例无报错要求"
            source = step["step_id"] if event["source"] and event["source"] == spec.get("source") else None
            owner = step
            prior = previous.get(event["source"])
            if prior is not None:
                earlier = prior["feedback"]
                end = earlier["coverage"]["ended_ms"]
                if (earlier["document"] == data["document"] and earlier["frame"] == data["frame"]
                        and end is not None and end <= data["coverage"]["started_ms"]):
                    owner = prior
                    source = prior["step_id"]
                    status = "note" if severity == "info" else "pending"
                    advice = "跨步迟到，保留来源，不补判已结束断言"
            if not source and spec.get("source") and status == "failed":
                status, advice = "pending", "关联码缺失或不符，需核对来源"
            note = "来源步骤 " + source if source else "观察范围内出现，因果未证实"
            item = finding(identity, step, f"feedback/{seq}", status, channel["kind"] + " " + channel["selector"],
                           event["text"] + " · " + note, advice, source_step_id=source, event_index=seq, at_ms=at,
                           image_missing_reason=row.get("image_missing_reason") or (
                               "仅有回读后截图，未证实提示现场" if row.get("image") else "未取得提示现场原图"))
            item["action_index"] = len(actions)-1
            owner.setdefault("findings", []).append(item)
            active[event["node"]] = item
        # A screenshot requested after a notice disappeared is never evidence of the notice.
        if "image_end_ms" in data and row.get("image"):
            for target in steps:
                for item in target.get("findings", []):
                    if (item["observed_step_id"] == step["step_id"] and "event_index" in item
                            and item["at_ms"] <= data["image_ms"]
                            and item.get("end_ms", float("inf")) > data["image_end_ms"]):
                        item.pop("image_missing_reason", None)
                        item["image_receipt_ref"] = row["image_receipt_ref"]
                        picture = step["images"][-1]
                        picture.update(role="key", caption="提示持续期间取图 · 请核对实际可见画面")
        if spec.get("source") and data["actions"] and row.get("action_receipt_ref") and (
                row.get("dispatch_outcome") != "not-dispatched"):
            previous[spec["source"]] = step
