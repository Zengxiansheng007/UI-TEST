"""Project validated interactive rows into the shared observation and timeline shapes."""
from datetime import datetime
import json
import math
import re
from pathlib import Path

from .interactive_flow import require, present as text
from .workflow import digest


def same(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def within(start, at, end):
    require(isinstance(at, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", at)
            and start <= at <= end, "TIME")
    datetime.fromisoformat(at)
    return at


def epoch_ms(utc):
    return round(datetime.fromisoformat(utc).timestamp() * 1000)


def owner(case):
    return {k: case[k] for k in ("case_id", "branch_id", "attempt_ref")}


def chrome(row, evidence, action, read, lower):
    page, tool = row["binding"]["pageId"], action["kind"]
    require(evidence["actor"] == "chrome-devtools-mcp" and evidence["tool"] == tool
            and type(evidence["pageId"]) is int and evidence["pageId"] == page
            and text(evidence["uid"]) and text(evidence["basis"]), "MCP")
    outcome = action["disposition"]
    receipt = evidence["receipt"]
    require(receipt or outcome == "unknown", "MCP")
    upper = evidence["ended_at"]
    invoked = None
    for key, operation in ((evidence["selection_ref"], "take_snapshot"),
                           (evidence["snapshot_ref"], "take_snapshot"), ((receipt or {}).get("ref"), tool)):
        if not key:
            require(operation == tool and outcome == "unknown", "MCP")
            continue
        original = read(key)
        require(original["run_id"] == row["run_id"] and original["ref"] == key and original["tool"] == operation
                and type(original["pageId"]) is int and original["pageId"] == page, "MCP")
        if operation == tool:
            require(original["outcome"] == outcome, "MCP")
            lower = max(lower, evidence["started_at"])
        lower = within(lower, original["started_at"], upper)
        if operation == tool:
            invoked = epoch_ms(lower)
        lower = within(lower, original["ended_at"], upper)
    return invoked


SDK_ACTIONS = {"click": ("aiTap", "Tap"), "fill": ("aiInput", "Input"), "hover": ("aiHover", "Hover"),
               "press_key": ("aiKeyboardPress", "KeyboardPress"), "type_text": ("aiInput", "Input")}


def midscene(row, evidence, action, read, state):
    tool, operation = SDK_ACTIONS[action["kind"]]
    receipt = evidence["receipt"]
    ref = receipt["ref"]
    proof = read(ref)
    state["sdk"] += 1
    expected = dict(run_id=row["run_id"], action_id=action["id"], step_id=row["step_id"], sdk_version="1.17.7",
                    actor="midscene", tool=tool, sequence=state["sdk"],
                    started_at=evidence["started_at"], ended_at=evidence["ended_at"])
    require(evidence["actor"] == "midscene" and evidence["tool"] == tool and text(evidence["basis"])
            and same(dict(proof, ref=ref, sha256=state["files"][ref.lower()]), receipt)
            and all(same(proof[k], v) for k, v in expected.items()), "SDK")
    if action["disposition"] != "dispatched":
        require(action["disposition"] == "unknown" and not (proof["verified"] and proof["returned"]), "SDK")
        return
    locate, invoke = proof["locate"], proof["execution"]
    require(proof["verified"] is True and proof["returned"] is True
            and invoke["status"] == "finished" and invoke["operation"] == operation, "SDK_TRACE")
    tasks = [proof["execution_ref"], invoke["task_ref"]]
    times = [invoke["start_ms"], invoke["end_ms"]]
    source = state.pop("prior_input", None)
    if action.get("focused"):
        require(source and locate["status"] == "inherited" and proof["case_id"] == row["case_id"]
                and proof["hit"].get("focused") is True and proof["hit"]["approved"] is True
                and source == (row["case_id"], row["step_id"], locate["source_action_id"], locate["task_ref"],
                               locate["source_execution_ref"], locate["source_receipt_ref"], locate["source_sha256"]),
                "SDK_FOCUS")
    else:
        require(locate["status"] == "finished", "SDK_TRACE")
        tasks.append(locate["task_ref"])
        times[:0] = [locate["start_ms"], locate["end_ms"]]
        if action["kind"] == "fill" and proof.get("case_id") == row["case_id"]:
            state["prior_input"] = (row["case_id"], row["step_id"], action["id"], locate["task_ref"],
                                    proof["execution_ref"], ref, receipt["sha256"])
        if action.get("write") or action.get("require_hit") or action["kind"] == "type_text":
            require(proof["hit"]["approved"] is True
                    and all(type(proof["hit"][k]) is int for k in ("x", "y")), "SDK_HIT")
    for key in tasks:
        require(re.fullmatch("[a-f0-9]{64}", key) and key not in state["tasks"], "SDK_TRACE")
        state["tasks"].add(key)
    lower = epoch_ms(proof["started_at"])
    upper = epoch_ms(proof["ended_at"])
    for at in times:
        require(type(at) is int and lower <= at <= upper, "SDK_TIME")
        lower = at
    return invoke["start_ms"]


def actions(row, step, state, read):
    recorded, planned = row["actions"], step["actions"]
    require(isinstance(recorded, list) and len(recorded) <= len(planned)
            and (row["stop"] or len(recorded) == len(planned)), "ACTIONS")
    lower = row["signals"]["started_at"]
    result = []
    write_start = None
    for number, (entry, original) in enumerate(zip(recorded, planned), 1):
        extra = {"dispatched", "disposition", "evidence", "reason"}
        require(same({k: v for k, v in entry.items() if k not in extra}, dict(original, step_id=row["step_id"])),
                "ACTION")
        proof, outcome = entry["evidence"], entry["disposition"]
        require(type(entry["dispatched"]) is bool and outcome in {"dispatched", "unknown", "not-dispatched", "skipped"}
                and (entry["dispatched"] == (outcome == "dispatched") or outcome == "unknown"), "ACTION")
        if outcome == "skipped":
            require(original.get("optional") and not original.get("write") and proof is None and text(entry["reason"]),
                    "OPTIONAL")
        elif outcome != "dispatched":
            require(row["stop"] and number == len(recorded), "STOP")
        if proof is not None:
            begin = within(lower, proof["started_at"], row["signals"]["ended_at"])
            end = within(begin, proof["ended_at"], row["signals"]["ended_at"])
            if row["stage"] == "explore-chrome" or step.get("credential_entry"):
                invoked = chrome(row, proof, entry, read, lower)
            else:
                invoked = midscene(row, proof, entry, read, state)
            if original.get("write"):
                write_start = invoked
            lower = end
        else:
            require(outcome != "dispatched", "RECEIPT")
        actor = (proof or {}).get("actor", "none")
        tool = (proof or {}).get("tool", original["kind"])
        ref = ((proof or {}).get("receipt") or {}).get("ref")
        label = [entry["intent"].replace("{{object}}", row["object_ref"])]
        if proof:
            label.append(proof["basis"])
            if "uid" in proof:
                label.append(f'页面 {proof["pageId"]} · UID {proof["uid"]} · {proof["snapshot_ref"]}')
        elif entry.get("reason"):
            label.append(entry["reason"])
        result.append(dict(evidence=proof, operation=original["kind"], actor=actor, tool=tool, target=" · ".join(label),
                           action_actor=actor, action_tool=tool, dispatch_outcome=outcome, action_receipt_ref=ref,
                           dispatched=entry["dispatched"], parent_step_id=row["step_id"], sequence=number))
        if outcome == "unknown":
            # The standard short subaction layout does not turn an unknown dispatch into zero.
            result[-1].pop("operation")
            result[-1]["dispatch_outcome"] = "派发状态未知，禁止重提"
    return result, write_start


def check_timing(row, step=None):
    """The baseline precedes its write. Final checks follow every actual action."""
    lower, upper = row["signals"]["started_at"], row["signals"]["ended_at"]
    before_start, before_end = None, upper
    for action in row["actions"]:
        proof = action["evidence"]
        if action.get("write"):
            before_start, before_end = lower, proof["started_at"] if proof else upper
        if action["dispatched"]:
            require(proof, "RECEIPT")
            lower = proof["ended_at"]
    # A failed precondition can stop the step before the write action is recorded.
    if before_start is None and row["stop"] and step:
        following = step["actions"][len(row["actions"]):]
        if following and following[0].get("write"):
            before_start = lower
    for item in row["checks"]:
        at = within(row["signals"]["started_at"], item["at"], upper)
        if item["phase"] == "before":
            require(before_start is not None and before_start <= at <= before_end, "CHECK_TIME")
        else:
            require(at >= lower, "CHECK_TIME")


def checks(row, step):
    check_timing(row, step)
    actual, before, after = [], [], []
    failed = False
    for item in row["checks"]:
        phase, kind = item["phase"], item["kind"]
        require(item["actor"] == "playwright" and phase in ("before", "after") and text(item["label"])
                and kind in ("text", "value", "contains", "visible", "editable", "checked", "enabled", "selected")
                and type(item["private"]) is bool and text(item["id"]), "CHECK")
        values = before if phase == "before" else after
        require(item["id"] not in values, "CHECK")
        values.append(item["id"])
        value, expected = item["actual"], item["expected"]
        if item["private"]:
            require(expected == "受控值一致" and value in ("受控值一致", "受控值不一致"), "PRIVATE")
        else:
            typ = str if kind in ("text", "value", "contains") else bool
            require(type(value) is typ and type(expected) is typ, "CHECK")
        match = expected in value and bool(expected.strip()) if kind == "contains" else value == expected
        require(item["passed"] is match, "CHECK_RESULT")
        if phase == "before" and row["write"] and row["write"]["outcome"] != "not-dispatched":
            require(match, "PRECONDITION")
        failed |= not match
        actual.append(("写入前 " if phase == "before" else "") + f'{item["label"]} = {value}')
    require(after or row["stop"], "CHECK_MISSING")
    require(before or not row["write"] or row["write"]["outcome"] == "not-dispatched", "PRECONDITION")
    for name, ids in (("checks", after), ("before_checks", before)):
        if name == "checks" or any(a.get("write") for a in step["actions"]):
            require(step.get(name), "CHECK_SCOPE")
        if ids or name in step and not row["stop"]:
            require(ids == step.get(name), "CHECK_ORDER")
    if not row["stop"]:
        require(all(any(c["phase"] == "after" and c["id"] == key and c["passed"]
                        for c in row["checks"]) for key in step.get("required_for_next", [])), "DEPENDENCY")
    return failed, "；".join(actual)


def rejection_check(row, step):
    spec, write = step.get("expected_rejection"), row.get("write")
    if not spec or not write or write["outcome"] != "rejected":
        return None
    checks = {c["id"]: c for c in row["checks"] if c["phase"] == "after" and c["passed"]}
    traffic = write["traffic"]
    if (not set(spec.values()) <= checks.keys() or len(traffic) > 1 or
            any(t["transport"] != "finished" or t.get("accepted") is True
                or not 200 <= (t["http_status"] or 0) < 500 for t in traffic)):
        return None
    return checks[spec["rejected"]]


def tick(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def complete_frame(view, tools):
    interval = view["coverage"]
    start, end = interval.get("started_ms"), interval.get("ended_ms")
    marks = view.get("actions") or []
    if not tick(start) or not tick(end) or end <= start or [m.get("tool") for m in marks] != tools:
        return False
    for records in (marks, view["events"]):
        previous = start
        for item in records:
            at = item.get("at_ms")
            if not tick(at) or not previous <= at <= end:
                return False
            previous = at
    return True


def marked_actions(row):
    return [a for a in row["actions"] if a.get("evidence") or a["disposition"] in ("unknown", "dispatched")]


def recorded_success(row, frame_index, event_index, invoked):
    """A later navigation must not move the write's visual evidence window."""
    write = row["write"]
    traffic = write["traffic"]
    if len(row["findings"]) != 1:
        return False
    marked = marked_actions(row)
    pos = next((i for i, a in enumerate(marked) if a.get("write")), None)
    if pos is None or not marked[pos]["dispatched"]:
        return False
    image = next((pic for pic in row["images"] if pic["point"] == "receipt"
                  and pic.get("feedback_ref") == dict(frame_index=frame_index, event_index=event_index)), None)
    if (not image or image.get("missing_reason") or not image["full_page"]
            or image.get("onsite", {}).get("decision") != "verified" or image["object_ref"] != write["subject"]
            or not feedback_during_capture(row, image, invoked)):
        return False
    if pos == len(marked) - 1:
        return True
    view = row["signals"]["feedback"][frame_index]
    return (len(traffic) == 1 and traffic[0].get("accepted") is True
            and traffic[0]["transport"] == "finished" and 200 <= (traffic[0]["http_status"] or 0) < 300
            and view["receipt_end_ms"] <= view["actions"][pos + 2]["at_ms"]
            and image["completed_at"] <= marked[pos + 1]["evidence"]["started_at"])


def verify_feedback(row, required, refusal, invoked):
    """Reconcile each finding with the original event without reading redacted copy."""
    expected, successes = [], []
    for frame_index, view in enumerate(row["signals"]["feedback"]):
        actions = view.get("actions") or []
        first = actions[0].get("at_ms") if actions else None
        for event_index, event in enumerate(view["events"]):
            channel = event["channel"]
            require(type(channel) is int and 0 <= channel < len(view["channels"])
                    and type(event["visible"]) is bool, "FEEDBACK")
            rule = view["channels"][channel]
            kind = rule["kind"]
            if kind == "success":
                require(rule["selector"] == ".next-message-success,.el-message--success,.ant-message-success", "FEEDBACK")
            require(kind in {"modal", "toast", "notification", "message", "error", "success"}
                    and rule["severity"] == ("error" if kind == "error" else "unknown"), "FEEDBACK")
            if not event["visible"] or kind == "modal" or tick(first) and tick(event.get("at_ms")) and event["at_ms"] < first:
                continue
            matched = (refusal and event.get("source") == row["write"]["action_id"]
                       and refusal["kind"] == "text" and not refusal["private"]
                       and event["text"] not in ("", "（受控内容）") and event["text"] == refusal["actual"])
            status = "note" if matched else "failed" if kind == "error" and required else "pending"
            expected.append([frame_index, event_index, status])
            if kind == "success" and actions and tick(event.get("at_ms")):
                if row["write"] and "receipt_origin" in event:
                    eligible = recorded_success(row, frame_index, event_index, invoked)
                else:  # Non-write steps and historical seals retain their original criterion.
                    eligible = tick(actions[-1].get("at_ms")) and event["at_ms"] >= actions[-1]["at_ms"]
                if eligible:
                    successes.append(expected[-1])
    checks, write = row["checks"], row["write"] or {}
    only_success = (bool(successes) and len(successes) == len(row["findings"]) == len(expected)
            and not row["stop"] and not row["monitoring"].get("verdict")
            and any(a["dispatched"] for a in row["actions"])
            and any(c["phase"] == "after" for c in checks)
            and all(c["actor"] == "playwright" and c["passed"] for c in checks)
            and (not any(a.get("write") for a in row["actions"])
                 or write.get("outcome") == "accepted" and write["subject"] == row["object_ref"]))
    if only_success:
        check_timing(row)
        for occurrence in successes:
            occurrence[2] = "note"
    actual = [[f.get("frame_index"), f.get("event_index"), f["status"]]
              for f in row["findings"] if f["source"] == "网页提示"]
    native = [f["status"] for f in row["findings"] if f["source"] == "原生弹框"]
    dialog = row["signals"].get("native")
    require(same(expected, actual) and native == (["pending"] if dialog else []), "FEEDBACK")
    if dialog:
        require(row["stop"] and dialog["type"] in ("confirm", "alert", "prompt", "beforeunload"), "FEEDBACK")
        within(row["signals"]["started_at"], dialog["at"], row["signals"]["ended_at"])
    return only_success


def late_responses(row, state):
    pending = state.setdefault("pending_traffic", {})
    signals = row["signals"]
    late = signals.get("late_responses", [])
    expected = []
    seen = set()
    for item in late:
        ref = item["source_step_id"], item["request_index"]
        require(type(ref[1]) is int and ref in pending and ref not in seen, "LATE_RESPONSE")
        seen.add(ref)
        source = pending[ref]
        # The listener stays attached between steps. An arrival may predate
        # this step's opening, but never the previously sealed window.
        at = state["traffic_end"]
        if "response_at" in item:
            require(source["http_status"] is None and type(item["http_status"]) is int, "LATE_RESPONSE")
            at = within(at, item["response_at"], signals["ended_at"])
        else:
            require(same(source["http_status"], item["http_status"]), "LATE_RESPONSE")
        require(item["transport"] in ("finished", "pending", "failed", "cancelled")
                and ("accepted" not in item or type(item["accepted"]) is bool and source.get("write")
                     and item["http_status"] is not None)
                and ("accepted" not in source or item.get("accepted") is source["accepted"]), "LATE_RESPONSE")
        if item["transport"] == "pending":
            require("response_at" in item and "ended_at" not in item, "LATE_RESPONSE")
            pending[ref] = dict(source, **item)
        else:
            require("ended_at" in item, "LATE_RESPONSE")
            at = within(at, item["ended_at"], signals["ended_at"])
            del pending[ref]
        confirmed = True
        if source.get("write"):
            confirmed = (item.get("accepted") is True and item["transport"] == "finished"
                         and 200 <= (item["http_status"] or 0) < 300)
            require(confirmed or row["stop"], "LATE_RESPONSE")
            require(all(not a["dispatched"] or confirmed and a["evidence"]["started_at"] >= at
                        for a in row["actions"]), "LATE_RESPONSE")
        expected.append([*ref, "note" if confirmed else "pending"])
    actual = [[f.get("source_step_id"), f.get("request_index"), f["status"]]
              for f in row["findings"] if f["source"] == "迟到响应"]
    require(same(expected, actual), "LATE_RESPONSE")
    if any(source.get("write") for source in pending.values()):
        require(not any(a["dispatched"] for a in row["actions"]), "LATE_RESPONSE")
    for event in signals["traffic"]:
        if event["transport"] == "pending":
            pending[row["step_id"], event["index"]] = event
    state["traffic_end"] = signals["ended_at"]


def monitor(row, basis, step, invoked):
    data, signals = row["monitoring"], row["signals"]
    end = row["ended_at"]
    start = within(row["started_at"], signals["started_at"], end)
    within(start, signals["ended_at"], end)
    require(signals["termination"] == "complete" or row["stop"] and signals["termination"] == "cancelled", "MONITOR")
    require(data["source"] == "standard" and data["kind"] == ("action" if step["actions"] else "read")
            and data["required"] is bool(basis) and data.get("basis") == basis, "MONITOR")
    frames, tech = signals["feedback"], signals["technical"]
    for frame in frames:
        require(same(frame["binding"], row["binding"]) and frame["step_id"] == row["step_id"]
                and isinstance(frame["events"], list), "FEEDBACK")
    refusal = rejection_check(row, step)
    only_success = verify_feedback(row, bool(basis), refusal, invoked)
    active = any(tick(f["coverage"].get("started_ms")) for f in frames)
    count = sum(len(f["events"]) for f in frames) if active else None
    technical = tech["signals"]
    failures = [t for t in signals["traffic"] if t["transport"] == "failed" or (t["http_status"] or 0) >= 400]
    expected_failures = [[t["index"], "pending" if t["write"] and not refusal else "note"] for t in failures]
    actual_failures = [[f.get("request_index"), f["status"]] for f in row["findings"] if f["source"] == "自然流量"]
    require(same(expected_failures, actual_failures), "FINDING")
    trouble = [s for s in technical if set(s["channels"]) & {"error", "pageerror"}]
    require([f["status"] for f in row["findings"] if f["source"] == "技术异常"]
            == ["pending"] * len(trouble), "FINDING")
    notices = set()
    for finding in row["findings"]:
        require(finding["status"] in {"failed", "pending", "note", "insufficient"}
                and all(text(finding[k]) for k in ("occurrence_id", "source", "impact", "recommendation"))
                and finding.get("observed_step_id", row["step_id"]) == row["step_id"], "FINDING")
        notices.add(finding["source"])
    coverage = tech["coverage"]
    require(coverage["script"] in ("page", "unavailable") and coverage["network"] in ("status-only", "unavailable"),
            "COVERAGE")
    if "unavailable" in (coverage["script"], coverage["network"]) or "原生弹框" in notices:
        require(data["technical"]["status"] in ("partial", "missing"), "COVERAGE")
    if trouble or failures:
        require((not trouble or "技术异常" in notices) and (not failures or "自然流量" in notices), "FINDING")
    tools = ["observe"] + [a["kind"] for a in marked_actions(row)]
    if "原生弹框" in notices or any(not complete_frame(f, tools) or f["coverage"].get("gap")
            or {"dynamic-frame", "detached-frame", "popup", "canvas"} & set(f["coverage"].get("limits", []))
            for f in frames):
        require(data["feedback"]["status"] in ("partial", "missing") and text(data["feedback"]["reason"]), "COVERAGE")
    detected = not only_success and bool(notices & {"网页提示", "原生弹框"})
    late = signals.get("late_responses", [])
    partial = False
    for channel, events, seen in ((data["feedback"], count, detected),
                                   (data["technical"], len(technical) + len(failures) + len(late), trouble or failures or late)):
        status = channel["status"]
        require(same(channel["events"], events) and isinstance(channel["reason"], str)
                and (status in ("missing", "partial") or status == ("detected" if seen else "clear")), "COVERAGE")
        partial |= status in ("partial", "missing")
    require((data["feedback"]["status"] == "missing") == (not active)
            and data.get("verdict") == (("insufficient" if basis else "note") if partial else None), "COVERAGE")
    if partial and basis:
        require(any(f["status"] == "insufficient" for f in row["findings"]), "COVERAGE")
    for index, event in enumerate(signals["traffic"], 1):
        require(type(event["index"]) is int and event["index"] == index and text(event["method"])
                and event["transport"] in ("pending", "cancelled", "finished", "failed")
                and (event["http_status"] is None or type(event["http_status"]) is int), "TRAFFIC")
        require("accepted" not in event or type(event["accepted"]) is bool, "TRAFFIC")
        require(all(re.fullmatch(r"[a-z_]{1,40}", key) for key in event.get("matches", [])), "TRAFFIC")
        at = within(start, event["started_at"], signals["ended_at"])
        # Earlier same-window receipts may contain a status without a response clock.
        if "response_at" in event:
            require(event["http_status"] is not None, "TRAFFIC")
            at = within(at, event["response_at"], signals["ended_at"])
        if event["transport"] == "pending":
            require("ended_at" not in event, "TRAFFIC")
        else:
            within(at, event["ended_at"], signals["ended_at"])


def verify_write(row, step, state, scope, read, write_start):
    entry = next((a for a in row["actions"] if a.get("write")), None)
    write = row["write"]
    traffic = [t for t in row["signals"]["traffic"] if t.get("write")]
    if write is None:
        require((entry is None or entry["disposition"] == "not-dispatched" and not entry["evidence"])
                and not traffic, "WRITE_MISSING")
        return
    number = state["writes"] + 1
    state["writes"] = number
    subject = write["subject"]
    outcome = write["outcome"]
    require(entry and text(subject) and subject == row["object_ref"] == state.setdefault("subject", subject)
            and number <= len(scope["writes"]) and scope["writes"][number-1] == entry["write"] == write["id"]
            and write["action_id"] == entry["id"] and text(write["actual"])
            and outcome in ("accepted", "rejected", "not-dispatched", "unknown")
            and (outcome == "accepted" and not step.get("expected_rejection")
                 or rejection_check(row, step) or row["stop"]), "WRITE")
    require((outcome == "not-dispatched") == (entry["disposition"] == "not-dispatched")
            and (entry["disposition"] == "dispatched" or outcome in ("not-dispatched", "unknown")), "OUTCOME")
    claim = read(f"interactive-write-{number:02}.json")
    final = read(f"interactive-result-{number:02}.json")
    identity = dict(run_id=row["run_id"], id=write["id"], action_id=entry["id"], subject=subject)
    require(claim == dict(identity, at=claim["at"]) and final == dict(identity, at=final["at"], outcome=outcome), "LEDGER")
    # finishWrite follows window.finish. The window already bounds every
    # action, readback and natural response, even on a cancelled step.
    signals = row["signals"]
    at = within(signals["started_at"], claim["at"], signals["ended_at"])
    within(signals["ended_at"], final["at"], row["ended_at"])
    if entry["evidence"]:
        require(at <= entry["evidence"]["started_at"] <= entry["evidence"]["ended_at"] <= final["at"], "WRITE_TIME")
    require(all(c["at"] <= at for c in row["checks"] if c["phase"] == "before"), "PRECONDITION")
    require(same(write["traffic"], traffic) and all(t["write"] == write["id"] for t in traffic), "TRAFFIC")
    if outcome in ("accepted", "rejected"):
        # The wrapper may include target selection. Compare with the verified
        # tool invocation or SDK Action Space task, never the wrapper start.
        require(write_start is not None and all(epoch_ms(t["started_at"]) >= write_start for t in traffic),
                "WRITE_TIME")
    if outcome == "rejected":
        require(len(traffic) <= 1 and all(t.get("accepted") is not True for t in traffic), "REJECTION")
    if rejection_check(row, step):
        require(all(c["at"] >= entry["evidence"]["ended_at"] for c in row["checks"] if c["phase"] == "after")
                and all(at <= t["started_at"] <= t["ended_at"] <= final["at"] for t in traffic), "REJECTION")
    if outcome == "accepted":
        after = [c for c in row["checks"] if c["phase"] == "after"]
        decisive = [write["transition"]] if write.get("transition") else step.get("required_for_next")
        require(after and all(c["at"] >= entry["evidence"]["ended_at"] for c in after)
                and (set(decisive) <= {c["id"] for c in after if c["passed"]}
                     if decisive else all(c["passed"] for c in after)), "RESULT")
        if len(traffic) == 1 and traffic[0]["transport"] == "pending":
            require(write.get("transition") and traffic[0]["http_status"] is None
                    and at <= traffic[0]["started_at"] <= final["at"], "TRANSITION")
        elif traffic:
            require(len(traffic) == 1 and traffic[0]["transport"] == "finished"
                    and traffic[0].get("accepted") is not False
                    and type(traffic[0]["http_status"]) is int and 200 <= traffic[0]["http_status"] < 300
                    and at <= traffic[0]["started_at"] <= traffic[0]["ended_at"] <= final["at"], "TRAFFIC")
        else:
            require(any(c["id"] == write.get("transition") for c in after), "TRANSITION")
    if outcome == "not-dispatched" and traffic:
        # The passive matcher was armed after the claim, before MCP refreshed
        # the snapshot. Only the verified MCP receipt proves non-dispatch.
        require(write_start is not None and entry["evidence"]["actor"] == "chrome-devtools-mcp"
                and all(at <= t["started_at"] for t in traffic), "TRAFFIC")


def feedback_during_capture(row, image, invoked):
    """Correlate a visual candidate only. The outcome still needs independent checks."""
    ref = image.get("feedback_ref")
    if not isinstance(ref, dict) or invoked is None:
        return False
    frame_index, event_index = ref.get("frame_index"), ref.get("event_index")
    frames = row["signals"]["feedback"]
    if type(frame_index) is not int or not 0 <= frame_index < len(frames):
        return False
    view = frames[frame_index]
    events = view["events"]
    if type(event_index) is not int or not 0 <= event_index < len(events):
        return False
    actions = marked_actions(row)
    if not complete_frame(view, ["observe", *(a["kind"] for a in actions)]):
        return False
    mark = next(view["actions"][i]["at_ms"] for i, a in enumerate(actions, 1) if a.get("write"))
    point = image["point"]
    start, end = view.get(point + "_start_ms"), view.get(point + "_end_ms")
    event = events[event_index]
    wall = event.get("wall_ms")
    kind = view["channels"][event["channel"]]["kind"]
    if point == "notice":
        if event.get("in_dialog") is not False or event.get("receipt_origin") != "unbound" or kind not in ("toast", "message"):
            return False
    elif "receipt_origin" in event or "in_dialog" in event:
        origin = event.get("receipt_origin")
        if event.get("in_dialog") is not False or not (
                origin == "action" or origin == "unbound" and kind in ("success", "error")):
            return False
    return (event["visible"] and text(event.get("text")) and kind != "modal"
            and event.get("source") in (None, row["write"]["action_id"])
            and tick(start) and tick(end) and mark < event["at_ms"] <= start <= end <= view["coverage"]["ended_ms"]
            and type(wall) is int and invoked <= wall <= epoch_ms(image["captured_at"])
            and not any(item["node"] == event["node"] and item["at_ms"] <= end for item in events[event_index+1:]))


def pages(folder, row, state, write_start):
    require(isinstance(row["images"], list) and row["images"], "CAPTURE")
    points = {}
    for image in row["images"]:
        require(all(image[k] == row[k] for k in ("run_id", "stage", "branch_id", "case_id", "attempt_ref", "step_id"))
                and text(image["point"]) and image["full_page"] is (image["point"] != "locator")
                and not image.get("data_uri") and text(image["object_ref"]), "IMAGE")
        within(row["started_at"], image["requested_at"], row["ended_at"])
        if not image.get("path"):
            require(text(image["missing_reason"]), "MISSING_IMAGE")
            continue
        capture = image["capture_id"]
        require(re.fullmatch("[a-f0-9-]{36}", capture) and capture not in state["images"], "CAPTURE")
        state["images"].add(capture)
        file = folder / "images" / (capture + ".png")
        receipt = file.with_suffix(".json")
        require(not file.is_symlink() and not receipt.is_symlink() and file.resolve().is_relative_to(folder.resolve())
                and Path(image["path"]) == file and digest(file.read_bytes()) == image["sha256"], "IMAGE_BYTES")
        raw = receipt.read_bytes()
        state["files"]["images/" + receipt.name] = digest(raw)
        if image["point"] in ("receipt", "notice"):
            recorded = json.loads(raw)
            if image["point"] == "notice":
                require(recorded["point"] == "notice" and row["write"] and image["object_ref"] == row["write"]["subject"]
                        and image["moment_ref"] == f'notice:{row["step_id"]}:{row["write"]["action_id"]}'
                        and (image.get("feedback_ref") is None or feedback_during_capture(row, image, write_start)),
                        "NOTICE_IMAGE")
            require(("feedback_ref" in image) == ("feedback_ref" in recorded)
                    and same(image.get("feedback_ref"), recorded.get("feedback_ref")), "RECEIPT_IMAGE")
        within(image["requested_at"], image["captured_at"], row["ended_at"])
        within(image["captured_at"], image["completed_at"], row["ended_at"])
        if image["full_page"] and not image.get("missing_reason"):
            require(image["onsite"]["decision"] == "verified" and text(image["visual_review"]["context"]), "IMAGE_REVIEW")
            points[image["point"]] = image
    if not row["stop"]:
        require(set(points) & {"ordinary", "query", "final", "failure"}, "FINAL_IMAGE")
    if row["write"]:
        action = next(a for a in row["actions"] if a.get("write"))
        before = points.get("pre_submit")
        require(before and before["object_ref"] == row["write"]["subject"], "BEFORE_IMAGE")
        if action["evidence"]:
            require(before["completed_at"] <= action["evidence"]["started_at"], "BEFORE_IMAGE")
        if row["write"]["outcome"] == "accepted" or not row["stop"]:
            require("receipt" in points and points["receipt"]["object_ref"] == row["write"]["subject"]
                    and points["receipt"]["captured_at"] >= action["evidence"]["ended_at"], "RECEIPT_IMAGE")
            if not row["stop"]:
                final = points.get("final") or points.get("failure")
                require(final and final["captured_at"] >= points["receipt"]["completed_at"],
                        "FINAL_IMAGE")
        if action["dispatched"]:
            receipt = points.get("receipt")
            # Old seals predate feedback references. Retain their exact fields.
            if receipt and "feedback_ref" in receipt:
                return "observed" if feedback_during_capture(row, receipt, write_start) else "gap"


def project(folder, row, spec, step, scope, basis, state, read):
    children, write_start = actions(row, step, state, read)
    monitor(row, basis, step, write_start)
    late_responses(row, state)
    if scope.get("poc"):
        require(all(c["private"] is False for c in row["checks"]), "POC_ORIGINAL")
    failed, values = checks(row, step)
    verify_write(row, step, state, scope, read, write_start)
    receipt = pages(folder, row, state, write_start)
    write = row["write"]
    unknown = any(a["disposition"] == "unknown" for a in row["actions"]) or write and write["outcome"] == "unknown"
    page_failed = failed
    failed |= any(f["status"] == "failed" for f in row["findings"])
    if write and write["outcome"] in ("accepted", "rejected"):
        failed |= not bool(rejection_check(row, step)) if write["outcome"] == "rejected" else bool(step.get("expected_rejection"))
    status = "unknown" if unknown else "failed" if failed else "blocked" if row["stop"] else "passed"
    result = {key: row[key] for key in ("step_id", "sequence", "started_at", "ended_at", "actual_result",
                                         "object_ref", "stop", "checks", "images", "monitoring", "signals", "findings", "write")}
    # event_index in the shared review contract refers to one top-level frame.
    # Our original event arrays are per frame and cannot use that address.
    result["findings"] = [dict(item) for item in row["findings"]]
    for item in result["findings"]:
        if item["source"] == "网页提示":
            item["frame_event_index"] = item.pop("event_index")
    actors = [a for a in children if a["actor"] != "none"]
    last = actors[-1] if actors else {}
    reasons = ["用例版本 " + spec["case_version"], "本步对象 " + row["object_ref"]]
    if write:
        if receipt:
            result["receipt_evidence"] = receipt
        reasons.append(write["actual"])
        if not write["traffic"]:
            reasons.append("未记录可归属的自然请求" + ("，独立状态核验 " + write["transition"]
                           if write.get("transition") else ""))
        if write["outcome"] == "not-dispatched" and write["traffic"]:
            reasons.append("请求归属冲突，工具明确未派发。以下匹配流量不能证明本次写入或拒绝，禁止重提")
        for t in write["traffic"]:
            reasons.append(f'自然请求 {t["index"]} · {t["method"]} · {t["transport"]} · HTTP {t["http_status"]}')
            if t.get("matches"):
                reasons.append("匹配字段 " + "、".join(t["matches"]))
            if "accepted" in t:
                reasons.append("自然响应业务标记 " + str(t["accepted"]))
        result["write_state"] = write["outcome"]
        if write["outcome"] != "not-dispatched":
            result["write_result"] = dict(object_id=write["subject"], acceptance=write["outcome"],
                                          sent="unknown", delivered="unknown")
    if actors:
        proof = next(a["evidence"] for a in reversed(row["actions"]) if a["evidence"])
        result.update(action_tool=proof["tool"], action_receipt_ref=last["action_receipt_ref"],
                      target_actor="codex" if proof["actor"] == "chrome-devtools-mcp" else "midscene")
        if "uid" in proof:
            result["locator"] = dict(uid=proof["uid"], pageId=proof["pageId"], basis=proof["basis"],
                                     snapshot_receipt_ref=proof["snapshot_ref"])
    if values:
        result.update(verification_actor="playwright", page_result=dict(status="failed" if page_failed else "passed", actual=values))
    result.update(phase="preparation" if step.get("credential_entry") else "test", action=step["intent"],
                  operation=last.get("tool", "action" if step["actions"] else "read"),
                  action_actor=last.get("actor", "none"), expected_result=step["expected_result"],
                  subactions=children, dispatch_count=sum(a["dispatched"] for a in children),
                  decision_reason=" · ".join(reasons), status=status, reason=row["stop"])
    return result


def attribute_late(indexed, steps, run_id):
    """Keep arrival evidence on the observer. Attribute a bound finding to the original action."""
    for key, observed in indexed.items():
        signals = observed["signals"]
        events = signals.get("late_responses", [])
        if not events:
            continue
        target = steps[key][0]
        observed["technical"] = dict(signals["technical"], late_responses=[])
        findings = [f for f in observed["findings"] if f["source"] == "迟到响应"]
        for event, finding in zip(events, findings, strict=True):
            source_id = event["source_step_id"]
            original = indexed[source_id]
            spec = steps[source_id][0]
            arrival = event.get("response_at") or event["ended_at"]
            offset = (datetime.fromisoformat(arrival) -
                      datetime.fromisoformat(signals["started_at"])).total_seconds() * 1000
            ref = dict(owner(spec), packet_id=spec["packet_id"], run_id=run_id,
                       action_receipt_ref=original.get("action_receipt_ref"))
            observed["technical"]["late_responses"].append(dict(event, source_ref=ref, offset_ms=offset))
            observed["findings"].remove(finding)
            finding.update(source="迟到自然响应", observed_step_id=key, offset_ms=offset)
            if spec is not target and original.get("action_receipt_ref"):
                finding.update(source_packet_id=spec["packet_id"], observed_packet_id=target["packet_id"])
            original["findings"].append(finding)
            coverage = original["monitoring"]["technical"]
            if coverage["status"] == "clear" and finding["status"] == "pending":
                coverage["status"] = "detected"


def link_cases(batch, plan, indexed):
    caller, child = batch["cases"]
    call = plan["linked_call"]
    source, resume = call["source_step"], call["resume_step"]
    trace = dict(caller=dict(owner(caller), packet_id=plan["cases"][0]["packet_id"]),
                 callee=dict(owner(child), packet_id=plan["cases"][1]["packet_id"]), source_step=source, resume_step=resume,
                 timeline=batch["timeline"])
    batch["linked_calls"] = [trace]
    caller["linked_call"] = dict(index=0, role="caller")
    child["linked_call"] = dict(index=0, role="callee")
    if child["steps"]:
        sent = indexed[source]
        trace["call"] = dict(source_sequence=sent["sequence"], authorized=True, actual=dict(object=sent["object_ref"]))
        if resume in indexed:
            last = child["steps"][-1]
            require(last["object_ref"] == sent["object_ref"] == indexed[resume]["object_ref"], "RETURN")
            trace["returned"] = dict(source_sequence=last["sequence"], authorized=True, actual=dict(object=last["object_ref"]))
            indexed[resume]["prior_step_ref"] = dict(owner(child), step_id=last["step_id"], sequence=last["sequence"])
