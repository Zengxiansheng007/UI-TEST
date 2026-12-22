"""Apply a required observation interval without treating ordinary review as a business result."""


def process_check(step, pointer, trusted, original_basis=None):
    monitoring = step.get("monitoring") or {}
    if not original_basis:
        return None
    basis = original_basis
    result = dict(id="过程禁错", kind="business", expected=basis, status="unreadable",
                  source=basis, selector=None, evidence=pointer + "/monitoring" if pointer else None)
    if not trusted or step.get("reference_only") or step.get("status") in {"not_executed", "not-executed"}:
        return dict(result, reason="本次无可核实的观察")
    forbidden = [f["impact"] for f in step.get("findings", [])
                 if f.get("status") == "failed" and {"event_index", "frame_event_index", "signal_index"} & f.keys()]
    if forbidden:
        return dict(result, status="mismatch", actual=forbidden, evidence=pointer + "/findings")
    if not monitoring.get("required") or any(
            (monitoring.get(k) or {}).get("status") not in ("clear", "detected")
            for k in ("feedback", "technical")):
        return dict(result, reason="必要时段未完整观察")
    if any(f.get("status") == "pending" and {"event_index", "frame_event_index"} & f.keys()
           for f in step.get("findings", [])):
        return dict(result, reason="提示性质待核实")
    return dict(result, status="passed", actual="必要时段未发现禁止错误")
