"""Reserve and publish a sealed, ordered interactive exploration via the selected workflow."""
import re
import runpy

from .path_planner import validate_existing_path_containment
from .routing import select_exploration, select_packet
from .strict_json import load_strict_json
from .workflow import (digest, load_exploration, path_in, project_exploration, reopening_chrome,
                       take_claim, verify_files)


def require(ok, kind="SCOPE"):
    if not ok:
        raise ValueError("E_INTERACTIVE_" + kind)


def identity(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9:._-]{0,127}", value)


def present(x):
    return isinstance(x, str) and x.strip()


def action_kinds(operation, *, writes, autosave):
    """At least one of these actions must implement the business operation."""
    allowed = {"click": {"click"}, "fill": {"fill"}, "select": {"click", "press_key"},
               "navigate": {"click", "hover"}, "check": {"click"}, "query": {"click", "fill", "press_key"},
               "submit": {"click"}, "publish": {"click"}, "approve": {"click"}}
    if writes:
        allowed.update(update={"click"}, delete={"click"})
        if autosave:
            allowed["update"].update({"fill", "press_key"})
    return allowed.get(operation, set())


def operations(step, original, scope, first):
    items, key = step["actions"], step["step_id"]
    login = original["action"] == "login"
    require(type(step.get("credential_entry", False)) is bool and login == step.get("credential_entry", False)
            and login == (key == scope.get("credential_entry")), "LOGIN")
    if login:
        from .case_results import login_actions
        require(first and login_actions(items), "LOGIN")
    elif not items:
        require(original["action"] == "assert", "OPERATION")
    else:
        kind = original["action"]
        allowed = action_kinds(kind, writes="write_targets" in scope, autosave=step.get("autosave") is True)
        require(any(i["kind"] in allowed for i in items) and original["risk_level"] != "r0-read-only", "OPERATION")
        if kind in {"submit", "publish", "approve", "update", "delete"}:
            require(any(i.get("write") for i in items), "WRITE")
    writing = any(i.get("write") for i in items)
    if "negative_probe" in step:
        probe = step["negative_probe"]
        targets = [a for a in items if a.get("id") == probe]
        require(identity(probe) and not login and not writing and len(targets) == 1
                and targets[0].get("optional") is True and targets[0].get("kind") == "click"
                and step.get("permission", {}).get("effect", "read") == "read", "NEGATIVE_PROBE")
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


def serial_target(scope, step, operation, seen):
    writes = [a["write"] for a in step["actions"] if a.get("write")]
    permission = step.get("permission", {})
    if not writes:
        require(permission.get("effect", "read") == "read", "WRITE")
        return
    require(len(writes) == 1 and writes[0] in scope["write_targets"], "WRITE")
    target = scope["write_targets"][writes[0]]
    effect = {"submit": "create", "update": "edit", "delete": "delete"}.get(operation)
    require(isinstance(target, dict) and effect and target.get("effect") == permission.get("effect") == effect
            and identity(target.get("object")) and permission.get("object") == target["object"]
            and type(permission.get("count")) is int and permission["count"] == 1
            and permission.get("environment") == "test" and present(permission.get("account"))
            and set(target) <= {"object", "effect", "rename"}, "WRITE_TARGET")
    if "rename" in target:
        change = target["rename"]
        require(effect == "edit" and isinstance(change, dict) and set(change) == {"from", "to"}
                and all(present(v) for v in change.values()) and change["from"] != change["to"], "RENAME")
    ref = target["object"]
    require((ref, effect) not in seen and (ref, "delete") not in seen
            and (effect == "create" or (ref, "create") in seen)
            and all(("create", "edit", "delete").index(prev) <= ("create", "edit", "delete").index(effect)
                    for _, prev in seen), "WRITE_ORDER")
    seen.add((ref, effect))


def resume_source(scope, run, executor, serial, key="resume_create"):
    """Plan prerequisite only. No run may be claimed without the task ledger receipt."""
    ref = scope[key]
    require(executor == "midscene" and serial is True and scope.get("poc")
            and isinstance(ref, dict)
            and set(ref) == {"run_id", "dispatch_ref", "step_id", "write", "object", "subject", "account", "identity"}
            and all(present(v) for v in ref.values())
            and all(identity(ref[k]) for k in ("step_id", "object", "write"))
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", ref["run_id"])
            and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", ref["dispatch_ref"])
            and ref["run_id"] != run and ref["write"] not in scope["writes"], "RESUME")
    return ref


def resume_prefix(scope, plan, seen, entries):
    """References only. The task journal and sealed prior segment must agree separately."""
    first = scope["resume_create"]
    prefix = scope["resume_prefix"]
    require(isinstance(prefix, list) and prefix and
            not {"resume_second", "resume_cancelled", "chrome_continuation"} & scope.keys(), "RESUME_PREFIX")
    created = {first["object"]: first}
    steps, writes = {first["step_id"]}, {first["write"]}
    for row in prefix:
        keys = {"object", "subject", "account", "identity", "step_id", "write", "effect"}
        require(isinstance(row, dict) and keys <= row.keys() <= keys | {"rename", "pending"}
                and all(present(row[k]) for k in keys)
                and all(identity(row[k]) for k in ("step_id", "object", "write"))
                and row["account"] == first["account"] and row["step_id"] not in steps
                and row["step_id"] not in plan["order"] and row["write"] not in writes
                and row["write"] not in scope["writes"], "RESUME_PREFIX")
        obj, effect = row["object"], row["effect"]
        steps.add(row["step_id"])
        writes.add(row["write"])
        if effect == "create":
            require(row.keys() == keys and obj not in created and all(k == "create" for _, k in seen)
                    and all(r["subject"] != row["subject"] for r in created.values()), "RESUME_PREFIX")
            created[obj] = row
            entries[obj] = scope["target_ref"]
        else:
            require(effect == "edit" and obj in created and (obj, effect) not in seen
                    and all(row[k] == created[obj][k] for k in ("subject", "identity")), "RESUME_PREFIX")
            if "pending" in row:
                require(row is prefix[-1] and row["pending"] is True, "RESUME_PREFIX")
            if "rename" in row:
                change = row["rename"]
                require(isinstance(change, dict) and change.keys() == {"from", "to"}
                        and all(present(v) for v in change.values()) and change["from"] != change["to"]
                        and row["subject"].count(change["from"]) == 1, "RESUME_PREFIX")
        seen.add((obj, effect))


def checked_prefix(scope, prior, candidate):
    """Match every claimed effect to its sealed result, including a still-open edit."""
    refs = [dict(scope["resume_create"], effect="create"), *scope.get("resume_prefix", [])]
    verify_only = refs[-1].get("pending") is True and not scope["writes"] and not scope["write_targets"]
    require(prior and present(prior["candidate"]) and (prior["candidate"] == candidate or verify_only)
            and prior["executor"] == "midscene"
            and len(prior["segments"]) == 1 and len(prior["writes"]) == len(refs), "RESUME_BINDING")
    for ref, event in zip(refs, prior["writes"], strict=True):
        require(event["actor"] == "midscene" and event["run_id"] == refs[0]["run_id"]
                and event["id"] == ref["write"]
                and all(event[k] == ref[k] for k in ("step_id", "object", "effect"))
                and event["state"] == ("unknown" if ref.get("pending") else "accepted"), "RESUME_BINDING")


def cancelled_source(scope, run, steps):
    """Validate references only. The selected ledger must prove non-dispatch."""
    ref = scope["resume_cancelled"]
    created = scope.get("resume_create")
    require(isinstance(ref, dict) and isinstance(created, dict)
            and set(ref) == {"run_id", "dispatch_ref", "step_id", "write", "subject", "check", "sha256"}
            and all(present(v) for v in ref.values())
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", ref["run_id"])
            and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", ref["dispatch_ref"])
            and re.fullmatch(r"read-check/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.json", ref["check"])
            and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"])
            and ref["run_id"] not in {run, created["run_id"]} and ref["dispatch_ref"] != created["dispatch_ref"]
            and ref["subject"] != created["subject"] and scope["writes"][:1] == [ref["write"]]
            and ref["step_id"] in steps and any(a.get("write") == ref["write"]
                for a in steps[ref["step_id"]][1]["actions"]), "RESUME_CANCELLED")
    target = scope["write_targets"][ref["write"]]
    require(target["effect"] == "create" and target["object"] != created["object"], "RESUME_CANCELLED")
    return ref


def verified_resume(scope, run, claim, attempt, decision):
    # first_consent.reserve checks the original dispatch, snapshots, accepted
    # effect and unchanged grant on each entry, including reopening for sealing.
    source = scope.get("resume_second") or scope.get("resume_cancelled", scope["resume_create"])
    require(isinstance(attempt, dict) and decision.get("allowed", True) is True
            and present(decision.get("task_id")) and attempt.get("task_id") == decision["task_id"]
            and attempt.get("run_id") == decision.get("run_id") == run and attempt.get("scope") == scope
            and attempt.get("mode") == "interactive" and attempt.get("executor") == "midscene"
            and attempt.get("serial_batch") is True and attempt.get("previous_ref") == source["dispatch_ref"]
            and present(attempt.get("dispatch_ref"))
            and attempt["dispatch_ref"] not in {source["dispatch_ref"], scope["resume_create"]["dispatch_ref"]}
            and attempt.get("request_sha256") == claim["request_sha256"]
            and attempt.get("decisions") == decision["decisions"], "RESUME_BINDING")


def read_approval(project, scope, files, plan_hash):
    """Both reservation and live continuation use the current approved file set."""
    rule = scope.get("limited_read")
    if isinstance(rule, dict) and rule.get("phase") != "p0":
        name = rule.get("authority_file")
        require(present(name) and name in files, "LIMITED_SCOPE")
        return load_strict_json(path_in(project, name)), plan_hash


def authorized(plan, packets, scope, executor, run, *, continuation=None, historical=False, approval=None):
    """Flatten only the ordered call authorized by the original packets."""
    cases = plan["cases"]
    rule = scope.get("limited_read")
    if isinstance(rule, dict) and rule.get("phase") != "p0" and not historical:
        require(approval is not None and present(rule.get("authority_file")), "LIMITED_SCOPE")
        document, plan_hash = approval
        from .interactive_projection import same
        require(same(document, dict(run_id=run, executor=executor, plan_sha256=plan_hash, order=plan["order"],
                                    approval_ref=scope["approval_ref"], target_ref=scope["target_ref"],
                                    disclosure=scope["disclosure"], limited_read=rule)), "LIMITED_SCOPE")
    require(plan["run_id"] == run and plan["approval_ref"] == scope["approval_ref"] and plan["executor"] == executor)
    require(scope["environment"] == "test" and all(present(scope[k]) for k in ("approval_ref", "target_ref", "disclosure")))
    require("credential_entry" not in scope or scope["credential_entry"] == plan["order"][0], "LOGIN")
    if executor == "chrome" or "model_calls" in scope:
        require(type(scope.get("model_calls")) is int and
                (scope["model_calls"] == 0 if executor == "chrome" else scope["model_calls"] > 0))
    serial = plan.get("serial_batch", False)
    require(type(serial) is bool and serial == ("write_targets" in scope)
            and isinstance(cases, list) and isinstance(packets, list) and len(cases) == len(packets)
            and (bool(cases) if serial else len(cases) in (1, 2)))
    seen = set()
    creation_entries = {}
    if "chrome_continuation" in scope:
        require(continuation and executor == "chrome" and serial and scope.get("poc"), "CHROME_CONTINUATION")
        seen.add((continuation["object"], "create"))
    require("resume_cancelled" not in scope or "resume_create" in scope, "RESUME_CANCELLED")
    if "resume_create" in scope:
        ref = resume_source(scope, run, executor, serial)
        require(ref["step_id"] not in plan["order"], "RESUME")
        seen.add((ref["object"], "create"))
        creation_entries[ref["object"]] = scope["target_ref"]
    if "resume_prefix" in scope:
        require("resume_create" in scope, "RESUME_PREFIX")
        resume_prefix(scope, plan, seen, creation_entries)
    if "resume_second" in scope:
        require("resume_create" in scope and "resume_cancelled" not in scope, "RESUME_SECOND")
        second = resume_source(scope, run, executor, serial, "resume_second")
        require(second["step_id"] not in plan["order"] and second["account"] == ref["account"]
                and all(second[k] != ref[k] for k in ("object", "subject", "step_id", "write", "dispatch_ref", "run_id")),
                "RESUME_SECOND")
        seen.add((second["object"], "create"))
        creation_entries[second["object"]] = scope["target_ref"]
    if serial:
        require("linked_call" not in plan and isinstance(scope["write_targets"], dict)
                and set(scope["write_targets"]) == set(scope["writes"]), "WRITE_TARGET")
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
        from .interactive_native import check_plan
        check_plan(case, executor, historical=historical)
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
            if not historical and original["action"] == "query" and (case.get("original_case") or {}).get("version") == "1.3":
                require(step["operation"] == "query", "QUERY_SCOPE")
            if "query_ids" in step:
                require(original["action"] == "query" and (case.get("original_case") or {}).get("version") == "1.3",
                        "QUERY_SCOPE")
            if "limited_read" in scope:
                from .limited_read import phase_allowed
                require(phase_allowed(scope["limited_read"], key, executor == "chrome"), "LIMITED_SCOPE")
            if "display_order" in step:
                from .display_order import allowed
                require(allowed(step, scope), "ORDER_SCOPE")
            if serial:
                serial_target(scope, step, original["action"], seen)
                if original["action"] == "submit" and step.get("permission", {}).get("effect") == "create":
                    permission = step["permission"]
                    creation_entries[permission["object"]] = permission.get("entry")
                if (case.get("original_case") or {}).get("version") == "1.3" and original["action"] == "delete":
                    require("readonly_steps" in step, "READBACK")
            steps[key] = case, step
            if "autosave" in step:
                # 串行批次沿用已核对的目标与额度。输入或失焦本身就是唯一的编辑动作。
                permission = step.get("permission", {})
                require(step["autosave"] is True and permission.get("effect") == "edit"
                        and len(step["actions"]) == 1, "WRITE")
                trigger = step["actions"][0].get("write")
                if serial:
                    require(original["action"] == "update" and trigger in scope["write_targets"]
                            and present(permission.get("entry"))
                            and permission["entry"] == creation_entries.get(permission["object"])
                            and step.get("effect_guard", {}).get("state")
                            and "rename" not in scope["write_targets"][trigger], "WRITE")
                else:
                    require(executor == "midscene" and trigger == "edit", "WRITE")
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
    if serial:
        order = list(steps)
    elif len(cases) == 2:
        link = plan["linked_call"]
        require(link["caller"] == cases[0]["case_id"] and link["callee"] == cases[1]["case_id"], "CALL")
        cut = order.index(link["resume_step"])
        require(cut and order[cut-1] == link["source_step"], "RETURN")
        order[cut:cut] = [s["step_id"] for s in cases[1]["steps"]]
    else:
        require("linked_call" not in plan)
    require(order == plan["order"], "ORDER")
    for pos, key in enumerate(order):
        current = [a["write"] for a in steps[key][1]["actions"] if a.get("write")]
        require(len(current) <= 1, "WRITE")
        source = steps[key][1]
        policy = source.get("display_order", {})
        if "visible_order" in policy:
            # Only new, live comparison plans need a write next to the observation.
            # Reassessing a previously sealed pair never runs either step.
            from .interactive_native import native_case
            preceding = steps[order[pos-1]][1] if pos else {}
            permission = preceding.get("permission", {})
            require(native_case(steps[key][0]) and preceding.get("actions")
                    and preceding["actions"][-1].get("write") and not preceding.get("expected_rejection")
                    and permission.get("effect") == ("edit" if policy["edit"] else "create")
                    and source.get("permission", {}).get("object", permission.get("object")) == permission.get("object"),
                    "ORDER_SCOPE")
        if "readonly_steps" in source:
            suffix = source["readonly_steps"]
            require(serial and current and not source.get("expected_rejection") and not source.get("autosave")
                    and source["actions"][-1].get("write") == current[0]
                    and isinstance(suffix, list) and suffix and suffix == order[pos+1:pos+1+len(suffix)], "READBACK")
            for next_key in suffix:
                check = steps[next_key][1]
                target = scope.get("write_targets", {}).get(current[0], {}).get("object")
                require(not check.get("credential_entry") and not check.get("autosave")
                        and present(target) and check.get("permission", {}).get("object", target) == target
                        and check.get("permission", {}).get("effect", "read") == "read"
                        and not any(a.get("write") for a in check["actions"]), "READBACK")
        writes.extend(current)
    require(scope["writes"] == writes and len(writes) == len(set(writes)), "WRITE")
    if "resume_second" in scope:
        require(all(v["effect"] != "create" and v["object"] in (ref["object"], second["object"])
                    for v in scope["write_targets"].values()) and (second["object"], "delete") in seen, "RESUME_SECOND")
    if "resume_cancelled" in scope:
        cancelled_source(scope, run, steps)
    if "resume_create" in scope:
        require(any(obj == scope["resume_create"]["object"] and effect != "create" for obj, effect in seen),
                "RESUME")
    if executor == "midscene" and "model_calls" in scope:
        require(sum(1 for _, s in steps.values() if not s.get("credential_entry")
                    for action in s["actions"] if not action.get("focused")) <= scope["model_calls"], "MODEL_BUDGET")
    return steps


def interactive_workflow(suite, project, layout, request, result, request_path):
    from .codex_dispatch_state import publish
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
    trace = project / "临时" / "workflow" / run
    validate_existing_path_containment(project, trace)
    claim = dict(request_sha256=result["request_sha256"], plan_sha256=files[exp["steps"]])
    continuation = None
    if "chrome_continuation" in scope:
        from .chrome_continuation import marker, verify
        continuation = verify(project, scope, plan, packets, claim, existing=(trace / "explore-claim.json").exists())
    historical = (trace / "explore-claim.json").is_file()
    approval = None if historical else read_approval(project, scope, files, claim["plan_sha256"])
    steps = authorized(plan, packets, scope, executor, run, continuation=continuation,
                       historical=historical, approval=approval)
    if plan.get("serial_batch") and "task_id" in scope:
        require(present(scope["task_id"]) and (executor != "midscene" or
                scope["task_id"] == (request.get("midscene_consent") or {}).get("task_id")), "TASK_IDENTITY")
    from .case_delivery import validate_case_sources
    validate_case_sources(project, stage, run, plan["cases"])
    if not historical and "resume_prefix" in scope:
        from .task_progress import candidate, prior_segment
        binding = dict(task_id=request["midscene_consent"]["task_id"],
                       candidate=candidate(suite, suite.skill_path(child)))
        prior = prior_segment(dict(project=str(project), stage=stage, scope=scope, task_binding=binding), preflight=True)
        checked_prefix(scope, prior, binding["candidate"])
    if executor == "midscene" and ("poc" in scope or "midscene_consent" in request or
                                    any("permission" in s for case in plan["cases"] for s in case["steps"])):
        from .workflow import initial_consent
        initial_consent(suite, project, request, result, packets, plan["cases"], interactive=True)
        if result["consent"]["stopped_before"]:
            return dict(result, reason="E_MIDSCENE_CONSENT")
    attempt = result.get("consent", {}).get("attempt")
    if "resume_create" in scope:
        require(result["consent"].get("allowed") is True, "RESUME_BINDING")
        verified_resume(scope, run, claim, attempt, result["consent"])
        require(attempt["files"] == files, "RESUME_BINDING")
        if "snapshot" in attempt and not historical and "resume_prefix" not in scope:
            from .task_progress import prior_segment
            prior_segment(dict(project=str(project), stage=stage, scope=scope, attempt=attempt,
                               task_binding={"task_id": attempt["task_id"]}), preflight=True)
    if plan.get("serial_batch") and not historical:
        from .task_progress import check_unspent, task_identity
        check_unspent(project, task_identity(dict(claim, scope=scope, attempt=attempt or {})), scope)
    approval = digest((attempt["dispatch_ref"] if attempt else scope["approval_ref"]).encode())
    reservation = trace.parent / ("interactive-" + approval + ".json")
    new = False
    if executor != "chrome" or not reopening_chrome(
            layout, trace, reservation, claim, batch_ref=scope["approval_ref"]):
        if executor == "chrome":
            from .case_results import validate_chrome_checks
            validate_chrome_checks(plan)
            if continuation:
                require(take_claim(marker(project, scope["chrome_continuation"]), claim), "CHROME_CONTINUATION")
        trace.mkdir(parents=True, exist_ok=True)
        take_claim(reservation, claim)
        new = take_claim(trace / "explore-claim.json", claim)
    result["deliveries"]["plan"] = str(trace / "packet.json")
    output = layout.run_dir(stage, run)
    target = output / ("chrome-plan.json" if executor == "chrome" else "midscene-plan.json")
    observer = suite.root / "scripts/observer"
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
    if plan.get("serial_batch"):
        from .task_progress import bind
        marker_file = trace / "task-binding.json"
        validate_existing_path_containment(project, marker_file)
        if new:
            command["task_binding"] = bind(suite, command)
            publish(marker_file, command["task_binding"])
        elif marker_file.exists():
            command["task_binding"] = load_strict_json(marker_file)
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
    from .case_delivery import finish_case_delivery
    delivery = finish_case_delivery(observations, output, delivery)
    if "task_binding" in command:
        from .task_progress import effective_task
        view = effective_task(project, command, observations["task_progress"], steps)
        if view is not observations["task_progress"]:
            delivery["task_progress"] = view
    delivery.update(execution_method=method)
    result["deliveries"]["explore"] = delivery
    view = project_exploration(suite, delivery, observations)
    if view["summary"]["unknown_writes"]:
        return dict(result, reason="E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN")
    if delivery["status"] != "observed":
        return dict(result, reason="E_WORKFLOW_EXPLORATION_REVIEW")
    return dict(result, status="completed", reason="E_WORKFLOW_EXPLORATION_ONLY")
