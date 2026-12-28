"""Verify each native assertion against its original, route-specific observed fact."""
from hashlib import sha256
import re
from datetime import datetime

from .case_results import _check_criteria, _check_reference, _require, _matches, same_value

TOOLS = {"midscene": ("midscene", "explore", {"aiAssert"}),
         "explore-chrome": ("codex", "explore-chrome", {"take_snapshot", "take_screenshot"})}


def _owns(fact, spec, ownership):
    if "read_hint" in spec or "read_hint_sha256" in fact:
        hint = spec.get("read_hint")
        if not isinstance(hint, str) or fact.get("read_hint_sha256") != sha256(hint.encode("utf8")).hexdigest():
            return False
    if (fact.get("ready") is not True or type(fact.get("controls")) is not int or fact["controls"] != 1
            or not fact.get("area") or spec.get("area") and not same_value(spec["area"], fact.get("area"))):
        return False
    for field in ("row", "dialog", "role", "attribute"):
        if field in spec and (field not in fact or not same_value(spec[field], fact[field])):
            return False
    if spec.get("require_change"):
        proof = fact.get("assertion") or {}
        if "before" not in proof or proof["before"] == fact.get("value"):
            return False
    target = spec.get("target") or spec.get("label") or spec.get("selector")
    if ownership == "label":
        return bool(fact.get("label")) and (not target or same_value(fact["label"], target))
    if not target or fact.get("label") and not same_value(fact["label"], target):
        return False
    if ownership == "selector":
        return target.startswith(("#", ".")) and target == fact.get("text_selector")
    return bool(ownership == "same-row" and same_value(fact.get("field"), target) and fact.get("row")
                and same_value(fact["row"], fact.get("field_row")))


def receipt_times(trace):
    """Return the SDK capture and final assertion times only for one ordered frame."""
    try:
        query, assertion = trace
        frame = query["receipt_frame"]
        if (not same_value(frame, assertion["receipt_frame"]) or not re.fullmatch("[a-f0-9]{64}", frame["image_sha256"])
                or query["tool"] != "aiQuery"
                or assertion["tool"] != "aiAssert"):
            return None
        times = (frame["observed_at"], query["started_at"], query["ended_at"],
                 assertion["started_at"], assertion["ended_at"])
        if not all(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", t) for t in times):
            return None
        ticks = [round(datetime.fromisoformat(t).timestamp() * 1000) for t in times]
    except (KeyError, ValueError, TypeError, OSError, OverflowError):
        return None
    return (ticks[0], ticks[-1]) if ticks == sorted(ticks) else None


def visible_at_capture(events, index, observed):
    """A change in the same millisecond cannot reliably be ordered after the capture."""
    node = events[index].get("node")
    return type(node) is int and all(
        event.get("node") != node or type(event.get("wall_ms")) is int and event["wall_ms"] > observed
        for event in events[index+1:])


def receipt_window(times, evidence, receipt):
    """The SDK action begins after locating. Its outer wrapper starts too early."""
    proof = evidence.get("receipt") or {}
    invoked = (proof.get("execution") or {}).get("start_ms")
    if not times or proof.get("ref") != receipt or type(invoked) is not int:
        return False
    try:
        returned = round(datetime.fromisoformat(evidence["ended_at"]).timestamp() * 1000)
    except (KeyError, ValueError, TypeError, OSError, OverflowError):
        return False
    observed = times[0]
    return invoked < observed <= invoked + 12000 and invoked <= returned <= observed


def receipt_after_write(times, evidence, receipt, step, message):
    if not receipt_window(times, evidence, receipt):
        return False
    # The deletion reconciliation separately resolves document, notice clock and legacy baselines.
    pending = (step.get("write") or {}).get("pending_readback") or {}
    if "deletion" in pending.get("expected", {}):
        return True
    return receipt_history(step, message, evidence["receipt"]["execution"]["start_ms"], times[0])


def receipt_history(step, message, invoked, observed):
    """Check the final stream against the observed frame, including late repetitions."""
    signals = step.get("signals", {})
    frames = signals.get("feedback", [])
    # Only a filtered, visible event may use an equality fact. Rebuild its
    # position from the original arrays before considering *any* conflict.
    filtered = []
    for fi, frame in enumerate(frames):
        baseline = frame.get("baseline", [])
        for index, item in enumerate([*baseline, *frame["events"]], -len(baseline)):
            if "receipt_match" not in item:
                continue
            if (item.get("visible") is not True or type(item["receipt_match"]) is not bool
                    or type(item.get("node")) is not int
                    or item.get("text") not in ("（受控内容）", "（认证或停点画面未收录）", "（认证内容未收录）")):
                raise ValueError("E_INTERACTIVE_NATIVE_RECEIPT")
            filtered.append([fi, index, item["node"], item["receipt_match"]])
    native = step.get("native_readback", {})
    if (filtered or "filtered" in signals or "filtered_count" in native) and (
            not filtered or not same_value(filtered, signals.get("filtered"))
            or "native_readback" in step and not same_value(native.get("filtered_count"), len(filtered))):
        raise ValueError("E_INTERACTIVE_NATIVE_RECEIPT")

    def matches(item):
        return item.get("visible") and item.get("receipt_match", item.get("text") == message)

    found = False
    prior = False
    for frame in frames:
        events = frame["events"]
        previous = {entry.get("node") for entry in frame.get("baseline", [])
                    if matches(entry)}
        prior |= bool(previous)
        # A distinct fresh node must be distinguishable from a previous
        # message that was still on screen. A missing clock proves no change.
        for node in previous:
            if not any(event.get("node") == node and type(event.get("wall_ms")) is int
                       and event["wall_ms"] < observed
                       and not matches(event)
                       for event in events):
                return False
        for index, event in enumerate(events):
            if not matches(event):
                continue
            wall = event.get("wall_ms")
            if (found or event.get("node") in previous or frame.get("frame") is not None
                    or type(wall) is not int or not invoked < wall <= observed
                    or event.get("receipt_origin") == "other" or event.get("in_dialog")
                    or not visible_at_capture(events, index, observed)):
                return False
            found = True
    return found or not prior


def dual_checks(checks):
    return (isinstance(checks, list) and len(checks) == 2
            and checks[0].get("source") == "midscene-receipt" and checks[0].get("wait") == "receipt"
            and checks[1].get("wait") == "direct" and "source" not in checks[1]
            and checks[0]["id"] != checks[1]["id"]
            and all(c.get("kind", "business") == "business" and not c.get("require_change") for c in checks))


def dual_trace(trace, checks, evidence):
    """Partition by the approved order. Partial observations cannot certify either sibling."""
    try:
        if not isinstance(trace, list) or not dual_checks(checks):
            return None
        groups = {c["id"]: [] for c in checks}
        first, last = groups
        seen = {field: set() for field in ("request_id", "task_ref", "execution_ref")}
        stamp = evidence["ended_at"]
        for task in trace:
            name = task["result_id"]
            group = groups[name]
            if (name == first and groups[last] or len(group) >= 2
                    or task["tool"] != ("aiAssert" if group else "aiQuery")
                    or name == last and "receipt_frame" in task):
                return None
            start = task["started_at"]
            end = task.get("ended_at", start)
            if not stamp <= start <= end:
                return None
            for value in (start, end):
                if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", value):
                    return None
                datetime.fromisoformat(value)
            stamp = end
            for field, used in seen.items():
                value = task.get(field)
                if value is not None:
                    if not isinstance(value, str) or not value.strip() or value in used:
                        return None
                    used.add(value)
            group.append(task)
        return groups
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def complete_tasks(tasks):
    return len(tasks) == 2 and all(all(t.get(k) for k in ("ended_at", "request_id", "task_ref", "execution_ref"))
                                   for t in tasks)


def _receipt_pair(step, fact, name, trace):
    """A later page reading or a different action cannot stand in for an immediate result."""
    query, assertion = fact.get("query"), fact.get("assertion")
    if not isinstance(query, dict) or not isinstance(assertion, dict):
        return False
    receipt = step.get("action_receipt_ref")
    if not (receipt and receipt == fact.get("action_receipt_ref")
            and query.get("result_id") == assertion.get("result_id") == name
            and same_value(trace, [query, assertion])):
        return False
    for field in ("request_id", "task_ref", "execution_ref"):
        if not all(isinstance(t.get(field), str) and t[field].strip() for t in (query, assertion)) or query[field] == assertion[field]:
            return False
    times = receipt_times(trace)
    actions = step.get("subactions")
    return bool(times and isinstance(actions, list) and actions and isinstance(actions[-1], dict)
                and actions[-1].get("dispatched") is True
                and actions[-1].get("action_receipt_ref") == receipt
                and receipt_after_write(times, actions[-1].get("evidence") or {}, receipt, step, fact.get("value")))


class NativeTimingError(ValueError):
    """A structurally intact observation cannot be attributed to this step."""


def _instant(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value):
        raise ValueError("invalid native time")
    return datetime.fromisoformat(value)


def _current_tasks(step, name, tasks):
    """Only final readings belong after the action. A before-query has its own window."""
    try:
        starts, ends = [], []
        for window in (step, step.get("signals") or {}):
            if "started_at" in window or "ended_at" in window:
                starts.append(_instant(window["started_at"]))
                ends.append(_instant(window["ended_at"]))
        for action in step.get("subactions", []):
            if action.get("dispatched"):
                starts.append(_instant(action["evidence"]["ended_at"]))
        for read in step.get("limited_reads", []):
            if read["result_id"] == name and read["outcome"] == "restored":
                starts.append(_instant(read["ended_at"]))
        if "checks" in step:
            check, = [c for c in step["checks"] if c["phase"] == "after" and c["id"] == name]
            ends.append(_instant(check["at"]))
        lower, upper = max(starts, default=None), min(ends, default=None)
        for task in tasks:
            start, end = _instant(task["started_at"]), _instant(task["ended_at"])
            if start > end or (lower and start < lower) or (upper and end > upper):
                raise ValueError("outside native window")
            lower = end
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise NativeTimingError(f"E_CASE_RESULT: {step['step_id']} / {name} native time") from exc


def _host_call(root, source):
    from pathlib import Path
    from .strict_json import loads_strict

    relative = Path(source["file"])
    location = root / relative
    if (relative.anchor or ".." in relative.parts or location.resolve(strict=True) != location or not location.is_relative_to(root)
            or not location.is_file() or location.suffix.lower() != ".jsonl"
            or type(source["line"]) is not int or source["line"] < 1):
        raise ValueError("native source")
    with location.open("rb") as stream:
        line = next((line for i, line in enumerate(stream, 1) if i == source["line"]), b"").rstrip(b"\r\n")
    if sha256(line).hexdigest() != source["line_sha256"]:
        raise ValueError("native source")
    return loads_strict(line.decode("utf8"))


def _standard_snapshot(folder, case, step, trace, original):
    """Bind a standard semantic observation to the reserved operation and its own call window."""
    from .strict_json import loads_strict

    capture = trace["capture"]
    path = folder / "chrome-plan.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("native plan")
    data = path.read_bytes()
    plan = loads_strict(data.decode("utf8"))
    owner, = [c for c in plan.get("cases", [plan])
              if all(c[key] == case[key] for key in ("case_id", "branch_id", "attempt_ref"))]
    approved, = [s for s in owner["steps"] if s["step_id"] == step["step_id"]]
    action = approved["action"]
    actor = "chrome-devtools-mcp"
    tool = {"read": "take_snapshot", "click": "click", "fill": "fill", "select": "fill"}[action]
    ref, receipt = trace["execution_ref"], step["action_receipt_ref"]
    if not (sha256(data).hexdigest() == capture["plan_sha256"] and plan["run_id"] == case["run_id"]
            and approved["target"]["strategy"] == "semantic" and approved["verify"]["native"] is True
            and step["step_id"] == capture["step_id"] and step["operation"] == action == capture["operation"]
            and step["phase"] == "control" and step["target_actor"] == "codex"
            and step["action_actor"] == step["observation_actor"] == actor
            and step["action_tool"] == tool and not step.get("subactions")
            and step.get("dispatch_outcome") != "not-dispatched" and not step.get("deviation")
            and type(step["dispatch_count"]) is int and step["dispatch_count"] == 1
            and step["selection_ref"] == capture["selection_ref"] and ref != step["selection_ref"]
            and receipt and (ref == receipt) == (action == "read")
            and (action != "read" or (approved["risk_level"] == "r0-read-only"
                 and "write" not in approved["verify"] and not step.get("write_result")
                 and "before_ref" not in trace and step["locator"]["snapshot_receipt_ref"] == step["selection_ref"]))
            and _instant(capture["started_at"]) <= _instant(original["started_at"])
            <= _instant(original["ended_at"]) <= _instant(capture["ended_at"])):
        raise ValueError("native control snapshot")


def _chrome_snapshot(case, step, row, trace, project):
    """Real MCP calls store timing with the tool result, shared by all its fields."""
    from pathlib import Path
    from .strict_json import loads_strict

    assertion = row["assertion"]
    ref = assertion["execution_ref"]
    receipt = step.get("action_receipt_ref")
    if not (isinstance(trace, dict) and trace.get("native_version") == 2
            and all(same_value(assertion.get(k), v) for k, v in trace.items())
            and trace.get("execution_ref") == ref and trace.get("tool") == "take_snapshot"
            and type(trace.get("pageId")) is int
            and same_value(trace["pageId"], case["browser_binding"]["pageId"])
            and trace["host"]["source"] == "chrome-devtools-mcp" and trace["host"]["version"]
            and trace["action_receipt_ref"] == (receipt or ref)
            and ref != trace.get("before_ref")
            and re.fullmatch("[a-f0-9]{64}", trace["snapshot_sha256"])):
        raise ValueError("native snapshot")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}", ref):
        raise ValueError("native reference")
    root = Path(project).resolve()
    path = (root / row["evidence"]["file"]).parent / ref
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise ValueError("native reference")
    if "capture" in trace:
        if not isinstance(trace["capture"], dict):
            raise ValueError("native capture")
        original = _host_call(root, trace["capture"]["source"])
        _standard_snapshot(path.parent, case, step, trace, original)
    else:
        if receipt == ref:
            raise ValueError("native action reused")
        record = loads_strict(path.read_text(encoding="utf8"))
        original = _host_call(root, record["source"])
        if (record["run_id"] != case["run_id"] or record["tool"] != trace["tool"]
                or not same_value(record["pageId"], trace["pageId"])
                or not all(same_value(original[k], record[k]) for k in ("ref", "started_at", "ended_at", "raw", "args"))):
            raise ValueError("native record")
    if (original["name"] != trace["tool"] or original["ref"] != ref or original["raw"].get("isError")
            or not same_value(original["args"]["pageId"], trace["pageId"])):
        raise ValueError("native source")
    text, = [part["text"] for part in original["raw"]["content"] if part["type"] == "text"]
    if sha256(text.encode("utf8")).hexdigest() != trace["snapshot_sha256"]:
        raise ValueError("native snapshot digest")
    _current_tasks(step, row["result_id"], [original])


def _verify_tasks(stage, case, step, spec, fact, trace, row, project):
    name = spec["id"]
    assertion = fact["assertion"]
    if (trace is None and ("started_at" in step or "ended_at" in step)
            and "started_at" not in assertion and "ended_at" not in assertion):
        raise NativeTimingError(f"E_CASE_RESULT: {step['step_id']} / {name} missing native time")
    if stage == "explore-chrome":
        if "native_version" in assertion or isinstance(trace, dict) and "native_version" in trace:
            try:
                _chrome_snapshot(case, step, row, trace, project)
            except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
                raise NativeTimingError(f"E_CASE_RESULT: {step['step_id']} / {name} native snapshot") from exc
        if isinstance(trace, list) and sum(same_value(task, assertion) for task in trace) != 1:
            raise NativeTimingError(f"E_CASE_RESULT: {step['step_id']} / {name} native trace")
        if "started_at" in assertion or "ended_at" in assertion:
            _current_tasks(step, name, [assertion])
        return
    if spec.get("source") == "midscene-receipt":
        return  # Separate capture, order and visible-event checks in _receipt_pair.
    if spec.get("source") == "midscene-assert":
        _current_tasks(step, name, [assertion])
        return
    if trace is None and "query" not in fact and "started_at" not in assertion and "ended_at" not in assertion:
        return  # Legacy assertion without an SDK task trace.
    query = fact.get("query")
    if query is None and "started_at" not in assertion and "ended_at" not in assertion:
        # A tool-only trace is readable, but cannot establish an SDK observation.
        raise NativeTimingError(f"E_CASE_RESULT: {step['step_id']} / {name} native query unavailable")
    raw = {k: v for k, v in assertion.items() if k != "before"}
    _require(isinstance(trace, list) and isinstance(query, dict) and query.get("tool") == "aiQuery"
             and query.get("result_id") == raw.get("result_id") == name
             and step.get("action_receipt_ref") == fact.get("action_receipt_ref")
             and all("phase" not in task and "receipt_frame" not in task
                     and all(isinstance(task.get(k), str) and task[k].strip()
                             and sum(t.get(k) == task[k] for t in trace) == 1
                             for k in ("request_id", "execution_ref", "task_ref")) for task in (query, raw))
             and any(same_value(trace[i:i+2], [query, raw]) for i in range(len(trace)-1)),
             step["step_id"], "native query and assertion")
    _current_tasks(step, name, [query, raw])


def _native_observation(stage, case, step, plan, spec, row, project):
    """Verify the SDK reading independently of the final event attribution."""
    actor, strategy, tools = TOOLS[stage]
    sid = step["step_id"]
    aid = row.get("assertion")
    status = row.get("status")
    _require(step.get("verification_actor") == actor == row.get("verification_actor")
             and row["result_id"] == spec["id"] and status in ("passed", "mismatch")
             and isinstance(aid, dict) and aid.get("tool") in tools
             and isinstance(aid.get("execution_ref"), str) and aid["execution_ref"].strip()
             and aid.get("passed") is (status == "passed"), sid, "native assertion")
    binding = plan.get("case_binding") or {}
    owner = dict(step_id=sid, case_id=case["case_id"], branch_id=case["branch_id"],
                 attempt_id=case["attempt_ref"], run_id=case["run_id"],
                 verification_actor=actor, strategy=strategy)
    if binding:
        _require(binding["case_id"] == case["case_id"] and
                 binding["branch_id"] == (case.get("original_requirements") or {}).get("source_branch_id", binding["branch_id"]),
                 sid, "native branch")
        owner.update(source_branch_id=binding["branch_id"], case_plan_sha256=plan["case_plan_sha256"])
    if "object_id" in binding:
        _require(same_value(binding["object_id"], step.get("object_id")), sid, "native object")
    if step.get("object_id") is not None:
        owner["object_id"] = step["object_id"]
    fact = _check_reference(row, project, sid, owner)
    _require(isinstance(fact, dict) and _owns(fact, spec, row.get("ownership"))
             and same_value(fact.get("assertion"), aid),
             sid, "native fact")
    trace = step.get("native_trace")
    if spec.get("source") == "midscene-assert":
        # Reopen a structured assertion against the actual SDK task, not
        # another assertion with the same value or the enclosing verdict.
        raw = {k: v for k, v in aid.items() if k != "before"}
        _require(stage == "midscene" and spec.get("wait") != "receipt" and "query" not in fact
                 and aid.get("result_id") == spec["id"] and isinstance(trace, list)
                 and fact.get("action_receipt_ref") == step.get("action_receipt_ref")
                 and any(same_value(t, raw) for t in trace) and "receipt_frame" not in raw and "phase" not in raw
                 and all(isinstance(raw.get(k), str) and raw[k].strip()
                         and sum(t.get(k) == raw[k] for t in trace) == 1
                         for k in ("request_id", "execution_ref", "task_ref"))
                 and re.fullmatch("[a-f0-9]{64}", raw.get("demand_sha256", ""))
                 and raw.get("started_at") and raw.get("ended_at"),
                 sid, "native structured observation")
    approved = plan.get("result_checks")
    if dual_checks(approved):
        actions = step.get("subactions") or []
        last = actions[-1] if actions else {}
        receipt = step.get("action_receipt_ref")
        evidence = last.get("evidence") or {}
        groups = dual_trace(trace, approved, evidence)
        trace = (groups or {}).get(spec["id"], [])
        _require(actor == "midscene" and receipt and last.get("dispatched") is True
                 and last.get("action_receipt_ref") == receipt == fact.get("action_receipt_ref")
                 and (evidence.get("receipt") or {}).get("ref") == receipt and complete_tasks(trace)
                 and same_value(trace, [fact.get("query"), aid]), sid, "native paired tasks")
    actual, expected = row["actual"], spec["expected"]
    _require(actual is not None and same_value(row["expected"], expected)
             and all(same_value(row.get(k), spec[k]) for k in ("source", "wait") if k in spec),
             sid, "native expected")
    matches = _matches(spec, actual, sid)
    _require(matches == aid["passed"], sid, "native comparison")
    _verify_tasks(stage, case, step, spec, fact, trace, row, project)
    return fact, trace


def verify_native(stage, case, step, plan, spec, row, project):
    """Re-check raw bytes, even when opening an unchanged report from the catalog."""
    fact, trace = _native_observation(stage, case, step, plan, spec, row, project)
    if spec.get("source") == "midscene-receipt":
        _require(stage == "midscene" and spec.get("wait") == "receipt" and _receipt_pair(step, fact, spec["id"], trace),
                 step["step_id"], "native receipt frame")


def verify_receipt_conflict(case, step, plan, reading, project):
    """A disputed attribution still needs this action's original SDK evidence."""
    fact, trace = _native_observation("midscene", case, step, plan, plan["result_checks"][0], reading, project)
    _require(fact.get("action_receipt_ref") == step["action_receipt_ref"]
             and same_value(trace, [fact.get("query"), fact.get("assertion")]),
             step["step_id"], "native receipt conflict")


def qualified_ids(stage, case, step, req, project):
    """A damaged sibling cannot certify a result or erase a different verified observation."""
    if stage not in TOOLS or step.get("verification_actor") != TOOLS[stage][0]:
        return set()
    plans = [p for p in case.get("planned_steps", []) if p.get("step_id") == req["step_id"]]
    if len(plans) != 1:
        return set()
    checks = {c["id"]: c for c in plans[0].get("result_checks", [])}
    approved = {c["id"]: c for c in req.get("result_checks", [])}
    if len(checks) != len(plans[0].get("result_checks", [])) or len(approved) != len(req.get("result_checks", [])):
        return set()
    qualified = set()
    for row in step.get("results", []):
        try:
            name = row["result_id"]
            spec = approved[name]
            if name not in checks or row.get("status") not in ("passed", "mismatch"):
                continue
            _check_criteria(spec, checks[name], req["step_id"])
            verify_native(stage, case, step, plans[0], spec, row, project)
            qualified.add(name)
        except (ValueError, TypeError, KeyError, AttributeError, OSError):
            continue
    return qualified
