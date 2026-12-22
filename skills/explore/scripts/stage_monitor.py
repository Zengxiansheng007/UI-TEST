"""Project actual page steps with the selected suite's shared observation rules."""
import hashlib
import json
import runpy
from collections import defaultdict


def selected(suite):
    root = suite.root / "scripts/observer"
    return root, tuple(runpy.run_path(str(root / (name + ".py"))) for name in ("monitoring", "feedback", "technical"))


def required(plan, monitoring):
    steps = [{**s, "verify": s.get("observe", {}),
              "action": "read" if s["operation"] in ("aiQuery", "read") else s["operation"],
              "expected_result": s.get("expected_result") or ""} for s in plan["steps"]]
    return monitoring["required_steps"]({**plan, "steps": steps})


def validation(suite, cases):
    root, (monitoring, feedback, _) = selected(suite)
    for plan in cases:
        if "steps" in plan:
            from ui_test_core.case_results import original_requirements
            original_requirements(plan)
            for step in required(plan, monitoring):
                feedback["validate_spec"](step.get("feedback", {}))
    return root


def sha(payload):
    return hashlib.sha256(payload).hexdigest().encode()


def external(case):
    """Keep legacy business facts separate from any claims about the standard host."""
    for step in case["steps"]:
        claimed = any(k in step for k in ("monitoring", "feedback", "technical", "findings", "action_receipt_ref"))
        for key in ("monitoring", "feedback", "technical", "findings", "action_receipt_ref", "dispatch_outcome",
                    "results", "native_actions", "native_trace"):
            step.pop(key, None)
        for key in ("action_actor", "observation_actor", "verification_actor"):
            if key in step:
                step[key] = "external"
        missing = dict(status="missing", events=None, reason="外部回调未提供标准监测回执")
        step["monitoring"] = dict(kind="action", source="conflict" if claimed else "external",
                                  feedback=missing, technical=missing, verdict="insufficient")
        if claimed:
            case.update(status="blocked", reason=case.get("reason") or "未核实本次标准执行来源")


def project(suite, output, raw):
    envelope = json.loads(raw)
    stamp = output / ".midscene-observation.sha256"
    valid = (not stamp.is_symlink() and stamp.is_file() and stamp.read_bytes() == sha(raw))
    batch = envelope.get("batch", envelope)
    cases = batch["cases"]
    plans = envelope["plans"] if valid else [None] * len(cases)
    _, (monitoring, feedback, technical) = selected(suite)
    trace = envelope.get("trace") if valid else None
    groups = defaultdict(list)
    for index, (case, plan) in enumerate(zip(cases, plans, strict=True)):
        if not plan:
            external(case)
            continue
        from ui_test_core.case_results import original_requirements
        case.update(original_requirements(plan))
        planned = required(plan, monitoring)
        steps = case["steps"]
        if [s["step_id"] for s in steps] != [s["step_id"] for s in planned[:len(steps)]]:
            raise ValueError("E_MIDSCENE_STEP_ORDER")
        rows = [dict(step) for step in steps]
        from ui_test_core.native_inputs import midscene_data
        for original, step, row in zip(planned, steps, rows):
            if "native_actions" in row:
                step.pop("business_data", None)
                data = midscene_data(original, row)
                if data is not None:
                    step["business_data"] = data
            if step.get("subactions") is not None:
                actions = step["subactions"]
                confirm = original.get("confirmation")
                if (not trace or index != 1 or not confirm or not original.get("write_guard")
                        or len(actions) != step["dispatch_count"] or not 1 <= len(actions) <= 2
                        or len(set(a["action_receipt_ref"] for a in actions)) != len(actions)
                        or [a["target"] for a in actions] != [step["action_target"], confirm["name"]][:len(actions)]
                        or step["action_receipt_ref"] != actions[-1]["action_receipt_ref"]
                        or any(a["action_tool"] != "aiTap" or a["action_actor"] != step["action_actor"]
                               or a["actor"] != a["action_actor"] or a["operation"] != a["tool"] or a["tool"] != "aiTap"
                               or a["sequence"] != n or a["parent_step_id"] != step["step_id"]
                               or a["dispatched"] != (a["actor"] != "none") for n, a in enumerate(actions, 1))
                        or (step["status"] == "passed" and (len(actions) != 2 or
                            any(a["dispatch_outcome"] != "returned" for a in actions)))):
                    raise ValueError("E_MIDSCENE_CONFIRMATION")
                row["subactions"] = [dict(tool=a["action_tool"], claim=a["action_receipt_ref"]) for a in actions]
            elif step.get("dispatch_count") == 2:
                first, takeover = step["first_attempt"], step["takeover"]
                if (not original.get("takeover", {}).get("permitted")
                        or original["operation"] != "aiTap" or original["verify"]
                        or first["action_tool"] != "aiTap" or takeover["action_actor"] != "playwright"
                        or takeover["action_tool"] != original["takeover"]["kind"]
                        or first["action_receipt_ref"] == takeover["action_receipt_ref"]):
                    raise ValueError("E_MIDSCENE_TAKEOVER")
                # The shared feedback verifier matches the two actual marks
                # without inventing a second planned business step.
                row["subactions"] = [dict(tool=a["action_tool"], claim=a["action_receipt_ref"])
                                     for a in (first, takeover)]
            if "write_result" in step:
                technical["validate_events"](original["verify"], step["interface_result"], step["timing"])
        binding = next((s["readback"]["binding"] for s in steps if (s.get("readback") or {}).get("binding")), None)
        case["browser_binding"] = binding
        case["dispatch_count"] = sum(step.get("dispatch_count", 0) for step in steps)
        identity = {name: case[name] for name in ("run_id", "case_id", "branch_id", "attempt_ref")}
        feedback["collect_feedback"](planned, rows, steps, binding, identity)
        technical["collect_technical"](planned, rows, steps, binding, identity, feedback["finding"],
                                       linked_pair=bool(trace and index < 2))
        monitoring["collect"](planned, rows, steps, identity, "standard", feedback["finding"])
        for step in steps:
            if "display" in step.get("guard_after", {}).get("changed", []):
                step.setdefault("findings", []).append(feedback["finding"](
                    identity, step, "write/display", "failed", "展示检查",
                    "展示与预期不一致", "保留差异，依据业务状态和原始回执独立判断后续操作"))
            if step.get("native_dialog"):
                step.setdefault("findings", []).append(feedback["finding"](
                    identity, step, "native/dialog", "insufficient", "浏览器原生弹框",
                    "未获准处理，保留现场", "核实原结果，禁止重提"))
            if step.get("technical_termination"):
                channel = step["monitoring"]["technical"]
                if channel["status"] != "missing":
                    channel.update(status="partial", reason="观察提前结束 " + step["technical_termination"])
        complete = (len(steps) == len(planned) and steps[-1]["status"] in ("passed", "failed"))
        case["attempt_progress"] = "complete" if complete else "interrupted" if steps else "not_started"
        groups[case["case_id"], case["branch_id"]].append(case)
        problem = next((f for s in steps for f in s.get("findings", []) if f["status"] != "note"), None)
        if problem and case["status"] == "observed":
            case.update(status="blocked", reason=problem["recommendation"])
    if trace:
        module = runpy.run_path(str(suite.root / "scripts/observer/linked_case.py"))
        links = envelope["plan"]["cases"]
        receipt = dict(cases=cases, transfers=[dict(linked_call=trace, actions_started_at=batch["started_at"],
                                                    actions_ended_at=batch["ended_at"])] + [{} for _ in cases[1:]])
        module["project"](batch, links, receipt)
        technical["linked_responses"](batch, receipt, feedback["finding"])
    if groups:
        completed = passed = 0
        for attempts in groups.values():
            progress = {c["attempt_progress"] for c in attempts}
            result = "complete" if "complete" in progress else "interrupted" if "interrupted" in progress else "not_started"
            success = all(c["attempt_progress"] == "complete" and c["status"] == "observed"
                          and all(map(feedback["findings_pass"], c["steps"])) for c in attempts)
            for case in attempts:
                case.update(progress=result, final_passed=success)
            completed += result == "complete"
            passed += success
        batch.update(observation_version=1, summary=dict(completed=completed, passed=passed, total=len(groups)))
    with (output / ".midscene-projection.sha256").open("xb") as stream:
        stream.write(sha(json.dumps(batch, sort_keys=True).encode()))
    return batch
