"""Derive monitoring requirements from the approved input, never from a case verdict."""
import hashlib
import json
import re
import struct


def canonical(value):
    if type(value) in (int, float):
        return ["number", struct.pack(">d", value or 0).hex()]
    if isinstance(value, list):
        return ["array", list(map(canonical, value))]
    if isinstance(value, dict):
        keys = sorted(value, key=lambda s: s.encode("utf-16-be"))
        return ["object", [[k, canonical(value[k])] for k in keys]]
    return value


def reconcile(output, digest, index, steps, rows, binding):
    """Independent first-seal check. A raw label alone never proves collection."""
    result = []
    for step, row in zip(steps, rows):
        if evidence_source(row) == "standard":
            path = output / f".chrome-observation-{index}-{step['step_id']}.sha256"
            observed = {k: v for k, v in row.items() if k not in ("guard_before", "guard_after")}
            material = canonical([digest, step, binding, observed])
            payload = json.dumps(material, ensure_ascii=False, separators=(",", ":")).encode()
            try:
                match = (path.resolve(strict=True).parent == output.resolve() and not path.is_symlink()
                         and path.read_bytes() == hashlib.sha256(payload).hexdigest().encode())
            except OSError:
                match = False
            if not match:
                claimed = any(key in row for key in ("feedback", "technical", "evidence_source"))
                row = dict(row, evidence_source="conflict" if claimed else "external")
        result.append(row)
    return result



NO_ERROR = re.compile(r"(?:无|不得|不应|不能|禁止|禁|没有|不可|不允许|不)(?:出现|发生|有)?(?:任何|其他|额外)?(?:报错|错误|异常|错)|no[ -]errors?\b", re.I)
GLOBAL = re.compile(r"全程|全过程|整个(?:流程|过程)|throughout", re.I)


def required_steps(plan):
    """Resolve original expectations before matching evidence. Do not edit approved bytes."""
    original = plan.get("original_case", {})
    steps = plan["steps"]
    if "original_case" in plan:
        if (not isinstance(original, dict) or original.get("case_id") != plan["case_id"]
                or not isinstance(original.get("expected_result", ""), str)
                or not isinstance(original.get("steps"), list)
                or any(not isinstance(s, dict) or not isinstance(s.get("expected_result"), str)
                       or not s["expected_result"].strip() for s in original["steps"])
                or [s.get("step_id") for s in original["steps"]] != [s["step_id"] for s in steps]):
            raise ValueError("E_CHROME_ORIGINAL_CASE")
    originals = original.get("steps", steps)
    versioned = original.get("version") == "1.3"
    scopes = [original] if versioned else [original, plan]
    shared = [s["expected_result"] for s in scopes
              if isinstance(s.get("expected_result"), str) and NO_ERROR.search(s["expected_result"])]
    for step in (originals if versioned else [*originals, *steps]):
        text = step["expected_result"]
        if GLOBAL.search(text) and NO_ERROR.search(text):
            shared.append(text)
    result = []
    for step, origin in zip(steps, originals, strict=True):
        texts = [origin["expected_result"]]
        if not versioned:
            texts.append(step["expected_result"])
        requirement = next(iter(shared or [t for t in texts if NO_ERROR.search(t)]), None)
        feedback = step.get("feedback", {})
        if versioned and not requirement and feedback.get("expectation") == "no-error":
            # A stricter generated plan can observe more but cannot change the original verdict.
            step = {**step, "feedback": {**feedback, "expectation": "observe"}}
            feedback = step["feedback"]
        if requirement or feedback.get("expectation") == "no-error":
            step = {**step, "feedback": {**feedback, "expectation": "no-error"},
                    "no_error_basis": requirement or "feedback.expectation = no-error"}
        if any(s.get("evidence_required") == "original-page" for s in (step, origin)):
            step = {**step, "evidence_required": "original-page"}
        result.append(step)
    return result


def capture_stop(step, row):
    """Called only after the original plan, binding and full row have been reconciled."""
    boundary = row.get("poc_stop") in ("E_INTERACTIVE_POC_SCOPE", "E_INTERACTIVE_POC_CREDENTIALS")
    if (not (boundary or step.get("verify", {}).get("write")) or evidence_source(row) != "standard"
            or row.get("status") != "blocked" or row.get("dispatch_count") != 0
            or any(row.get(key) is not None for key in
                   ("action_tool", "action_receipt_ref", "claim", "readback", "dispatch_outcome"))):
        return None
    stops = []
    for image in row.get("pages") or []:
        event = image.get("onsite") or {}
        protected = (image.get("point") == "pre_submit" and event.get("decision") == "pause"
                     or boundary and image.get("point") == "blocked" and image.get("poc")
                     and event.get("decision") in ("missing", "pause") and not image.get("path"))
        if (protected and image.get("full_page") is True and image.get("missing_reason")
                and event.get("reason") == image["missing_reason"] and event.get("at")
                and image.get("requested_at") and image.get("object_ref")
                and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", str(image.get("request_id")))):
            stops.append(image["request_id"])
    return stops[0] if len(stops) == 1 else None


def evidence_source(*objects):
    # Only raw receipt metadata is considered. Report case.evidence_source is a path.
    names = set()
    for item in objects:
        if "monitoring" in item:
            return "conflict"
        if "evidence_source" in item:
            label = item["evidence_source"]
            if not isinstance(label, str):
                return "conflict"
            names.add(label)
    if not names or names == {"standard"}:
        return "standard"
    return next(iter(names)) if len(names) == 1 and names <= {"manual", "external"} else "conflict"


def channel(step, name, source):
    data = step.get(name)
    if source != "standard":
        return dict(status="missing", reason="来源非标准或冲突，未采信为自动监测", events=None)
    if not data:
        return dict(status="missing", reason="本步无通道回执", events=None)
    coverage = data["coverage"]
    if name == "feedback":
        available = coverage["started_ms"] is not None
        gaps = [coverage.get("gap"), *coverage.get("limits", [])]
        if available and coverage.get("ended_ms") == coverage["started_ms"]:
            gaps.append("观察时段长度为零")
        if coverage["termination"] != "complete":
            gaps.append("观察提前结束 " + coverage["termination"])
        events = sum(e["visible"] and bool(e["text"]) for e in data["events"])
        anomalous = any("event_index" in f and f["status"] != "note" for f in step.get("findings", []))
    else:
        gaps = [key + " 不可用" for key, value in coverage.items() if value == "unavailable"]
        available = coverage["script"] == "page" or coverage["network"] in ("status-only", "object")
        if available and data.get("elapsed_ms") == 0:
            gaps.append("观察时段长度为零")
        signals = data["signals"]
        bad_requests = [e for e in (step.get("interface_result") or {}).get("events", [])
                        if e["transport"] in ("failed", "cancelled") or (e.get("http_status") or 0) >= 400]
        events = len(signals) + len(bad_requests) + len(data.get("late_responses", []))
        anomalous = bool(bad_requests) or any(f.get("source") == "迟到自然响应"
                                              for f in step.get("findings", [])) or any(set(s["channels"]) - {"info", "debug", "log"} for s in signals)
    reason = "；".join(filter(None, gaps))
    status = "partial" if reason else "detected" if anomalous else "clear"
    if not available and not events:
        status, events = "missing", None
    return dict(status=status, reason=reason, events=events)


def collect(planned, rows, steps, identity, source, finding):
    for plan, row, step in zip(planned, rows, steps):
        origin = evidence_source(dict(evidence_source=source), row) if source != "standard" else evidence_source(row)
        if plan.get("evidence_required") == "original-page":
            step["evidence_required"] = "original-page"
            # A readback can establish text, but not the required original visual fact.
            pages = [p for p in step.get("images", []) if p.get("full_page") is True]
            repaired = {p.get("repair_of") for p in pages if p.get("repair_of") and p.get("visual_review")
                        and not p.get("missing_reason") and p.get("capture_id")}
            if origin != "standard" or not pages or any(
                    p.get("request_id") not in repaired and (p.get("missing_reason") or not p.get("capture_id")
                    or not p.get("visual_review") or p.get("support") == "context") for p in pages):
                step.setdefault("findings", []).append(finding(
                    identity, step, "page/original", "insufficient", "原时点整页",
                    "缺少唯一必验整页", "保留当时读值和证据缺口，不得以后图替代"))
        required = "no_error_basis" in plan
        details = step["monitoring"] = dict(
            kind="read" if plan["action"] == "read" else "action", source=origin,
            required=required, basis=plan.get("no_error_basis"),
            feedback=channel(step, "feedback", origin), technical=channel(step, "technical", origin))
        missing = [k for k in ("feedback", "technical") if details[k]["status"] in ("missing", "partial")]
        if not missing:
            continue
        details["verdict"] = "insufficient" if required or origin != "standard" else "note"
        if details["verdict"] == "insufficient" and not any(
                f["status"] == "insufficient" for f in step.get("findings", [])):
            step.setdefault("findings", []).append(finding(
                identity, step, "monitoring/gap", "insufficient", "监测覆盖",
                "；".join(k + " " + details[k]["reason"] for k in missing),
                "无报错依据不足" if required else "整理材料未证明标准执行"))
