"""Capture masked pixels from the live Playwright page at a case-owned assertion."""
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

POINTS = {"pre_submit", "receipt", "final", "timeout", "failure", "blocked", "unknown", "query", "author", "ordinary"}
STANDARD_MASK = 'input[type=password], [data-ui-sensitive], [autocomplete=cc-number], [autocomplete=one-time-code]'


def capture_step(page, step, *, context, run_root, point, object_ref, observation, reason=None,
                 full_page=True, mask_selectors=(), reveal=None, ref=None, preferred=False, support="direct",
                 state_ref=None, moment_ref=None, final_goal=None):
    """Append evidence without changing the action, issuing requests or granting a verdict."""
    fields = [object_ref, observation, step["step_id"]]
    if point == "author":
        fields.append(reason)
    qualifiers = {"state_ref": state_ref, "moment_ref": moment_ref, "final_goal": final_goal}
    fields.extend(value for value in qualifiers.values() if value is not None)
    if (point not in POINTS or type(full_page) is not bool or type(preferred) is not bool
            or support not in ("direct", "context") or (final_goal is not None and (point != "receipt" or support != "direct"))
            or not all(isinstance(s, str) and s.strip() for s in fields)):
        raise ValueError("Invalid capture point, object or observation")
    root = Path(run_root).resolve()
    relative = Path(ref or f"images/{uuid4().hex}.png")
    target = (root / relative).resolve()
    if relative.is_absolute() or relative.drive or ".." in relative.parts or not target.is_relative_to(root):
        raise ValueError("Invalid screenshot path")
    if root.parent.parent.name == "运行":
        from .artifact_layout import checked_path
        checked_path(target)
    image = {key: context[key] for key in ("run_id", "case_id", "attempt_ref")}
    image.update(stage="playwright", step_id=step["step_id"], point=point, object_ref=object_ref,
                 observation=observation, caption=" · ".join((object_ref, point, observation)),
                 role="ordinary" if point == "ordinary" else "key", full_page=full_page)
    image.update(preferred=preferred, support=support, capture_id=uuid4().hex,
                 requested_at=datetime.now(timezone.utc).isoformat())
    image.update({key: value for key, value in qualifiers.items() if value is not None})
    if reason:
        step["key_reason"] = image["reason"] = reason
    step["actual_result"] = observation
    step.setdefault("images", []).append(image)
    try:
        if reveal is not None:
            if reveal.page is not page or reveal.count() != 1:
                image["missing_reason"] = "Scroll target is ambiguous or belongs to another page"
                return image
            reveal.scroll_into_view_if_needed(timeout=2500)
            # The browser must actually show the target inside every clipping ancestor.
            visible = reveal.evaluate("""node => new Promise(resolve => {
                const watcher = new IntersectionObserver(([entry]) => {
                    watcher.disconnect()
                    resolve(entry.isIntersecting && entry.intersectionRatio > 0)
                })
                watcher.observe(node)
            })""", timeout=2500)
            if not visible:
                image["missing_reason"] = "Scroll target still clipped"
                return image
            image["revealed"] = True
        masks = [frame.locator(selector) for frame in page.frames for selector in (STANDARD_MASK, *mask_selectors)]
        image["captured_at"] = datetime.now(timezone.utc).isoformat()
        pixels = page.screenshot(type="png", full_page=full_page, mask=masks, mask_color="#000000")
        image["completed_at"] = datetime.now(timezone.utc).isoformat()
        if not pixels.startswith(b"\x89PNG\r\n\x1a\n") or len(pixels) < 33:
            image["missing_reason"] = "Invalid page capture"
            return image
    except Exception:
        image["missing_reason"] = "Masked page capture unavailable"
        return image
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(pixels)
    except OSError:
        image["missing_reason"] = "Masked page capture could not be stored"
        return image
    image.update(path=relative.as_posix(), sha256=hashlib.sha256(pixels).hexdigest(),
                 width=int.from_bytes(pixels[16:20], "big"), height=int.from_bytes(pixels[20:24], "big"))
    if full_page and min(image["width"], image["height"]) < 40:
        image["missing_reason"] = "Page capture too narrow to review"
    step.setdefault("evidence_refs", []).append(image["path"])
    return image
