"""Two separately planned read-only navigation actions. Never retry a write."""


import json


def require(ok):
    if not ok:
        raise ValueError("E_CHROME_NAVIGATION")


def validate(steps):
    require(len(steps) == 2 and "navigation_recovery" not in steps[0])
    first, second = steps
    rule = second.get("navigation_recovery")
    require(isinstance(rule, dict) and set(rule) == {"object", "from_step"}
            and rule["from_step"] == first["step_id"] and isinstance(rule["object"], dict)
            and set(rule["object"]) == {"selector", "text"}
            and all(isinstance(v, str) and v.strip() for v in rule["object"].values()))
    for step in steps:
        require(step["action"] == "click" and step.get("risk_level") == "r0-read-only"
                and type(step.get("max_actions")) is int and step["max_actions"] == 1
                and step.get("target", {}).get("strategy") == "snapshot" and step["target"]["role"] == "button"
                and set(step["verify"]) == {"visible"} and step["verify"]["visible"].get("require_change") is True
                and step["verify"]["visible"].get("before_text") and not step.get("value")
                and not set(step) & {"from_step", "allowed_actions", "write_guard", "presentation"})
    opening, recovery = (s["verify"]["visible"] for s in steps)
    require(first["target"]["name"] != second["target"]["name"] and opening["selector"] == recovery["selector"]
            and opening["text"] == recovery["text"]
            and len({opening["before_text"], opening["text"], recovery["before_text"]}) == 3)


def reconcile(steps, rows, recorded, binding):
    validate(steps)
    if not rows:
        return
    rule = steps[1]["navigation_recovery"]
    guard = rule["object"]
    expected = dict(selector=guard["selector"], actual=guard["text"], verification_actor="playwright")
    doc = {k: binding[k] for k in ("url", "timeOrigin")}
    refs = set()
    for i, (step, row, item) in enumerate(zip(steps, rows, recorded)):
        if row.get("action_tool"):
            require(row.get("guard_before") == expected)
            item.update(guard_before=expected)
            if row.get("action_receipt_ref"):
                require(row["action_receipt_ref"] not in refs)
                refs.add(row["action_receipt_ref"])
        if i:
            item.update(navigation_recovery=rule, decision_reason="按原计划对同一对象执行一次只读恢复")
        page = item.get("page_result", {})
        visible = step["verify"]["visible"]
        if row.get("readback"):
            require(page.get("selector") == visible["selector"] and
                    page.get("baseline") == dict(state="visible", actual=visible["before_text"]))
        if row.get("guard_after") == expected:
            item.update(guard_after=expected)
        if i == 0 and len(rows) == 2:
            require(row["status"] == page.get("status") == "failed" and page.get("cause") == "mismatch"
                    and page.get("actual") == steps[1]["verify"]["visible"]["before_text"]
                    and page.get("expected") == visible["text"])
            item.update(decision_reason="首次导航失败，已核实原对象及获准恢复的异常状态")
        if row["status"] == "passed" or i == 0 and len(rows) == 2:
            target, locator = step["target"], row["locator"]
            excerpt = f'uid={locator["uid"]} button {json.dumps(target["name"], ensure_ascii=False)}'
            require(row.get("action_receipt_ref") and row.get("action_tool") == "click"
                    and item.get("guard_after") == expected and locator.get("snapshot_excerpt") == excerpt
                    and item.get("document") == {"before": doc, "after": doc})
