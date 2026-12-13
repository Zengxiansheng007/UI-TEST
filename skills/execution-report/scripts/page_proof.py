"""Distinguish a page original from viewport, historical and failed evidence."""


def page_proof(step, entries):
    """Inspect claims separately from V5. Visual suitability still needs review."""
    if step.get("recorded") is False or step.get("status") in {"not-executed", "not_executed", "skipped"}:
        return ""
    usable = []
    missing = set()
    originals = set()
    for _, _, image, _, _, available in entries:
        if image.get("full_page") is not True:
            continue  # Separate optional locator pictures cannot satisfy or invalidate a page.
        point = image.get("point", "unknown")
        moment = (point, image.get("moment_ref"), image.get("object_ref"))
        if (not available or image.get("missing_reason")
                or image.get("support") == "context" or not image.get("captured_at")
                or not image.get("capture_id") or not image.get("object_ref")
                or not all(image.get(k) for k in ("run_id", "case_id", "step_id", "attempt_ref"))):
            missing.add(moment)
            continue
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
    elif missing:
        reason = "部分时点缺图"
    else:
        return f'<p data-page-proof="present">已留整页 {len(usable)} 张 · 内容待核对</p>'
    return f'<p class="evidence-limit" data-page-proof="missing">整页待补 · {reason}</p>'
