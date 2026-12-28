"""校验执行计划内的独立结果。旧版未声明逐项检查时保留原有行为。"""
import hashlib
import json
from operator import eq, ge, le
from pathlib import Path


def _guard_nested(a, b):
    # Python 默认把布尔值等同于数字 0 或 1，数组和对象内也要检查。
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and isinstance(a, bool) != isinstance(b, bool):
        raise TypeError("mixed boolean and number")
    if isinstance(a, list) and isinstance(b, list):
        for left, right in zip(a, b):
            _guard_nested(left, right)
    elif isinstance(a, dict) and isinstance(b, dict):
        for key in a.keys() & b.keys():
            _guard_nested(a[key], b[key])


def same_value(left, right):
    """逐层核对判据与事实的类型和值，不使用业务比较器判定来源身份。"""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same_value(v, right[k]) for k, v in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(same_value(a, b) for a, b in zip(left, right))
    return left == right


def _checked(op):
    def compare(actual, expected):
        _guard_nested(actual, expected)
        return op(actual, expected)
    return compare


def _contains(actual, expected):
    if isinstance(actual, list):
        for item in actual:
            _guard_nested(item, expected)
    return expected in actual


_COMPARATORS = {"equal": _checked(eq), "contains": _contains, "at-least": _checked(ge), "at-most": _checked(le)}


def _matches(check, actual, step):
    expected = check["expected"]
    compare = _COMPARATORS[check.get("compare", "equal")]
    try:
        return type(actual) is type(expected) and compare(actual, expected)
    except TypeError as exc:
        raise ValueError(f"E_CASE_RESULT: {step} {check['id']} incomparable") from exc


def _require(condition, step, detail):
    if not condition:
        raise ValueError(f"E_CASE_RESULT: {step} {detail}")


def _index(rows, key, step):
    _require(isinstance(rows, list) and rows, step, "empty list")
    indexed = {}
    for row in rows:
        name = row.get(key) if isinstance(row, dict) else None
        _require(isinstance(name, str) and name.strip() and name not in indexed, step, "invalid id")
        _require(row.get("expected") is not None, step, "missing expectation")
        indexed[name] = row
    return indexed


def _validate_hint(check, sid):
    if "read_hint" in check:
        _require(all(isinstance(check.get(k), str) and check[k].replace("\ufeff", "").strip()
                     for k in ("read_hint", "area", "target")), sid, "invalid read_hint")
        _require(not any(0xD800 <= ord(char) <= 0xDFFF for char in check["read_hint"]), sid, "invalid read_hint")


def validate_chrome_checks(case):
    """Chrome has no native evidence for a Midscene natural-language read constraint."""
    for source in (case, case.get("original_case")):
        if not isinstance(source, dict) or not isinstance(source.get("steps"), list):
            continue
        for step in source["steps"]:
            if not isinstance(step, dict) or not isinstance(step.get("result_checks"), list):
                continue
            _require(not any(isinstance(c, dict) and "read_hint" in c for c in step["result_checks"]),
                     step.get("step_id"), "read_hint is only supported by Midscene")


def validate_checks(plan):
    step = plan["step_id"]
    if "case_binding" in plan:
        link = plan["case_binding"]
        _require(isinstance(link, dict) and all(isinstance(link.get(k), str) and link[k].strip()
                 for k in ("plan_file", "case_id", "branch_id")), step, "invalid binding")
        _require(isinstance(plan.get("case_plan_sha256"), str) and len(plan["case_plan_sha256"]) == 64,
                 step, "missing digest")
    checks = _index(plan["result_checks"], "id", step)
    for check in checks.values():
        _validate_hint(check, step)
        comparator = check.get("compare", "equal")
        _require(isinstance(comparator, str) and comparator in _COMPARATORS, step, "invalid comparator")
    return checks


def _check_criteria(original, planned, sid):
    _validate_hint(original, sid)
    _validate_hint(planned, sid)
    defaults = {"compare": "equal", "kind": "business", "require_change": False}
    for field in ("expected", "source", "wait", "compare", "kind", "selector", "target", "area", "read_hint",
                  "label", "row", "dialog", "role", "attribute", "require_change", "write_level"):
        default = defaults.get(field)
        _require(same_value(original.get(field, default), planned.get(field, default)), sid, "changed " + field)


def login_actions(actions):
    """Only the two controlled fills followed by a mandatory login click."""
    return ([a.get("kind") for a in actions] == ["fill", "fill", "click"]
            and all(a.get("secret") is True for a in actions[:2])
            and not any(a.get("optional") or a.get("write") for a in actions))


def _preparation_only(plan, original, generated):
    """An explicitly empty login is valid only before independently checked business steps."""
    if (original.get("result_checks") != [] or original.get("operation") != "login"
            or generated is not plan["steps"][0] or generated.get("credential_entry") is not True
            or not generated.get("checks") or "result_checks" in generated
            or "case_binding" in generated or "case_binding" in original):
        return False
    if not login_actions(generated.get("actions") or []):
        return False
    return any(s.get("operation") != "login" and not s.get("credential_entry")
               and any(c.get("kind", "business") == "business" for c in s.get("result_checks", []))
               for s in plan["steps"][1:])


def original_requirements(plan):
    """Keep the approved source separate from the generated checks and the receipt."""
    source = plan.get("original_case") or {}
    if not isinstance(source, dict) or source.get("version") != "1.3":
        return {}
    _require(isinstance(source.get("source"), str) and source["source"].strip()
             and source.get("case_id") == plan["case_id"]
             and source.get("branch_id", plan.get("branch_id")) == plan.get("branch_id")
             and isinstance(source.get("steps"), list) and len(source["steps"]) == len(plan["steps"]),
             plan["case_id"], "source identity")
    for original, generated in zip(source["steps"], plan["steps"], strict=True):
        sid = generated["step_id"]
        operation = generated.get("operation") or generated.get("action")
        _require(isinstance(original, dict) and original.get("step_id") == sid and original.get("operation") == operation
                 and isinstance(original.get("action"), str) and original["action"].strip()
                 and isinstance(original.get("expected_result"), str) and original["expected_result"].strip(),
                 sid, "source step")
        checks = {} if _preparation_only(plan, original, generated) else validate_checks(original)
        if source.get("source_branch_id") and "case_binding" not in generated:
            raise ValueError(f"E_CASE_RESULT: {sid} missing binding")
        if "case_binding" in generated:
            bound = validate_checks(generated)
            # The adapter freezes both business and explicitly requested technical fields.
            # Diagnostics are on demand and cannot substitute for a required field.
            required = {k for k, c in checks.items() if c.get("kind", "business") in ("business", "technical")}
            _require(set(bound) == required, sid, "source binding differs")
        _require(all(c.get("kind", "business") in ("business", "technical", "diagnostic")
                     for c in checks.values()), sid, "check kind")
        # 计划可以漏项，但不能替换原稿的判据或用途。
        if "result_checks" in generated:
            for key, row in validate_checks(generated).items():
                _require(key in checks, sid, "unknown result")
                _check_criteria(checks[key], row, sid)
    return {"original_requirements": source}


def _check_reference(row, project, step, identity):
    name, ref = row["result_id"], row["evidence"]
    _require(isinstance(ref, dict) and all(isinstance(ref.get(k), str) and ref[k].strip()
             for k in ("file", "sha256", "pointer")), step, name + " reference")
    _require(ref["pointer"].startswith("/") and len(ref["sha256"]) == 64, step, name + " pointer")
    _require(row.get("ownership") in ("label", "same-row", "selector"), step, name + " ownership")
    if project is None:
        return
    relative = Path(ref["file"])
    source = (project / relative).resolve()
    _require(not relative.anchor and source.is_relative_to(project.resolve())
             and source.suffix.lower() == ".json" and source.is_file(), step, name + " file")
    raw = source.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == ref["sha256"], step, name + " digest")
    try:
        if identity.get("verification_actor"):
            from ui_test_core.strict_json import loads_strict
            value = loads_strict(raw.decode("utf8"))
        else:
            value = json.loads(raw)
        fact = None
        parts = ref["pointer"][1:].split("/")
        if identity or isinstance(value, list) and parts[-1] == "value":
            _require(len(parts) == 2 and parts[0].isascii() and parts[0].isdecimal()
                     and parts[1] == "value" and isinstance(value, list), step, name + " reference")
            fact = value[int(parts[0])]
            _require(isinstance(fact, dict) and fact.get("id") == name
                     and all(same_value(fact.get(k), v) for k, v in identity.items()), step, name + " identity")
        for segment in parts:
            segment = segment.replace("~1", "/").replace("~0", "~")
            if isinstance(value, list):
                _require(segment.isascii() and segment.isdecimal(), step, name + " index")
                segment = int(segment)
            value = value[segment]
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"E_CASE_RESULT: {step} {name} pointer") from exc
    _require(same_value(value, row["actual"]), step, name + " value")
    return fact


def validate_results(plan, observation, project=None, case=None, *, versioned=False):
    if "result_checks" not in plan and "results" not in observation:
        return
    step = plan["step_id"]
    checks = validate_checks(plan) if "result_checks" in plan else None
    passed = observation.get("status") == "passed"
    binding = plan.get("case_binding")
    # 有原稿时由版本化评估判定业务结果，保留缺项，不能补造读值。
    separate = versioned or bool(case and case.get("original_requirements"))
    native = (isinstance(plan.get("verify"), dict) and plan["verify"].get("native") is True
              and observation.get("verification_actor") in ("codex", "midscene"))
    if binding and "object_id" in binding and observation.get("object_id") is not None:
        _require(same_value(observation["object_id"], binding["object_id"]), step, "object mismatch")
    if (not passed or separate) and "results" not in observation:
        return
    if separate and observation.get("results") == []:
        return
    rows = _index(observation.get("results"), "result_id", step)
    if checks is not None:
        _require(rows.keys() <= checks.keys() if separate else rows.keys() == checks.keys(),
                 step, "result set differs")
    for name, row in rows.items():
        # 旧格式回执只保留实际给出的逐项记录，不能据此补造计划或推断覆盖。
        check = checks[name] if checks is not None else row
        for field in ("source", "wait"):
            if field in check:
                _require(same_value(check[field], row.get(field)), step, name + " " + field)
        expected = check["expected"]
        _require(same_value(row["expected"], expected), step, name)
        status = row.get("status")
        _require(status in ("passed", "mismatch", "not-ready", "not-run", "unreadable"), step, name)
        # 旧版原生步骤仅允许计划明确列出的辅助项单独记录未通过状态。
        auxiliary = native and checks is not None and check.get("kind") in ("technical", "diagnostic")
        _require(separate or auxiliary or not passed or status == "passed", step, name)
        if status not in ("passed", "mismatch") and (separate or auxiliary):
            _require(row.get("actual") is None, step, name + " unverified actual")
        if status in ("passed", "mismatch"):
            if binding and "object_id" in binding:
                _require(same_value(observation.get("object_id"), binding["object_id"]), step, "missing object")
            actual = row.get("actual")
            evidence = row.get("evidence")
            _require(actual is not None and (isinstance(evidence, str) and evidence.strip()
                     or isinstance(evidence, dict) and evidence), step, name)
            if checks is None:
                continue
            if (separate or native) and case and project and observation.get("verification_actor") in {"codex", "midscene"}:
                from ui_test_core.native_results import verify_native, NativeTimingError
                stage = "midscene" if observation["verification_actor"] == "midscene" else "explore-chrome"
                try:
                    verify_native(stage, case, observation, plan, check, row, project)
                except NativeTimingError:
                    # Preserve the original receipt. The versioned assessment
                    # requalifies each item and reports only this one as missing.
                    if (case.get("original_requirements") or {}).get("version") != "1.3":
                        raise
            elif "case_plan_sha256" in plan:
                identity = {}
                if case and "case_binding" in plan:
                    identity = dict(case_id=case["case_id"], step_id=step, run_id=case["run_id"],
                                    attempt_id=case["attempt_ref"], case_plan_sha256=plan["case_plan_sha256"])
                _check_reference(row, project, step, identity)
            matched = _matches(check, actual, step)
            _require(matched == (status == "passed"), step, name)


def validate_case_results(case, project=None):
    planned = {}
    for plan in case["planned_steps"]:
        if "result_checks" in plan:
            step = plan["step_id"]
            _require(step not in planned, step, "duplicate plan")
            validate_checks(plan)
            link = plan.get("case_binding")
            if link:
                _require(link["case_id"] == case["case_id"], step, "case mismatch")
            planned[step] = plan
    seen = set()
    for observation in case["steps"]:
        step = observation.get("step_id")
        if step in planned:
            _require(step not in seen, step, "duplicate observation")
            validate_results(planned[step], observation, project, case)
            seen.add(step)
    if (not case.get("original_requirements") and case["status"] in ("passed", "observed", "complete")
            and not case.get("stopped_before")):
        for step in planned:
            _require(step in seen, step, "missing observation")
