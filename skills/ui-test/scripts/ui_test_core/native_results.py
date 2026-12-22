"""Verify each native assertion against its original, route-specific observed fact."""
from .case_results import _check_reference, _require, _COMPARATORS

TOOLS = {"midscene": ("midscene", "explore", {"aiAssert"}),
         "explore-chrome": ("codex", "explore-chrome", {"take_snapshot", "take_screenshot"})}


def _owns(fact, spec, ownership):
    if (fact.get("ready") is not True or type(fact.get("controls")) is not int or fact["controls"] != 1
            or not fact.get("area") or spec.get("area") and spec["area"] != fact.get("area")):
        return False
    for field in ("row", "dialog", "role", "attribute"):
        if field in spec and (field not in fact or spec[field] != fact[field]):
            return False
    if spec.get("require_change"):
        proof = fact.get("assertion") or {}
        if "before" not in proof or proof["before"] == fact.get("value"):
            return False
    target = spec.get("target") or spec.get("label") or spec.get("selector")
    if ownership == "label":
        return bool(fact.get("label")) and (not target or fact["label"] == target)
    if not target or fact.get("label") and fact["label"] != target:
        return False
    if ownership == "selector":
        return target.startswith(("#", ".")) and target == fact.get("text_selector")
    return bool(ownership == "same-row" and fact.get("field") == target and fact.get("row")
                and fact["row"] == fact.get("field_row"))


def verify_native(stage, case, step, plan, spec, row, project):
    """Re-check raw bytes, even when opening an unchanged report from the catalog."""
    actor, strategy, tools = TOOLS[stage]
    sid = step["step_id"]
    aid = row.get("assertion")
    status = row.get("status")
    _require(step.get("verification_actor") == actor == row.get("verification_actor")
             and row["result_id"] == spec["id"] and status in ("passed", "mismatch")
             and isinstance(aid, dict) and aid.get("tool") in tools
             and isinstance(aid.get("execution_ref"), str) and aid["execution_ref"].strip()
             and aid.get("passed") is (status == "passed"), sid, "native assertion")
    binding = plan.get("case_binding") or {}
    owner = dict(step_id=sid, case_id=case["case_id"], branch_id=case["branch_id"],
                 attempt_id=case["attempt_ref"], run_id=case["run_id"],
                 verification_actor=actor, strategy=strategy)
    if binding:
        _require(binding["case_id"] == case["case_id"] and
                 binding["branch_id"] == case["original_requirements"].get("source_branch_id", binding["branch_id"]),
                 sid, "native branch")
        owner.update(source_branch_id=binding["branch_id"], case_plan_sha256=plan["case_plan_sha256"])
    if "object_id" in binding:
        _require(binding["object_id"] == step.get("object_id"), sid, "native object")
    if step.get("object_id") is not None:
        owner["object_id"] = step["object_id"]
    fact = _check_reference(row, project, sid, owner)
    _require(isinstance(fact, dict) and _owns(fact, spec, row.get("ownership"))
             and fact.get("assertion") == aid and fact["assertion"].get("passed") is aid["passed"],
             sid, "native fact")
    actual, expected = row["actual"], spec["expected"]
    _require(actual is not None and type(row["expected"]) is type(expected) and row["expected"] == expected
             and all(row.get(k) == spec[k] for k in ("source", "wait") if k in spec),
             sid, "native expected")
    matches = type(actual) is type(expected) and _COMPARATORS[spec.get("compare", "equal")](actual, expected)
    _require(matches == aid["passed"], sid, "native comparison")


def qualified_ids(stage, case, step, req, project):
    """A damaged sibling cannot certify a result or erase a different verified observation."""
    if stage not in TOOLS or step.get("verification_actor") != TOOLS[stage][0]:
        return set()
    plans = [p for p in case.get("planned_steps", []) if p.get("step_id") == req["step_id"]]
    if len(plans) != 1:
        return set()
    checks = {c["id"]: c for c in plans[0].get("result_checks", [])}
    approved = {c["id"]: c for c in req.get("result_checks", [])}
    qualified = set()
    for row in step.get("results", []):
        try:
            name = row["result_id"]
            spec = approved[name]
            if name not in checks or row.get("status") not in ("passed", "mismatch"):
                continue
            verify_native(stage, case, step, plans[0], spec, row, project)
            qualified.add(name)
        except (ValueError, TypeError, KeyError, AttributeError, OSError):
            continue
    return qualified
