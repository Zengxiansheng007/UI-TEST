"""Project approved write requirements and bounded technical facts into findings."""
import math


def require(value):
    if not value:
        raise ValueError("E_CHROME_TECHNICAL")


def elapsed(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def valid_required(write):
    if "required" not in write:
        return True
    fields = write["required"]
    return (isinstance(fields, list) and bool(fields) and all(isinstance(f, str) for f in fields)
            and len(set(fields)) == len(fields) and
            (fields == ["unchanged"] if write["level"] == "rejected" else
             set(fields) <= {"attachments", "audience"}))


def validate_events(spec, receipt, timing):
    events = receipt["events"]
    require(isinstance(events, list) and type(receipt.get("matches")) is int
            and len(events) == receipt["matches"] and valid_required(spec["write"]))
    previous = timing.get("dispatch_ms")
    require(elapsed(previous))
    fields = spec["write"].get("required", [])
    for event in events:
        require(isinstance(event, dict) and
                set(event) <= {"start_ms", "response_ms", "end_ms", "http_status", "transport", "accepted", "required"})
        started = event.get("start_ms")
        require(elapsed(started) and previous <= started < spec["response"].get("timeoutMs", 3000))
        previous = started
        require(event.get("transport") in ("pending", "failed", "finished", "cancelled"))
        if event["transport"] != "pending":
            require(elapsed(event.get("end_ms")) and event["end_ms"] >= started)
        else:
            require("end_ms" not in event)
        if "response_ms" in event:
            require(elapsed(event["response_ms"]) and started <= event["response_ms"] <= event.get("end_ms", math.inf)
                    and type(event.get("http_status")) is int and 100 <= event["http_status"] <= 599)
        else:
            require("http_status" not in event and "accepted" not in event)
        if "accepted" in event:
            require(type(event["accepted"]) is bool and (not event["accepted"] or 200 <= event["http_status"] < 300))
        if "required" in event:
            require("accepted" in event and isinstance(event["required"], dict)
                    and set(event["required"]) <= set(fields)
                    and all(type(v) is bool for v in event["required"].values()))
    if receipt["status"] in ("passed", "failed"):
        require(len(events) == 1 and events[0].get("accepted") is receipt.get("actual")
                and events[0].get("http_status") == receipt.get("http_status"))
    if not fields:
        return {}
    values = events[0].get("required", {}) if len(events) == 1 else {}
    return {field: "unknown" if field not in values else "passed" if values[field] else "failed"
            for field in fields}


def collect_technical(planned, rows, recorded, binding, identity, finding, *, linked_pair=False):
    """Preserve each channel and occurrence, without changing the business verdict."""
    prior = {}
    seen = set()
    for approved, row, step in zip(planned, rows, recorded):
        data = row.get("technical")
        receipt = step.get("interface_result") or {}
        if "technical" not in row:
            if "events" not in receipt:
                continue
            require("write_result" in step)
            # Independent write receipts remain meaningful if the listener record is missing.
            data = {"signals": [], "coverage": {"script": "unavailable", "network": "unavailable"}, "elapsed_ms": 0}
        require(isinstance(data, dict) and set(data) - {"late_responses"} == {"signals", "coverage", "elapsed_ms"}
                and isinstance(data["signals"], list) and elapsed(data["elapsed_ms"]) and binding)
        coverage = data["coverage"]
        require(isinstance(coverage, dict) and set(coverage) == {"script", "network"}
                and coverage["script"] in ("page", "unavailable") and
                coverage["network"] in ("object", "status-only", "unavailable"))
        if "technical" in row:
            step["technical"] = data
        late = data.get("late_responses", [])
        require(isinstance(late, list))
        for index, event in enumerate(late):
            # A linked response can refer to the other case, including a
            # later manifest slot. Reconcile it after checking actual order.
            optional = {"accepted", "source_ref"} if linked_pair else {"accepted"}
            require(isinstance(event, dict) and set(event) - optional ==
                    {"source_step_id", "request_index", "http_status", "offset_ms"})
            key, position = event["source_step_id"], event["request_index"]
            require(isinstance(key, str) and (linked_pair or key in prior) and type(position) is int and
                    (key, position) not in seen and elapsed(event["offset_ms"]) and
                    event["offset_ms"] <= data["elapsed_ms"] and type(event["http_status"]) is int and
                    100 <= event["http_status"] <= 599 and
                    ("accepted" not in event or type(event["accepted"]) is bool and
                     (not event["accepted"] or 200 <= event["http_status"] < 300)))
            if linked_pair:
                continue
            owner, original = prior[key]
            events = owner["interface_result"]["events"]
            current = row.get("readback") or {}
            require(0 <= position < len(events) and events[position]["transport"] == "pending"
                    and "response_ms" not in events[position] and original.get("frame") == current.get("frame")
                    and original.get("document", {}).get("before") == current.get("document", {}).get("before")
                    and original.get("document", {}).get("before"))
            seen.add((key, position))
            outcome = {True: "受理", False: "拒绝"}.get(event.get("accepted"), "业务字段未核实")
            owner.setdefault("findings", []).append(finding(
                identity, step, f"late/{index}", "pending", "迟到自然响应",
                f"来源步骤 {key}，在 {step['step_id']} 观察到 HTTP {event['http_status']} · {outcome}",
                "保留原时限内结论，复核当前前提，禁止重提", source_step_id=key,
                request_index=position, offset_ms=event["offset_ms"]))
        if "write_result" in step and row.get("action_receipt_ref") and "technical" in row:
            prior[step["step_id"]] = (step, row["readback"])
        occurrences = []

        def add(status, source, impact, recommendation, **fields):
            occurrences.append(finding(identity, step, f"technical/{len(occurrences)+1}",
                                       status, source, impact, recommendation, **fields))

        strict = approved.get("feedback", {}).get("expectation") == "no-error"
        for index, signal in enumerate(data["signals"]):
            require(isinstance(signal, dict) and set(signal) <= {"linked", "channels", "offsets_ms", "http_status"}
                    and type(signal.get("linked")) is bool)
            channels, offsets = signal.get("channels"), signal.get("offsets_ms")
            require(isinstance(channels, list) and 1 <= len(channels) <= 2 and
                    all(c in ("pageerror", "error", "log", "info", "warning", "debug",
                              "failed", "cancelled", "http") for c in channels) and
                    (len(channels) == 1 or "pageerror" in channels and len(set(channels)) == 2) and
                    isinstance(offsets, list) and len(offsets) == len(channels) and
                    all(elapsed(t) and t <= data["elapsed_ms"] for t in offsets) and offsets == sorted(offsets))
            if "http" in channels:
                require(type(signal.get("http_status")) is int and 400 <= signal["http_status"] <= 599)
            else:
                require("http_status" not in signal)
            related = signal["linked"] or "pageerror" in channels
            required_failure = strict and signal["linked"] and ("pageerror" in channels or "error" in channels)
            source = "页面脚本" if "pageerror" in channels else (
                "未归属网络" if channels[0] in ("http", "failed", "cancelled") else "控制台")
            add("failed" if required_failure else "pending" if related else "note", source,
                "违反无报错预期" if required_failure else "本步对象或脚本出现异常，影响待核" if related else "未见本步业务关联线索",
                "核对组件影响" if related else "保留附注", signal_index=index, channels=channels)
        for capability, state in coverage.items():
            if state == "unavailable":
                add("insufficient" if strict else "note", capability, "辅助监测不可用", "保留覆盖缺口")
        native = approved["verify"].get("native") is True and step.get("verification_actor") == "codex"
        if "write_result" in step and not native:
            require("events" in receipt)
        if coverage["network"] != "unavailable":
            if native:
                require((coverage["network"] == "object") == ("events" in receipt))
            else:
                require((coverage["network"] == "object") == ("response" in approved["verify"]))
        for index, event in enumerate(receipt.get("events", [])):
            transport = event["transport"]
            if transport in ("failed", "cancelled") or (event.get("http_status") or 0) >= 400:
                impact = {"failed": "传输失败", "cancelled": "请求取消"}.get(transport, "HTTP 异常")
                add("note" if step["status"] == "passed" else "insufficient", "自然请求",
                    impact, "对照同对象业务结果", request_index=index)
        write = step.get("write_result")
        if write:
            if write["acceptance"] == "rejected":
                negative = write["level"] == "rejected"
                add("note" if negative and step["status"] == "passed" else "insufficient" if negative else "failed",
                    "业务回执", "预期拒绝" if negative else "正向保存遭拒", "保留原输入与拒绝依据")
            if step.get("write_state") == "write_outcome_unknown":
                add("insufficient", "写入结果", "受理证据冲突" if write["acceptance"] == "conflict" else "结果未知",
                    "仅只读对账，禁止重提")
            page = {} if native else step["page_result"]
            if page.get("status") == "failed" and page.get("cause") == "mismatch":
                add("failed", "页面回读", "页面结果与预期不符", "核对本步页面展示")
            for key, result in write.get("required", {}).items():
                if result != "passed":
                    add("failed" if result == "failed" else "insufficient",
                        "业务明细", key + (" 不符合预期" if result == "failed" else " 缺少依据"),
                        "核对必验结果", field=key)
        if occurrences:
            step.setdefault("findings", []).extend(occurrences)


def linked_responses(batch, receipt, finding):
    """Resolve a live request against one earlier attempt, never by step name alone."""
    def mark(case, step, result):
        step.setdefault("findings", []).append(result)
        case["status"] = "blocked"
        case.setdefault("reason", result["recommendation"])

    for index, link in enumerate(batch["linked_calls"]):
        cases = {c["linked_call"]["role"]: (c, row)
                 for c, row in zip(batch["cases"], receipt["cases"], strict=True)
                 if c.get("linked_call", {}).get("index") == index}
        ordered = sorted(((s["sequence"], c, s, raw) for c, row in cases.values()
                          for s, raw in zip(c["steps"], row["steps"], strict=True)), key=lambda x: x[0])
        prior, seen = {}, set()
        for _, case, step, raw in ordered:
            owner = link[case["linked_call"]["role"]]
            current = raw.get("readback") or {}
            origin = step["monitoring"]["source"]
            for i, event in enumerate(step.get("technical", {}).get("late_responses", [])):
                key = event.get("source_ref")
                position = event["request_index"]
                ref = key.get("action_receipt_ref") if isinstance(key, dict) else None
                previous = prior.get(ref) if isinstance(ref, str) else None
                verified = False
                if previous:
                    source, original, read, expected = previous
                    events = original["interface_result"]["events"]
                    doc = read.get("document", {}).get("before")
                    verified = (key == expected and event["source_step_id"] == original["step_id"]
                                and origin == original["monitoring"]["source"] == "standard"
                                and (ref, position) not in seen and 0 <= position < len(events)
                                and events[position]["transport"] == "pending" and "response_ms" not in events[position]
                                and read.get("frame") == current.get("frame") and doc
                                and doc == current.get("document", {}).get("before"))
                if not verified:
                    mark(case, step, finding(case, step, f"late/unbound/{i}", "insufficient", "跨例来源待查",
                                             "迟到回执未能唯一对应原请求", "保留原记录，仅只读核实，禁止重提"))
                    continue
                seen.add((ref, position))
                outcome = {True: "受理", False: "拒绝"}.get(event.get("accepted"), "业务字段未核实")
                where = f"{owner['packet_id']}/{step['step_id']}"
                mark(source, original, finding(
                    case, step, f"late/{i}", "pending", "迟到自然响应",
                    f"来源 {key['packet_id']}/{original['step_id']}，在 {where} 观察到 HTTP {event['http_status']} · {outcome}",
                    "保留原判，核对当前前提，禁止重提", source_step_id=original["step_id"],
                    source_packet_id=key["packet_id"], observed_packet_id=owner["packet_id"],
                    request_index=position, offset_ms=event["offset_ms"]))
                coverage = original["monitoring"]["technical"]
                if coverage["status"] == "clear":
                    coverage["status"] = "detected"
                # The event count belongs to the observing window only.
            ref = raw.get("action_receipt_ref")
            if "write_result" in step and ref and "technical" in raw:
                expected = dict(owner, run_id=batch["run_id"], action_receipt_ref=ref)
                prior[ref] = case, step, current, expected
