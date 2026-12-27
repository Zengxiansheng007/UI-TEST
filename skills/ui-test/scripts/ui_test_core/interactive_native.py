"""Bind interactive reads to the approved packet before and after execution."""
from .case_results import original_requirements
from .interactive_flow import require


def native_case(case):
    return (case.get("original_case") or {}).get("version") == "1.3"


def check_plan(case, executor=None):
    if not native_case(case):
        require(not any(s.get("verify", {}).get("native") for s in case["steps"]), "NATIVE_SOURCE")
        return
    source = original_requirements(case)["original_requirements"]
    for s, req in zip(case["steps"], source["steps"], strict=True):
        require(s["intent"] == req["action"] and s["expected_result"] == req["expected_result"], "NATIVE_SOURCE")
        if s.get("credential_entry"):
            require("result_checks" not in s, "LOGIN")
            continue
        require([r["id"] for r in s.get("result_checks", [])] == s["checks"]
                and bool(s["actions"]) == (s["operation"] != "read"), "NATIVE_CHECKS")
        checks = s.get("result_checks", [])
        if any(r.get("source") == "midscene-receipt" for r in checks):
            require(executor == "midscene" and len(checks) == 1 and checks[0].get("wait") == "receipt"
                    and checks[0].get("kind", "business") == "business" and not checks[0].get("require_change")
                    and s["actions"] and s["actions"][-1].get("write")
                    and sum(bool(a.get("write")) for a in s["actions"]) == 1, "NATIVE_RECEIPT")


def native_items(row, step):
    from .interactive_projection import epoch_ms, same
    from .native_results import receipt_after_write, receipt_times
    response = row.get("native_readback")
    require(isinstance(response, dict) and not step.get("credential_entry"), "NATIVE_READ")
    actor = "codex" if row["stage"] == "explore-chrome" else "midscene"
    last = next((a for a in reversed(row["actions"]) if a["dispatched"]), None)
    receipt = last["evidence"]["receipt"]["ref"] if last else None
    require(response["verification_actor"] == actor and response["action_receipt_ref"] == receipt, "NATIVE_ORIGIN")
    rows = {r["result_id"]:r for r in response["results"]}
    require(len(rows)==len(response["results"]) and rows.keys() <= set(step["checks"]), "NATIVE_SET")
    after = [item for item in row["checks"] if item["phase"] == "after"]
    require(len(after) == len(step["result_checks"]), "NATIVE_SET")
    for item, spec in zip(after, step["result_checks"], strict=True):
        reading = rows.get(spec["id"])
        require(item["actor"] == actor and item["kind"] == "native" and item["private"] is False
                and item["id"] == spec["id"] and item["label"] == (spec.get("target") or spec.get("label") or spec["id"])
                and same(item["expected"], spec["expected"]), "NATIVE_CHECK")
        if reading is None:
            require(item["actual"] is None and item["passed"] is False, "NATIVE_GAP")
            continue
        require(reading.get("verification_actor",actor) == actor and same(item["actual"],reading.get("actual"))
                and same(item["expected"],reading["expected"])
                and item["passed"] is (reading["status"] == "passed"), "NATIVE_VALUE")
        if spec.get("source") == "midscene-receipt" and reading["status"] in ("passed", "mismatch"):
            trace = response.get("native_trace")
            times = receipt_times(trace)
            require(actor == "midscene" and last and last is row["actions"][-1] and last.get("write")
                    and receipt and receipt_after_write(times, last["evidence"], receipt, row, item["actual"])
                    and times[1] <= epoch_ms(item["at"]) and same(trace[1], reading.get("assertion"))
                    and all(task.get("result_id") == spec["id"] for task in trace), "NATIVE_RECEIPT")
    return response
