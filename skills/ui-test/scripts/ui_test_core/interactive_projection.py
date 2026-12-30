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


def remaining_actions(row, step):
    planned = step["actions"]
    if "prior_queries" not in row:
        return planned
    prior = row["prior_queries"]
    ids = step.get("query_ids")
    require(step["operation"] == "query" and isinstance(ids, list) and isinstance(prior, list) and prior
            and [p["id"] for p in prior] == ids[:len(prior)]
            and len(set(p["ref"] for p in prior)) == len(prior)
            and all(set(p) == {"id", "object_ref", "ref"} and p["object_ref"] == row["object_ref"]
                    and text(p["ref"]) for p in prior)
            and not row.get("write") and "limited_reads" not in row and not any(a.get("write") for a in planned)
            and not any(c.get("require_change") or c.get("wait") == "receipt" for c in step["result_checks"])
            and ("native_readback" not in row or row["native_readback"]["object_id"] == row["object_ref"]),
            "PRIOR_DISPATCH")
    return planned[1 + [a["id"] for a in planned].index(prior[-1]["id"]):]


def actions(row, step, state, read):
    recorded, planned = row["actions"], remaining_actions(row, step)
    require(isinstance(recorded, list) and len(recorded) <= len(planned)
            and (row["stop"] or len(recorded) == len(planned)), "ACTIONS")
    lower = row["signals"]["started_at"]
    result = []
    write_start = None
    for number, (entry, original) in enumerate(zip(recorded, planned), 1):
        extra = {"dispatched", "disposition", "evidence", "reason", "business_data"}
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


DEPENDENCY_STOP = "E_INTERACTIVE_DEPENDENCY"


def stopped_observation(batch, case, step, plan, row):
    """Reopen only completed native reads at the sealed dependency boundary."""
    from .interactive_native import native_items

    if (not row["stop"] == step["stop"] == step["reason"] == batch["stop"] == DEPENDENCY_STOP
            or step.get("status") not in ("blocked", "failed") or case["attempt_progress"] != "interrupted"
            or case["steps"][-1] is not step or not same(row["checks"], step["checks"])
            or "signals" in step and not same(row["signals"], step["signals"])):
        return False
    if "timeline" in batch:
        last = batch["timeline"][-1]
        if not all(same(row[k], last[k]) for k in ("sequence", "step_id", *owner(case))):
            return False
    # The full plan is checked at publication. Its historical projection only
    # retains the result criteria, not the action list or required_for_next.
    check_timing(row)
    native_items(row, dict(plan, checks=[c["id"] for c in plan["result_checks"]]))
    return any(c["phase"] == "after" and not c["passed"] for c in row["checks"])


def verified_interaction(batch, case, step, req, folder):
    """Recover the business action from a sealed interactive projection, not the last tool.

    The publisher already checked every raw action against the reserved plan
    (including optional actions), and verified each MCP or SDK receipt. Reopen
    that exact row to bind the assessment to the ordered, actual dispatches.
    This intentionally leaves the historical observation bytes unchanged.
    """
    from .strict_json import loads_strict
    from .interactive_flow import action_kinds
    from .interactive_native import conditional_observation

    try:
        sid = req["step_id"]
        plan, = (p for p in case["planned_steps"] if p["step_id"] == sid)
        if (not all(plan[k] == req[k] for k in ("operation", "action", "expected_result"))
                or step["action"] != req["action"] or step["expected_result"] != req["expected_result"]
                or step["phase"] != "test" or step["monitoring"]["source"] != "standard"
                or step.get("reference_only") or step.get("dispatch_outcome") == "not-dispatched"
                or step.get("status") in ("not-executed", "not_executed", "skipped")):
            return False
        name = f'interactive-{step["sequence"]:02}.json'
        path = folder / name
        ref = step["source_record"]
        if (ref["file"] != name or ref["sha256"] != batch["source_files"][name]
                or path.is_symlink() or not path.is_file()):
            return False
        raw = path.read_bytes()
        if digest(raw) != ref["sha256"]:
            return False
        row = loads_strict(raw.decode("utf8"))
        if (not all(same(row[k], batch[k]) for k in ("run_id", "stage", "binding", "plan_sha256", "request_sha256"))
                or not all(row[k] == v for k, v in owner(case).items())
                or not all(same(row[k], step[k]) for k in ("step_id", "sequence", "object_ref"))
                or case["run_id"] != batch["run_id"]):
            return False
        chrome_route = batch["stage"] == "explore-chrome"
        actor = "chrome-devtools-mcp" if chrome_route else "midscene"
        dispatched = []
        receipts = set()
        for i, (entry, child) in enumerate(zip(row["actions"], step["subactions"], strict=True), 1):
            kind = entry["kind"]
            if (child["sequence"] != i or child["parent_step_id"] != entry["step_id"] or entry["step_id"] != sid
                    or child["operation"] != kind or child["dispatch_outcome"] != entry["disposition"]
                    or child["dispatched"] is not entry["dispatched"] or not same(child["evidence"], entry["evidence"])):
                return False
            proof = entry["evidence"]
            if entry["disposition"] == "skipped":
                if (entry.get("optional") is not True or entry.get("write") or proof is not None
                        or entry["dispatched"] is not False or not text(entry["reason"])
                        or child["actor"] != "none" or child["action_actor"] != "none" or child["action_receipt_ref"]):
                    return False
                continue
            tool = kind if chrome_route else SDK_ACTIONS[kind][0]
            receipt = proof["receipt"]["ref"]
            if (entry["disposition"] != "dispatched" or entry["dispatched"] is not True
                    or child["action_receipt_ref"] != receipt or not text(receipt) or receipt in receipts
                    or not child["actor"] == child["action_actor"] == proof["actor"] == actor
                    or not child["tool"] == child["action_tool"] == proof["tool"] == tool):
                return False
            receipts.add(receipt)
            dispatched.append(entry)
        negative = any(f.get("source") == "负向操作" for f in step.get("findings", []))
        if "negative_probe" in plan:
            probe, = (a for a in row["actions"] if a["id"] == plan["negative_probe"])
            if (probe["kind"] != "click" or probe.get("optional") is not True or probe.get("write")
                    or (probe["disposition"] == "skipped") != negative):
                return False
        if not dispatched or negative:
            native = row.get("native_readback") or {}
            if (row.get("stop") or step.get("stop")) and not stopped_observation(batch, case, step, plan, row):
                return False
            if (not row["actions"] or row.get("write") or any(a.get("write") for a in row["actions"])
                    or native["action_receipt_ref"] != step.get("action_receipt_ref")
                    or not native["verification_actor"] == step.get("verification_actor") == ("codex" if chrome_route else actor)
                    or not same(native["results"], step["results"])
                    or not same(native.get("object_id", step.get("object_id")), step.get("object_id"))
                    or not same(native.get("native_trace"), step.get("native_trace"))):
                return False
        if not dispatched:
            if not (step["operation"] == "action" and step["dispatch_count"] == 0 and step["action_actor"] == "none"
                    and not step.get("action_tool") and not step.get("action_receipt_ref")
                    and step.get("observation_actor") == actor and native["action_receipt_ref"] is None):
                return False
            approved = conditional_observation(req, plan, row["actions"])
            return {"gap": "负向操作未执行" if negative else None if approved else "必要操作未执行"}
        if (step["dispatch_count"] != len(dispatched) or step["action_actor"] != actor
                or step["target_actor"] != ("codex" if chrome_route else "midscene")
                or not step["operation"] == step["action_tool"] == tool or step["action_receipt_ref"] != receipt):
            return False
        writing = req["operation"] in {"submit", "publish", "approve", "update", "delete"}
        allowed = action_kinds(req["operation"], writes=True, autosave=bool(row.get("write")))
        if writing != any(a.get("write") for a in dispatched):
            return False
        if negative:
            return {"gap": "负向操作未执行"}
        if any(a["kind"] in allowed and (not writing or a.get("write")) for a in dispatched):
            return {"gap": None}
        return False
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError):
        return False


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
    if "native_readback" in row:
        from .interactive_native import native_items
        native_items(row, step)
    actual, before, after = [], [], []
    failed = False
    for item in row["checks"]:
        phase, kind = item["phase"], item["kind"]
        if "native_readback" in row and phase == "after":
            after.append(item["id"])
            raw = item["actual"]
            spec = step["result_checks"][len(after) - 1]
            failed |= spec.get("kind", "business") == "business" and raw is not None and not item["passed"]
            actual.append(item["label"] + " = " + ("未取得" if raw is None else str(raw)))
            continue
        require(item["actor"] == "playwright" and phase in ("before", "after") and text(item["label"])
                and kind in ("text", "value", "contains", "visible", "editable", "checked", "enabled", "selected")
                and type(item["private"]) is bool and text(item["id"]), "CHECK")
        values = before if phase == "before" else after
        require(item["id"] not in values, "CHECK")
        values.append(item["id"])
        value, expected = item["actual"], item["expected"]
        if "display_count" in item:
            count = item["display_count"]
            required = step.get("required_for_next")
            require(phase == "after" and not item["private"] and not step.get("credential_entry")
                    and not step.get("expected_rejection") and required and item["id"] not in required
                    and (kind in ("text", "contains") and text(expected) or kind == "visible" and expected is True)
                    and type(count) is int and count in (0, 1)
                    and value == ("未找到展示项" if count == 0 else "展示项不可见"), "DISPLAY_GAP")
        elif item["private"]:
            require(expected == "受控值一致" and value in ("受控值一致", "受控值不一致"), "PRIVATE")
        else:
            typ = str if kind in ("text", "value", "contains") else bool
            require(type(value) is typ and type(expected) is typ, "CHECK")
        match = "display_count" not in item and (
            expected in value and bool(expected.strip()) if kind == "contains" else value == expected)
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
    if row["stop"] == DEPENDENCY_STOP:
        # This stop is raised only after all actions and the final checks.
        # Other interruptions can legitimately contain a prefix.
        required = set(step.get("required_for_next", []))
        unmet = {c["id"] for c in row["checks"] if c["phase"] == "after" and not c["passed"]}
        require(len(row["actions"]) == len(remaining_actions(row, step))
                and all(a["disposition"] in ("dispatched", "skipped") for a in row["actions"])
                and required <= set(after) and required & unmet, "DEPENDENCY")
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


def reports_error(copy):
    """Apply the same clause-local negation scope as the interactive collector."""
    for clause in re.split(r"[，,。！!；;：:.\r\n]|但是|不过|但", copy):
        clause = clause.strip()
        match = re.search(r"(?:错误|出错|失败|异常|\b(?:error|failed|failure))$", clause, re.I | re.A)
        if not match:
            continue
        prefix = clause[:match.start()].strip()
        if re.search(r"(?:无|没有|没|未|未见|不存在|不含|不曾|不会)(?:发生|出现|发现|检测到|遇到)?\s*(?:任何|新的?|明显|相关|其他)?\s*(?:系统|网络|业务|应用|服务|服务端|程序|操作|执行|校验|保存|提交|请求|上传)?\s*$", prefix, re.A):
            continue
        if not re.search(r"并非|不是|未发现|未检测到|已解决|如果|若发生|若出现|\b(?:no|not|without|resolved)\b", prefix, re.I | re.A):
            return True
    return False


def notice_kind(row, view, index, event):
    """Replay the new native notice binding. Historical rows have no such document."""
    doc = (row.get("native_readback") or {}).get("notice_document")
    copy = event.get("text")
    at = event.get("at_ms")
    marks = view.get("actions") or []
    end = (view.get("coverage") or {}).get("ended_ms")
    if (not doc or view.get("frame") or not same(doc.get("frame_index"), index)
            or not tick(doc.get("timeOrigin")) or (view.get("document") or {}).get("timeOrigin") != doc["timeOrigin"]
            or not event["visible"] or event.get("in_dialog")
            or view["channels"][event["channel"]]["kind"] not in ("message", "notification", "toast")
            or event.get("change") not in ("added", "shown", "changed") or event.get("receipt_origin") == "other"
            or not text(copy) or not tick(at) or not marks or not tick(marks[-1].get("at_ms"))
            or at <= marks[-1]["at_ms"] or not tick(end) or at > end
            or any(e["visible"] and (e["text"] == copy or e["node"] == event["node"] and event["change"] != "changed")
                   for e in view["baseline"])):
        return None
    if reports_error(copy):
        return "error"
    if re.search(r"未发现|没有|不存在|无|并非|已解决|未发生|未检测到|\b(?:no|not|without|resolved)\b", copy, re.I | re.A):
        return None
    if (not re.search(r"(?:成功|完成|\b(?:success|successful|completed|saved))\s*[!！。.]*$", copy, re.I | re.A)
            or re.search(r"未成功|不成功|未完成|错误|出错|失败|异常|\b(?:error|failed|failure)\b", copy, re.I | re.A)
            or sum(e["visible"] and e["text"] == copy for e in view["events"]) != 1):
        return None
    if any(c["phase"] == "after" and c["kind"] == "native" and not c["private"] and c["passed"]
           and c["expected"] == copy == c["actual"] for c in row["checks"]):
        return "success"
    return None


def verify_feedback(row, required, refusal, invoked):
    """Reconcile each finding with the original event without reading redacted copy."""
    expected, successes = [], []
    native_read = row.get("native_readback")
    actor = native_read["verification_actor"] if native_read else "playwright"
    last = next((a for a in reversed(row["actions"]) if a["dispatched"]), None)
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
                       and refusal["kind"] in ("text", "native") and not refusal["private"]
                       and event["text"] not in ("", "（受控内容）") and event["text"] == refusal["actual"])
            notice = notice_kind(row, view, frame_index, event)
            forbidden = ((kind == "error" or notice == "error") and required and event.get("receipt_origin") != "other")
            status = "note" if matched else "failed" if forbidden else "pending"
            expected.append([frame_index, event_index, status])
            if (kind == "success" or notice == "success") and actions and tick(event.get("at_ms")):
                if native_read:
                    eligible = (last and actor in ("midscene", "codex")
                                and native_read["action_receipt_ref"] == last["evidence"]["receipt"]["ref"]
                                and event.get("text") and event["text"] != "（受控内容）" and not event.get("in_dialog")
                                and event.get("receipt_origin") != "other" and tick(actions[-1].get("at_ms"))
                                and event["at_ms"] > actions[-1]["at_ms"]
                                and any(c["phase"] == "after" and c["kind"] == "native" and c["actual"] == event["text"]
                                        for c in row["checks"])
                                and (not row["write"] or last.get("write") and type(invoked) is int
                                     and tick(event.get("wall_ms")) and event["wall_ms"] >= invoked))
                elif row["write"] and "receipt_origin" in event:
                    eligible = recorded_success(row, frame_index, event_index, invoked)
                else:  # Non-write steps and historical seals retain their original criterion.
                    eligible = tick(actions[-1].get("at_ms")) and event["at_ms"] >= actions[-1]["at_ms"]
                if eligible:
                    successes.append(expected[-1])
    checks, write = row["checks"], row["write"] or {}
    verified = (bool(successes) and not row["stop"]
            and any(a["dispatched"] for a in row["actions"])
            and any(c["phase"] == "after" for c in checks)
            and all(c["actor"] == (actor if c["phase"] == "after" else "playwright") and c["passed"] for c in checks)
            and (not any(a.get("write") for a in row["actions"])
                 or write.get("outcome") == "accepted" and write["subject"] == row["object_ref"]))
    if verified:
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
    return bool(verified) and not dialog and all(item[2] == "note" for item in expected)


def interrupted_lookup(row, source, actor):
    """actions() already authenticated the planned MCP/SDK dispatch, not its result."""
    if (not row.get("stop") or "native_readback" in row or "reconciliation" in row
            or row.get("write") or row.get("checks")):
        return False
    stage, executor = ("explore-chrome", "chrome-devtools-mcp") if actor == "codex" else ("midscene", "midscene")
    dispatched = [a for a in row["actions"] if a["dispatched"]]
    if row["stage"] != stage or not dispatched:
        return False
    for action in dispatched:
        proof = action.get("evidence") or {}
        receipt = (proof.get("receipt") or {}).get("ref")
        if (action["disposition"] != "dispatched" or proof.get("actor") != executor
                or not text(receipt) or receipt == source["action_receipt_ref"]
                or proof["started_at"] < source["signals"]["ended_at"]):
            return False
    return True


def pending_delete_lookup(row, state, ref):
    """Only the next same-route, read-only lookup can cross its own pending request."""
    active = state.get("readback")
    if not active or active["target"]["effect"] != "delete":
        return False
    source = active["source"]
    actor = source.get("verification_actor")
    write = source["write"]
    request = write["pending_readback"]
    position = len(active["refs"]) - 1
    if (actor not in ("codex", "midscene")
            or (row.get("native_readback", {}).get("verification_actor") != actor
                and not interrupted_lookup(row, source, actor))
            or source["object_ref"] != row["object_ref"] or any(a.get("write") for a in row["actions"])
            or not 0 <= position < len(request["steps"]) or request["steps"][position] != row["step_id"]
            or len(write["traffic"]) != 1):
        return False
    event, = write["traffic"]
    return (ref == (source["step_id"], event["index"]) and event["write"] == write["id"]
            and event["transport"] == "pending" and event.get("receipt_state") == "missing"
            and "accepted" not in event)


def late_responses(row, state, *, tail=None):
    pending = state.setdefault("pending_traffic", {})
    signals = row["signals"] if tail is None else tail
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
                and ("receipt_state" not in item or source.get("write") and item["http_status"] is not None
                     and item["receipt_state"] in ("accepted", "rejected", "missing", "conflict", "invalid")
                     and "accepted" not in item)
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
            lookup = pending_delete_lookup(row, state, ref)
            if lookup:
                confirmed = ("accepted" not in item and item.get("receipt_state", "missing") in ("missing", "accepted")
                             and (item["transport"] in ("pending", "finished")
                                  or item["transport"] == "failed" and item.get("transport_timeout") is True)
                             and (item["http_status"] is None or 200 <= item["http_status"] < 300))
            if tail is None:
                require(confirmed or row["stop"], "LATE_RESPONSE")
                require(lookup or all(not a["dispatched"] or confirmed and a["evidence"]["started_at"] >= at
                                      for a in row["actions"]), "LATE_RESPONSE")
        expected.append([*ref, "note" if confirmed else "pending"])
    if tail is not None:
        # This window follows the final signed step and cannot dispatch anything.
        # Recompute every finding from the validated outstanding request.
        tail["findings"] = [
            dict(source="迟到响应", source_step_id=key, request_index=index, status=status,
                 occurrence_id="tail-" + digest(json.dumps([row["run_id"], key, index]).encode())[:24],
                 impact=f"{key} · 请求 {index} · 收尾时收到自然响应",
                 recommendation="保留原件并核对同一操作的业务结果，禁止重提")
            for key, index, status in expected]
        return any(status == "pending" for _, _, status in expected)
    actual = [[f.get("source_step_id"), f.get("request_index"), f["status"]]
              for f in row["findings"] if f["source"] == "迟到响应"]
    require(same(expected, actual), "LATE_RESPONSE")
    if any(source.get("write") and not pending_delete_lookup(row, state, ref) for ref, source in pending.items()):
        require(not any(a["dispatched"] for a in row["actions"]), "LATE_RESPONSE")
    for event in signals["traffic"]:
        if event["transport"] == "pending":
            pending[row["step_id"], event["index"]] = event
    state["traffic_end"] = signals["ended_at"]


def disconnect_request(row, invoked):
    """Old seals do not have a risk link. Validate new links against the exact dispatched action."""
    channel = row["monitoring"]["technical"]
    if "write_risk_request" not in channel:
        return None
    index = channel["write_risk_request"]
    write = row["write"]
    candidates = [t for t in row["signals"]["traffic"] if t["write"] or t.get("receipt_state") == "unattributed"]
    require(type(index) is int and index > 0 and type(invoked) is int and write and write.get("id")
            and write["outcome"] == "unknown" and write["subject"] == row["object_ref"]
            and any(a["id"] == write["action_id"] and a.get("write") == write["id"] and a["dispatched"]
                    for a in row["actions"])
            and len(candidates) == 1 and same(write["traffic"], candidates), "FINDING")
    request, = candidates
    require(request["index"] == index and request["write"] == write["id"] and request["transport"] == "failed"
            and request["http_status"] is None and request.get("matches") and "accepted" not in request
            and request.get("receipt_state") in (None, "missing") and epoch_ms(request["started_at"]) >= invoked,
            "FINDING")
    return index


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
    disconnect = disconnect_request(row, invoked)
    expected_failures = [[t["index"], "pending" if t["write"] and not refusal and t["index"] != disconnect else "note"]
                         for t in failures]
    actual_failures = [[f.get("request_index"), f["status"]] for f in row["findings"] if f["source"] == "自然流量"]
    require(same(expected_failures, actual_failures), "FINDING")
    trouble = [s for s in technical if set(s["channels"]) & {"error", "pageerror"}]
    paired = [s for s in technical if disconnect and same(s.get("resource_request_index"), disconnect)]
    linked = len(paired) == 2 and all(any(s["channels"] == [kind] for s in paired) for kind in ("failed", "error"))
    expected_signals = [["note", disconnect] if linked and signal in paired else ["pending", None] for signal in trouble]
    require(same([[f["status"], f.get("request_index")] for f in row["findings"] if f["source"] == "技术异常"],
                 expected_signals), "FINDING")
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
        if "receipt_state" in event:
            state = event["receipt_state"]
            require(isinstance(state, str) and state in {"accepted", "rejected", "conflict", "invalid", "late",
                                                         "ambiguous", "duplicate", "unattributed", "missing"}, "TRAFFIC")
            if state in ("accepted", "rejected"):
                require(event.get("accepted") is (state == "accepted"), "TRAFFIC")
            else:
                require(event.get("accepted") is not True, "TRAFFIC")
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


def guard_fields(row, step, proof, phase, remaining, expected, lower, upper, *, hit_window=None):
    require(isinstance(proof, dict) and proof.get("verified") is True and proof.get("phase") == phase
            and proof.get("action") == row["write"]["action_id"] and proof.get("write") == row["write"]["id"]
            and proof.get("step_id") == row["step_id"] and proof.get("remaining") == remaining, "RESUME_EFFECT")
    snapshot = within(lower, proof.get("at"), upper)
    if hit_window:
        require(hit_window[0] <= epoch_ms(snapshot) <= hit_window[1], "RESUME_EFFECT")
    for name, value in expected.items():
        item = proof["fields"].get(name)
        kinds = ("enabled", "selected", "editable", "checked") if name == "state" and value is True else ("text", "value")
        require(isinstance(item, dict) and item.get("id") == name and item.get("phase") == phase
                and item.get("actor") == "playwright" and item.get("kind") in kinds
                and item.get("passed") is True and item.get("private") is False and same(item.get("count"), 1)
                and (text(value) or name == "state" and value is True)
                and same(item.get("actual"), value) and same(item.get("expected"), value)
                and (name in ("identity", "state") or item.get("ref") == step["permission"][name]), "RESUME_EFFECT")
        at = within(snapshot, item["at"], upper)
        if hit_window:
            require(epoch_ms(at) <= hit_window[1], "RESUME_EFFECT")


def provisional_creation(row, step, entry, after):
    """Replay what was known before writeProof, then account for the closed window."""
    write = row["write"]
    events = row["signals"]["traffic"]
    matched = [t for t in events if t.get("write")]
    candidates = [t for t in events if t.get("receipt_state") == "unattributed"]
    extra = len(matched) > 1 or bool(candidates)
    require(matched and same(matched, write["traffic"]) and all(t["write"] == write["id"] for t in matched)
            and all(t.get("write") is None for t in candidates)
            and extra == (row["stop"] == "E_INTERACTIVE_EXTRA_WRITE_REQUEST"), "RESUME_EFFECT")

    initial = [dict(c) for c in row["checks"] if c["phase"] == "after"]
    observation = row.get("native_readback", {}).get("receipt_conflict")
    require(bool(initial) and (observation is not None) == (initial[0].get("receipt_conflict") is True),
            "RESUME_EFFECT")
    if observation is not None:
        require(isinstance(observation, dict) and observation.get("status") in ("passed", "mismatch")
                and initial[0]["id"] == observation["result_id"], "RESUME_EFFECT")
        initial[0].update(actual=observation["actual"], passed=observation["status"] == "passed")
    require(observation or extra or "readonly_steps" in step and row["stop"] == "E_INTERACTIVE_READBACK",
            "RESUME_EFFECT")

    if "accepted_basis" in after:
        basis = after["accepted_basis"]
        require(isinstance(basis, dict) and set(basis) == {"at", "through", "request"}
                and type(basis["through"]) is int and isinstance(basis["request"], dict), "RESUME_EFFECT")
        at, through, request = basis["at"], basis["through"], basis["request"]
        within(row["signals"]["started_at"], at, row["signals"]["ended_at"])
        # Request sequence disambiguates arrivals in the same millisecond.
        require(0 < through <= len(events) and matched[0]["index"] <= through
                and all(t["index"] > through for t in matched[1:] + candidates)
                and all(t["started_at"] <= at for t in events[:through])
                and all(t["started_at"] >= at for t in events[through:]), "RESUME_EFFECT")
        expected = dict(request, receipt_state="ambiguous", accepted=False) if candidates else request
        require(same(expected, matched[0]), "RESUME_EFFECT")
    else:
        # Older rows only proved a single, unchanged acceptance and a late notice conflict.
        require(observation and not extra and "readonly_steps" not in step, "RESUME_EFFECT")
        at, request = after["at"], matched[0]
    require(request.get("accepted") is True and request.get("receipt_state", "accepted") == "accepted"
            and request["transport"] == "finished" and type(request.get("http_status")) is int
            and 200 <= request["http_status"] < 300
            and epoch_ms(request["started_at"]) >= entry["evidence"]["receipt"]["execution"]["start_ms"]
            and request["ended_at"] <= at <= after["at"] <= row["signals"]["ended_at"]
            and all(c["at"] <= at for c in initial), "RESUME_EFFECT")
    accepted_checks(step, write, entry, initial)


def resume_effect(row, step, scope, target, state, claimed_at, finished_at):
    """Bind each write to its verified creation and both sides of the single claim."""
    prior = scope["resume_create"]
    write = row["write"]
    withdrawn = "provisional_create_at" in write
    if withdrawn:
        require(scope.get("resume_cancelled", {}).get("write") == write["id"]
                and scope["write_targets"][write["id"]] == target, "RESUME_EFFECT")
    original = target["object"] == prior["object"]
    require(not ("resume_second" in scope and "resume_cancelled" in scope), "RESUME_EFFECT")
    if original:
        source = prior
    elif "resume_prefix" in scope:
        source = next((r for r in scope["resume_prefix"]
                       if r["effect"] == "create" and r["object"] == target["object"]), None)
        require(source and source["account"] == prior["account"] and target["effect"] != "create", "RESUME_EFFECT")
    elif "resume_second" in scope:
        source = scope["resume_second"]
        require(source["object"] == target["object"] and source["account"] == prior["account"]
                and target["effect"] != "create", "RESUME_EFFECT")
    else:
        source = scope.get("resume_cancelled")
        if not source or scope["write_targets"][source["write"]]["object"] != target["object"]:
            return
    require(row["write"]["subject"] == source["subject"], "RESUME_EFFECT")
    entry = next(a for a in row["actions"] if a.get("write"))
    proofs = row.get("effect_checks", [])
    require(isinstance(proofs, list) and all(isinstance(p, dict) for p in proofs), "RESUME_EFFECT")
    # Guards on preliminary actions may precede the write. Once the write
    # starts, only its own permit, hit and optional creation receipt belong here.
    prefix = {a["id"] for a in row["actions"][:row["actions"].index(entry)] if a["disposition"] == "dispatched"}
    start = next((i for i, p in enumerate(proofs) if p.get("action") not in prefix), len(proofs))
    require(all(p.get("phase") == "before" for p in proofs[:start]), "RESUME_EFFECT")
    proofs = proofs[start:]
    pending = "pending_readback" in write
    if pending:
        request = write["pending_readback"]
        require(isinstance(request, dict) and request.get("steps") and request["steps"] == step.get("readonly_steps")
                and write["outcome"] == "unknown" and entry["disposition"] == "dispatched", "RESUME_EFFECT")
    created = target["effect"] == "create" and (write["outcome"] == "accepted" or pending)
    evidence = entry["evidence"]
    receipt = (evidence or {}).get("receipt") or {}
    hit = entry["disposition"] == "dispatched" or (receipt.get("hit") or {}).get("approved") is True
    guards = row.get("effect_checks", [])
    require(all("accepted_basis" not in p for p in (guards[:-1] if withdrawn else guards)), "RESUME_EFFECT")
    if withdrawn:
        require(source is scope.get("resume_cancelled") and source["write"] == write["id"]
                and source["step_id"] == row["step_id"] and target["effect"] == "create" and not created
                and row.get("stop") and not step.get("expected_rejection")
                and write["outcome"] == "unknown" and entry["disposition"] == "dispatched"
                and len(proofs) == 3 and proofs[-1].get("at") == write["provisional_create_at"], "RESUME_EFFECT")
        provisional_creation(row, step, entry, proofs[-1])
    require(len(proofs) == 1 + hit + created + withdrawn, "RESUME_EFFECT")
    number = state["writes"]
    displayed = source["subject"]
    edits = [scope["write_targets"][key] for key in scope["writes"][:number]]
    for edit in [*scope.get("resume_prefix", []), *edits]:
        if edit["object"] == target["object"] and "rename" in edit:
            rename = edit["rename"]
            require(displayed.count(rename["from"]) == 1, "RESUME_EFFECT")
            displayed = displayed.replace(rename["from"], rename["to"])
    expected = dict(object=displayed, account=prior["account"], state=step.get("effect_guard", {}).get("state"))
    resumed = original or "resume_second" in scope or "resume_prefix" in scope
    if (target["effect"] == "delete" or step.get("autosave") or
            target["effect"] == "edit" and state.get("native_resume") and resumed):
        expected["identity"] = (source["identity"] if resumed
                                else state.get("current_identity"))
    guard_fields(row, step, proofs[0], "before", scope["writes"][number-1:], expected,
                 row["signals"]["started_at"], claimed_at)
    if hit:
        # The SDK wrapper starts before locating the target. verifyHit runs
        # after Locate and before Action Space, with this write already held.
        located = (receipt.get("locate") or {}).get("end_ms")
        invoked = (receipt.get("execution") or {}).get("start_ms")
        require(type(located) is int and type(invoked) is int and located <= invoked, "RESUME_EFFECT")
        guard_fields(row, step, proofs[1], "before", scope["writes"][number:], expected,
                     max(claimed_at, evidence["started_at"]), evidence["ended_at"], hit_window=(located, invoked))
    if created or withdrawn:
        after = proofs[-1]
        identity = after["fields"].get("identity", {}).get("actual")
        guard_fields(row, step, after, "after", scope["writes"][number:], dict(object=displayed, identity=identity),
                     row["actions"][-1]["evidence"]["ended_at"], min(row["signals"]["ended_at"], finished_at))
        if write["outcome"] == "accepted":
            state["current_identity"] = identity


def compatible_notice(item, expected, effect):
    """A passing substring assertion alone cannot confirm the complete notice."""
    from .interactive_native import notice_fits, notice_text
    if not item or not notice_fits(expected, effect):
        return False
    if item["actual"] is None:
        return not item["passed"]

    actual, planned = notice_text(item["actual"]), notice_text(expected)
    if not item["passed"] and planned == "Saved" and actual == "保存成功":
        return True
    return actual == planned and bool(re.fullmatch(
        r"(?:(?:保存|提交|创建|新增|新建|发布|修改|编辑|更新|操作|删除)(?:已)?成功|成功|"
        r"saved|created|updated|submitted|published|deleted|removed)", actual, re.I | re.A))


def accepted_checks(step, write, entry, after):
    if "result_checks" in step:
        business = {c["id"] for c in step["result_checks"] if c.get("kind", "business") == "business"}
        after = [c for c in after if c["id"] in business]
    if step.get("result_checks") and step["result_checks"][0].get("source") == "midscene-receipt":
        first, *others = step["result_checks"]
        notice = next((c for c in after if c["id"] == first["id"]), None)
        require(compatible_notice(notice, first.get("expected"), step.get("permission", {}).get("effect")) and
                (not others or any(c["id"] == others[0]["id"] and c["passed"] for c in after)) and
                (notice["passed"] or others and step.get("required_for_next") == [others[0]["id"]]), "RESULT")
    decisive = [write["transition"]] if write.get("transition") else step.get("required_for_next")
    require(after and all(c["at"] >= entry["evidence"]["ended_at"] for c in after)
            and (set(decisive) <= {c["id"] for c in after if c["passed"]}
                 if decisive else all(c["passed"] for c in after)), "RESULT")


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
    require(entry and text(subject) and subject == row["object_ref"]
            and number <= len(scope["writes"]) and scope["writes"][number-1] == entry["write"] == write["id"]
            and write["action_id"] == entry["id"] and text(write["actual"])
            and outcome in ("accepted", "rejected", "not-dispatched", "unknown")
            and (outcome == "accepted" and not step.get("expected_rejection") and "readonly_steps" not in step
                 or outcome == "unknown" and "pending_readback" in write and "readonly_steps" in step
                 or rejection_check(row, step) or row["stop"]), "WRITE")
    if "write_targets" in scope:
        target = scope["write_targets"][write["id"]]
        ref = target["object"]
        subjects = state.setdefault("subjects", {})
        require(all(step["permission"][field] == target[field] for field in ("object", "effect"))
                and (ref not in subjects and subject not in subjects.values() if target["effect"] == "create"
                     else subjects.get(ref) == subject), "WRITE_TARGET")
        if outcome == "accepted":
            require(len(traffic) == 1 and traffic[0].get("accepted") is True
                    and traffic[0]["transport"] == "finished", "TRAFFIC")
            subjects[ref] = subject
    else:
        require(subject == state.setdefault("subject", subject), "WRITE")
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
    if "resume_create" in scope:
        resume_effect(row, step, scope, target, state, at, final["at"])
    within(signals["ended_at"], final["at"], row["ended_at"])
    if entry["evidence"]:
        require(at <= entry["evidence"]["started_at"] <= entry["evidence"]["ended_at"] <= final["at"], "WRITE_TIME")
    require(all(c["at"] <= at for c in row["checks"] if c["phase"] == "before"), "PRECONDITION")
    require(same(write["traffic"], traffic) and all(t["write"] == write["id"] for t in traffic), "TRAFFIC")
    if "pending_readback" in write and not row["stop"]:
        if scope.get("write_targets", {}).get(write["id"], {}).get("effect") == "delete":
            require(sum(bool(a.get("write")) for a in row["actions"]) == 1 and entry is row["actions"][-1]
                    and write["pending_readback"].get("expected", {}).get("deletion", {}).get("submit_ms") == write_start,
                    "READBACK")
        require(write_start is not None and all(epoch_ms(t["started_at"]) >= write_start for t in traffic),
                "WRITE_TIME")
    if outcome in ("accepted", "rejected"):
        require(not any(t.get("receipt_state") == "unattributed" for t in signals["traffic"]), "TRAFFIC")
        require(all(t.get("receipt_state", outcome) == outcome for t in traffic), "TRAFFIC")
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
        accepted_checks(step, write, entry, after)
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


DELETE_REFUSAL = re.compile(
    r"删除.{0,12}(?:失败|拒绝|回滚|撤销|[未不]成功|无权|未授权)"
    r"|(?:拒绝|无法|未能|不允许|无权限?|没有权限|未授权|撤销|回滚)(?:本次|此次|该|执行|进行)?删除")


def deletion_evidence(source, request, operation, object_id):
    """Validate the exact deletion independently from a server acknowledgment."""
    d = request["expected"].get("deletion")
    require(isinstance(d, dict) and text(object_id) and d.get("object_id") == object_id == request.get("object_id")
            and text(operation) and d.get("operation_ref") == operation and d.get("title") == request["title"]
            and text(d.get("message")) and re.fullmatch(r"删除成功[!！。]?", d["message"]), "READBACK")
    start, shown = d.get("submit_ms"), d.get("notice_ms")
    require(type(start) is int and type(shown) is int and start < shown <= start + 12000
            and shown <= epoch_ms(source["signals"]["ended_at"]) <= epoch_ms(source["ended_at"]), "READBACK")
    if source.get("verification_actor") in ("codex", "midscene"):
        checks = source.get("checks", [])
        require(source.get("action_receipt_ref") == operation
                and not any(c["phase"] == "before" and c.get("actual") == d["message"] for c in checks)
                and any(c["phase"] == "after" and c.get("actor") == source["verification_actor"]
                        and c.get("passed") is True and c.get("actual") == d["message"]
                        and epoch_ms(c["at"]) >= shown for c in checks), "READBACK")
    for frame in source["signals"].get("feedback", []):
        for event in frame["events"]:
            if event.get("receipt_origin") != "action":
                continue
            message = (event.get("text") or "").strip()
            require(not DELETE_REFUSAL.search(message), "READBACK")
            if re.fullmatch(r"删除成功[!！。]?", message):
                require(message == d["message"], "READBACK")
    traffic = [t for t in source["signals"]["traffic"] if t["write"] or "receipt_state" in t]
    accepted = False
    if traffic:
        event = traffic[0]
        require(len(traffic) == 1 and start <= epoch_ms(event["started_at"]) <= epoch_ms(source["signals"]["ended_at"]),
                "READBACK")
        status = event["http_status"]
        ok = event["transport"] == "finished" and type(status) is int and 200 <= status < 300
        matched = event["write"] == source["write"]["id"]
        accepted = ok and matched and event.get("accepted") is True and event.get("receipt_state", "accepted") == "accepted"
        # First check the sealed step, then the projected source at the end of the lookup.
        actor = source.get("verification_actor") or (source.get("native_readback") or {}).get("verification_actor")
        candidate = event["write"] is None and event.get("receipt_state") == "unattributed"
        observed = (actor in ("codex", "midscene") and event["transport"] in ("pending", "failed", "cancelled", "finished")
                    and (status is None or type(status) is int))
        stalled = (observed and (status is None or 200 <= status < 300)
                   and (event["transport"] == "pending"
                        or event["transport"] == "failed" and event.get("transport_timeout") is True))
        require(accepted or "accepted" not in event and (
            (ok or stalled) and matched and event.get("receipt_state") == "missing"
            or candidate and (ok or observed)), "READBACK")
    require(d.get("network") == ("accepted" if accepted else "unattributed"), "READBACK")
    titles = list(dict.fromkeys([source["write"]["subject"], request["title"]]))
    peers = d.get("peers")
    require(isinstance(peers, list) and [p["title"] for p in peers] == titles, "READBACK")
    seen = {object_id}
    for peer in peers:
        require(isinstance(peer["ids"], list) and isinstance(peer["rows"], list)
                and len(peer["ids"]) == len(peer["rows"]), "READBACK")
        for key, record in zip(peer["ids"], peer["rows"]):
            require(text(key) and key not in seen and record.get("title") == peer["title"]
                    and all(text(record.get(k)) for k in ("type", "source", "published", "region")), "READBACK")
            seen.add(key)
    return {p["title"]: p for p in peers}


def native_lookup(query, pending, actor):
    """Require a new query action, clean filters and every page of the returned set."""
    lookup = query.get("lookup")
    observation = pending.get("reads", {}).get(query["step_id"])
    require(isinstance(lookup, dict) and observation
            and observation.get("native_readback", {}).get("verification_actor") == actor == lookup.get("actor"),
            "READBACK")
    ref = lookup.get("operation_ref")
    actions = [a["evidence"] for a in observation["actions"] if a.get("dispatched")
               and a["evidence"]["receipt"]["ref"] == ref]
    at = lookup.get("completed_at")
    require(text(ref) and ref != pending["operation_ref"] and len(actions) == 1 and text(at)
            and epoch_ms(pending["source"]["signals"]["ended_at"]) <= epoch_ms(actions[0]["started_at"])
            and observation["started_at"] <= actions[0]["started_at"] <= at
            and any(c["phase"] == "after" and c["at"] >= at for c in observation["checks"])
            and lookup.get("result") == "success" and same(lookup.get("filters"), dict(
                title=query["title"], published=["", ""], source="", effective=["", ""])), "READBACK")
    within(observation["started_at"], at, observation["ended_at"])
    size, ids = lookup.get("page_size"), query["ids"]
    require(type(size) is int and size > 0 and isinstance(ids, list) and same(lookup.get("total"), len(ids)),
            "READBACK")
    pages = [dict(number=1+i//size, ids=ids[i:i+size]) for i in range(0, max(1, len(ids)), size)]
    require(same(lookup.get("pages"), pages), "READBACK")


def verify_readback_original(pending, row, closure, read, hashes):
    """Replay only the declared same-attempt reads, independent of the host verdict."""
    source, target, refs = pending["source"], pending["target"], pending["refs"]
    write = source["write"]
    request = write["pending_readback"]
    expected = request.get("expected")
    ids, title, prior = request["steps"], request["title"], write["subject"]
    effect = target["effect"]
    ref = closure.get("evidence_ref")
    name = f"interactive-readback-{source['sequence']:02}.json"
    require(isinstance(ref, dict) and ref.get("file") == name and isinstance(expected, dict), "READBACK")
    facts = read(name)
    require(ref.get("sha256") == hashes[name] and isinstance(facts, dict), "READBACK")
    expected_binding = dict(run_id=row["run_id"], plan_sha256=row["plan_sha256"], request_sha256=row["request_sha256"],
                            binding=row["binding"], source_step_id=source["step_id"], prior_records=refs,
                            id=write["id"], action_id=write["action_id"], operation_ref=pending["operation_ref"],
                            object_id=closure["object_id"], readonly_steps=ids)
    require(all(same(facts.get(key), value) for key, value in expected_binding.items()), "READBACK")
    within(row["started_at"], facts["observed_at"], row["ended_at"])
    fields = ("source", "type", "published")
    peers = (deletion_evidence(source, request, pending["operation_ref"], closure["object_id"])
             if effect == "delete" else None)
    queries = facts.get("queries")
    require(all(text(expected.get(key)) for key in fields)
            and (effect == "delete" or re.fullmatch(r"[a-f0-9]{64}", expected.get("body_sha256", "")))
            and isinstance(queries, list) and queries and [q["step_id"] for q in queries] == expected.get("query_steps"),
            "READBACK")
    from .original_peers import same_peers
    seen, lookups, pos = set(), set(), 0
    for query in queries:
        key = query["step_id"]
        require(key in ids and ids.index(key) >= pos and query["complete"] is True
                and query["title"] in (title, prior) and isinstance(query["rows"], list), "READBACK")
        pos = ids.index(key)
        seen.add(query["title"])
        if effect == "delete":
            if source.get("verification_actor") in ("codex", "midscene"):
                native_lookup(query, pending, source["verification_actor"])
                reference = query["lookup"]["operation_ref"]
                require(reference not in lookups, "READBACK")
                lookups.add(reference)
            peer = peers[query["title"]]
            require(same_peers(peer, query), "READBACK")
        elif query["title"] != title:
            if "original_peers" in expected:
                require(effect == "edit" and same_peers(expected["original_peers"], query), "READBACK")
            else:
                require(query["ids"] == [] and query["rows"] == [], "READBACK")
        else:
            require(query["ids"] == [closure["object_id"]] and len(query["rows"]) == 1, "READBACK")
            hit = query["rows"][0]
            require(hit["title"] == title and all(hit[k] == expected[k] for k in fields), "READBACK")
    require({prior, title} <= seen, "READBACK")
    if effect == "edit":
        form = facts.get("form")
        require(isinstance(form, dict) and form.get("step_id") == expected.get("form_step") in ids
                and form.get("title") == title and all(form.get(k) == expected[k] for k in ("source", "type", "body_sha256")),
                "READBACK")
    return queries


def deletion_document(pending, binding, index, frame):
    """An action mark is shared by every frame. Only a bound main document qualifies."""
    source = pending["source"]
    origin = (frame.get("document") or {}).get("timeOrigin")
    if (frame.get("frame", False) is not None or not tick(origin) or not same(frame.get("binding"), binding)
            or frame.get("step_id") != source["step_id"]):
        return False
    if "feedback_document" in pending:
        return same(pending["feedback_document"], dict(frame_index=index, timeOrigin=origin))
    # Legacy observations lack a direct link. Only use an independently
    # corroborated main document spanning the write and the native read.
    images = [item for item in source.get("images", []) if item["point"] in ("pre_submit", "final")]
    return (sum(view.get("frame", False) is None for view in source["signals"]["feedback"]) == 1
            and {item["point"] for item in images} == {"pre_submit", "final"}
            and all(item.get("document_time_origin") == origin for item in images))


def chrome_deletion_trace(trace, operation, binding):
    """A Chrome snapshot has an independent reference and no SDK frame clock."""
    if not isinstance(trace, dict):
        return False
    host = trace.get("host")
    refs = [trace.get(k) for k in ("before_ref", "execution_ref", "action_receipt_ref")]
    digest = trace.get("snapshot_sha256")
    return (trace.get("native_version") == 2 and trace.get("tool") == "take_snapshot"
            and type(trace.get("pageId")) is int and trace["pageId"] == binding.get("pageId")
            and isinstance(host, dict) and host.get("source") == "chrome-devtools-mcp" and text(host.get("version"))
            and isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest) and "receipt_frame" not in trace
            and all(text(ref) for ref in refs) and len(set(refs)) == 3 and refs[-1] == operation)


def current_deletion_notice(pending, deletion, binding):
    """Recheck original signals, including baseline-only nodes absent from findings."""
    from .native_results import receipt_times, visible_at_capture

    source = pending["source"]
    if source.get("object_id", source["object_ref"]) != source["object_ref"]:
        return False, None
    observed = False
    matches = []
    native = source.get("native_readback") or source
    trace = native.get("native_trace")
    if "native_trace" not in native:
        trace = ()
    elif native.get("verification_actor") == "codex":
        if (native.get("action_receipt_ref") != deletion.get("operation_ref")
                or not chrome_deletion_trace(trace, deletion.get("operation_ref"), binding)):
            return False, None
        trace = ()
    elif (not isinstance(trace, list) or not all(isinstance(item, dict) for item in trace)
          or ("verification_actor" in native and native["verification_actor"] != "midscene")):
        return False, None
    sampled = any("receipt_frame" in item for item in trace)
    # Older frame-only checks omit the actor. Only the full, ordered SDK
    # receipt pair below can establish their clock. Publication checks actor.
    if "native_trace" in native and "verification_actor" not in native and not sampled:
        return False, None
    if sampled:
        times = receipt_times(trace)
        start, shown = deletion.get("submit_ms"), deletion.get("notice_ms")
        if (not times or type(start) is not int or type(shown) is not int
                or not start < shown <= times[0] <= start + 12000):
            return False, None
    for fi, frame in enumerate(source["signals"].get("feedback", [])):
        old = {item.get("node") for item in frame.get("baseline", [])
               if item.get("visible") and item.get("text") == deletion["message"]}
        observed |= bool(old)
        actions = frame.get("actions")
        for ei, event in enumerate(frame["events"]):
            if not event.get("visible") or event.get("text") != deletion["message"]:
                continue
            observed = True
            if (actions and tick(event.get("at_ms")) and tick(actions[-1].get("at_ms"))
                    and event["at_ms"] <= actions[-1]["at_ms"]):
                old.add(event.get("node"))
            if (type(event.get("node")) is int and event["node"] not in old
                    and deletion_document(pending, binding, fi, frame)
                    and frame["channels"][event["channel"]]["kind"] in ("success", "notification", "toast", "message")
                    and event.get("receipt_origin") in ("action", "unbound") and event.get("in_dialog") is False
                    and (sampled or event.get("wall_ms") == deletion["notice_ms"])
                    and actions and tick(event.get("at_ms")) and tick(actions[-1].get("at_ms"))
                    and event["at_ms"] > actions[-1]["at_ms"]):
                if (event.get("wall_ms") != deletion["notice_ms"]
                        or sampled and not visible_at_capture(frame["events"], ei, times[0])):
                    return False, None
                matches.append((fi, ei))
    return not observed or len(matches) == 1, matches[0] if len(matches) == 1 else None


def old_notice_cleared(frames, frame_index, event, invoked):
    """Only a distinct baseline node seen retiring before this click can be excluded."""
    from .interactive_native import notice_text

    message = notice_text(event["text"])

    def matching(item):
        return item.get("visible") and item.get("receipt_match", notice_text(item.get("text")) == message)

    frame = frames[frame_index]
    marked = frame["actions"][-1]["at_ms"]
    if frame["coverage"].get("gap") or "baseline" not in frame:
        return False
    for view in frames:
        if any(item is not event and matching(item) for item in view["events"]):
            return False
        for prior in view.get("baseline", ()):
            if not matching(prior):
                continue
            node = prior.get("node")
            if view is not frame or type(node) is not int or node == event["node"]:
                return False
            if not any(type(item.get("node")) is int and item["node"] == node
                       and item.get("visible") is False and item.get("change") in ("hidden", "removed")
                       and item["at_ms"] < marked and type(item.get("wall_ms")) is int
                       and 0 < item["wall_ms"] < invoked for item in frame["events"]):
                return False
    return True


def native_success_position(row, step, effect):
    """The proof belongs to the dispatch, not to a screenshot or a transport status."""
    from .case_results import _matches
    from .interactive_native import native_items
    from .native_results import dual_checks

    native = row.get("native_readback")
    if (not native or "receipt_conflict" in native or effect not in ("create", "edit")
            or not dual_checks(step.get("result_checks")) or row["stop"]
            or native.get("object_id") != row["object_ref"] or row["object_ref"] != row["write"]["subject"]):
        return None
    # Reuse the SDK frame interval, visibility at capture, actor, action
    # receipt and exact pairing with the live title. Never infer an omitted read.
    try:
        native_items(row, step)
    except ValueError:
        return None
    first = step["result_checks"][0]
    notice = next((r for r in native["results"] if r["result_id"] == first["id"]), None)
    if (not notice or notice.get("source") != "midscene-receipt" or notice.get("wait") != "receipt"
            or notice["status"] != "passed" or first.get("compare", "equal") not in ("equal", "contains")
            or not _matches(first, notice["actual"], row["step_id"])
            or not compatible_notice(dict(actual=notice["actual"], passed=True), first["expected"], effect)):
        return None

    doc = native.get("notice_document") or {}
    frames = row["signals"]["feedback"]
    message = notice["actual"]
    matches = [(fi, ei) for fi, frame in enumerate(frames) for ei, e in enumerate(frame["events"])
               if e.get("visible") and e.get("text") == message]
    if len(matches) != 1:
        return None
    fi, ei = matches[0]
    frame = frames[fi]
    event = frame["events"][ei]
    origin = (frame.get("document") or {}).get("timeOrigin")
    if (not tick(origin) or not same(doc, dict(frame_index=fi, timeOrigin=origin))
            or frame.get("frame", False) is not None or not same(frame.get("binding"), row["binding"])
            or frame.get("step_id") != row["step_id"] or event.get("change") not in ("added", "shown", "changed")
            or frame["channels"][event["channel"]]["kind"] not in ("success", "toast", "notification", "message")
            or event.get("in_dialog") is not False or event.get("receipt_origin") not in ("action", "unbound")
            or not complete_frame(frame, ["observe"] + [a["kind"] for a in marked_actions(row)])
            or event["at_ms"] <= frame["actions"][-1]["at_ms"]):
        return None
    invoked = row["actions"][-1]["evidence"]["receipt"]["execution"]["start_ms"]
    if not old_notice_cleared(frames, fi, event, invoked):
        return None
    ref = dict(frame_index=fi, event_index=ei)
    if any(image.get("feedback_ref") is not None and not same(image["feedback_ref"], ref)
           for image in row["images"] if image["point"] == "receipt"):
        return None
    return fi, ei


def confirm_notice(source, position, recommendation):
    """Annotate only the independently identified event, never the entire step."""
    matches = [item for item in source["findings"] if item["source"] == "网页提示"
               and item["status"] == "pending" and (item["frame_index"], item["frame_event_index"]) == position]
    if len(matches) != 1:
        return
    matches[0].update(status="note", recommendation=recommendation)
    feedback = source["monitoring"]["feedback"]
    if feedback["status"] == "detected" and all(
            item["status"] == "note" for item in source["findings"] if item["source"] in ("网页提示", "原生弹框")):
        source["monitoring"] = dict(source["monitoring"], feedback=dict(feedback, status="clear"))


def seed_pending(state, pending, keys):
    """Rebind only the lookup context. The older operation keeps its own receipt."""
    row, target, refs = pending["source"], pending["target"], pending["refs"]
    stable, record = pending["object_id"], pending["record"]
    write, action = row["write"], row["actions"][-1]
    request = write["pending_readback"]
    ids, expected = request["steps"][1:], request["expected"]
    obj = target["object"]
    require(not row["stop"] and row["stage"] == keys["stage"] and row["run_id"] != keys["run_id"]
            and write["outcome"] == "unknown" and action["dispatched"] and action["disposition"] == "dispatched"
            and action["id"] == write["action_id"] and action["write"] == write["id"] and target["effect"] == "edit"
            and text(stable) and request["object_id"] == stable and record["title"] == row["object_ref"]
            and len(refs) in (1, 2) and ids and expected["form_step"] in ids
            and all(step in ids for step in expected["query_steps"]), "READBACK")
    context = dict(keys, object_ref=row["object_ref"])
    prior = {k: row[k] for k in ("run_id", "plan_sha256", "request_sha256")}
    prior["records"] = refs
    state.setdefault("selection_records", {})[obj] = dict(id=stable, record=record, scope=context, sequence=0)
    state.setdefault("readback_ids", {})[obj] = stable
    state["readback"] = dict(source=dict(row, sequence=0,
        verification_actor=row.get("native_readback", {}).get("verification_actor")), target=target,
        refs=[prior], matched=False, prior=prior, operation_ref=action["evidence"]["receipt"]["ref"])


def reconcile_readback(row, step, item, scope, state, read):
    """Replay the append-only suffix without rewriting any dispatch or natural receipt."""
    pending = state.get("readback")
    write = row["write"]
    closure = row.get("reconciliation")
    if not pending:
        require("reconciliation" not in row, "READBACK")
        if not write or "pending_readback" not in write:
            if (not write and not row.get("stop") and row.get("native_readback")
                    and any(a.get("dispatched") for a in row.get("actions", []))):
                state.setdefault("selection_reads", {})[row["step_id"]] = row
            return
        request = write["pending_readback"]
        require(isinstance(request, dict) and request.get("steps") == step.get("readonly_steps")
                and request["steps"] and write["outcome"] == "unknown" and not step.get("expected_rejection")
                and "write_targets" in scope and not step.get("autosave"), "READBACK")
        if row["stop"]:
            return
        target = scope["write_targets"][write["id"]]
        entry = row["actions"][-1]
        traffic = [t for t in row["signals"]["traffic"] if t["write"] or "receipt_state" in t]
        if target["effect"] == "delete":
            deletion_evidence(row, request, entry["evidence"]["receipt"]["ref"], request.get("object_id"))
        require(entry["disposition"] == "dispatched" and entry.get("write") == write["id"]
                and (target["effect"] == "delete" or not traffic and target["effect"] in ("create", "edit") or
                     len(traffic) == 1 and traffic[0]["write"] == write["id"] and traffic[0].get("accepted") is True
                     and traffic[0].get("receipt_state", "accepted") == "accepted"
                     and traffic[0]["transport"] == "finished" and 200 <= traffic[0]["http_status"] < 300
                     and traffic[0]["started_at"] >= entry["evidence"]["started_at"]), "READBACK")
        guards = [p for p in row.get("effect_checks", []) if p.get("action") == entry["id"]]
        require(guards and guards[0]["phase"] == "before", "READBACK")
        title = request["title"]
        before = guards[0]["fields"]
        number = state["writes"]
        expected = write["subject"]
        if state.get("continuation", {}).get("edited"):
            expected = state["continuation"]["edited"]
        prefix = scope.get("resume_prefix", []) if "resume_create" in scope else []
        for prior in [*prefix, *(scope["write_targets"][key] for key in scope["writes"][:number])]:
            if target["object"] == prior["object"] and "rename" in prior:
                change = prior["rename"]
                require(expected.count(change["from"]) == 1, "READBACK")
                expected = expected.replace(change["from"], change["to"])
        from .native_results import dual_checks
        paired = (target["effect"] != "delete" and row.get("native_readback", {}).get("verification_actor") == "midscene"
                  and dual_checks(step.get("result_checks")))
        if (target["effect"] != "delete" and step.get("result_checks")
                and step["result_checks"][0].get("source") == "midscene-receipt"):
            first = step["result_checks"][0]
            notice = next((c for c in row["checks"] if c["phase"] == "after" and c["id"] == first["id"]), None)
            require(compatible_notice(notice, first.get("expected"), target["effect"]), "READBACK")
        missed = paired and any(c["phase"] == "after" and c["id"] == step["checks"][0] and c["actual"] is None
                                for c in row["checks"])
        require(text(title) and title == expected and all(c["passed"] or
                (missed and c["phase"] == "after" and c["id"] == step["checks"][0]) for c in row["checks"])
                and (not paired or any(c["phase"] == "after" and c["id"] == step["checks"][1] and c["actual"] == title
                                      for c in row["checks"]))
                and (target["effect"] == "delete" or any(c["phase"] == "after" and c["actual"] == title
                                                        for c in row["checks"])), "READBACK")
        if "original_peers" in request["expected"]:
            from .original_peers import valid_peers
            from .visible_identity import linked
            peers = request["expected"]["original_peers"]
            prior = state.get("selection_records", {}).get(target["object"])
            stable = request.get("object_id")
            require(target["effect"] == "edit" and row.get("native_readback") and title != row["object_ref"]
                    and isinstance(peers, dict)
                    and linked(prior, row, state.get("selection_reads", {}).get(peers.get("step_id")), peers, stable)
                    and valid_peers(peers, stable, row["object_ref"], prior["record"]), "READBACK")
        account = before["account"]["actual"]
        accounts = state.setdefault("readback_accounts", {})
        require(accounts.setdefault(target["object"], account) == account, "READBACK")
        fields = dict(object=title, account=account, state=step["effect_guard"]["state"])
        if target["effect"] == "delete":
            if "native_readback" in row:
                stable = request["object_id"]
                require(state.get("readback_ids", {}).get(target["object"], stable) == stable, "READBACK")
                if "selection" in before["identity"]:
                    from .visible_identity import selected
                    link = before["identity"]["selection"]
                    require(isinstance(link, dict) and selected(
                        state.get("selection_records", {}).get(target["object"]), row,
                        state.get("selection_reads", {}).get(link.get("step_id")), before, stable), "READBACK")
                else:
                    require(stable == before["identity"]["actual"], "READBACK")
            fields["identity"] = state.get("readback_visible", {}).get(target["object"],
                                                                       before["identity"]["actual"])
        guard_fields(row, step, guards[0], "before", scope["writes"][number-1:], fields,
                     row["signals"]["started_at"], entry["evidence"]["started_at"])
        if target["effect"] == "create":
            identity = guards[-1]["fields"]["identity"]["actual"]
            guard_fields(row, step, guards[-1], "after", scope["writes"][number:], dict(object=title, identity=identity),
                         entry["evidence"]["ended_at"], row["ended_at"])
            state.setdefault("readback_visible", {})[target["object"]] = identity
        state["readback"] = dict(source=item, target=target, refs=[item["source_record"]], matched=False,
                                 origin=row, missed_notice=missed,
                                 clock=state.pop("first_return", None),
                                 operation_ref=entry["evidence"]["receipt"]["ref"])
        if paired and not missed and not state.get("legacy_readback"):
            state["readback"]["notice_position"] = native_success_position(row, step, target["effect"])
        native = row.get("native_readback", {})
        if "feedback_document" in native:
            state["readback"]["feedback_document"] = native["feedback_document"]
        return
    source, target, refs = pending["source"], pending["target"], pending["refs"]
    original = source["write"]
    request = original["pending_readback"]
    ids = request["steps"]
    if pending.get("prior"):
        ids = ids[1:]
        if not pending.get("started") and row["step_id"] != ids[0]:
            require(not write and not closure and not any(a.get("write") for a in step["actions"]), "READBACK")
            return
        pending["started"] = True
    require(not write and not step.get("credential_entry") and not any(a.get("write") for a in step["actions"])
            and not step.get("autosave") and step.get("permission", {}).get("effect", "read") == "read"
            and step.get("permission", {}).get("object", target["object"]) == target["object"]
            and row["step_id"] == ids[len(refs)-1], "READBACK")
    if row["stop"]:
        require(closure is None, "READBACK")
        return
    after = [c for c in row["checks"] if c["phase"] == "after"]
    require(source["object_ref"] == row["object_ref"] and after and all(c["passed"] for c in after)
            and all(a["disposition"] in ("skipped", "dispatched") for a in row["actions"]), "READBACK")
    if source.get("verification_actor") in ("codex", "midscene"):
        require(all(c["actor"] == source["verification_actor"] for c in after), "READBACK")
        pending.setdefault("reads", {})[row["step_id"]] = row
    pending["matched"] |= any(c["actual"] == c["expected"] == request["title"] for c in after)
    if len(refs) < len(ids):
        require("reconciliation" not in row, "READBACK")
        refs.append(item["source_record"])
        return
    require(pending["matched"] and isinstance(closure, dict) and closure.get("steps") == ids
            and closure.get("basis") == "durable_readback" and closure.get("prior_records") == refs
            and closure.get("subject") == original["subject"] and closure.get("id") == original["id"]
            and text(closure.get("actual")) and text(closure.get("object_id")), "READBACK")
    pending["queries"] = verify_readback_original(pending, row, closure, read, state["files"])
    stable = closure["object_id"]
    identities = state.setdefault("readback_ids", {})
    require(request["object_id"] in (None, stable) and
            all((key == target["object"]) == (value == stable) for key, value in identities.items()), "READBACK")
    deletion = target["effect"] == "delete"
    position = None
    if deletion and source.get("verification_actor") in ("codex", "midscene"):
        proven, position = current_deletion_notice(pending, request["expected"]["deletion"], row["binding"])
        if not proven:
            # Older executors could seal a complete lookup despite a stale notice.
            # Preserve the raw ledger and queries without crediting a confirmation.
            source["status"] = "unknown"
            source["decision_reason"] += " · 无法唯一确认本次删除成功提示，结果未知，禁止重删"
            del state["readback"]
            return
    if pending.get("prior"):
        from .visible_identity import track
        obj = target["object"]
        selected = track(state["selection_records"][obj], row, target, stable, request["title"], pending["queries"])
        require(selected and stable == identities[obj], "READBACK")
        state["selection_records"][obj] = selected
        state.pop("selection_reads", None)
        item["prior_reconciliation"] = dict(run_id=source["run_id"], step_id=source["step_id"],
            id=original["id"], object_id=stable, evidence_ref=closure["evidence_ref"])
        del state["readback"]
        return
    if not deletion and pending.get("origin", {}).get("native_readback"):
        from .visible_identity import track
        records = state.setdefault("selection_records", {})
        records[target["object"]] = track(records.get(target["object"]), pending["origin"], target, stable,
                                           request["title"], pending["queries"])
        if "chrome_continuation" in scope:
            require(records[target["object"]], "CHROME_CONTINUATION")
    state.pop("selection_reads", None)
    identities[target["object"]] = stable
    state["subjects"][target["object"]] = original["subject"]
    if target["effect"] == "create" and scope.get("resume_cancelled", {}).get("write") == original["id"]:
        state["current_identity"] = state["readback_visible"][target["object"]]
    source["reconciliation"] = dict(closure, final_record=item["source_record"])
    no_receipt = deletion and request["expected"]["deletion"]["network"] == "unattributed"
    if deletion:
        source["decision_reason"] += " · 业务删除成功 · 接口受理" + ("未知" if no_receipt else "已确认")
    source["write_state"] = "deleted" if deletion else "accepted"
    if not no_receipt:
        source["write_result"]["acceptance"] = "accepted"
    if deletion and source.get("verification_actor") in ("codex", "midscene"):
        confirm_notice(source, position, "本次删除成功提示与同一对象的独立查回一致")
    elif "notice_position" in pending:
        confirm_notice(source, pending["notice_position"], "本次原生成功提示与同一对象的独立查回一致")
    elif state.pop("readback_success", False) and not no_receipt and not pending.get("missed_notice"):
        # The source observation was pending at capture time. Classify only
        # the projected notice after the same object is durably confirmed.
        source["findings"][0].update(status="note", recommendation="原图中的成功提示、受理回执和独立查回一致")
        source["monitoring"] = dict(source["monitoring"], feedback=dict(source["monitoring"]["feedback"], status="clear"))
    source["status"] = "failed" if any(f["status"] == "failed" for f in source["findings"]) else "passed"
    if pending.get("missed_notice") and source["status"] == "passed":
        source.update(status="blocked", reason="稳定结果已查回，缺少本次即时提示的原生核验")
    source["decision_reason"] += (" · 独立查回 " + " → ".join(ids) + " · " + closure["actual"]
                                  + " · 对象 " + stable + (" · 无可归属网络回执" if not original["traffic"] else ""))
    del state["readback"]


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


def receipt_gap(row, action):
    # Only the failed original capture, never a later substitute or a review refusal.
    images = [i for i in row["images"] if i["point"] == "receipt"]
    require(len(images) == 1 and action["dispatched"] and action is row["actions"][-1], "RECEIPT_IMAGE")
    image = images[0]
    onsite = image["onsite"]
    reason = image["missing_reason"]
    timeout = reason == "Playwright timed out while capturing the business page"
    require((timeout or reason == "未覆盖当前文档，可能只有视口或控件")
            and image["full_page"] and image["object_ref"] == row["write"]["subject"]
            and image["moment_ref"] == f'receipt:{row["step_id"]}:{action["id"]}'
            and onsite["decision"] == "missing" and onsite["reason"] == reason
            and not image.get("visual_review") and tick(image["document_time_origin"])
            and same(onsite["checked_origin"], image["document_time_origin"])
            and bool(image.get("path")) != timeout and ("completed_at" in image) != timeout
            and any(f["source"] == "回执取证" and f["status"] == "insufficient"
                    and f["occurrence_id"] == image["request_id"] for f in row["findings"]), "RECEIPT_IMAGE")
    within(action["evidence"]["ended_at"], image["requested_at"], image["captured_at"])
    within(image["captured_at"], image.get("completed_at", image["captured_at"]), onsite["at"])
    within(image["captured_at"], onsite["at"], row["ended_at"])
    require(all(c["at"] >= onsite["at"] for c in row["checks"] if c["phase"] == "after"), "RECEIPT_IMAGE")
    return onsite["at"]


def final_gutter_gap(row, action, receipt_end):
    """A narrow exception for a proven capture fault after a dispatched pending write."""
    images = [i for i in row["images"] if i["point"] == "final"]
    require(len(images) in (1, 2) and row["write"].get("pending_readback")
            and action == row["actions"][-1] and action["dispatched"]
            and any(c["phase"] == "after" for c in row["checks"])
            and all(c["actor"] == "playwright" and c["passed"] for c in row["checks"]), "FINAL_IMAGE")
    first, last = images[0], images[-1]
    origin = first.get("document_time_origin")
    require(tick(origin) and not first.get("repair_of"), "FINAL_IMAGE")
    lower = max(receipt_end, *(c["at"] for c in row["checks"] if c["phase"] == "after"))
    for image in images:
        a, b = image.get("document_extent"), image.get("document_extent_after")
        event = image.get("onsite", {})
        require(a and b and image.get("path") and not image.get("visual_review") and image["full_page"]
                and image["object_ref"] == row["write"]["subject"] and image.get("moment_ref") == "final"
                and image.get("missing_reason") == event.get("reason") == "未覆盖当前文档，可能只有视口或控件"
                and not event.get("repair_error") and image.get("document_time_origin") == origin == b["origin"]
                and a["dpr"] == b["dpr"] > 0 and a["viewport"] == b["viewport"]
                and a["viewportHeight"] == b["viewportHeight"] > 0
                and 0 < a["clientWidth"] < a["viewport"] and b["clientWidth"] == b["viewport"]
                and image["width"] == a["width"] == a["clientWidth"] * a["dpr"]
                and b["width"] == b["viewport"] * b["dpr"] and a["width"] + 2 < b["width"]
                and image["height"] == a["height"] >= b["height"] > a["viewportHeight"] * a["dpr"],
                "FINAL_IMAGE")
        within(lower, image["requested_at"], image["captured_at"])
        lower = within(image["completed_at"], event["at"], row["ended_at"])
        if image is not last:
            require(event["decision"] == "retake" and text(event["repair"])
                    and last.get("repair_of") == first["request_id"] and last.get("original_origin") == origin,
                    "FINAL_IMAGE")
            lower = within(lower, event["repaired_at"], row["ended_at"])
    require(last["onsite"]["decision"] == "missing" and last["onsite"].get("checked_origin") == origin
            and any(f["source"] == "最终取证" and f["status"] == "insufficient"
                    and f["occurrence_id"] == last["request_id"] for f in row["findings"]), "FINAL_IMAGE")


def pages(folder, row, state, write_start, visual=False):
    require(isinstance(row["images"], list) and row["images"], "CAPTURE")
    points = {}
    for image in row["images"]:
        require(all(image[k] == row[k] for k in ("run_id", "stage", "branch_id", "case_id", "attempt_ref", "step_id"))
                and text(image["point"]) and image["full_page"] is (image["point"] != "locator")
                and not image.get("data_uri") and text(image["object_ref"]), "IMAGE")
        within(row["started_at"], image["requested_at"], row["ended_at"])
        onsite = image.get("onsite") or {}
        if onsite.get("auxiliary"):
            require(onsite["auxiliary"] is True and text(image["request_id"]) and text(image.get("moment_ref"))
                    and (image["point"] != "receipt" or row["write"] and
                         image["moment_ref"] == f'receipt:{row["step_id"]}:{row["write"]["action_id"]}'), "IMAGE_GAP")
            require(not visual and image["full_page"] and image["point"] not in points
                    and not image.get("visual_review") and not image.get("repair_of")
                    and onsite["decision"] == "missing" and text(image["missing_reason"])
                    and onsite["reason"] == image["missing_reason"] and tick(image["document_time_origin"])
                    and same(onsite["checked_origin"], image["document_time_origin"]), "IMAGE_GAP")
            within(image["requested_at"], image["captured_at"], onsite["at"])
            within(image["captured_at"], image.get("completed_at", image["captured_at"]), onsite["at"])
            within(image["captured_at"], onsite["at"], row["ended_at"])
            # An attempt satisfies timing only. It cannot serve as a visual proof.
            points[image["point"]] = dict(image, completed_at=onsite["at"])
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
        if onsite.get("auxiliary") or (image["point"] == "final" and image.get("missing_reason") and not row["stop"]):
            require(same(json.loads(raw), {k: v for k, v in image.items() if k != "onsite"}), "FINAL_IMAGE")
        if image["point"] in ("receipt", "notice"):
            recorded = json.loads(raw)
            if image.get("onsite", {}).get("decision") == "missing" and image["point"] == "receipt":
                require(same(recorded, {k: v for k, v in image.items() if k != "onsite"}), "RECEIPT_IMAGE")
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
            if not visual and onsite.get("decision") == "pending":
                require(not image.get("visual_review") and not image.get("repair_of")
                        and same(json.loads(raw), {k: v for k, v in image.items() if k != "onsite"}), "IMAGE_REVIEW")
            else:
                require(onsite["decision"] == "verified" and text(image["visual_review"]["context"]), "IMAGE_REVIEW")
            points[image["point"]] = image
    if not row["stop"] and not row["write"]:
        require(set(points) & {"ordinary", "query", "final", "failure"}, "FINAL_IMAGE")
    if row["write"]:
        action = next(a for a in row["actions"] if a.get("write"))
        before = points.get("pre_submit")
        require(before and before["object_ref"] == row["write"]["subject"], "BEFORE_IMAGE")
        if action["evidence"]:
            require(before["completed_at"] <= action["evidence"]["started_at"], "BEFORE_IMAGE")
        if row["write"]["outcome"] == "accepted" or not row["stop"]:
            receipt = points.get("receipt")
            if receipt:
                require(receipt["object_ref"] == row["write"]["subject"]
                        and receipt["captured_at"] >= action["evidence"]["ended_at"], "RECEIPT_IMAGE")
                end = receipt["completed_at"]
            else:
                end = receipt_gap(row, action)
            if not row["stop"]:
                final = points.get("final") or points.get("failure")
                if final:
                    require(final["captured_at"] >= end, "FINAL_IMAGE")
                else:
                    final_gutter_gap(row, action, end)
            if not receipt or receipt.get("missing_reason"):
                return "gap"
        if action["dispatched"]:
            receipt = points.get("receipt")
            # Old seals predate feedback references. Retain their exact fields.
            if receipt and "feedback_ref" in receipt:
                return "observed" if feedback_during_capture(row, receipt, write_start) else "gap"


# Apply the same name checks to sealed actions as to newly dispatched actions.
RESTRICTED = re.compile(
    r"密码|口令|凭据|令牌|密钥|账号|帐号|用户名|登录名|(?:验证|恢复|认证|备份|登录|重置|安全|找回)(?:代)?码|"
    r"passw(?:or)?d|passcode|token|secret|cookie|authorization|credential|"
    r"(?:api|private|access)[_ .-]?key|user[_ .-]?name|account|session[_ .-]?id|"
    r"(?:recovery|backup|login|reset|verification|auth(?:enticator|entication)?|one[_ .-]?time|two[_ .-]?factor)[_ .-]?code|"
    r"(?:^|[^a-z])(?:auth|otp|totp|mfa|2fa|pin)(?:$|[^a-z])|"
    r"(?:sms|email|login|auth)[_ .-]?(?:totp|otp)|"
    r"(?:^|[^a-z])(?:otp|totp|mfa|2fa|pin)[_ .-]?(?:code|value)", re.I)


def business_data(row, step, scope):
    """Project only the frozen adapter's display fields after validating actor receipts."""
    fields = {}
    confirmed_empty = False
    missing = False
    for action in row["actions"]:
        if "business_data" not in action:
            missing |= action["disposition"] != "skipped"
            continue
        data = action["business_data"]
        typing = action["kind"] in ("fill", "type_text")
        require(scope.get("poc") and not step.get("credential_entry") and not action.get("secret")
                and action["disposition"] == "dispatched" and action["dispatched"] and action["evidence"]
                and not any(RESTRICTED.search(key) for key in (row["step_id"], action["id"], action.get("value_ref", "")))
                and isinstance(data, dict) and len(data) <= 1, "BUSINESS_DATA")
        if not data:
            require(not typing, "BUSINESS_DATA")
            confirmed_empty = True
            continue
        label, value = next(iter(data.items()))
        require(text(label) and not RESTRICTED.search(label)
                and (isinstance(value, str) if typing else action["kind"] in ("click", "press_key")
                     and (type(value) in (str, int, bool) or type(value) is float and math.isfinite(value))), "BUSINESS_DATA")
        name, n = label, 1
        while name in fields:
            n += 1
            name = f"{label}（{n}）"
        fields[name] = value
    if fields or confirmed_empty and not missing:
        return fields


def first_return(row, invoked, step=None):
    """Use the verified dispatch time, same-action visual event and Playwright creation guard."""
    returned = row["first_return_ms"]
    guards = [p for p in row.get("effect_checks", []) if p.get("phase") == "after"]
    if row["stop"] or type(invoked) is not int or type(returned) is not int or len(guards) != 1:
        return
    identity = guards[0].get("fields", {}).get("identity", {}).get("actual")
    if not text(identity) or not invoked <= returned <= epoch_ms(guards[0]["at"]):
        return
    clock = dict(submit_ms=invoked, return_ms=returned, identity=" ".join(identity.split()))
    from .native_results import dual_checks
    if dual_checks((step or {}).get("result_checks")):
        # The full-page screenshot can outlast a valid native sample. Neither
        # its start nor the later title can replace the original frozen pair.
        from .interactive_native import native_items
        if (not guards[0].get("verified") or any(not c["passed"] for c in row["checks"])
                or any(f["status"] == "failed" for f in row["findings"])
                or not row.get("native_readback")):
            return
        try:
            native_items(row, step)
        except ValueError:
            return
        if row["actions"][-1]["evidence"]["receipt"]["execution"]["start_ms"] == invoked:
            return clock
        return
    if len(row["findings"]) != 1 or row["monitoring"].get("verdict"):
        return
    signal = row["findings"][0]
    if signal["source"] != "网页提示" or signal["status"] != "pending":
        return
    fi, ei = signal["frame_index"], signal["event_index"]
    frame = row["signals"]["feedback"][fi]
    event = frame["events"][ei]
    if (frame["channels"][event["channel"]]["kind"] != "success"
            or not recorded_success(row, fi, ei, invoked)
            or event.get("text") == "（受控内容）" or event.get("receipt_origin") not in ("action", "unbound")):
        return
    return clock


def project(folder, row, spec, step, scope, basis, state, read):
    children, write_start = actions(row, step, state, read)
    monitor(row, basis, step, write_start)
    late_responses(row, state)
    if scope.get("poc"):
        require(all(c["private"] is False for c in row["checks"]), "POC_ORIGINAL")
    failed, values = checks(row, step)
    verify_write(row, step, state, scope, read, write_start)
    pending = (row["write"] or {}).get("pending_readback")
    # 原生删除留待同路线查回后核实，截图和接口均不替代页面事实。
    from .native_results import dual_checks
    native_notice = "native_readback" in row and dual_checks(step.get("result_checks"))
    if (pending and (not native_notice or state.get("legacy_readback"))
            and not ("native_readback" in row and "deletion" in pending.get("expected", {}))
            and row["write"]["traffic"] and not row["stop"] and not row["monitoring"].get("verdict") and len(row["findings"]) == 1):
        notice = row["findings"][0]
        if notice["source"] == "网页提示" and notice["status"] == "pending":
            fi, ei = notice["frame_index"], notice["event_index"]
            frame = row["signals"]["feedback"][fi]
            event = frame["events"][ei]
            state["readback_success"] = (frame["channels"][event["channel"]]["kind"] == "success"
                                         and recorded_success(row, fi, ei, write_start))
    if row["write"] and row["write"].get("pending_readback") and "first_return_ms" in row:
        state["first_return"] = first_return(row, write_start, step)
    original = next((s for s in (spec.get("original_case") or {}).get("steps", [])
                     if s["step_id"] == step["step_id"]), {})
    visual = any(s.get("evidence_required") == "original-page" for s in (step, original))
    receipt = pages(folder, row, state, write_start, visual)
    write = row["write"]
    unknown = any(a["disposition"] == "unknown" for a in row["actions"]) or write and write["outcome"] == "unknown"
    page_failed = failed
    failed |= any(f["status"] == "failed" for f in row["findings"])
    if write and write["outcome"] in ("accepted", "rejected"):
        failed |= not bool(rejection_check(row, step)) if write["outcome"] == "rejected" else bool(step.get("expected_rejection"))
    status = "unknown" if unknown else "failed" if failed else "blocked" if row["stop"] else "passed"
    result = {key: row[key] for key in ("step_id", "sequence", "started_at", "ended_at", "actual_result",
                                         "object_ref", "stop", "checks", "images", "monitoring", "signals", "findings", "write")}
    if visual:
        result["evidence_required"] = "original-page"
    data = business_data(row, step, scope)
    if data is not None:
        result["business_data"] = data
    # event_index in the shared review contract refers to one top-level frame.
    # Our original event arrays are per frame and cannot use that address.
    result["findings"] = [dict(item) for item in row["findings"]]
    for item in result["findings"]:
        if item["source"] == "网页提示":
            item["frame_event_index"] = item.pop("event_index")
    actors = [a for a in children if a["actor"] != "none"]
    last = actors[-1] if actors else {}
    reasons = ["用例版本 " + spec["case_version"], "本步对象 " + row["object_ref"]]
    if "limited_reads" in row:
        from .limited_read import project_reads
        reasons.append(project_reads(row, step, scope, state, result))
    if "query_ids" in step:
        query_ids = step["query_ids"]
        results = {a["id"]: a["disposition"] for a in row["actions"] if a["id"] in query_ids}
        if "prior_queries" in row:
            prior = result["prior_queries"] = row["prior_queries"]
            require("post_query_ids" not in original and original["query_ids"] == query_ids, "PRIOR_DISPATCH")
            results.update({p["id"]: "previously-dispatched" for p in prior})
            reasons.append("已派发查询仅核当前结果 · " + "、".join(p["id"] + " " + p["ref"] for p in prior)
                           + f' · 本次新增 {sum(v == "dispatched" for v in results.values())}')
        result["query_dispatches"] = {key: results.get(key, "not-run") for key in query_ids}
        reasons.append(f'原稿查询 {len(query_ids)} 次，已派发 {sum(v in ("dispatched", "previously-dispatched") for v in results.values())} 次 · '
                       + "、".join(f"{k} {v}" for k, v in result["query_dispatches"].items()))
    if "surface_retries" in row:
        retries = row["surface_retries"]
        require(scope.get("poc") and type(retries) is int and retries > 0, "POC_SCOPE")
        result["surface_retries"] = retries
        reasons.append(f"业务页面检查超时，仅重读 {retries} 次，未重放操作")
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
            if "native_readback" in row and rejection_check(row, step):
                result["write_result"]["expected_rejection"] = True
    if actors:
        proof = next(a["evidence"] for a in reversed(row["actions"]) if a["evidence"])
        result.update(action_tool=proof["tool"], action_receipt_ref=last["action_receipt_ref"],
                      target_actor="codex" if proof["actor"] == "chrome-devtools-mcp" else "midscene")
        if "uid" in proof:
            result["locator"] = dict(uid=proof["uid"], pageId=proof["pageId"], basis=proof["basis"],
                                     snapshot_receipt_ref=proof["snapshot_ref"])
    if "native_readback" in row:
        from .interactive_native import native_case
        require(native_case(spec) and not step.get("credential_entry"), "NATIVE_SOURCE")
        native = row["native_readback"]
        result.update({k: native[k] for k in ("verification_actor", "results", "object_id", "native_trace") if k in native})
        # Record who actually observed the page even when a required probe
        # was skipped. The read cannot establish an attempted interaction.
        if not remaining_actions(row, step) or (row["actions"] and all(a["disposition"] == "skipped" for a in row["actions"])):
            result["observation_actor"] = "midscene" if row["stage"] == "midscene" else "chrome-devtools-mcp"
    elif values and any(c["phase"] == "after" for c in row["checks"]):
        require(not (spec.get("original_case") and step.get("result_checks")) or row["stop"], "NATIVE_READ")
        result.update(verification_actor="playwright", page_result=dict(status="failed" if page_failed else "passed", actual=values))
    result.update(phase="preparation" if step.get("credential_entry") else "test", action=step["intent"],
                  operation=last.get("tool", "action" if step["actions"] else "read"),
                  action_actor=last.get("actor", "none"), expected_result=step["expected_result"],
                  subactions=children, dispatch_count=sum(a["dispatched"] for a in children),
                  decision_reason=" · ".join(reasons), status=status, reason=row["stop"])
    # Only the frozen plan can require a negative interaction as evidence.
    # A successful independent read still describes the page, not the untried behavior.
    if "negative_probe" in step:
        for action in row["actions"]:
            if action["id"] != step["negative_probe"] or action["disposition"] != "skipped":
                continue
            impact = "负向操作未执行，行为证据不足 · " + action["reason"]
            key = json.dumps([row["run_id"], row["step_id"], action["id"]]).encode()
            result["findings"].append(dict(source="负向操作", status="insufficient",
                occurrence_id="probe-" + digest(key)[:24], observed_step_id=row["step_id"],
                impact=impact, recommendation="保留只读核验结果，单独复核未执行的操作"))
            result["decision_reason"] += " · " + impact
            if result["status"] == "passed":
                result.update(status="blocked", reason=impact)
    if "display_order" in step or "display_order" in row:
        from .display_order import project_order
        if step.get("display_order", {}).get("local_clock") and not row["stop"]:
            state.setdefault("clock_orders", []).append((row, step, result, state.get("readback")))
        else:
            project_order(row, step, result, state.get("readback"))
    return result


def attribute_late(indexed, steps, run_id, *, tail=None):
    """Keep arrival evidence on the observer. Attribute a bound finding to the original action."""
    for key, observed in indexed.items():
        signals = observed["signals"]
        events = list(signals.get("late_responses", []))
        findings = [f for f in observed["findings"] if f["source"] == "迟到响应"]
        sealed_count = len(events)
        if tail and key == next(reversed(indexed)):
            events.extend(tail["late_responses"])
            findings.extend(tail["findings"])
        if not events:
            continue
        target = steps[key][0]
        observed["technical"] = dict(signals["technical"], late_responses=[])
        for number, (event, finding) in enumerate(zip(events, findings, strict=True)):
            source_id = event["source_step_id"]
            original = indexed[source_id]
            spec = steps[source_id][0]
            arrival = event.get("response_at") or event["ended_at"]
            offset = (datetime.fromisoformat(arrival) -
                      datetime.fromisoformat(signals["started_at"])).total_seconds() * 1000
            ref = dict(owner(spec), packet_id=spec["packet_id"], run_id=run_id,
                       action_receipt_ref=original.get("action_receipt_ref"))
            arrival_record = dict(event, source_ref=ref, offset_ms=offset)
            observed["technical"]["late_responses"].append(arrival_record)
            if number < sealed_count:
                observed["findings"].remove(finding)
            else:
                arrival_record["terminal"] = True
            finding.update(source="迟到自然响应", observed_step_id=key, offset_ms=offset)
            if spec is not target and original.get("action_receipt_ref"):
                finding.update(source_packet_id=spec["packet_id"], observed_packet_id=target["packet_id"])
            original["findings"].append(finding)
            write = original.get("write") or {}
            if (original.get("write_state") == "deleted"
                    and any(t["index"] == event["request_index"] and t["write"] == write["id"]
                            for t in write["traffic"])
                    and (event.get("receipt_state") in ("rejected", "conflict") or event.get("accepted") is False
                         or event["http_status"] is not None and not 200 <= event["http_status"] < 300)):
                # Keep the notice, lookup and original ledger. Only the effective
                # business conclusion changes, never the write budget.
                original["write_state"] = "unknown"
                if original["status"] != "failed":
                    original["status"] = "unknown"
                original["decision_reason"] = ("原查回判定 · " + original["decision_reason"]
                    + " · 同次删除迟到响应与查回冲突，撤回成功判定，结果未知，禁止重删")
                finding["impact"] += " · 与本次删除查回冲突"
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
