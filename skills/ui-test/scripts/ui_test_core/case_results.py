"""校验执行计划内的独立结果。旧版未声明逐项检查时保留原有行为。"""
import hashlib
import json
from operator import eq, ge, le, contains
from pathlib import Path

_COMPARATORS = {"equal": eq, "contains": contains, "at-least": ge, "at-most": le}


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
        comparator = check.get("compare", "equal")
        _require(isinstance(comparator, str) and comparator in _COMPARATORS, step, "invalid comparator")
    return checks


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
        value = json.loads(raw)
        parts = ref["pointer"][1:].split("/")
        if identity or isinstance(value, list) and parts[-1] == "value":
            _require(len(parts) == 2 and parts[0].isascii() and parts[0].isdecimal()
                     and parts[1] == "value" and isinstance(value, list), step, name + " reference")
            fact = value[int(parts[0])]
            _require(isinstance(fact, dict) and fact.get("id") == name
                     and all(fact.get(k) == v for k, v in identity.items()), step, name + " identity")
        for segment in parts:
            segment = segment.replace("~1", "/").replace("~0", "~")
            if isinstance(value, list):
                _require(segment.isascii() and segment.isdecimal(), step, name + " index")
                segment = int(segment)
            value = value[segment]
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"E_CASE_RESULT: {step} {name} pointer") from exc
    _require(type(value) is type(row["actual"]) and value == row["actual"], step, name + " value")


def validate_results(plan, observation, project=None, case=None):
    if "result_checks" not in plan and "results" not in observation:
        return
    step = plan["step_id"]
    checks = validate_checks(plan) if "result_checks" in plan else None
    passed = observation.get("status") == "passed"
    if not passed and "results" not in observation:
        return
    rows = _index(observation.get("results"), "result_id", step)
    if checks is not None:
        _require(rows.keys() == checks.keys(), step, "result set differs")
    for name, row in rows.items():
        # 旧格式回执只保留实际给出的逐项记录，不能据此补造计划或推断覆盖。
        check = checks[name] if checks is not None else row
        for field in ("source", "wait"):
            if field in check:
                _require(check[field] == row.get(field), step, name + " " + field)
        expected = check["expected"]
        _require(type(row["expected"]) is type(expected) and row["expected"] == expected, step, name)
        status = row.get("status")
        _require(status in ("passed", "mismatch", "not-ready", "not-run", "unreadable"), step, name)
        _require(not passed or status == "passed", step, name)
        if status in ("passed", "mismatch"):
            actual = row.get("actual")
            evidence = row.get("evidence")
            _require(actual is not None and (isinstance(evidence, str) and evidence.strip()
                     or isinstance(evidence, dict) and evidence), step, name)
            if checks is None:
                continue
            if "case_plan_sha256" in plan:
                identity = {}
                if case and "case_binding" in plan:
                    identity = dict(case_id=case["case_id"], step_id=step, run_id=case["run_id"],
                                    attempt_id=case["attempt_ref"], case_plan_sha256=plan["case_plan_sha256"])
                _check_reference(row, project, step, identity)
            compare = _COMPARATORS[check.get("compare", "equal")]
            try:
                matched = type(actual) is type(expected) and compare(actual, expected)
            except TypeError as exc:
                raise ValueError(f"E_CASE_RESULT: {step} {name} incomparable") from exc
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
    if case["status"] in ("passed", "observed", "complete") and not case.get("stopped_before"):
        for step in planned:
            _require(step in seen, step, "missing observation")
