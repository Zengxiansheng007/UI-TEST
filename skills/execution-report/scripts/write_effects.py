"""Separate action, receipt and business layers. Never infer delivery from transport."""


def write_effect(step, requirement, checks, dispatched):
    result = step.get("write_result") or {}
    state = step.get("write_state")
    if not (result or state):
        return None, None
    subject = step.get("object_ref") or step.get("object_id")
    # 一条回执的归属适用于全部结果层级。独立页面断言仍按当前对象核算。
    if subject and result.get("object_id") and subject != result["object_id"]:
        result = {}
    receipt = result.get("acceptance", "unknown")
    levels = dict(dispatched="verified" if dispatched else "unknown", acceptance=receipt,
                  effective="unknown", sent=result.get("sent", "unknown"), delivered=result.get("delivered", "unknown"))
    for level in ("effective", "sent", "delivered"):
        rows = [row["status"] for spec, row in zip(requirement.get("result_checks", []), checks, strict=True)
                if spec.get("write_level") == level and row["kind"] == "business"]
        if rows:
            levels[level] = ("mismatch" if "mismatch" in rows else "passed" if all(v == "passed" for v in rows)
                             else "unknown")
    if state == "deleted" and step.get("reconciliation"):
        levels["effective"] = "verified"
    if state in {"unknown", "write_outcome_unknown", "write_unknown", "write_unconfirmed"}:
        return levels, "写入结果未知，禁止重提"
    if state == "not-dispatched":
        return levels, "写入未派发"
    # Only a verified projection for this object and this acceptance level can overturn the display.
    expected = result.get("level")
    if dispatched and subject and subject == result.get("object_id") and expected in {"accepted", "rejected"}:
        if "recheck" in result:
            levels["recheck"] = result["recheck"]
        if receipt in {"accepted", "rejected"}:
            levels["expected_acceptance"] = expected
            if receipt != expected:
                return levels, None
            if expected == "rejected" and result.get("required", {}).get("unchanged") == "unknown":
                return levels, "拒绝后原状态未核实"
    if receipt == "conflict":
        return levels, "写入结果冲突"
    if receipt == "rejected" and not (result.get("level") == "rejected" or result.get("expected_rejection") is True):
        return levels, "拒绝与预期不一致，需只读核实"
    return levels, None


def effect_details(step):
    levels = step.get("write_effect")
    if not levels:
        return ""
    labels = dict(dispatched="派发", acceptance="受理", effective="生效断言", sent="发送", delivered="送达")
    states = dict(verified="已核实", unknown="未知", passed="符合", mismatch="不符", accepted="已受理",
                  rejected="拒绝", conflict="冲突")
    fields = [label + " " + states.get(levels[key], "未知") for key, label in labels.items()]
    return "<dt>写入核实</dt><dd>" + " · ".join(fields) + "</dd>"
