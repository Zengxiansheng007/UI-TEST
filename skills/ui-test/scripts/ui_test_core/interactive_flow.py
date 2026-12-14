"""Reserve and publish a sealed, ordered interactive exploration via the selected workflow."""
import re
import runpy

from .codex_dispatch_state import publish
from .path_planner import validate_existing_path_containment
from .routing import select_exploration, select_packet
from .strict_json import load_strict_json
from .workflow import digest, load_exploration, path_in, take_claim, verify_files


def require(ok, kind="SCOPE"):
    if not ok:
        raise ValueError("E_INTERACTIVE_" + kind)


def identity(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9:._-]{0,127}", value)


def present(x):
    return isinstance(x, str) and x.strip()


def operations(step, original, scope, first):
    items, key = step["actions"], step["step_id"]
    login = original["action"] == "login"
    require(type(step.get("credential_entry", False)) is bool and login == step.get("credential_entry", False)
            and login == (key == scope.get("credential_entry")), "LOGIN")
    if login:
        require(first and [i["kind"] for i in items] == ["fill", "fill", "click"]
                and all(i.get("secret") is True for i in items[:2])
                and all(not i.get("write") and not i.get("optional") for i in items), "LOGIN")
    elif not items:
        require(original["action"] == "assert", "OPERATION")
    else:
        kind = original["action"]
        allowed = {"click": {"click"}, "fill": {"fill"}, "select": {"click", "press_key"},
                   "navigate": {"click", "hover"}, "check": {"click"}, "query": {"click", "fill", "press_key"},
                   "submit": {"click"}, "publish": {"click"}, "approve": {"click"}}
        require(kind in allowed and any(i["kind"] in allowed[kind] for i in items)
                and original["risk_level"] != "r0-read-only", "OPERATION")
        if kind in {"submit", "publish", "approve"}:
            require(any(i.get("write") for i in items), "WRITE")
    writing = any(i.get("write") for i in items)
    for name in ("checks", "before_checks", "required_for_next"):
        if name == "checks" or name == "before_checks" and writing or name in step:
            ids = step.get(name)
            require(isinstance(ids, list) and ids and all(identity(i) for i in ids) and len(set(ids)) == len(ids), "READ")
    require(set(step.get("required_for_next", [])) <= set(step["checks"]), "DEPENDENCY")
    if "expected_rejection" in step:
        spec = step["expected_rejection"]
        require(writing and isinstance(spec, dict) and set(spec) == {"rejected", "unchanged"}
                and all(identity(v) for v in spec.values()) and len(set(spec.values())) == 2
                and set(spec.values()) <= set(step["checks"]), "REJECTION")
    for n, item in enumerate(items):
        if item.get("focused"):
            require(item["kind"] == "press_key" and item.get("key") == "Enter" and n >= 1
                    and items[n-1]["kind"] == "fill" and not items[n-1].get("secret")
                    and not items[n-1].get("optional") and not item.get("optional"), "FOCUS")
        if item["kind"] == "type_text":
            require(original["action"] == "fill" and n >= 2 and items[n-2]["kind"] == "fill"
                    and not any(part.get("optional") for part in items[n-2:n+1])
                    and items[n-1]["kind"] == "press_key" and items[n-1].get("focused") is True, "APPEND")
        require(set(item) <= {"id", "kind", "intent", "write", "key", "value_ref", "secret", "optional", "require_hit", "focused"}
                and all(type(item.get(field, False)) is bool for field in ("secret", "require_hit", "optional", "focused"))
                and present(item["intent"]), "ACTION")
        if item["kind"] in {"fill", "type_text"}:
            require(identity(item["value_ref"]) and (item["value_ref"].startswith("credential:") == login)
                    and item.get("secret", False) == login, "INPUT")
        else:
            require("value_ref" not in item and not item.get("secret"), "INPUT")
        require((item.get("key") in {"Tab", "Escape", "ArrowDown", "ArrowUp", "Enter"})
                if item["kind"] == "press_key" else "key" not in item, "KEY")
        require("write" not in item or identity(item["write"]), "WRITE")


def authorized(plan, packets, scope, executor, run):
    """Flatten only the ordered call authorized by the original packets."""
    cases = plan["cases"]
    require(plan["run_id"] == run and plan["approval_ref"] == scope["approval_ref"] and plan["executor"] == executor)
    require(scope["environment"] == "test" and all(present(scope[k]) for k in ("approval_ref", "target_ref", "disclosure")))
    require("credential_entry" not in scope or scope["credential_entry"] == plan["order"][0], "LOGIN")
    if executor == "chrome" or "model_calls" in scope:
        require(type(scope.get("model_calls")) is int and
                (scope["model_calls"] == 0 if executor == "chrome" else scope["model_calls"] > 0))
    require(isinstance(cases, list) and isinstance(packets, list) and len(cases) == len(packets) in (1, 2))
    steps, actions, entries, writes, owners = {}, set(), set(), [], set()
    for case, packet in zip(cases, packets):
        route = select_packet(packet, exploration_executor=executor)
        if "poc" in scope or "poc" in packet["scope"]:
            require(scope.get("poc") and scope["poc"] == packet["scope"].get("poc"), "POC_SCOPE")
        require(all(packet["scope"][k] == packets[0]["scope"][k] for k in ("project_group", "product", "system")),
                "PROJECT")
        require(route["ok"] and route["route"] == "explore" and packet["state"] not in {"blocked", "done"}, "PACKET")
        require(case["case_id"] == packet["case"]["case_id"] and case["branch_id"] == packet["branch"]["branch_id"]
                and case["packet_id"] == packet["packet_id"] and packet["run"]["run_id"] == run
                and packet["scope"]["environment"] == "test" and case["case_id"] not in owners
                and packet["packet_id"] not in entries and identity(case["attempt_ref"])
                and isinstance(case["case_version"], str) and case["case_version"].strip()
                and case["case_version"] == scope.get("case_version"), "IDENTITY")
        require(case["steps"] and len(case["steps"]) == len(packet["steps"]))
        owners.add(case["case_id"])
        entries.add(case["packet_id"])
        for step, original in zip(case["steps"], packet["steps"]):
            key = step["step_id"]
            require(identity(key) and key not in steps and key == original["step_id"]
                    and step["intent"] == original["intent"] and step["expected_result"] == original["postcondition"]
                    and original["required"] is True and isinstance(step["actions"], list)
                    and original["risk_level"] not in ("r3-high-impact",), "STEP")
            require(present(step["intent"]) and present(step["expected_result"]), "STEP")
            operations(step, original, scope, not steps)
            steps[key] = case, step
            if "autosave" in step:
                require(executor == "midscene" and step["autosave"] is True
                        and step.get("permission", {}).get("effect") == "edit"
                        and len(step["actions"]) == 1 and step["actions"][0].get("write") == "edit", "WRITE")
            for item in step["actions"]:
                require(identity(item["id"]) and item["id"] not in actions and item["intent"]
                        and item["kind"] in {"click", "fill", "press_key", "hover", "type_text"}, "ACTION")
                actions.add(item["id"])
                if item.get("write"):
                    require(identity(item["write"]) and original["risk_level"] == "r2-ui-write-test"
                            and (item["kind"] == "click" or step.get("autosave") and
                                 (item["kind"] == "fill" or item["kind"] == "press_key" and item["key"] == "Tab"))
                            and not item.get("optional"), "WRITE")
    order = [s["step_id"] for s in cases[0]["steps"]]
    if len(cases) == 2:
        link = plan["linked_call"]
        require(link["caller"] == cases[0]["case_id"] and link["callee"] == cases[1]["case_id"], "CALL")
        cut = order.index(link["resume_step"])
        require(cut and order[cut-1] == link["source_step"], "RETURN")
        order[cut:cut] = [s["step_id"] for s in cases[1]["steps"]]
    else:
        require("linked_call" not in plan)
    require(order == plan["order"], "ORDER")
    for key in order:
        current = [a["write"] for a in steps[key][1]["actions"] if a.get("write")]
        require(len(current) <= 1, "WRITE")
        writes.extend(current)
    require(scope["writes"] == writes and len(writes) == len(set(writes)), "WRITE")
    if executor == "midscene" and "model_calls" in scope:
        require(sum(1 for _, s in steps.values() if not s.get("credential_entry")
                    for action in s["actions"] if not action.get("focused")) <= scope["model_calls"], "MODEL_BUDGET")
    return steps


def interactive_workflow(suite, project, layout, request, result, request_path):
    exp, manifest, scope = request["explore"], request["plan"], request["scope"]
    require(manifest["kind"] == "packets" and not request.get("build") and not request.get("formal"))
    run, executor = exp["run_id"], exp["executor"]
    child, method = select_exploration(executor)
    stage = "explore-chrome" if executor == "chrome" else "midscene"
    files = exp["files"]
    verify_files(project, files, [manifest["file"], exp["steps"], exp["runner"]])
    for name in files:
        validate_existing_path_containment(project, project / name)
    packets = load_strict_json(path_in(project, manifest["file"]))
    source = path_in(project, exp["steps"])
    plan = load_strict_json(source)
    steps = authorized(plan, packets, scope, executor, run)
    if executor == "midscene" and ("poc" in scope or "midscene_consent" in request or
                                    any("permission" in s for case in plan["cases"] for s in case["steps"])):
        from .workflow import initial_consent
        initial_consent(suite, project, request, result, packets, plan["cases"], interactive=True)
        if result["consent"]["stopped_before"]:
            return dict(result, reason="E_MIDSCENE_CONSENT")
    trace = project / "临时" / "workflow" / run
    validate_existing_path_containment(project, trace)
    trace.mkdir(parents=True, exist_ok=True)
    attempt = result.get("consent", {}).get("attempt")
    approval = digest((attempt["dispatch_ref"] if attempt else scope["approval_ref"]).encode())
    claim = dict(request_sha256=result["request_sha256"], plan_sha256=files[exp["steps"]])
    take_claim(trace.parent / ("interactive-" + approval + ".json"), claim)
    result["deliveries"]["plan"] = str(trace / "packet.json")
    new = take_claim(trace / "explore-claim.json", claim)
    output = layout.run_dir(stage, run)
    target = output / ("chrome-plan.json" if executor == "chrome" else "midscene-plan.json")
    observer = suite.skill_path("explore-chrome") / "scripts"
    resolve = runpy.run_path(str(observer / "monitoring.py"))["required_steps"]
    required = {s["step_id"]: s["no_error_basis"] for case in plan["cases"]
                for s in resolve(case) if "no_error_basis" in s}
    command = dict(stage=stage, run_id=run, output=str(output), plan=str(target), **claim,
                   project=str(project), runner=str(path_in(project, exp["runner"])),
                   suite=str(suite.root), child_skill=str(suite.skill_path(child)), scope=scope,
                   observer=str(observer), required_steps=required, request=str(request_path.resolve()),
                   entry=str(suite.root / "scripts/interactive.cjs"), files=files)
    if attempt:
        command.update(dispatch_ref=attempt["dispatch_ref"], attempt=attempt)
        for packet in packets:
            packet.setdefault("artifact_refs", []).append("midscene-attempt.json")
        if new:
            publish(trace / "midscene-attempt.json", attempt)
    if executor == "midscene" and result.get("consent"):
        command["model_decision"] = {k: result["consent"][k] for k in ("task_id", "run_id", "decisions", "journal")}
        if "model_calls" in result["consent"]:
            command["model_decision"]["model_calls"] = result["consent"]["model_calls"]
    if new:
        output = layout.reserve_run(stage, run)
        with target.open("xb") as writer:
            writer.write(source.read_bytes())
        require(digest(target.read_bytes()) == claim["plan_sha256"], "PLAN_CHANGED")
        publish(trace / "packet.json", packets)
        # The executor must read this reservation. Returning to workflow only seals
        # the existing attempt, including an interrupted or uncertain write.
        publish(output / "interactive-reservation.json", command)
        return dict(result, reason="E_WORKFLOW_INTERACTIVE_HANDOFF_REQUIRED", exploration_handoff=command)
    require(digest(target.read_bytes()) == claim["plan_sha256"] and load_strict_json(trace / "packet.json") == packets,
            "PLAN_CHANGED")
    require(load_strict_json(output / "interactive-reservation.json") == command, "RESERVATION")
    if not (output / "stage.json").exists():
        if not (output / "interactive-end.json").exists():
            raise ValueError("E_WORKFLOW_EXPLORATION_EXIT_UNCONFIRMED")
        from .interactive_publish import finish
        from .file_lock import exclusive_file_lock
        with exclusive_file_lock(output / ".interactive-publish.lock"):
            if not (output / "stage.json").exists():
                finish(suite, project, output, plan, steps, stage, claim, scope)
    else:
        from .interactive_publish import verify_sealed
        verify_sealed(output, plan, steps, stage, claim, scope)
    delivery, observations = load_exploration(layout, run, stage)
    require(observations["request_sha256"] == claim["request_sha256"]
            and observations["plan_sha256"] == claim["plan_sha256"], "DELIVERY")
    delivery.update(execution_method=method)
    result["deliveries"]["explore"] = delivery
    view = suite.load_package("review").review_anomalies(delivery["observations"])
    delivery.update(summary=view["summary"])
    if view["groups"]:
        delivery["review_handoff"] = dict(skill="review", report=delivery["report"], revision=view["revision"])
    if view["summary"]["unknown_writes"]:
        return dict(result, reason="E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN")
    if delivery["status"] != "observed":
        return dict(result, reason="E_WORKFLOW_EXPLORATION_REVIEW")
    return dict(result, status="completed", reason="E_WORKFLOW_EXPLORATION_ONLY")
