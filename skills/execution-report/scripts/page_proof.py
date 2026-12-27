"""Distinguish a page original from viewport, historical and failed evidence."""


from datetime import datetime
from html import escape


def checked_visual(image):
    """Require the collector's actual onsite verdict and its contemporaneous basis."""
    review = image.get("visual_review")
    if not isinstance(review, dict):
        return False
    context = review.get("context")
    onsite = image.get("onsite")
    if (not isinstance(context, str) or not context.strip() or len(context) > 512
            or onsite is not None and (not isinstance(onsite, dict) or onsite.get("decision") != "verified")):
        return False
    try:
        captured = datetime.fromisoformat(image["captured_at"])
        completed = datetime.fromisoformat(image.get("completed_at", image["captured_at"]))
        reviewed = datetime.fromisoformat(review["at"])
        return (reviewed.tzinfo is not None and captured <= completed <= reviewed
                and (not onsite or "at" not in onsite or reviewed <= datetime.fromisoformat(onsite["at"])))
    except (TypeError, ValueError, KeyError):
        return False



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


def picture_state(image):
    """选图和原地补拍使用同一状态依据，不用同一文档推断状态相同。"""
    return image.get("state_ref") or image.get("observation")


def onsite_pair(first, replacement):
    """要求原缺口、同一状态、原文档和修复后的新时点。旧版可无重复的故障说明。"""
    event = first.get("onsite", {})
    origin = first.get("document_time_origin")
    return (first.get("missing_reason") and first.get("request_id") == replacement.get("repair_of")
            and first.get("request_id") != replacement.get("request_id")
            and first.get("point") in ("ordinary", "query", "final", "pre_submit")
            and all(first.get(k) == replacement.get(k) for k in ("point", "moment_ref", "object_ref", "state_ref"))
            and picture_state(first) == picture_state(replacement)
            and event.get("decision") == "retake" and event.get("repair")
            and event.get("reason", first["missing_reason"]) == first["missing_reason"] and event.get("repaired_at")
            and origin and origin == replacement.get("document_time_origin") == replacement.get("original_origin")
            and replacement.get("captured_at", "") >= event["repaired_at"])


def inspect_pages(records):
    """逐步核实补拍链，返回可用于证明的原图位置及尚未消除的缺口。"""
    accepted = {}
    missing = set()
    originals = set()
    faults = {}
    for index, (image, available) in enumerate(records):
        if image.get("full_page") is not True or image.get("locator_only") or not direct_picture(image):
            continue  # Separate optional locator pictures cannot satisfy or invalidate a page.
        point = image.get("point", "unknown")
        moment = (point, image.get("moment_ref"), image.get("object_ref"))
        # 无请求号的历史图片也只能抵消同一状态的缺口，状态编号与观察文本不混用。
        state = picture_state(image)
        key = (moment, bool(image.get("state_ref")), state) if state is None or isinstance(state, str) else index
        if (not available or image.get("missing_reason")
                or not image.get("captured_at")
                or not image.get("capture_id") or not image.get("object_ref")
                or not all(image.get(k) for k in ("run_id", "case_id", "step_id", "attempt_ref"))):
            if image.get("request_id"):
                faults[image["request_id"]] = (moment, image)
            else:
                missing.add(key)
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
                if prior_moment == moment and onsite_pair(prior, first):
                    del faults[parent]
        ref = image.get("repair_of")
        if ref:
            _, original = faults.get(ref, (None, {}))
            if not checked_visual(image) or not onsite_pair(original, image):
                missing.add(key)
                continue
            del faults[ref]
        originals.add(key)
        accepted[index] = image
    missing.difference_update(originals)
    return accepted, bool(missing or faults)


def capture_gaps(batch, case, step, folder, trusted):
    """Count open faults only. Keep the rejected images and retake history intact."""
    from .observations import verify_capture
    from .image_viewer import read_bitmap
    from .page_proof import inspect_pages

    images = step.get("images", [])
    faults = [img for img in images if img.get("missing_reason")]
    if not trusted or not faults or not any(img.get("repair_of") for img in images):
        return len(faults), 0
    owner = dict(stage=batch["stage"], run_id=batch["run_id"], case_id=case["case_id"],
                 branch_id=case["branch_id"], attempt_ref=case["attempt_ref"], step_id=step["step_id"])
    repaired = 0
    for first in faults:
        request = first.get("request_id")
        if (not request or any(first.get(k) != v for k, v in owner.items())
                or sum(i.get("request_id") == request for i in images) != 1):
            continue
        candidates = [i for i in images if i.get("repair_of") == request]
        if len(candidates) != 1:
            continue
        retry = candidates[0]
        if (images.index(retry) <= images.index(first) or not retry.get("request_id")
                or retry.get("missing_reason") or retry.get("revisit_of")):
            continue
        try:
            path = verify_capture(retry, owner, folder)
            if not path or read_bitmap(dict(retry, path=path))[0] is None:
                continue
            accepted, incomplete = inspect_pages([(first, False), (retry, True)])
            if 1 in accepted and not incomplete:
                repaired += 1
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return len(faults) - repaired, repaired


def classified_images(images):
    """先按原始记录核对补拍依据。文件能否读取仍由报告的原图解析器验证。"""
    if not any(i.get("repair_of") or i.get("revisit_of") for i in images):
        yield from images
        return
    accepted, _ = inspect_pages((image, True) for image in images)
    for index, image in enumerate(images):
        if ((image.get("repair_of") or image.get("revisit_of")) and not image.get("missing_reason")
                and index not in accepted):
            # 仅变更报告投影，保留被拒的原图、顺序及原始请求，不能将其传作盲评的直接证据。
            yield {**image, "support": "context"}
        else:
            yield image


def page_proof(step, entries, *, gaps=None):
    """Inspect claims separately from V5. Visual suitability still needs review."""
    if step.get("recorded") is False or step.get("status") in {"not-executed", "not_executed", "skipped"}:
        return ""
    accepted, incomplete = inspect_pages((entry[2], entry[5]) for entry in entries)
    usable = [image.get("point", "unknown") for image in accepted.values()]
    if not usable:
        reason = "无当步截图" if not entries else "仅有辅助、缺失或无法核实的画面"
    elif step.get("status") in {"failed", "error", "unknown", "blocked"} and not (
            {"timeout", "failure", "unknown", "blocked"} & set(usable)):
        reason = "缺少失败或停点整页"
    elif set(usable) <= {"pre_submit", "notice", "receipt"} and not any(
            image.get("final_goal") for image in accepted.values()):
        reason = "缺少稳定结果整页"
    elif step.get("receipt_evidence") == "gap":
        reason = "回执缺口 · 无法核实即时提示与取图时段重合，当前页面与最终结果分列"
    elif incomplete:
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
        elif not (page.get("path") and page.get("capture_id") and checked_visual(page)):
            return False
    gaps = []
    entries = [(None, None, p, None, None, bool(p.get("path"))) for p in pages]
    page_proof(step, entries, gaps=gaps)
    return not gaps
