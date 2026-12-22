"""Distinguish a page original from viewport, historical and failed evidence."""


from html import escape


def invalid_retake(image):
    """只允许在执行方可原地复核的节点补拍，不能事后重建已消失的提示。"""
    return bool(image.get("repair_of")) and image.get("point") not in ("ordinary", "query", "final", "pre_submit")


def direct_picture(image):
    """定位和操作前的上下文不能因标为整页或首选就变成本步的结果图。"""
    return (not invalid_retake(image) and image.get("point") not in ("before", "locator")
            and image.get("moment_ref") not in ("before", "locator")
            and image.get("support", "direct") == "direct" and image.get("full_page") is not False)


def onsite_history(entries):
    records = []
    labels = {"pause": "保留唯一现场", "revisit": "同页已核对稳定状态，可在原许可内只读重访",
              "retake": "原地修复", "missing": "保留缺口"}
    for _, _, image, _, _, _ in entries:
        event = image.get("onsite") or {}
        if image.get("revisit_of"):
            data = image["revisit"]
            records.append(" · ".join(("只读补拍", image["captured_at"], "仅补足稳定状态", data["object_ref"],
                                       data["version"], data["result"], "原请求 " + image["revisit_of"],
                                       data["repaired_at"], data["repair"])))
        if image.get("repair_of"):
            records.append("原地补拍 " + str(image.get("captured_at") or image.get("requested_at")))
        if event.get("decision") in labels:
            fields = [image.get("requested_at"), image.get("missing_reason"), labels[event["decision"]],
                      event.get("repair"), event.get("repaired_at"), event.get("repair_error")]
            records.append(" · ".join(str(v) for v in fields if v))
    return "".join('<p class="capture-history">' + escape(text) + '</p>' for text in records)


def page_proof(step, entries, *, gaps=None):
    """Inspect claims separately from V5. Visual suitability still needs review."""
    if step.get("recorded") is False or step.get("status") in {"not-executed", "not_executed", "skipped"}:
        return ""
    usable = []
    missing = set()
    originals = set()
    faults = {}
    for _, _, image, _, _, available in entries:
        if image.get("full_page") is not True or not direct_picture(image):
            continue  # Separate optional locator pictures cannot satisfy or invalidate a page.
        point = image.get("point", "unknown")
        moment = (point, image.get("moment_ref"), image.get("object_ref"))
        if (not available or image.get("missing_reason")
                or not image.get("captured_at")
                or not image.get("capture_id") or not image.get("object_ref")
                or not all(image.get(k) for k in ("run_id", "case_id", "step_id", "attempt_ref"))):
            if image.get("request_id"):
                faults[image["request_id"]] = (moment, image)
            else:
                missing.add(moment)
            continue
        if image.get("revisit_of"):
            ref = image["revisit_of"]
            first_moment, first = faults.get(ref, (None, {}))
            if first_moment != moment or first.get("onsite", {}).get("decision") != "revisit":
                continue
            del faults[ref]
            # An unsuccessful in-place repair may precede the verified revisit.
            parent = first.get("repair_of")
            if parent and parent in faults:
                prior_moment, prior = faults[parent]
                if prior_moment == moment and prior.get("onsite", {}).get("decision") == "retake":
                    del faults[parent]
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
    elif set(usable) <= {"pre_submit", "notice", "receipt"} and not any(
            image.get("final_goal") and available and image.get("full_page") is True and direct_picture(image)
            for _, _, image, _, _, available in entries):
        reason = "缺少稳定结果整页"
    elif step.get("receipt_evidence") == "gap":
        reason = "回执缺口 · 无法核实即时提示与取图时段重合，当前页面与最终结果分列"
    elif missing or faults:
        reason = "部分时点缺图"
    elif step.get("signals") and step.get("write") and "receipt" in usable and not step.get("receipt_evidence"):
        # Legacy rechecks may correct presentation only. Preserve sealed page counts.
        return '<p class="evidence-limit" data-page-proof="unknown">回执缺口 · 历史画面无法核实即时提示时段</p>'
    else:
        return f'<p data-page-proof="present">已留整页 {len(usable)} 张 · 内容待核对</p>'
    if gaps is not None:
        gaps.append(step.get("step_id"))
    return f'<p class="evidence-limit" data-page-proof="missing">整页待补 · {reason} · 报告质量未通过</p>'


def required_original(step):
    """A contextual viewport, later revisit or mismatched repair is not the original fact."""
    pages = [p for p in step.get("images", []) if p.get("full_page") is True and direct_picture(p)]
    if not pages:
        return False
    for page in pages:
        if page.get("step_id") != step["step_id"] or page.get("revisit_of"):
            return False
        if page.get("missing_reason"):
            if not page.get("request_id") or not any(p.get("repair_of") == page["request_id"] for p in pages):
                return False
        elif not (page.get("path") and page.get("capture_id") and page.get("visual_review")):
            return False
    gaps = []
    entries = [(None, None, p, None, None, bool(p.get("path"))) for p in pages]
    page_proof(step, entries, gaps=gaps)
    return not gaps
