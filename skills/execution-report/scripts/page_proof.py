"""Distinguish a page original from viewport, historical and failed evidence."""


from html import escape


def onsite_history(entries):
    records = []
    labels = {"pause": "保留唯一现场", "revisit": "同页已核对稳定状态，可在原许可内只读重访",
              "retake": "原地修复", "missing": "保留缺口"}
    for _, _, image, _, _, _ in entries:
        event = image.get("onsite") or {}
        if image.get("repair_of"):
            records.append("原地补拍 " + str(image.get("captured_at") or image.get("requested_at")))
        if event.get("decision") in labels:
            fields = [image.get("requested_at"), image.get("missing_reason"), labels[event["decision"]],
                      event.get("repair"), event.get("repaired_at"), event.get("repair_error")]
            records.append(" · ".join(str(v) for v in fields if v))
    return "".join('<p class="capture-history">' + escape(text) + '</p>' for text in records)


def page_proof(step, entries):
    """Inspect claims separately from V5. Visual suitability still needs review."""
    if step.get("recorded") is False or step.get("status") in {"not-executed", "not_executed", "skipped"}:
        return ""
    usable = []
    missing = set()
    originals = set()
    faults = {}
    for _, _, image, _, _, available in entries:
        if image.get("full_page") is not True:
            continue  # Separate optional locator pictures cannot satisfy or invalidate a page.
        point = image.get("point", "unknown")
        moment = (point, image.get("moment_ref"), image.get("object_ref"))
        if (not available or image.get("missing_reason")
                or image.get("support") == "context" or not image.get("captured_at")
                or not image.get("capture_id") or not image.get("object_ref")
                or not all(image.get(k) for k in ("run_id", "case_id", "step_id", "attempt_ref"))):
            if image.get("request_id"):
                faults[image["request_id"]] = (moment, image)
            else:
                missing.add(moment)
            continue
        ref = image.get("repair_of")
        if ref:
            original_moment, original = faults.get(ref, (None, {}))
            event = original.get("onsite", {})
            if (moment != original_moment or not image.get("visual_review") or not event.get("repair")
                    or event.get("decision") != "retake" or not event.get("repaired_at")
                    or not original.get("document_time_origin")
                    or original["document_time_origin"] != image.get("document_time_origin")
                    or original["document_time_origin"] != image.get("original_origin")
                    or image["captured_at"] < event["repaired_at"]):
                missing.add(moment)
                continue
            del faults[ref]
        originals.add(moment)
        usable.append(point)
    missing.difference_update(originals)
    if not usable:
        reason = "无当步截图" if not entries else "仅有辅助、缺失或无法核实的画面"
    elif step.get("status") in {"failed", "error", "unknown", "blocked"} and not (
            {"timeout", "failure", "unknown", "blocked"} & set(usable)):
        reason = "缺少失败或停点整页"
    elif set(usable) <= {"pre_submit", "receipt"} and not any(
            image.get("final_goal") and available and image.get("full_page") is True
            for _, _, image, _, _, available in entries):
        reason = "缺少稳定结果整页"
    elif missing or faults:
        reason = "部分时点缺图"
    else:
        return f'<p data-page-proof="present">已留整页 {len(usable)} 张 · 内容待核对</p>'
    return f'<p class="evidence-limit" data-page-proof="missing">整页待补 · {reason} · 报告质量未通过</p>'
