"""Reserve and publish a Chrome exploration executed by the current Codex host."""
import argparse
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5


# Resolve shared readers before importing them. Relocated Chrome packages need
# the explicit CLI suite even on the read-only check-undispatched path.
def shared_scripts():
    if __name__ == "__main__":
        parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
        parser.add_argument("--suite", type=Path)
        options, _ = parser.parse_known_args()
        if options.suite:
            return options.suite.resolve() / "scripts"
    return Path(__file__).resolve().parents[2] / "ui-test/scripts"


SHARED = shared_scripts()
navigation = runpy.run_path(str(Path(__file__).with_name("navigation.py")))
presentation = runpy.run_path(str(Path(__file__).with_name("presentation.py")))
feedback = runpy.run_path(str(SHARED / "observer/feedback.py"))
native = runpy.run_path(str(Path(__file__).with_name("native_dialog.py")))

audit_transfers = runpy.run_path(str(Path(__file__).with_name("batch_transfer.py")))["audit"]
linked = runpy.run_path(str(SHARED / "observer/linked_case.py"))
chain = runpy.run_path(str(Path(__file__).with_name("write_chain.py")))
technical = runpy.run_path(str(SHARED / "observer/technical.py"))
monitoring = runpy.run_path(str(SHARED / "observer/monitoring.py"))
findings_pass = feedback["findings_pass"]
STAGE = "explore-chrome"
TOOLS = {"read": "take_snapshot", "fill": "fill", "click": "click", "select": "fill"}
STATUSES = {"passed", "failed", "blocked", "unknown"}
APPROVAL = ".chrome-plan-approval.json"
CASE_KEYS = ("case_id", "branch_id", "attempt_ref")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value)


def case_identity(row):
    return tuple(row[key] for key in CASE_KEYS)


def case_plans(plan):
    if "cases" not in plan:
        return [plan]
    cases = plan["cases"]
    if (not isinstance(cases, list) or not cases or
            any(not isinstance(row, dict) for row in cases) or
            any(key in plan for key in (*CASE_KEYS, "steps", "stopped_before"))):
        raise ValueError("E_CHROME_PLAN_CASES")
    return [{"target_url": plan.get("target_url"), **row} for row in cases]


def valid_response(response):
    origin = response.get("origin")
    if not text(origin):
        return False
    url = urlsplit(origin)
    obj, business = response.get("object"), response.get("business")
    timeout = response.get("timeoutMs", 1500)
    if (url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or
            origin != f"{url.scheme}://{url.netloc}" or not str(response.get("pathname", "")).startswith("/") or
            not re.fullmatch(r"[A-Z]+", str(response.get("method", ""))) or
            type(timeout) is not int or not 1 <= timeout <= 60000 or
            not isinstance(obj, dict) or not isinstance(business, dict) or
            obj.get("source") not in {"query", "json"}):
        return False
    for field in (obj, business):
        if not text(field.get("key")) or "value" not in field:
            return False
        value = field["value"]
        if value is not None and (type(value) not in (str, bool, int, float) or
                                  type(value) in (int, float) and not math.isfinite(value)):
            return False
    return obj["source"] != "query" or isinstance(obj["value"], str)


def valid_frame(frame):
    if (set(frame) - {"selector", "title", "url", "timeOrigin"} or
            not all(text(frame.get(key)) for key in ("selector", "title", "url"))):
        return False
    url = urlsplit(frame["url"])
    born = frame.get("timeOrigin", 1)
    return (url.scheme in {"http", "https"} and bool(url.hostname) and not url.username and not url.password
            and type(born) in (int, float) and math.isfinite(born) and born > 0)


def valid_button_plan(step, target):
    count = step.get("max_actions", 1)
    if (step["action"] != "click" or type(count) is not int or count != 1 or
            target.get("role") != "button" or not text(target.get("name"))):
        return False
    base = {"strategy", "role", "name"}
    if target.get("strategy") == "unique":
        return set(target) == base
    if (target.get("strategy") != "row" or set(target) != base | {"scope", "source", "fields"} or
            not text(target["scope"]) or not text(target["source"])):
        return False
    fields = target["fields"]
    if (not isinstance(fields, list) or not all(isinstance(field, dict) and text(field.get("column"))
            and not set(field) - {"column", "expected", "optional"}
            and type(field.get("optional", False)) is bool
            and ("expected" not in field or text(field["expected"]) and not field.get("optional"))
            for field in fields)):
        return False
    return (len({field["column"].strip() for field in fields}) == len(fields)
            and any("expected" in field for field in fields)
            and any("expected" not in field and not field.get("optional") for field in fields))


def compound_step(step):
    return ((step.get("target") or {}).get("strategy") == "query" or "from_step" in step
            or "allowed_actions" in step or "dialog" in step["verify"])


def linked_result(step):
    return "from_step" in step and ("write" in step["verify"] or step["action"] == "read")


def valid_link(step, previous):
    """Also subject to the ordinary write, visible and target validators below."""
    if not previous or step["from_step"] != previous["step_id"] or "value" in step:
        return False
    target = step.get("target") or {}
    verify = step["verify"]
    if step["action"] == "read":
        return (step.get("risk_level") == "r0-read-only" and "allowed_actions" not in step
                and "max_actions" not in step and target.get("strategy") == "snapshot"
                and set(verify) == {"visible"} and "write" in previous["verify"]
                and "from_step" in previous and previous["verify"].get("visible", {}).get("selector")
                == verify["visible"].get("selector"))
    return (step.get("risk_level") == "r2-ui-write-test" and step.get("max_actions") == 1
            and step.get("allowed_actions") == ["click"] and set(verify) <= {"visible", "response", "write"}
            and previous.get("target", {}).get("strategy") == "query"
            and previous["target"]["result"] == target)


def valid_compound(step, previous):
    target = step.get("target")
    query = target.get("strategy") == "query"
    key = "query" if query else "dialog"
    verify = step["verify"]
    check = verify.get(key)
    expected = ["fill", "check", "click", "wait"] if query else ["click", "inspect"]
    if (step["action"] != "click" or step.get("risk_level") != "r2-ui-write-test"
            or type(step.get("max_actions")) is not int or step["max_actions"] != 1
            or step.get("allowed_actions") != expected or "value" in step
            or type(step.get("capture_viewport", False)) is not bool
            or set(verify) != {key} or not isinstance(check, dict)
            or set(check) != ({"text", "timeoutMs"} if query else {"text", "timeoutMs", "column"})
            or type(check["timeoutMs"]) is not int or not 1 <= check["timeoutMs"] <= 60000
            or not text(check["text"]) or check["text"].count("{value}") != 1):
        return False
    result = target.get("result") if query else target
    if (not isinstance(result, dict) or result.get("strategy") != "row"
            or not valid_button_plan(step, result) or any(f.get("optional") for f in result["fields"])):
        return False
    columns = [f["column"] for f in result["fields"] if "expected" not in f]
    if query:
        return (set(target) == {"strategy", "scope", "field", "name", "result"}
                and "from_step" not in step and text(target["scope"]) and text(target["name"])
                and target["field"] in columns)
    return bool(previous and previous["step_id"] == step.get("from_step")
                and previous.get("target", {}).get("result") == target and check["column"] in columns)


def identifies(value, identity):
    parts = value.split(identity)
    return len(parts) == 2 and not re.search(r"[A-Za-z0-9_-]", parts[0][-1:] + parts[1][:1])


def valid_write_plan(step):
    verify = step["verify"]
    write, visible = verify["write"], verify.get("visible")
    response, target = verify.get("response", {}), step.get("target")
    if not isinstance(target, dict) or not valid_response(response):
        return False
    identity = response["object"]["value"]
    level, alone = write.get("level"), write.get("allow_receipt_only")
    count = step.get("max_actions", 1)
    return (step["action"] == "click" and type(count) is int and count == 1 and "control" not in verify
            and target.get("strategy") in ("row", "snapshot", "unique") and target.get("role") == "button"
            and level in ("accepted", "rejected", "sent", "delivered", "feedback")
            and not set(write) - {"level", "allow_receipt_only", "rejected_text", "required"}
            and technical["valid_required"](write)
            and type(alone) is bool and text(identity)
            and response["business"]["key"] == "accepted" and response["business"]["value"] is (level != "rejected")
            and (visible.get("require_change") is True if visible else alone and level in ("accepted", "rejected"))
            and ("rejected_text" not in write or visible and text(write["rejected_text"])
                 and identifies(write["rejected_text"], identity) and write["rejected_text"] != visible.get("text")))


def write_evidence(spec, row):
    """Reconcile the original facts against the approved write before sealing."""
    status = row["status"]
    count = row.get("dispatch_count")
    result = row.get("readback")
    if (type(count) is not int or count != int(status != "blocked")
            or count and row.get("action_tool") != "click" or not count and result is not None
            or not count and row.get("action_tool") and row.get("dispatch_outcome") != "not-dispatched"):
        raise ValueError("E_CHROME_STEP_DISPATCH")
    evidence = dict(action_count=count, dispatch_count=count)
    if "dispatch_outcome" in row:
        if row["dispatch_outcome"] != ("unconfirmed" if count else "not-dispatched"):
            raise ValueError("E_CHROME_STEP_DISPATCH")
        evidence["dispatch_outcome"] = row["dispatch_outcome"]
    if not result:
        if status not in ("blocked", "unknown"):
            raise ValueError("E_CHROME_STEP_WRITE")
        return evidence
    write, response = spec["write"], spec["response"]
    level, identity = write["level"], response["object"]["value"]
    receipt, page = result["interface_result"], result["page_result"]
    if any(receipt.get(key) != response[key] for key in ("origin", "method", "pathname", "object")):
        raise ValueError("E_CHROME_STEP_WRITE")
    natural = "unknown"
    if receipt["status"] in ("passed", "failed"):
        positive = receipt.get("actual")
        if (type(positive) is not bool or type(receipt.get("matches")) is not int or receipt["matches"] != 1
                or receipt.get("response_object") != identity or receipt.get("field") != "accepted"
                or positive and not 200 <= receipt.get("http_status", 0) < 300
                or (receipt["status"] == "passed") != (positive is response["business"]["value"])):
            raise ValueError("E_CHROME_STEP_WRITE")
        natural = "accepted" if positive else "rejected"
    visible = spec.get("visible")
    actual = page.get("actual")
    current = scoped = False
    if visible:
        baseline = page.get("baseline", {})
        if (page.get("selector") != visible["selector"] or baseline.get("state") not in ("visible", "absent", "hidden")
                or baseline["state"] == "visible" and not isinstance(baseline.get("actual"), str)
                or "before_text" in visible and baseline.get("actual") != visible["before_text"]):
            raise ValueError("E_CHROME_STEP_WRITE")
        current = text(actual) and actual != baseline.get("actual")
        scoped = (current and page.get("status") == "passed" and actual == visible["text"]
                  and identifies(actual, identity) and level != "feedback")
    elif page != {"status": "not-required"}:
        raise ValueError("E_CHROME_STEP_WRITE")
    observed = "unknown"
    if current and actual == write.get("rejected_text"):
        observed = "rejected"
    elif scoped and level in ("accepted", "rejected"):
        observed = level
    required = (technical["validate_events"](spec, receipt, result["timing"])
                if "events" in receipt or "required" in write else {})
    replies = {event["accepted"] for event in receipt.get("events", []) if type(event.get("accepted")) is bool}
    ambiguous = "events" in receipt and receipt.get("matches", 0) > 1
    if (len(replies) > 1 or natural != "unknown" and observed not in ("unknown", natural)
            or natural == "rejected" and scoped and level in ("sent", "delivered")):
        observed = "conflict"
    elif ambiguous:
        observed = "unknown"
    elif observed == "unknown" and write["allow_receipt_only"]:
        observed = natural
    expected = dict(object_id=identity, level=level, acceptance=observed, sent="unknown", delivered="unknown",
                    feedback=actual, feedback_status="recorded" if current else "unverified")
    verdict = "unknown"
    if not ambiguous and scoped and level in ("sent", "delivered") and observed != "conflict":
        expected[level], verdict = "verified", "passed"
    elif observed in ("accepted", "rejected"):
        if level == "feedback":
            verdict = "passed" if current else "unknown"
        elif level in ("accepted", "rejected") or observed == "rejected":
            verdict = "passed" if level == observed else "failed"
    if required:
        expected["required"] = required
        if "unknown" in required.values():
            verdict = "unknown"
        elif verdict == "passed" and "failed" in required.values():
            verdict = "failed"
    if row.get("dispatch_outcome") == "unconfirmed":
        verdict = "unknown"
    if result.get("write_result") != expected or status != verdict:
        raise ValueError("E_CHROME_STEP_WRITE")
    evidence["write_result"] = expected
    return evidence


def case_results_contract():
    # check-plan 可以在完整套件尚未激活时单独运行。
    source = SHARED / "ui_test_core/case_results.py"
    return runpy.run_path(str(source))


def semantic_plan(step):
    verify, target = step["verify"], step.get("target")
    checks = step.get("result_checks")
    if (not isinstance(target, dict) or target.get("strategy") != "semantic" or
            set(target) - {"strategy","area","dialog","row","role","name"} or
            not all(text(target.get(k)) for k in ("role","name")) or
            any(not text(target[k]) for k in ("area","dialog") if k in target) or
            "row" in target and not (isinstance(target["row"], list) and target["row"] and
                                     all(isinstance(v,str) for v in target["row"])) or
            not isinstance(verify,dict) or verify.get("native") is not True or
            set(verify) - {"native","frame","auxiliary","write","response"} or
            "frame" in verify and (not isinstance(verify["frame"],dict) or not valid_frame(verify["frame"])) or
            "auxiliary" in verify and (not isinstance(verify["auxiliary"],dict) or
                set(verify["auxiliary"]) != {"selector","before_text"} or
                not all(text(v) for v in verify["auxiliary"].values())) or
            any(k in step for k in ("write_guard","from_step","native_dialog","navigation_recovery",
                                    "allowed_actions","presentation","display_only")) or
            type(step.get("capture_viewport",False)) is not bool or type(step.get("max_actions",1)) is not int or
            step.get("max_actions",1) != 1 or
            not checks or any(not text(c.get("area")) or not text(c.get("target",c.get("label"))) for c in checks)):
        return False
    if step["action"] in ("fill","select"):
        if (not isinstance(step.get("value"),str) or
                step["action"] == "select" and (target["role"] != "combobox" or not text(step["value"]))):
            return False
    elif "value" in step:
        return False
    if "write" not in verify:
        return "response" not in verify and (
            step.get("risk_level") in ("r0-read-only","r1-read-only-authenticated") or
            step["action"] in ("fill","select") and step.get("risk_level") == "r2-ui-write-test")
    response, write = verify.get("response"), verify["write"]
    return (step["action"] == "click" and target["role"] == "button" and step.get("risk_level") == "r2-ui-write-test"
            and isinstance(response,dict) and valid_response(response) and text(response["object"]["value"])
            and response["object"]["value"] in target.get("row", []) and isinstance(write,dict)
            and all(owner.get("object_id", response["object"]["value"]) == response["object"]["value"]
                    for owner in (step, step.get("case_binding") or {}))
            and set(write) in ({"level","allow_receipt_only"}, {"level","allow_receipt_only","state_field"})
            and ("state_field" not in write or write["level"] == "rejected" and text(write["state_field"]))
            and write["level"] in ("accepted","rejected")
            and write["allow_receipt_only"] is False and response["business"]["key"] == "accepted"
            and response["business"]["value"] is (write["level"] == "accepted"))


def verify_native_effect(step, row, read, require):
    """Reconcile the effect from the observed values. A plan level is only an expectation."""
    spec = step["verify"]
    level = spec["write"]["level"]
    response = spec["response"]
    identity = response["object"]["value"]
    require(row.get("dispatch_count") == 1 and row.get("action_tool") == "click"
            and row["locator"]["identity"]["row"] == step["target"]["row"]
            and read.get("object_id") == identity)
    phrases = json.loads(Path(__file__).with_name("native_effects.json").read_text("utf8"))

    def outcome(value):
        return next((state for state, templates in phrases.items()
                     if any(value == phrase.replace("{id}", identity) for phrase in templates)), None)

    receipt = read["interface_result"]
    natural = None
    if "events" in receipt:
        require(all(receipt.get(key) == response[key] for key in ("origin", "method", "pathname", "object")))
        technical["validate_events"](spec, receipt, read["timing"])
        if receipt["status"] in ("passed", "failed"):
            actual = receipt.get("actual")
            require(type(actual) is bool and receipt.get("response_object") == identity
                    and receipt.get("field") == "accepted" and receipt.get("expected") is response["business"]["value"]
                    and (receipt["status"] == "passed") == (actual is response["business"]["value"]))
            natural = "accepted" if actual else "rejected"
        else:
            require(receipt["status"] == "insufficient"
                    and (receipt["matches"] != 1 or "accepted" not in receipt["events"][0]))
    else:
        require(receipt.get("status") == "unknown" and set(receipt) == {"status", "reason"})
    expected = dict(object_id=identity, level=level, sent="unknown", delivered="unknown")
    notices = []
    unchanged = "unknown"
    for check, item in zip(step["result_checks"], read["results"], strict=True):
        if check.get("kind", "business") != "business" or item["status"] not in ("passed", "mismatch"):
            continue
        proof, actual = item["assertion"], item["actual"]
        if proof["role"] in ("status", "alert"):
            require(proof.get("before") != actual)
            if outcome(actual):
                notices.append(item)
        elif (check["id"] == "unchanged" and check.get("row") == step["target"]["row"]
              and check.get("area") == step["target"].get("area")
              and check.get("dialog") == step["target"].get("dialog")
              and check.get("target") == spec["write"].get("state_field", "State")
              and check.get("compare", "equal") == "equal" and check["expected"] != identity
              and proof["role"] != "log" and "before" in proof and proof["before"] == check["expected"]):
            unchanged = "passed" if type(proof["before"]) is type(actual) and proof["before"] == actual else "failed"
    states = {outcome(item["actual"]) for item in notices}
    acceptance = next(iter(states)) if len(states) == 1 else "conflict" if states else "unknown"
    if natural and states and (len(states) > 1 or natural != acceptance):
        acceptance = "conflict"
        check = read.get("write_result", {}).get("recheck")
        require(isinstance(check, dict))
        expected["recheck"] = check
        if "reason" in check:
            require(set(check) == {"reason"} and text(check["reason"]))
        else:
            trace = read["native_trace"]
            require(check.get("result_id") == notices[0]["result_id"] and text(check.get("execution_ref"))
                    and check["execution_ref"] not in (trace["before_ref"], trace["execution_ref"],
                                                       trace["action_receipt_ref"], row.get("selection_ref"))
                    and re.fullmatch("[0-9a-f]{64}", check.get("snapshot_sha256", ""))
                    and check.get("excerpt") and "actual" in check)
            if len(states) == 1 and outcome(check["actual"]) == natural:
                acceptance = natural
    expected["acceptance"] = acceptance
    if level == "rejected":
        expected["required"] = {"unchanged": unchanged}
    statuses = {r["status"] for c, r in zip(step["result_checks"], read["results"], strict=True)
                if c.get("kind", "business") == "business"}
    if ("mismatch" in statuses or level == "rejected" and unchanged == "failed"
            or acceptance in ("accepted", "rejected") and level != acceptance):
        verdict = "failed"
    elif statuses == {"passed"} and acceptance == level and (level != "rejected" or unchanged == "passed"):
        verdict = "passed"
    else:
        verdict = "unknown"
    require(read.get("write_result") == expected and row.get("status") == verdict)


def semantic_proof(step, row, binding, *, sealed_native=False):
    read, locator = row.get("readback"), row.get("locator")
    def require(condition):
        if not condition:
            raise ValueError("E_CHROME_NATIVE: " + step["step_id"])
    if locator:
        require(text(locator.get("basis")) and text(locator.get("snapshot_receipt_ref"))
                and locator["snapshot_excerpt"].startswith("uid=" + locator["uid"] + " ")
                and locator.get("identity",{}).get("name") == step["target"]["name"])
    if row.get("action_tool"):
        require(locator and (step["action"] == "read" or text(locator.get("hit_ref"))))
    result = {k:row[k] for k in ("dispatch_count","claim","selection_ref","menu_recovery","deviation") if k in row}
    if "write" in step["verify"] and row.get("action_tool"):
        require(re.fullmatch("[0-9a-f]{64}",row.get("claim","")) and
                step["verify"]["response"]["object"]["value"] in locator["identity"]["row"])
    if read is None:
        require(row.get("status") != "passed")
        return result
    trace = read.get("native_trace",{})
    require(row.get("action_receipt_ref") and read.get("binding") == binding and
            read.get("verification_actor") == "codex" and row.get("status") == read.get("status") and
            trace.get("host",{}).get("source") == "chrome-devtools-mcp" and text(trace["host"].get("version")) and
            trace.get("pageId") == binding["pageId"] and trace.get("tool") == "take_snapshot" and
            text(trace.get("execution_ref")) and trace.get("action_receipt_ref") == row["action_receipt_ref"])
    if step["action"] == "read":
        require(trace["execution_ref"] == row["action_receipt_ref"])
        if trace.get("native_version") == 2:
            require(type(row.get("dispatch_count")) is int and row["dispatch_count"] == 1)
    else:
        require(trace.get("before_ref") == locator["snapshot_receipt_ref"] and
                trace["execution_ref"] not in (trace["before_ref"],row["action_receipt_ref"],row.get("selection_ref")))
    require([r["result_id"] for r in read["results"]] == [c["id"] for c in step["result_checks"]])
    for item in read["results"]:
        require(item.get("verification_actor") == "codex")
        if item["status"] not in ("passed","mismatch"):
            continue
        proof = item.get("assertion",{})
        require(all(proof.get(k)==v for k,v in trace.items()) and proof.get("passed") is (item["status"]=="passed")
                and proof.get("excerpt"))
    if "write" in step["verify"]:
        # 仅在已有封存记录逐字节校验后允许比较旧投影。新发布和写入续行不适用。
        if sealed_native and "native_version" not in trace:
            # 旧版只允许按原对象还原，不能由该分支首发或补发写入权限。
            expected_id = step["verify"]["response"]["object"]["value"]
            require(read.get("object_id", expected_id) == expected_id
                    and read.get("write_result", {}).get("object_id") == expected_id)
        else:
            verify_native_effect(step, row, read, require)
    else:
        require("write_result" not in read)
    from ui_test_core.native_inputs import chrome_data
    data = chrome_data(step, row)
    if data is not None:
        result["business_data"] = data
    result.update({key:read[key] for key in ("verification_actor","actual_result","interface_result","native_trace",
                   "object_id","auxiliary","write_result") if key in read})
    return result


def validate_case(plan, *, archived=False, linked_pair=False):
    if not archived:
        case_results_contract()["validate_chrome_checks"](plan)
    for key in CASE_KEYS:
        if not valid_id(plan.get(key)):
            raise ValueError("E_CHROME_PLAN_IDENTITY: " + key)
    if not text(plan.get("target_url")):
        raise ValueError("E_CHROME_PLAN_TARGET")
    url = urlsplit(plan["target_url"])
    if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
        raise ValueError("E_CHROME_PLAN_TARGET")
    steps = plan["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError("E_CHROME_PLAN_STEPS")
    guard = plan.get("read_guard")
    if "read_guard" in plan and (not isinstance(guard, dict) or set(guard) != {"selector", "text"}
                                 or not all(text(value) for value in guard.values())):
        raise ValueError("E_CHROME_READ_PLAN")
    ids = set()
    feedback_sources = set()
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("E_CHROME_PLAN_STEP")
        step_id = step.get("step_id")
        if (not valid_id(step_id) or step_id in ids or step.get("action") not in TOOLS or
                not all(text(step.get(k)) for k in ("intent", "expected_result"))):
            raise ValueError("E_CHROME_PLAN_STEP: " + str(step_id))
        ids.add(step_id)
        if ("reveal" in step and not text(step["reveal"]) or
                "maskSelectors" in step and (not isinstance(step["maskSelectors"], list)
                or not all(map(text, step["maskSelectors"])))):
            raise ValueError("E_CHROME_CAPTURE_CONFIG")
        if "result_checks" in step:
            case_results_contract()["validate_checks"](step)
        if "presentation" in step:
            presentation["validate"](step, guard)
        if "feedback" in step:
            feedback["validate_spec"](step["feedback"])
            if "source" in step["feedback"]:
                source = step["feedback"]["source"]
                if source in feedback_sources:
                    raise ValueError("E_CHROME_FEEDBACK")
                feedback_sources.add(source)
        verify = step.get("verify")
        if isinstance(step.get("target"),dict) and step["target"].get("strategy")=="semantic":
            if guard or not semantic_plan(step):
                raise ValueError("E_CHROME_PLAN_NATIVE: " + step_id)
            continue
        if (not isinstance(verify, dict) or set(verify) - {"control", "visible", "response", "frame", "query", "dialog", "write"} or
                not all(isinstance(value, dict) for value in verify.values())):
            raise ValueError("E_CHROME_PLAN_VERIFICATION: " + step_id)
        if "native_dialog" in step:
            native["validate"](step)
        if linked_result(step):
            if not isinstance(step.get("target"), dict) or not valid_link(step, steps[len(ids)-2] if len(ids)>1 else None):
                raise ValueError("E_CHROME_PLAN_ACTIONS: " + step_id)
        elif "query" in verify or "dialog" in verify or "from_step" in step or "allowed_actions" in step or isinstance(step.get("target"), dict) and compound_step(step):
            if not isinstance(step.get("target"), dict) or not valid_compound(step, steps[len(ids)-2] if len(ids)>1 else None):
                raise ValueError("E_CHROME_PLAN_ACTIONS: " + step_id)
            continue
        control, visible = verify.get("control", {}), verify.get("visible", {})
        if step["action"] == "select":
            target = step.get("target")
            count = step.get("max_actions", 1)
            if (not isinstance(target, dict) or set(target) != {"heading"} or not text(target["heading"])
                    or not text(step.get("value")) or set(verify) != {"control"}
                    or not isinstance(control.get("value"), str) or set(control) - {"label", "value"}
                    or "label" in control and not text(control["label"])
                    or step.get("risk_level") not in {"r0-read-only", "r1-read-only-authenticated", "r2-ui-write-test"}
                    or type(count) is not int or count != 1 or type(step.get("capture_viewport", False)) is not bool):
                raise ValueError("E_CHROME_PLAN_SELECTION: " + step_id)
            continue
        if "write" in verify and not valid_write_plan(step):
            raise ValueError("E_CHROME_PLAN_WRITE: " + step_id)
        if ("frame" in verify and (not valid_frame(verify["frame"]) or
                                   not isinstance(step.get("target"), dict) or
                                   step["target"].get("strategy") != "snapshot") or
                type(visible.get("require_change", False)) is not bool or
                any(type(part.get("timeoutMs", 3000)) is not int or not 1 <= part.get("timeoutMs", 3000) <= 60000
                    for part in (control, visible)) or
                "control" in verify and not (
                text(control.get("selector")) and all(isinstance(control[k], str) for k in ("label", "value") if k in control)) or
                "visible" in verify and not (
                    text(visible.get("selector")) and text(visible.get("text")) and
                    ("before_text" not in visible or isinstance(visible["before_text"], str))) or
                not ("write" in verify or visible or any(key in control for key in ("label", "value"))) or
                "response" in verify and not valid_response(verify["response"])):
            raise ValueError("E_CHROME_PLAN_VERIFICATION: " + step_id)
        if step["action"] == "fill" and (not isinstance(step.get("value"), str)
                                          or not isinstance(control.get("value"), str)):
            raise ValueError("E_CHROME_PLAN_INPUT: " + step_id)
        target = step.get("target")
        if target is not None:
            if not isinstance(target, dict) or type(step.get("capture_viewport", False)) is not bool:
                raise ValueError("E_CHROME_PLAN_TARGET_SCOPE: " + step_id)
            strategy = target.get("strategy")
            snapshot = strategy == "snapshot" and all(text(target.get(key)) for key in ("selector", "role", "name"))
            if "name_prefix" in target:
                snapshot = (strategy == "snapshot" and set(target) == {"strategy", "role", "name_prefix", "selector"}
                            and all(text(value) for value in target.values()) and not step.get("write_guard")
                            and "native_dialog" not in step and "navigation_recovery" not in step)
            visual = (strategy in ("viewport", "icon") and step["action"] == "click"
                      and set(target) == {"strategy", "scope", "name"}
                      and text(target["scope"]) and text(target["name"])
                      and type(step.get("max_actions", 1)) is int and step.get("max_actions", 1) == 1
                      and type(step.get("allow_click_at", False)) is bool
                      and text(visible.get("before_text")) and visible["before_text"] != visible.get("text"))
            if not (snapshot or visual or valid_button_plan(step, target)) or snapshot and step["action"] == "fill" and target["selector"] != control["selector"]:
                raise ValueError("E_CHROME_PLAN_TARGET_SCOPE: " + step_id)
        if type(step.get("display_only", False)) is not bool or step.get("display_only") and not guard:
            raise ValueError("E_CHROME_READ_PLAN")
        if guard and "write_guard" in step and step.get("display_only"):
            raise ValueError("E_CHROME_READ_PLAN")
        if guard and "write_guard" not in step and (step["action"] != "read" or not target or target["strategy"] != "snapshot"
                      or set(verify) != {"visible"} or "before_text" in visible):
            raise ValueError("E_CHROME_READ_PLAN")
    if any("navigation_recovery" in step for step in steps):
        navigation["validate"](steps)
    if any("write_guard" in step for step in steps) or (
            not archived and sum("write" in step["verify"] for step in steps) > 1):
        if not linked_pair:
            chain["validate"](steps)
    if plan.get("stopped_before") is not None and plan["stopped_before"] not in ids:
        raise ValueError("E_CHROME_PLAN_STOP")


def validate_plan(raw, approved_sha256, *, archived=False):
    plan = validate_recorded_plan(raw, approved_sha256, archived=archived)
    # case_plans splits a batch into children. The executor also checks the
    # batch's own original, even when no top-level execution steps exist.
    if not archived and "cases" in plan and "original_case" in plan:
        case_results_contract()["validate_chrome_checks"](plan)
    return plan


def validate_recorded_plan(raw, approved_sha256, *, archived=False):
    """Keep existing receipt checks separate from new dispatch constraints."""
    if hashlib.sha256(raw).hexdigest() != approved_sha256:
        raise ValueError("E_CHROME_PLAN_APPROVAL")
    plan = json.loads(raw)
    if not isinstance(plan, dict) or not valid_id(plan.get("run_id")) or not text(plan.get("approval_ref")):
        raise ValueError("E_CHROME_PLAN_IDENTITY")
    cases = case_plans(plan)
    paired = set()
    for index, case in enumerate(cases):
        if "linked_call" in case:
            paired.update((index, index+1))
        validate_case(case, archived=archived, linked_pair=index in paired)
        monitoring["required_steps"](case)
        if "original_case" in case:
            case_results_contract()["original_requirements"](case)
    linked["layout"](plan, cases, chain["validate"])
    if len({case_identity(case) for case in cases}) != len(cases):
        raise ValueError("E_CHROME_PLAN_CASES")
    return plan


def prepare(suite, project, plan_path, approved_sha256, *, poc=None):
    from ui_test_core.artifact_layout import ProjectLayout

    raw = plan_path.read_bytes()
    plan = validate_plan(raw, approved_sha256)
    if suite.load_package("execution-report").scan_sensitive(plan):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    original = {}
    if poc is not None:
        from ui_test_core.poc_evidence import confirmed_poc
        if not confirmed_poc(poc, poc):
            raise ValueError("E_CHROME_POC_SCOPE")
        original["poc"] = poc
    from ui_test_core.case_delivery import validate_case_sources
    validate_case_sources(project, STAGE, plan["run_id"], case_plans(plan))
    output = ProjectLayout(project).reserve_run(STAGE, plan["run_id"], exclusive=True)
    source = output / "chrome-plan.json"
    source.write_bytes(raw)
    (output / APPROVAL).write_text(json.dumps({
        "run_id": plan["run_id"], "plan_sha256": approved_sha256, "approval_ref": plan["approval_ref"], **original,
    }), encoding="utf8")
    return dict(status="prepared", output=str(output), plan=str(source), project=str(project),
                plan_sha256=approved_sha256, approval_ref=plan["approval_ref"],
                run_id=plan["run_id"], execution_method=STAGE, **original)


def image_source(output, image):
    relative = Path(image)
    path = (output / relative).resolve(strict=True)
    if relative.is_absolute() or not path.is_relative_to(output) or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
    return relative, path


def image_evidence(output, case, step_id, row, *, point, role):
    image = row.get("image")
    if image is None:
        if point == "after" and row.get("action_tool") == "take_snapshot" and not row.get("image_missing_reason"):
            return []
        return [dict(point=point, role=role, missing_reason=row.get("image_missing_reason") or "宿主未交付本步可保存的原图")]
    relative, path = image_source(output, image)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    owner = [case, step_id, relative.as_posix(), sha]
    if point == "before":
        owner.append(point)
    capture_id = str(uuid5(NAMESPACE_URL, json.dumps(owner, sort_keys=True)))
    evidence = dict(stage=STAGE, **case, step_id=step_id, path=str(path), sha256=sha,
                    capture_id=capture_id, point=point, role=role)
    if text(row.get("image_receipt_ref")):
        evidence["source_ref"] = row["image_receipt_ref"]
    return [evidence]


def matches_passed_expectations(spec, readback, *, require_origin):
    control = spec.get("control", {})
    expected = {key:control[key] for key in ("label", "value") if key in control}
    if expected:
        result = readback.get("control_result", {})
        actual = result.get("actual", {})
        if (result.get("status") != "passed" or actual.get("selector") != control["selector"] or
                any(actual.get(key) != value for key, value in expected.items())):
            return False
    visible = spec.get("visible")
    if visible:
        result = readback.get("page_result", {})
        if (result.get("status") != "passed" or result.get("actual") != visible["text"] or
                result.get("selector") != visible["selector"]):
            return False
        if visible.get("require_change"):
            baseline = result.get("baseline")
            if not isinstance(baseline, dict) or baseline.get("state") not in {"visible", "absent", "hidden"}:
                return False
            if baseline["state"] == "visible" and (
                    not isinstance(baseline.get("actual"), str) or baseline["actual"].strip() == visible["text"]):
                return False
            if "before_text" in visible and baseline.get("actual") != visible["before_text"]:
                return False
    response = spec.get("response")
    if response:
        result = readback.get("interface_result", {})
        if (result.get("matches", 1) != 1 or result.get("status") != "passed" or result.get("field") != response["business"]["key"] or
                result.get("actual") != response["business"]["value"] or
                any(result.get(key) != response[key] for key in ("method", "pathname", "object")) or
                (require_origin or "origin" in result) and result.get("origin") != response.get("origin")):
            return False
    return True


def png_dimensions(source):
    with source.open("rb") as stream:
        header = stream.read(24)
    if len(header) != 24 or not header.startswith(b"\x89PNG\r\n\x1a\n") or header[12:16] != b"IHDR":
        raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
    return int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")


def coordinate_image(output, case, step_id, locator):
    coordinates = (locator.get(key) for key in ("x", "y", "image_x", "image_y", "device_pixel_ratio"))
    if not all(type(value) in (int, float) and math.isfinite(value) and value >= 0 for value in coordinates):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    image, receipt = locator.get("viewport_image"), locator.get("viewport_receipt_ref")
    if not text(image) or not text(receipt):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    _, source = image_source(output, image)
    width, height = png_dimensions(source)
    ratio = locator["device_pixel_ratio"]
    if (ratio <= 0 or locator["image_x"] >= width or locator["image_y"] >= height
            or not math.isclose(locator["x"] * ratio, locator["image_x"], abs_tol=1e-6)
            or not math.isclose(locator["y"] * ratio, locator["image_y"], abs_tol=1e-6)):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    return image_evidence(output, case, step_id, dict(image=image, image_receipt_ref=receipt), point="before", role="normal")


def valid_selection_readback(step, locator, readback):
    control = readback.get("control", {})
    check = readback.get("control_result", {})
    actual = check.get("actual", {})
    value = actual.get("value")
    selected = control.get("state", {}).get("selected")
    if (not isinstance(value, str) or not isinstance(selected, list) or control.get("role") != "combobox"
            or control.get("selector") != locator["selector"] or actual.get("selector") != locator["selector"]):
        return False
    spec = step["verify"]["control"]
    expected = dict(selected=[step["value"]], value=spec["value"])
    observed = dict(selected=selected, value=value)
    selection = dict(status="passed" if expected == observed else "failed", expected=expected, actual=observed)
    label = control.get("label")
    attribute = dict(actual=label, required="label" in spec, status="observed" if label else "missing")
    if attribute["required"]:
        attribute.update(expected=spec["label"], status="passed" if label == spec["label"] else "failed")
    status = "passed" if selection["status"] == "passed" and attribute["status"] != "failed" else "failed"
    return (check.get("status") == readback["status"] == status and actual.get("label") == label
            and readback.get("selection_result") == selection and readback.get("label_result") == attribute)


def cell_owner(target, locator, candidate, values):
    """Replay the bounded verbose snapshot excerpt, without trusting a row ordinal."""
    lines = locator["snapshot_excerpt"].splitlines()
    if len(lines) != len(values) + 4 or candidate.get("association") != "same-row":
        return False
    expected = [("region", target["scope"]), ("row", None),
                *(("cell", value) for value in values), ("cell", target["name"]), ("button", target["name"])]
    ids, depths = set(), []
    for line, (role, name) in zip(lines, expected):
        match = re.fullmatch(r'( *)uid=(\S+) ([\w-]+)(?: ("(?:[^"\\]|\\.)*"))?(?: [^"].*)?', line)
        if not match or match[2] in ids or match[3] != role:
            return False
        try:
            label = json.loads(match[4]) if match[4] else None
        except ValueError:
            return False
        if label != name or role == "cell" and not text(label):
            return False
        ids.add(match[2])
        depths.append(len(match[1]))
    return (match[2] == locator["uid"] and depths[0] < depths[1] < depths[2] < depths[-1]
            and len(set(depths[2:-1])) == 1
            and candidate.get("ownerName") == " ".join([*values, target["name"]]))


def valid_button_locator(target, locator, evidence):
    attempts = evidence.get("attempts")
    if (evidence.get("target") != target or not isinstance(attempts, list) or not attempts or
            not isinstance(attempts[-1], dict) or not text(locator.get("snapshot_receipt_ref"))):
        return False
    last = attempts[-1]
    selected = last.get("selected")
    candidates = last.get("candidates", [])
    if (not isinstance(selected, dict) or selected.get("uid") != locator.get("uid")
            or selected.get("name") != target["name"] or selected.get("hit") is not True
            or last.get("snapshot_receipt_ref") != locator["snapshot_receipt_ref"]
            or last.get("reason") or not text(last.get("basis")) or not isinstance(candidates, list)
            or selected.get("index") not in range(len(candidates))
            or candidates[selected["index"]].get("hit") is not True):
        return False
    if target["strategy"] == "unique":
        return len(candidates) == 1
    identity, rows = last.get("source"), last.get("rows")
    candidate = candidates[selected["index"]]
    if (not isinstance(identity, list) or len(identity) != len(target["fields"])
            or identity != locator.get("identity") or identity != attempts[0].get("source")
            or last.get("scope") != target["scope"] or not isinstance(rows, list)
            or not text(candidate.get("association")) or candidate.get("owner") not in range(len(rows))):
        return False
    columns = []
    for i, field in enumerate(target["fields"]):
        if field.get("optional") and all(row[i] in ("", "—", "–", "-") for row in rows):
            continue
        if not text(identity[i]) or identity[i] != field.get("expected", identity[i]):
            return False
        columns.append(i)
    matching = [index for index, row in enumerate(rows) if all(row[i] == identity[i] for i in columns)]
    if re.match(r"\s*uid=\S+ region\b", locator.get("snapshot_excerpt", "")):
        if not cell_owner(target, locator, candidate, rows[candidate["owner"]]):
            return False
    return (matching == [candidate["owner"]] and rows[candidate["owner"]] == locator.get("actual")
            and sum(c.get("owner") == candidate["owner"] for c in candidates) == 1)


def validate_actions(step, row, binding):
    target = step["target"]
    query = target["strategy"] == "query"
    result = target["result"] if query else target
    children = row.get("subactions")
    passed = row["status"] == "passed"
    source = row.get("source")
    operations = step["allowed_actions"]
    error = "E_CHROME_STEP_ACTIONS: " + step["step_id"]

    def require(ok):
        if not ok:
            raise ValueError(error)

    require(isinstance(children, list) and len(children) <= len(operations))
    require(not passed or query and len(children) == len(operations))
    values = []
    if source is not None:
        require(isinstance(source, dict) and source.get("region") == result["source"]
                and source.get("fields") == result["fields"] and binding and source.get("binding") == binding
                and source.get("verification_actor") == "playwright")
        values = source.get("values")
    if children:
        require(isinstance(values, list) and len(values) == len(result["fields"]) and
                all(text(v) and v not in ("—", "–", "-") and v == f.get("expected", v)
                    for v, f in zip(values, result["fields"])))
    check = step["verify"]["query" if query else "dialog"]
    column = target["field"] if query else check["column"]
    names = [column, column, target["name"], result["scope"]] if query else [target["name"], column]
    value = values[[field["column"] for field in result["fields"]].index(column)] if children else None
    expected = check["text"].replace("{value}", value) if value else None
    clicks = 0
    for i, child in enumerate(children):
        op = operations[i]
        action = op in ("fill", "click")
        require(isinstance(child, dict) and child.get("parent_step_id") == step["step_id"]
                and child.get("operation") == op and child.get("sequence") == i+1
                and child.get("target") == names[i] and child.get("scope") == target["scope"]
                and child.get("actor") == ("chrome-devtools-mcp" if action else "playwright")
                and child.get("tool") == (op if action else "readback")
                and type(child.get("dispatched")) is bool)
        reading = child.get("readback")
        if reading is not None:
            require(isinstance(reading, dict) and reading.get("binding") == binding and
                    reading.get("verification_actor") == "playwright" and text(reading.get("actual_result")))
        if action:
            locator = child.get("locator")
            require(isinstance(locator, dict) and locator.get("pageId") == binding["pageId"]
                    and locator.get("strategy") == target["strategy"] and text(locator.get("uid"))
                    and text(locator.get("snapshot_receipt_ref")) and text(locator.get("snapshot_excerpt"))
                    and text(locator.get("basis")))
            if child["dispatched"] or child.get("action_receipt_ref"):
                require(re.fullmatch("[0-9a-f]{64}", str(child.get("claim"))))
            if i+1 < len(children) or passed:
                require(child["dispatched"] and text(child.get("action_receipt_ref")) and reading)
            if op == "fill":
                require(child.get("value") == value)
            elif "claim" in child:
                clicks += 1
                require(row.get("action_tool") == "click" and row.get("locator") == locator and
                        child.get("action_receipt_ref") == row.get("action_receipt_ref"))
                if not query:
                    require(locator.get("identity") == values)
                else:
                    before = child.get("before", {})
                    require(before.get("value") == value and before.get("condition") != expected)
        else:
            require(not child["dispatched"] and not set(child).intersection({"action_receipt_ref", "claim", "locator"})
                    and reading == children[i-1].get("readback"))
            if reading is not None:
                if op == "check" and (passed or len(children) > 2):
                    require(reading.get("status") == "passed" and isinstance(reading.get("actual"), dict)
                            and reading["actual"].get("value") == value)
                if op in ("inspect", "wait"):
                    require(reading == row.get("readback") and reading.get("status") == row["status"])
    require(clicks == int(row.get("action_tool") == "click"))
    if passed:
        actual = (row.get("readback") or {}).get("actual")
        require(isinstance(actual, dict) and actual.get("condition") == expected
                and actual.get("value") == value and isinstance(actual.get("rows"), list)
                and actual["rows"].count(values) == 1)
    confirmation = row.get("confirmation")
    if not query and (confirmation is not None or row.get("readback")):
        require(len(children) == 2 and clicks == 1 and row.get("readback") and isinstance(confirmation, dict))
        actual = row["readback"].get("actual")
        require(confirmation == dict(actual=actual, expected=expected, identity_verified=actual == expected,
                                     authorized=False, confirm_count=0)
                and row["status"] == ("blocked" if actual == expected else "unknown"))
    else:
        require(confirmation is None)
    return dict(source=source, subactions=children, action_count=clicks,
                allowed_actions=operations, risk_level=step["risk_level"], max_actions=step["max_actions"],
                **({"confirmation": confirmation} if confirmation is not None else {}),
                **({"from_step": step["from_step"]} if not query else {}))


def verify_visual_dispatch(step, actor, evidence, locator, step_id):
    target, host = step["target"], evidence.get("host", {})
    viewport, before = evidence.get("viewport", {}), evidence.get("before", {})
    view = evidence.get("view", {})
    expected = dict(scope=target["scope"], name=target["name"], count=1)
    tools = host.get("tools")
    required = {actor, "take_screenshot"}
    if actor == "click":
        required.add("take_snapshot")
    scale = viewport.get("dpr")
    if (not text(host.get("source")) or not text(host.get("version")) or not isinstance(tools, list)
            or any(tool not in tools for tool in required)
            or evidence.get("confirmed") != expected or view.get("scope") != target["scope"]
            or view.get("count") != 1 or view.get("hit") is not True
            or viewport.get("scale") != 1 or viewport.get("offsetLeft", 0) or viewport.get("offsetTop", 0)
            or type(scale) not in (int, float) or not math.isfinite(scale) or scale <= 0):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    for axis in ("width", "height"):
        dimensions = [before.get(axis), viewport.get(axis)]
        if (any(type(n) not in (int, float) or not math.isfinite(n) or n <= 0 for n in dimensions)
                or abs(before[axis] - viewport[axis] * scale) > 1):
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    if actor == "click_at" and (step.get("allow_click_at") is not True or locator["device_pixel_ratio"] != scale
                                or locator["x"] >= viewport["width"] or locator["y"] >= viewport["height"]):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)


def selection_checks(plan_step, row):
    target, step_id = plan_step["target"], plan_step["step_id"]
    actor, locator, readback = row.get("action_tool"), row.get("locator"), row.get("readback")
    status = row["status"]
    verification = {}
    verification.update(risk_level=plan_step["risk_level"], action_count=int(actor is not None))
    if row.get("selection_evidence") is not None:
        if actor or status != "blocked" or row["selection_evidence"].get("heading") != target["heading"]:
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        verification["selection_evidence"] = row["selection_evidence"]
    if readback is not None:
        if not actor or not valid_selection_readback(plan_step, locator, readback):
            raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
        verification.update(selection_result=readback["selection_result"], label_result=readback["label_result"])
    return verification


def readback_checks(plan_step, row, binding, *, require_origin):
    step_id, action = plan_step["step_id"], plan_step["action"]
    readback, locator, status = row["readback"], row.get("locator"), row["status"]
    verification = {}
    if "presentation" in plan_step:
        verification.update(presentation["reconcile"](plan_step, readback))
    required_frame = plan_step["verify"].get("frame")
    frame = readback.get("frame")
    if required_frame is not None or frame is not None:
        if (not required_frame or not isinstance(frame, dict) or "timeOrigin" not in frame or
                not valid_frame(frame) or not locator or locator.get("frame") != frame or
                any(frame.get(key) != value for key, value in required_frame.items())):
            raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
    if (not binding or readback.get("binding") != binding or readback.get("verification_actor") != "playwright" or
            readback.get("status") != status or not text(readback.get("actual_result")) or
            action != "select" and "write" not in plan_step["verify"] and status == "passed" and not matches_passed_expectations(plan_step["verify"], readback,
                                                                  require_origin=require_origin)):
        raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
    verification.update({key: readback[key] for key in ("verification_actor", "actual_result", "control",
                         "control_result", "page_result", "interface_result", "frame", "document",
                         "timing") if key in readback})
    return verification


def recorded_step(plan_step, row, binding, output, case, *, require_origin, versioned=False, sealed_native=False):
    step_id, action = plan_step["step_id"], plan_step["action"]
    status = row["status"]
    locator, actor, readback = row.get("locator"), row.get("action_tool"), row.get("readback")
    if status not in STATUSES or status != "passed" and not text(row.get("reason")):
        raise ValueError("E_CHROME_STEP_RESULT: " + step_id)
    target = plan_step.get("target") or {}
    strategy = target.get("strategy", "snapshot")
    expected_tool = "click_at" if strategy == "viewport" else TOOLS[action]
    if actor is not None and actor != expected_tool:
        raise ValueError("E_CHROME_STEP_ACTOR: " + step_id)
    if "missing_capability" in row:
        required = (expected_tool, "take_screenshot" if strategy == "viewport" else "take_snapshot")
        if strategy == "semantic":
            required = (*required, "evaluate_script")
        if row["missing_capability"] not in required or actor or status != "blocked":
            raise ValueError("E_STEP_MATERIAL_REQUIRED: " + step_id)
    candidates = row.get("candidates")
    if "candidates" in row and candidates is None:
        raise ValueError("E_STEP_MATERIAL_REQUIRED: " + step_id)
    if candidates is not None and (not binding or not isinstance(candidates, list)
                                   or not all(text(value) for value in candidates) or status == "passed"):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    if "candidate_receipt_ref" in row and (candidates is None or not text(row["candidate_receipt_ref"])):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    if "dispatch_outcome" in row and "write" not in plan_step["verify"] and (row["dispatch_outcome"] != "not-dispatched" or status != "blocked"
            or not actor or action == "read" or not text(row.get("action_receipt_ref")) or readback is not None):
        raise ValueError("E_CHROME_ACTION_RECEIPT: " + step_id)
    images = []
    needs_locator = status == "passed" or actor is not None and (action != "read" or not target)
    if locator is not None or needs_locator:
        if (not binding or not isinstance(locator, dict) or locator.get("pageId") != binding["pageId"] or
                locator.get("strategy", "snapshot") != strategy):
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        if strategy == "viewport":
            images.extend(coordinate_image(output, case, step_id, locator))
            if row.get("image") and image_source(output, row["image"])[1] == Path(images[0]["path"]):
                raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
        elif not text(locator.get("uid")) or not text(locator.get("snapshot_excerpt")):
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        elif strategy == "semantic":
            if not text(locator.get("basis")):
                raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        elif strategy == "query":
            if not text(locator.get("snapshot_receipt_ref")):
                raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        elif strategy == "icon":
            if not text(locator.get("snapshot_receipt_ref")) or not text(locator.get("basis")):
                raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        elif strategy in ("row", "unique"):
            if not valid_button_locator(target, locator, row.get("target_evidence", {})):
                raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        elif action == "select":
            if (locator.get("heading") != target["heading"] or locator.get("heading_count") != 1
                    or locator.get("candidates") != [locator["uid"]] or not text(locator.get("selector"))
                    or locator.get("controls") != [dict(selector=locator["selector"], enabled=True, options=1)]
                    or locator.get("option") != plan_step["value"] or not text(locator.get("option_uid"))
                    or not text(locator.get("snapshot_receipt_ref"))):
                raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        elif target and (locator.get("selector") != target["selector"] or not text(locator.get("snapshot_receipt_ref"))):
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        choice = locator.get("choice")
        if "name_prefix" in target or "choice" in locator:
            if (not isinstance(choice, dict) or "name_prefix" not in target
                    or choice.get("actor") != "codex" or choice.get("role") != target["role"]
                    or not all(text(choice.get(k)) for k in ("uid", "name", "basis", "snapshot_receipt_ref"))
                    or not choice["name"].startswith(target["name_prefix"])
                    or any((locator.get("frame") or {}).get(k) != v
                           for k, v in plan_step["verify"].get("frame", {}).items())
                    or bool(locator.get("frame")) != bool(plan_step["verify"].get("frame"))
                    or locator["snapshot_excerpt"] != "uid={} {} {}".format(
                        locator["uid"], choice["role"], json.dumps(choice["name"], ensure_ascii=False))):
                raise ValueError("E_CHROME_STEP_CHOICE: " + step_id)
    if target and row.get("image") and (plan_step.get("capture_viewport") is not True or not text(row.get("image_receipt_ref"))):
        raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
    if target and status != "passed" and not row.get("image") and not text(row.get("image_missing_reason")):
        raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
    if status == "passed" and (actor is None or readback is None):
        raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
    if target and status == "passed" and not text(row.get("action_receipt_ref")):
        raise ValueError("E_CHROME_ACTION_RECEIPT: " + step_id)
    verification = {}
    if strategy == "snapshot" and row.get("before_readback"):
        visible = plan_step["verify"].get("visible", {})
        before = dict(selector=visible.get("selector"), actual=visible.get("before_text"), verification_actor="playwright")
        if "before_text" not in visible or row["before_readback"] != before:
            raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
        verification["before_readback"] = before
    if strategy in ("row", "unique"):
        evidence = row.get("target_evidence")
        if evidence is not None:
            if not isinstance(evidence, dict) or evidence.get("target") != target:
                raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
            verification["target_evidence"] = evidence
        verification["action_count"] = int(actor is not None)
    if strategy == "semantic":
        verification.update(semantic_proof(plan_step,row,binding,sealed_native=sealed_native))
    elif "write" in plan_step["verify"]:
        if (strategy == "row" and row.get("dispatch_count")
                and plan_step["verify"]["response"]["object"]["value"] not in locator["identity"]):
            raise ValueError("E_CHROME_STEP_WRITE")
        verification.update(write_evidence(plan_step["verify"], row))
    if strategy in ("icon", "viewport") and "scope" in target:
        evidence = row.get("visual_evidence")
        if not isinstance(evidence, dict) or evidence.get("target") != target:
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        verification.update(visual_evidence=evidence, action_count=int(actor is not None))
        if "before_readback" in row:
            verification["before_readback"] = row["before_readback"]
        original = evidence.get("before")
        if original:
            if (not isinstance(original, dict) or plan_step.get("capture_viewport") is not True or not text(original.get("receipt"))
                    or not text(original.get("image"))):
                raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
            if not images:
                images.extend(image_evidence(output, case, step_id,
                                             dict(image=original["image"], image_receipt_ref=original["receipt"]),
                                             point="before", role="normal"))
            if (png_dimensions(Path(images[0]["path"])) != (original.get("width"), original.get("height")) or
                    images[0]["source_ref"] != original["receipt"] or
                    Path(images[0]["path"]) != image_source(output, original["image"])[1] or
                    row.get("image") and image_source(output, row["image"])[1] == Path(images[0]["path"])):
                raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
        if actor:
            verify_visual_dispatch(plan_step, actor, evidence, locator, step_id)
    if strategy in ("viewport", "icon") and actor:
        visible = plan_step["verify"]["visible"]
        before = dict(selector=visible["selector"], actual=visible["before_text"], verification_actor="playwright")
        if row.get("before_readback") != before:
            raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
        verification["before_readback"] = before
    if action == "select" and strategy != "semantic":
        verification.update(selection_checks(plan_step, row))
    if readback is not None and strategy != "semantic":
        verification.update(readback_checks(plan_step, row, binding, require_origin=require_origin))
    if linked_result(plan_step):
        verification.update(from_step=plan_step["from_step"], source=row.get("source"))
        if action == "read":
            verification.update(prior_write=row.get("prior_write"), prior_receipt_ref=row.get("prior_receipt_ref"),
                                dispatch_count=0)
        else:
            if actor and (not re.fullmatch("[0-9a-f]{64}", str(row.get("claim")))
                          or row["source"]["values"] != locator["identity"]
                          or not any(value == plan_step["verify"]["response"]["object"]["value"]
                                     and "expected" not in field
                                     for field, value in zip(target["fields"], locator["identity"]))):
                raise ValueError("E_CHROME_STEP_DISPATCH")
            verification.update(claim=row.get("claim"), allowed_actions=plan_step["allowed_actions"],
                                max_actions=plan_step["max_actions"])
            before = row.get("pre_submit")
            if before:
                if before.get("image") and (not plan_step.get("capture_viewport")
                        or not text(before.get("image_receipt_ref")) or before["image"] == row.get("image")):
                    raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
                images.extend(image_evidence(output, case, step_id, before, point="pre_submit", role="key"))
                images[-1]["caption"] = "提交前 · " + plan_step["intent"]
            elif actor:
                raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
    elif compound_step(plan_step):
        verification.update(validate_actions(plan_step, row, binding))
    verification.update(native["evidence"](plan_step, row, binding))
    if readback and "results" in readback:
        verification["results"] = readback["results"]
        if "case_binding" in plan_step and actor:
            verification.setdefault("action_count", int(row.get("dispatch_outcome") != "not-dispatched"))
            if readback.get("object_id") is not None:
                verification["object_id"] = readback["object_id"]
    if "result_checks" in plan_step or "results" in verification:
        case_results_contract()["validate_results"](plan_step, dict(verification, status=status), versioned=versioned)
    failure = status != "passed"
    point = "failure" if failure else "after"
    if not failure and linked_result(plan_step):
        point = "receipt" if action == "click" else "after"
    if "pages" not in row or row.get("image") or plan_step.get("capture_viewport"):
        images.extend(image_evidence(output, case, step_id, row, point=point,
                                     role="key" if failure or point == "receipt" else "normal"))
        if point == "receipt":
            images[-1]["caption"] = "写入回读 · " + plan_step["intent"]
    observation_method = "take_screenshot" if strategy == "viewport" else "take_snapshot"
    return dict(step_id=step_id, action=plan_step["intent"], expected_result=plan_step["expected_result"],
                phase="control", status=status, reason=row.get("reason"), action_actor=(row.get("deviation") or {}).get("actor", "chrome-devtools-mcp") if actor else None,
                operation=action, target_actor="codex" if locator else None,
                observation_actor="chrome-devtools-mcp" if locator else None,
                observation_method="chrome-devtools-mcp." + observation_method if locator else None, action_tool=actor,
                locator=locator, action_receipt_ref=row.get("action_receipt_ref"),
                images=images, **{key: row[key] for key in ("candidates", "candidate_receipt_ref", "dispatch_outcome",
                                                            "missing_capability")
                                  if key in row and key not in verification},
                **({"write_state": "write_outcome_unknown"} if status == "unknown" and actor and action != "read" else {}),
                **verification)


def guarded_reads(plan, rows, recorded):
    """Reconcile the approved read-only sequence independently of executor claims."""
    guard = plan["read_guard"]
    expected = dict(selector=guard["selector"], actual=guard["text"], verification_actor="playwright")
    for index, (step, row, item) in enumerate(zip(plan["steps"], rows, recorded)):
        more = index + 1 < len(rows)
        before = row.get("guard_before")
        if before != expected:
            if (index or more or item["status"] != "blocked" or item["action_tool"] is not None
                    or item["action_receipt_ref"] or item["locator"] or "readback" in row or
                    not isinstance(before, dict) or before.get("selector") != guard["selector"] or
                    before.get("verification_actor") != "playwright" or "actual" not in before or
                    before["actual"] == guard["text"] or
                    (before["actual"] is not None and not isinstance(before["actual"], str))):
                raise ValueError("E_CHROME_READ_PRECONDITION")
            item.update(guard_before=before, disposition="stop", decision_reason=item["reason"])
            return False
        item["guard_before"] = expected
        page = item.get("page_result", {})
        visible = step["verify"]["visible"]
        mismatch = (item["status"] == "failed" and page.get("status") == "failed" and
                    page.get("cause") == "mismatch" and page.get("selector") == visible["selector"] and
                    page.get("expected") == visible["text"] and isinstance(page.get("actual"), str) and
                    page["actual"].strip() != visible["text"])
        visual_failure = ("presentation" in step and item["status"] == "failed" and page.get("status") == "passed"
                          and page.get("actual") == visible["text"] and page.get("selector") == visible["selector"])
        observed = item["status"] == "passed" or mismatch or visual_failure
        if observed:
            ref = item["action_receipt_ref"]
            target, locator = step["target"], item["locator"] or {}
            name = json.dumps((locator.get("choice") or {}).get("name", target.get("name")), ensure_ascii=False)
            excerpt = f'uid={locator.get("uid")} {target["role"]} {name}'
            if (not text(ref) or item["action_tool"] != "take_snapshot" or
                    locator.get("snapshot_receipt_ref") != ref or locator.get("snapshot_excerpt") != excerpt or
                    item.get("interface_result", {}).get("status", "not-required") != "not-required" or
                    "control_result" in item):
                raise ValueError("E_CHROME_READ_EVIDENCE")
        bound = row.get("guard_after") == expected
        if bound:
            item["guard_after"] = expected
        if more and not (bound and observed and item.get("source_valid", True)
                         and (item["status"] == "passed" or step.get("display_only") is True)):
            raise ValueError("E_CHROME_STEP_AFTER_FAILURE")
        item["read_verified"] = observed and bound
        if more:
            item["disposition"] = "continue"
            item["decision_reason"] = ("可读性不符，" if visual_failure else "仅展示文字不符，" if mismatch else "本步符合预期，") + (
                f'同页对象 {guard["text"]} 已复核，按批准顺序继续只读检查 {rows[index+1]["step_id"]}')
        elif item["read_verified"] and len(rows) == len(plan["steps"]):
            item["disposition"] = "finish"
            item["decision_reason"] = "已在同一对象完成计划末步回读"
        else:
            item["disposition"] = "stop"
    return bool(recorded and recorded[-1]["disposition"] == "finish")


def build_case(output, plan, receipt, run_id, *, require_origin, legacy_stop=False, historical=False, source=None, observation_key=None, preceding=None, sealed_native=False):
    identity = {"run_id": run_id, **{key: plan[key] for key in CASE_KEYS}}
    planned = plan["steps"] if historical else monitoring["required_steps"](plan)
    source = source or monitoring["evidence_source"](receipt)
    rows = receipt.get("steps")
    if not isinstance(rows, list):
        raise ValueError("E_STEP_MATERIAL_REQUIRED: " + identity["case_id"])
    if not rows:
        plan_only = {*CASE_KEYS, "run_id", "plan_sha256", "started_at", "ended_at", "official_guides",
                     "steps", "reason", "status", "binding", "dispatch_count", "attempted"}
        if (set(receipt) - plan_only or receipt.get("binding") is not None or
                receipt.get("status", "not_executed") not in {"not_executed", "not-executed"} or
                receipt.get("dispatch_count", 0) != 0 or receipt.get("attempted", False) is not False):
            raise ValueError("E_STEP_MATERIAL_REQUIRED: " + identity["case_id"])
    elif receipt.get("status") in {"not-executed", "not_executed"} or receipt.get("attempted") is False:
        raise ValueError("E_CHROME_RECEIPT_CASES")
    if [step["step_id"] for step in rows] != [step["step_id"] for step in planned[:len(rows)]]:
        raise ValueError("E_CHROME_STEP_ORDER")
    recovery = any("navigation_recovery" in s for s in planned)
    if "read_guard" not in plan and not recovery and any(step["status"] != "passed" for step in rows[:-1]):
        raise ValueError("E_CHROME_STEP_AFTER_FAILURE")
    before = planned[len(rows)]["step_id"] if len(rows) < len(planned) else None
    if plan.get("stopped_before") in {step["step_id"] for step in rows}:
        raise ValueError("E_CHROME_PLAN_STOP")
    for idx, (approved, row) in enumerate(zip(planned, rows)):
        if linked_result(approved) and approved["action"] == "read":
            prior = rows[idx-1]
            if (not idx or row.get("prior_receipt_ref") != prior.get("action_receipt_ref")
                    or row.get("prior_write") != (prior.get("readback") or {}).get("write_result")
                    or row.get("dispatch_count", 0) != 0):
                raise ValueError("E_CHROME_STEP_WRITE")
        if (approved.get("from_step") and row.get("action_tool") and
                (not idx or row.get("source") != rows[idx-1].get("source"))):
            raise ValueError("E_CHROME_STEP_ACTIONS: " + approved["step_id"])
    last = rows[-1] if rows else {}
    binding = receipt.get("binding")
    if binding is not None and (binding.get("url") != plan["target_url"] or not text(binding.get("targetId"))
                                or type(binding.get("pageId")) is not int or binding["pageId"] < 0
                                or type(binding.get("timeOrigin")) not in (int, float)
                                or not math.isfinite(binding["timeOrigin"]) or binding["timeOrigin"] <= 0):
        raise ValueError("E_CHROME_RECEIPT_PAGE")
    if observation_key and source == "standard":
        rows = monitoring["reconcile"](output, *observation_key, plan["steps"], rows, binding)
    if "read_guard" in plan:
        validate_case(plan, linked_pair=preceding is not None)
    source_fields = case_results_contract()["original_requirements"](plan) if "original_case" in plan else {}
    recorded = [recorded_step(step, row, binding, output, identity, require_origin=require_origin,
                              versioned=bool(source_fields), sealed_native=sealed_native)
                for step, row in zip(planned, rows)]
    if recovery:
        navigation["reconcile"](planned, rows, recorded, binding)
    reached = before is None and last.get("status") == "passed"
    # A conclusive refusal or required-detail failure can finish the planned
    # attempt. This changes completeness only, never pass or write authority.
    if (not legacy_stop and before is None and recorded and last.get("status") == "failed"
            and recorded[-1].get("dispatch_count") == 1 and last.get("action_receipt_ref")
            and recorded[-1].get("write_result", {}).get("acceptance") in ("accepted", "rejected")):
        reached = True
    guarded_chain = any("write_guard" in step for step in planned)
    if "read_guard" in plan and not guarded_chain:
        reached = guarded_reads(plan, rows, recorded)
        if (not legacy_stop and before and before == plan.get("stopped_before")
                and recorded and recorded[-1].get("read_verified")):
            reached = True
            recorded[-1].update(disposition="finish", decision_reason=f"已完成批准范围内的回读，停在 {before} 之前")
    for index, item in enumerate(recorded):
        if binding and observation_key and source == "standard":
            stop = monitoring["capture_stop"](planned[index], rows[index])
            if stop:
                item["capture_stop_ref"] = stop
                if rows[index].get("poc_stop"):
                    item.update(poc_stop=rows[index]["poc_stop"], dispatch_count=0)
        # A reason and a missing-image note alone do not document a real check.
        if not binding or not (item["action_tool"] or item["locator"] or "candidates" in item
                               or item.get("guard_before") or item.get("verification_actor")
                               or item.get("selection_evidence", {}).get("candidates") is not None
                               or item.get("target_evidence", {}).get("attempts") or item.get("visual_evidence", {}).get("host")
                               or item.get("subactions") or item.get("missing_capability") or item.get("capture_stop_ref")
                               or any(pic.get("capture_id") for pic in item["images"])):
            raise ValueError("E_STEP_MATERIAL_REQUIRED: " + identity["case_id"] + "/" + item["step_id"])
    evidence = []
    for row in rows:
        if source == "standard" and monitoring["evidence_source"](row) == "standard":
            evidence.append(row)
        else:
            evidence.append({k: v for k, v in row.items() if k not in ("feedback", "technical")})
    feedback["collect_feedback"](planned, evidence, recorded, binding, identity)
    # Feedback's MCP viewport receipt applies only to that exact tool call.
    for step, row in zip(recorded, rows):
        if not row.get("pages"):
            continue
        for view in step["images"]:
            view.update(full_page=False, locator_only=True)
        for image in row["pages"]:
            expected = dict(identity, stage=STAGE, step_id=step["step_id"], full_page=image.get("point") != "locator")
            if any(image.get(k) != v for k, v in expected.items()):
                raise ValueError("E_CHROME_PAGE_OWNER")
            if source == "standard" and monitoring["evidence_source"](row) == "standard":
                step["images"].append(image)
            else:
                step["images"].append(dict(expected, point=image.get("point"), role="key",
                                           missing_reason="未核实当前步骤整页的采集来源"))
    for item in recorded:
        dialog = item.get("native_dialog")
        if dialog:
            actor = dialog["handler"] or "未处理"
            detail = f'{dialog["type"]} · {actor} · {dialog.get("result", "未证实关闭")} · {dialog["count"]} 次处理调用'
            item.setdefault("findings", []).append(feedback["finding"](
                identity, item, "native/dialog", "note", "浏览器原生弹框", detail,
                "回查原步骤的触发、授权和开闭记录", image_missing_reason=dialog["image_missing_reason"]))
    technical["collect_technical"](planned, evidence, recorded, binding, identity, feedback["finding"],
                                   linked_pair=preceding is not None)
    if not historical:
        monitoring["collect"](planned, rows, recorded, identity, source, feedback["finding"])
    if guarded_chain:
        reached = chain["check"](plan, rows, recorded, binding, identity, feedback["finding"],
                                 guarded_reads, preceding, cell_owner=cell_owner)
    passed = reached and all(map(findings_pass, recorded))
    reason = receipt.get("reason") or next((step["reason"] for step in recorded if step["reason"]), None)
    if not reason:
        reason = next((f["recommendation"] for step in recorded for f in step.get("findings", [])
                       if f["status"] != "note"), None)
    if before and before == plan.get("stopped_before") and reached and not reason:
        reason = recorded[-1]["decision_reason"]
    if not passed and not text(reason):
        raise ValueError("E_CHROME_STOP_REASON")
    # A verified prefix can pass its approved scope without authorizing downstream execution.
    status = "not_executed" if not rows else "observed" if passed and not before else "blocked"
    native_steps = {s["step_id"] for s in recorded if (s.get("native_trace") or {}).get("native_version") == 2}
    return dict(**identity, **source_fields, **{key: plan[key] for key in ("start_module", "topic") if key in plan},
                status=status, **({"reason": reason} if reason else {}),
                dispatch_count=sum(sum(child["dispatched"] for child in step["subactions"])
                                   if "subactions" in step else step.get("dispatch_count", int(
                                       step["action_tool"] is not None and step.get("dispatch_outcome") != "not-dispatched"))
                                   for step in recorded),
                stopped_before=before, browser_binding=binding,
                planned_steps=[dict(step_id=step["step_id"], action=step["intent"],
                                    expected_result=step["expected_result"],
                                    **({"verify": {"native": True}} if step["step_id"] in native_steps else {}),
                                    **{k: step[k] for k in ("result_checks", "case_plan_sha256", "case_binding") if k in step})
                               for step in planned],
                steps=recorded, attempt_progress="not_started" if not rows else "complete" if reached else "interrupted")


def build_batch(output, plan, plan_sha256, receipt, *, require_origin=False, legacy_stop=False, historical=False, check_observations=False, sealed_native=False):
    if receipt["plan_sha256"] != plan_sha256:
        raise ValueError("E_CHROME_RECEIPT_PLAN")
    started, ended = (datetime.fromisoformat(receipt[key]) for key in ("started_at", "ended_at"))
    if started.utcoffset() is None or ended.utcoffset() is None or ended < started:
        raise ValueError("E_CHROME_RECEIPT_TIME")
    cases = case_plans(plan)
    if "cases" in plan:
        rows = receipt.get("cases")
        if (not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows) or
                [case_identity(row) for row in rows] !=
                [case_identity(case) for case in cases]):
            raise ValueError("E_CHROME_RECEIPT_CASES")
    else:
        if "cases" in receipt:
            raise ValueError("E_CHROME_RECEIPT_CASES")
        rows = [receipt]
    paired = linked["layout"](plan, cases, chain["validate"])
    batch = dict(stage=STAGE, run_id=plan["run_id"], execution_method=STAGE,
                started_at=receipt["started_at"], ended_at=receipt["ended_at"], plan_sha256=plan_sha256,
                official_guides=receipt.get("official_guides", []),
                cases=[build_case(output, {**case, "approval_ref": plan.get("approval_ref")}, row,
                                  plan["run_id"], require_origin=require_origin, legacy_stop=legacy_stop,
                                  historical=historical, source=monitoring["evidence_source"](receipt, row),
                                  preceding=paired.get(index-1), sealed_native=sealed_native,
                                  observation_key=(plan_sha256, index) if check_observations else None)
                       for index, (case, row) in enumerate(zip(cases, rows, strict=True), int("cases" in plan))])
    if check_observations:
        batch["observation_version"] = 1
    if "cases" in plan:
        if paired:
            linked["project"](batch, cases, receipt)
            technical["linked_responses"](batch, receipt, feedback["finding"])
        audit_transfers(output, batch, cases, receipt, feedback["finding"])
    refs = set()
    groups = {}
    claims = set()
    for case in batch["cases"]:
        for step in case["steps"]:
            ref = step["action_receipt_ref"]
            if "guard_before" in step and step.get("claim"):
                if step["claim"] in claims:
                    raise ValueError("E_CHROME_WRITE_CHAIN")
                claims.add(step["claim"])
            if "guard_before" in step and ref:
                if ref in refs:
                    raise ValueError("E_CHROME_READ_EVIDENCE")
                refs.add(ref)
        groups.setdefault((case["case_id"], case["branch_id"]), []).append(case)
    completed = passed = 0
    for attempts in groups.values():
        progresses = {case["attempt_progress"] for case in attempts}
        progress = "complete" if "complete" in progresses else (
            "interrupted" if "interrupted" in progresses else "not_started")
        success = all(case["attempt_progress"] == "complete" and
                      all(map(findings_pass, case["steps"])) for case in attempts)
        completed += progress == "complete"
        passed += success
        for case in attempts:
            case.update(progress=progress, final_passed=success)
    batch["summary"] = dict(completed=completed, passed=passed)
    return batch


def publish_image_receipts(output, batch, *, archived):
    from ui_test_core.codex_dispatch_state import publish

    directory = output / "images"
    if directory.resolve().parent != output:
        raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
    pending = {}
    for case in batch["cases"]:
        for step in case["steps"]:
            for image in step["images"]:
                if "capture_id" not in image:
                    continue
                path = directory / (image["capture_id"] + ".json")
                if path.resolve().parent != directory:
                    raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
                # The immutable PNG receipt predates the executor's onsite
                # decision. The observation seal binds that later event.
                record = image
                if image.get("request_id") and image.get("full_page") is True:
                    record = {key: value for key, value in image.items() if key != "onsite"}
                if path.exists():
                    if record != json.loads(path.read_bytes()):
                        raise ValueError("E_CHROME_IMAGE_RECEIPT_CONFLICT")
                elif image.get("request_id") or archived or path in pending and pending[path] != image:
                    raise ValueError("E_CHROME_IMAGE_RECEIPT_CONFLICT")
                else:
                    pending[path] = image
    if pending:
        directory.mkdir(exist_ok=True)
        for path, image in pending.items():
            publish(path, image)


def existing_delivery(output):
    names = dict(report_html="report.html", execution_summary="execution-summary.json",
                 evidence_index="evidence-index.json", stage_record="stage.json",
                 observations="observations.json", step_evidence="step-evidence.json")
    paths = {key: output / name for key, name in names.items()}
    from ui_test_core.stage_origin import report_path
    if paths["stage_record"].is_file():
        paths["report_html"] = report_path(output, STAGE, json.loads(paths["observations"].read_bytes())["run_id"])
    if all(path.is_file() for path in paths.values()):
        return dict(report_url=paths["report_html"].as_uri(), **{key: str(path) for key, path in paths.items()})
    return None


def matches_relocated_seal(output, batch, archived):
    """Compare only project prefixes. Never open a path from the old image receipt."""
    from ui_test_core.path_planner import validate_existing_path_containment
    from ui_test_core.strict_json import load_strict_json

    original = output / "observations.json"
    index = output / "step-evidence.json"
    for file in (original, index, output / APPROVAL, output / "chrome-plan.json"):
        validate_existing_path_containment(output, file)
        if not file.is_file():
            return False
    ledger = load_strict_json(index)
    if (ledger.get("source_name") != original.name
            or ledger.get("source_sha256") != hashlib.sha256(original.read_bytes()).hexdigest()
            or load_strict_json(original) != archived):
        return False

    previous = None
    for i, (case, stored) in enumerate(zip(batch["cases"], archived["cases"], strict=True)):
        for j, (step, prior) in enumerate(zip(case["steps"], stored["steps"], strict=True)):
            for image, sealed in zip(step["images"], prior["images"], strict=True):
                if image.get("path") == sealed.get("path"):
                    continue
                if not text(image.get("path")) or not text(sealed.get("path")) or not image.get("capture_id"):
                    return False
                local = Path(image["path"])
                old = Path(sealed["path"])
                if (not local.is_relative_to(output) or not old.is_absolute() or ".." in old.parts
                        or str(old) != sealed["path"] or old.is_relative_to(output)):
                    return False
                relative = local.relative_to(output)
                suffix = (output.parent.name, output.name, *relative.parts)
                prefix = old.parts[:-len(suffix)]
                if old.parts[-len(suffix):] != suffix or not prefix or previous not in (None, prefix):
                    return False
                previous = prefix
                validate_existing_path_containment(output, local)
                validate_existing_path_containment(output, output / "images" / (image["capture_id"] + ".json"))
                owner = dict(run_id=batch["run_id"], step_id=step["step_id"],
                             **{key: case[key] for key in CASE_KEYS})
                rows = [row for row in ledger["steps"] if all(row.get(k) == v for k, v in owner.items())]
                target = dict(path=relative.as_posix(), sha256=image["sha256"])
                if (len(rows) != 1 or rows[0]["pointer"] != f"/cases/{i}/steps/{j}"
                        or rows[0]["screenshots"].count(target) != 1
                        or hashlib.sha256(local.read_bytes()).hexdigest() != image["sha256"]):
                    return False
                image["path"] = sealed["path"]
    return previous is not None and json.dumps(batch, sort_keys=True) == json.dumps(archived, sort_keys=True)


def _project_capture_gaps(batch, plan, receipt, archived):
    # The original viewport and the independent full-page capture may both
    # be missing, for different reasons. Preserve older sealed shapes.
    if archived is None or archived.get("capture_gap_version") == 1:
        raw_cases = receipt["cases"] if "cases" in plan else [receipt]
        for projected, raw_case in zip(batch["cases"], raw_cases, strict=True):
            for observed, raw_step in zip(projected["steps"], raw_case["steps"], strict=True):
                gap = raw_step.get("image_missing_reason")
                if raw_step.get("pages") and not raw_step.get("image") and text(gap):
                    if not any(item.get("missing_reason") == gap for item in observed["images"]):
                        observed["viewport_gap"] = gap
                        batch["capture_gap_version"] = 1
    return batch


def seal(suite, project, receipt_path):
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.file_lock import exclusive_file_lock

    receipt = json.loads(receipt_path.read_bytes())
    output = ProjectLayout(project).run_dir(STAGE, receipt["run_id"])
    reporter = suite.load_package("execution-report")
    if reporter.scan_sensitive(receipt):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    with exclusive_file_lock(output / ".chrome-publish.lock"):
        original = output / "observations.json"
        archived = json.loads(original.read_bytes()) if original.is_file() else None
        approval_path = output / APPROVAL
        approved = json.loads(approval_path.read_bytes()) if approval_path.is_file() else None
        # Historical runs can retry only from an already sealed original, never from a new claim.
        authority = approved if approved is not None else archived
        if not isinstance(authority, dict) or authority.get("run_id") != receipt["run_id"]:
            raise ValueError("E_CHROME_PLAN_APPROVAL")
        plan_sha256 = authority["plan_sha256"]
        # Even the first seal reads a bound receipt. Only prepare/check-plan
        # authorize a new handoff. Keep first-seal origin checks strict.
        plan = validate_recorded_plan((output / "chrome-plan.json").read_bytes(), plan_sha256,
                                      archived=archived is not None)
        if (plan["run_id"] != receipt["run_id"] or
                approved is not None and plan["approval_ref"] != approved.get("approval_ref")):
            raise ValueError("E_CHROME_RECEIPT_IDENTITY")
        historical = archived is not None and not any(
            "monitoring" in step for case in archived["cases"] for step in case["steps"])
        check_observations = archived is None or archived.get("observation_version") == 1
        stamp = output / ".chrome-projection.sha256"
        sealed_native = (archived is not None and check_observations and existing_delivery(output) is not None
                         and stamp.is_file() and not stamp.is_symlink() and stamp.read_bytes() ==
                         hashlib.sha256(json.dumps(archived, sort_keys=True).encode()).hexdigest().encode())
        batch = build_batch(output, plan, plan_sha256, receipt, require_origin=approved is not None,
                            historical=historical, check_observations=check_observations, sealed_native=sealed_native)
        # A versioned viewport gap was introduced after the legacy stop shape.
        if archived is not None and "capture_gap_version" not in archived and batch != archived and any(
                case["attempt_progress"] == "complete" and (case["stopped_before"]
                    or case["steps"] and case["steps"][-1].get("write_result")) for case in batch["cases"]):
            # Compare the previous stop projection only for re-delivery of a sealed record.
            batch = build_batch(output, plan, plan_sha256, receipt, require_origin=approved is not None,
                                legacy_stop=True, historical=historical, check_observations=check_observations, sealed_native=sealed_native)
        _project_capture_gaps(batch, plan, receipt, archived)
        if archived is not None and "summary" not in archived:
            # Older sealed originals did not store derived progress. Compare their exact original shape.
            batch.pop("summary")
            for case in batch["cases"]:
                for key in ("attempt_progress", "progress", "final_passed"):
                    case.pop(key)
        if archived is not None and all("dispatch_count" not in case for case in archived["cases"]):
            # Reconstruct the legacy shape solely for the existing immutable delivery comparison.
            for case in batch["cases"]:
                case.pop("dispatch_count")
                if case["status"] == "not_executed":
                    case["status"] = "blocked"
        relocated = archived is not None and batch != archived
        if relocated:
            if approved is None or not matches_relocated_seal(output, batch, archived):
                raise ValueError("E_CHROME_RECEIPT_ALREADY_SEALED")
            batch = archived
        if reporter.scan_sensitive(batch):
            raise ValueError("E_STAGE_SENSITIVE_FIELDS")
        publish_image_receipts(output, batch, archived=archived is not None)
        if archived is not None:
            existing = existing_delivery(output)
            if existing is not None:
                view = None
                versioned = any((case.get("original_requirements") or {}).get("version") == "1.3"
                                for case in batch["cases"])
                # 初判已有待审项时仍没有人工答复文件，重发须从封存原件重建同一复核视图。
                registered = "anomaly_review" in json.loads((output / "stage.json").read_bytes())
                if (registered or (output / "anomaly-decisions.json").exists()
                        or versioned and all("attempt_progress" in case for case in batch["cases"])):
                    view = suite.load_package("review").review_anomalies(original)
                    if view.get("sync_required"):
                        raise ValueError("E_REVIEW_SYNC_REQUIRED")
                if versioned:
                    cases = reporter.assess_batch(batch, output)
                    if view is not None:
                        reporter.project_review(cases, view)
                        existing["review_summary"] = view["summary"]
                        if view["groups"]:
                            existing["review_handoff"] = dict(skill="review", report=existing["report_html"],
                                                              revision=view["revision"])
                    existing["assessment_summary"] = reporter.assessment_summary(cases)
                from ui_test_core.case_delivery import finish_case_delivery
                return finish_case_delivery(batch, output, existing)
            if approved is None or relocated:
                raise ValueError("E_CHROME_LEGACY_DELIVERY_INCOMPLETE")
        if archived is None:
            # A direct renderer call cannot make its own monitoring labels authoritative.
            path = output / ".chrome-projection.sha256"
            digest = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()
            try:
                with path.open("x", encoding="ascii") as stamp:
                    stamp.write(digest)
            except FileExistsError:
                if path.is_symlink() or path.read_bytes() != digest.encode():
                    raise ValueError("E_CHROME_PROJECTION_CONFLICT") from None
        return reporter.deliver_observations(suite, batch, output, archived=archived is not None)


def undispatched(suite, project, output, digest):
    """Reconcile a previous run locally. Never seal, repair or reissue it."""
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.stage_origin import report_path

    def load(name):
        path = output / name
        if path.resolve(strict=True) != path:
            raise ValueError("E_CHROME_HISTORY_PATH")
        return json.loads(path.read_bytes())

    plan = validate_recorded_plan((output / "chrome-plan.json").read_bytes(), digest)
    run = plan["run_id"]
    if output != ProjectLayout(project).run_dir(STAGE, run):
        raise ValueError("E_CHROME_HISTORY_PATH")
    receipt = load("chrome-receipt.json")
    saved = load("observations.json")
    approval = load(APPROVAL)
    if "poc" in approval:
        from ui_test_core.poc_evidence import confirmed_poc
        poc = approval.pop("poc")
        if not confirmed_poc(poc, poc):
            raise ValueError("E_CHROME_HISTORY_CONFLICT")
    if (approval != dict(run_id=run, plan_sha256=digest, approval_ref=plan["approval_ref"])
            or receipt.get("run_id") != run):
        raise ValueError("E_CHROME_HISTORY_CONFLICT")
    rebuilt = build_batch(output, plan, digest, receipt, require_origin=True,
                          check_observations=saved.get("observation_version") == 1)
    if _project_capture_gaps(rebuilt, plan, receipt, saved) != saved:
        raise ValueError("E_CHROME_HISTORY_CONFLICT")
    stage = load("stage.json")
    report = report_path(output, STAGE, run)
    index = suite.load_package("evidence").build_index(output / "observations.json", allow_empty_attempts=True)
    if (load("step-evidence.json") != index or not report.is_file()
            or stage["report_owner"]["sha256"] != hashlib.sha256(report.read_bytes()).hexdigest()
            or any(stage[k] != saved[k] for k in ("started_at", "ended_at"))):
        raise ValueError("E_CHROME_HISTORY_CONFLICT")

    result = []
    for n, (case, original) in enumerate(zip(saved["cases"], case_plans(plan), strict=True)):
        rows = case["steps"]
        if (not rows or any(f.get("source") == "批次交接" for s in rows for f in s.get("findings", []))):
            continue
        registered = [a for c in stage["cases"] if c["case_id"] == case["case_id"]
                      and c["branch_id"] == case["branch_id"] for a in c["attempts"]
                      if a["attempt_ref"] == case["attempt_ref"]]
        ref = (output / "observations.json").relative_to(project).as_posix()
        if (len(registered) != 1 or registered[0]["status"] != case["status"]
                or registered[0]["execution_ref"] != ref or registered[0]["evidence_ref"] != ref):
            continue
        for pos, step in enumerate(original["steps"]):
            if "write" not in step["verify"]:
                continue
            if pos >= len(rows):
                safe = case["stopped_before"] == original["steps"][len(rows)]["step_id"] and text(case.get("reason"))
            else:
                row = rows[pos]
                safe = (row["status"] == "blocked" and row.get("dispatch_count") == row.get("action_count") == 0
                        and (row.get("dispatch_outcome") == "not-dispatched" and text(row.get("action_receipt_ref"))
                             or not row.get("action_tool") and not row.get("action_receipt_ref")))
            if safe:
                result.append([n, step["step_id"]])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path)
    parser.add_argument("--project", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("prepare")
    start.add_argument("plan", type=Path)
    start.add_argument("--approved-sha256", required=True)
    finish = commands.add_parser("publish")
    finish.add_argument("receipt", type=Path)
    check = commands.add_parser("check-plan")
    check.add_argument("--approved-sha256", required=True)
    history = commands.add_parser("check-undispatched")
    history.add_argument("directory", type=Path)
    history.add_argument("digest")
    args = parser.parse_args()
    try:
        if args.command == "check-plan":
            validate_plan(sys.stdin.buffer.read(), args.approved_sha256)
            return
        if args.suite is None or args.project is None:
            parser.error("prepare and publish require --suite and --project")
        root = runpy.run_path(str(args.suite / "scripts/ui_test_suite.py"))["activate"](args.suite)
        os.environ["UI_TEST_SUITE"] = str(root)
        from ui_test_core.suite import selected_suite

        project = args.project.resolve(strict=True)
        suite = selected_suite(root)
        if args.command == "check-undispatched":
            print(json.dumps(undispatched(suite, project, args.directory, args.digest)))
            return
        result = (prepare(suite, project, args.plan, args.approved_sha256) if args.command == "prepare"
                  else seal(suite, project, args.receipt))
        print(json.dumps(result, ensure_ascii=True))
    except (TypeError, ValueError, KeyError, OSError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
