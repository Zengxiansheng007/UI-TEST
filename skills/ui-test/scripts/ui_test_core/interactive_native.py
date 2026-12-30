"""Bind interactive reads to the approved packet before and after execution."""
import re

from .case_results import original_requirements, validate_chrome_checks
from .interactive_flow import require
from .native_results import dual_checks, dual_trace, complete_tasks


def notice_text(value):
    return re.sub(r"[。.!！]\Z", "", value.strip(" \t\r\n　")) if isinstance(value, str) else ""


def notice_fits(value, effect):
    """An explicit effect in a planned notice must agree with the approved write."""
    if not effect:
        return True
    text = notice_text(value)
    for pattern, allowed in (
        (r"(?:创建|新增|新建)(?:已)?成功|created", ("create",)),
        (r"(?:修改|编辑|更新)(?:已)?成功|edited|updated", ("edit",)),
        (r"删除(?:已)?成功|deleted|removed", ("delete",)),
        (r"发布(?:已)?成功|published", ("publish",)),
        (r"保存(?:已)?成功|saved", ("create", "edit")),
    ):
        if re.fullmatch(pattern, text, re.I | re.A):
            return effect in allowed
    return True


def native_case(case):
    return (case.get("original_case") or {}).get("version") == "1.3"


def conditional_observation(req, plan, actions):
    """Only a jointly declared state check may waive the interaction itself."""
    return (req.get("observe_if_skipped") is True and plan.get("observe_if_skipped") is True
            and req["operation"] == plan["operation"] and plan["operation"] in ("query", "check", "select")
            and not any(c.get("require_change") or c.get("wait") == "receipt" for c in plan["result_checks"])
            and "negative_probe" not in plan and "negative_probe" not in req
            and plan.get("permission", {}).get("effect", "read") == "read"
            and bool(actions) and all(a.get("optional") is True and not a.get("write") for a in actions)
            and any(c.get("kind", "business") == "business" for c in plan["result_checks"])
            and {c["id"] for c in plan["result_checks"]} == {c["id"] for c in req["result_checks"]})


def query_tail(source, actions, trigger):
    """Only predeclared optional result pages and a paired detail/return."""
    if "post_query_ids" not in source:
        return actions[-1]["id"] == trigger
    names = [a["id"] for a in actions]
    if (trigger not in names or not trigger.endswith(".query")
            or [n for n in names if n.endswith(".query")] != source["query_ids"]):
        return False
    tail = actions[names.index(trigger)+1:]
    if (not tail or source["post_query_ids"] != [a["id"] for a in tail]
            or not all(a["kind"] == "click" and a.get("optional") is True and "write" not in a for a in tail)):
        return False
    if len(tail) >= 2 and tail[-2]["id"].endswith(".identity.details") and tail[-1]["id"].endswith(".identity.back"):
        tail = tail[:-2]
    return all(a["id"].endswith(".next") for a in tail)


def check_plan(case, executor=None, *, historical=False):
    if executor in ("chrome", "explore-chrome"):
        validate_chrome_checks(case)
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
        if "post_query_ids" in req:
            require(req.get("arrival_ids") and "query_ids" in s, "QUERY_SCOPE")
        if ("query_ids" in s or "query_ids" in req or (not historical and s["operation"] == "query"
                and not conditional_observation(req, s, s["actions"]))):
            from .interactive_flow import identity
            ids, arrival = req.get("query_ids"), req.get("arrival_ids", [])
            require(isinstance(ids, list) and ids and isinstance(arrival, list)
                    and all(identity(k) for k in ids + arrival)
                    and len(set(ids + arrival)) == len(ids) + len(arrival)
                    and s["operation"] == "query" and s.get("query_ids") == ids
                    and ((historical and "post_query_ids" not in req) or not arrival or
                         (s["actions"] and req.get("actions") == s["actions"]
                          and query_tail(req, s["actions"], ids[-1])))
                    and not any(a.get("write") or a["id"] in ids and
                                (a.get("optional") or a["kind"] not in ("click", "fill", "press_key"))
                                for a in s["actions"])
                    and [a["id"] for a in s["actions"] if a["id"] not in arrival] == ids
                    and [a["id"] for a in s["actions"] if a["id"] in arrival] == arrival, "QUERY_SCOPE")
        if "observe_if_skipped" in s or "observe_if_skipped" in req:
            require(conditional_observation(req, s, s["actions"]), "CONDITIONAL_QUERY")
        if any(r.get("source") == "midscene-receipt" for r in checks):
            paired = (dual_checks(checks) and checks[1]["id"] in s.get("required_for_next", s["checks"])
                      and s.get("permission", {}).get("effect") != "delete" and not s.get("expected_rejection"))
            require(executor == "midscene" and (len(checks) == 1 or paired)
                    and notice_fits(checks[0].get("expected"), s.get("permission", {}).get("effect"))
                    and checks[0].get("source") == "midscene-receipt" and checks[0].get("wait") == "receipt"
                    and checks[0].get("kind", "business") == "business" and not checks[0].get("require_change")
                    and s["actions"] and s["actions"][-1].get("write")
                    and sum(bool(a.get("write")) for a in s["actions"]) == 1, "NATIVE_RECEIPT")


def native_items(row, step):
    from .interactive_projection import epoch_ms, same
    from .native_results import receipt_after_write, receipt_history, receipt_times, receipt_window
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
    pairs = None
    if dual_checks(step["result_checks"]):
        require(actor == "midscene" and receipt and last is row["actions"][-1] and last.get("write")
                and (not row.get("object_ref") or response.get("object_id") == row["object_ref"]),
                "NATIVE_RECEIPT")
        pairs = dual_trace(response.get("native_trace"), step["result_checks"], last["evidence"])
        require(pairs, "NATIVE_RECEIPT")
    if any("receipt_conflict" in c for c in after):
        require(after[0].get("receipt_conflict") is True and "receipt_conflict" in response, "NATIVE_RECEIPT")
    if "receipt_conflict" in response:
        from .case_results import _matches
        conflict = response["receipt_conflict"]
        spec = step["result_checks"][0]
        gap = rows.get(spec["id"], {})
        trace = pairs[spec["id"]] if pairs else response.get("native_trace")
        times = receipt_times(trace)
        require(actor == "midscene" and spec.get("source") == "midscene-receipt"
                and row["stop"] and row["write"]["outcome"] in ("unknown", "rejected")
                and response.get("object_id") == row["object_ref"] and last is row["actions"][-1]
                and last.get("write") and receipt and receipt_window(times, last["evidence"], receipt)
                and complete_tasks(trace) and all(task["result_id"] == spec["id"] for task in trace)
                and all(isinstance(trace[0][key], str) and isinstance(trace[1][key], str)
                        and trace[0][key].strip() and trace[1][key].strip() and trace[0][key] != trace[1][key]
                        for key in ("request_id", "task_ref", "execution_ref"))
                and times[1] <= epoch_ms(after[0]["at"]) and isinstance(conflict, dict)
                and conflict["result_id"] == spec["id"] and conflict["status"] in ("passed", "mismatch")
                and same(conflict["assertion"], trace[1]) and same(conflict["expected"], spec["expected"])
                and _matches(spec, conflict["actual"], row["step_id"]) is (conflict["status"] == "passed")
                and gap.get("status") == "unreadable" and gap.get("actual") is None
                and gap is response["results"][0] and gap.get("source") == "midscene-receipt"
                and gap.get("wait") == "receipt" and isinstance(gap.get("reason"), str) and gap["reason"].strip()
                and not receipt_history(row, conflict["actual"], last["evidence"]["receipt"]["execution"]["start_ms"],
                                        times[0]), "NATIVE_RECEIPT")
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
        if reading["status"] not in ("passed", "mismatch"):
            if pairs:
                require(item["actual"] is None, "NATIVE_GAP")
            continue
        trace = pairs[spec["id"]] if pairs else response.get("native_trace")
        if pairs:
            require(complete_tasks(trace) and same(trace[1], reading.get("assertion"))
                    and trace[1]["ended_at"] <= item["at"], "NATIVE_RECEIPT")
        if spec.get("source") == "midscene-receipt":
            times = receipt_times(trace)
            require(actor == "midscene" and last and last is row["actions"][-1] and last.get("write")
                    and receipt and receipt_after_write(times, last["evidence"], receipt, row, item["actual"])
                    and times[1] <= epoch_ms(item["at"]) and same(trace[1], reading.get("assertion"))
                    and all(task.get("result_id") == spec["id"] for task in trace), "NATIVE_RECEIPT")
    return response
