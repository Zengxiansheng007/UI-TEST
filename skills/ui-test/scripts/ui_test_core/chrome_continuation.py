"""Reopen a sealed Chrome creation or edit before reserving its untouched tail."""
import json
from pathlib import Path
import re

from .interactive_flow import authorized, present, read_approval, require
from .interactive_projection import same, guard_fields
from .path_planner import validate_existing_path_containment
from .strict_json import load_strict_json
from .workflow import digest, load_exploration, path_in, verify_files


def check(value):
    require(value, "CHROME_CONTINUATION")


def intent_file(project, scope, subject, effect):
    key = json.dumps([scope["environment"], subject, effect], ensure_ascii=False, separators=(",", ":"))
    return project / "临时" / "workflow" / ("interactive-effect-" + digest(key.encode()) + ".json")


def marker(project, ref):
    return project / "临时" / "workflow" / ("chrome-continuation-" + ref.get("retry_after", ref)["request_sha256"] + ".json")


def _bind_legacy_queries(previous, case):
    """Derive the only allowed metadata addition from the immutable action list."""
    original = previous.get("original_case") or {}
    if original.get("version") != "1.3":
        return
    for index, (prior, actual) in enumerate(zip(previous["steps"], case["steps"], strict=True)):
        source = original["steps"][index]
        if (prior.get("operation") != "query" or "query_ids" in prior or "query_ids" not in actual
                or any(k in source for k in ("query_ids", "arrival_ids", "post_query_ids", "actions"))):
            continue
        actions = prior["actions"]
        # Older multi-action queries label each search explicitly. For an old
        # navigation or input group only the final required action closes it.
        check(actions and not any(a.get("write") for a in actions))
        names = [a["id"] for a in actions]
        triggers = [name for name in names if name.endswith(".query")] or [names[-1]]
        arrivals = [name for name in names if name not in triggers]
        tail = names[names.index(triggers[-1])+1:]
        original["steps"][index] = dict(source, actions=actions, query_ids=triggers, arrival_ids=arrivals,
                                        **({"post_query_ids": tail} if tail else {}))
        previous["steps"][index] = dict(prior, query_ids=triggers)


def compare_plan(old, packets, plan, current, step):
    """Allow a read-only prefix and every remaining step after the creation proof."""
    keys = old["order"]
    index = keys.index(step["step_id"])
    tail = keys[index + 1 + len(step["readonly_steps"]):]
    order = plan["order"]
    check(tail and order[-len(tail):] == tail)
    prefix = order[:-len(tail)]
    check(prefix == keys[:len(prefix)] and len(prefix) <= index)
    wanted = set(order)
    check(same(plan, dict(old, run_id=plan["run_id"], approval_ref=plan["approval_ref"],
                          order=order, cases=plan["cases"])))
    def trim(item):
        return dict(item, steps=[s for s in item["steps"] if s["step_id"] in wanted])
    pairs = [(trim(c), trim(p)) for c, p in zip(old["cases"], packets, strict=True)]
    pairs = [(c, p) for c, p in pairs if c["steps"]]
    check(len(plan["cases"]) == len(current) == len(pairs))
    for (previous, packet), case, actual in zip(pairs, plan["cases"], current):
        if "original_case" in previous:
            previous["original_case"] = trim(previous["original_case"])
        _bind_legacy_queries(previous, case)
        check(same(case, dict(previous, attempt_ref=case["attempt_ref"])))
        expected = dict(packet["run"], run_id=plan["run_id"])
        if "started_at" in expected:
            expected["started_at"] = actual["run"]["started_at"]
        check(same(actual, dict(packet, run=expected)))


def _undispatched_tail(end, prior, first, rows):
    """Only login, passive reading and the original notice-list navigation may precede this stop."""
    order = prior["order"]
    boundary = order.index(first)
    check(end["stop"] and rows and len(rows) <= boundary + 1)
    steps = {s["step_id"]: s for case in prior["cases"] for s in case["steps"]}
    for index, row in enumerate(rows):
        key = order[index]
        check(row["step_id"] == key and not row.get("write") and not row.get("reconciliation"))
        step = steps[key]
        if index == boundary:
            if not row["actions"]:
                continue  # The host stopped before the first action was prepared.
            action, = row["actions"]
            check(action["id"] == step["actions"][0]["id"] and action["dispatched"] is False
                  and action["disposition"] == "not-dispatched" and not action.get("evidence"))
            continue
        actions = step["actions"]
        check(not any(a.get("write") for a in actions))
        if step["operation"] == "login":
            continue
        if step["operation"] == "read":
            check(not actions)
            continue
        check(step["operation"] == "query" and tuple(a["id"].split(".")[-1] for a in actions)
              == ("ops", "messages", "notices") and all(a["kind"] == "click" for a in actions)
              and step["query_ids"] == [actions[-1]["id"]])
    check(rows[-1]["stop"] == end["stop"])


def _remaining_reads(previous, scope, rows):
    """Cap each segment at its sealed predecessor's unused grant, also on retry."""
    rule = previous.get("limited_read")
    if not isinstance(rule, dict) or rule.get("phase") not in ("p1-before", "p1-after"):
        return
    current = scope["limited_read"]
    limit = current["limit"]
    check(type(limit) is int and type(rule["limit"]) is int and rule["limit"] < 2**53
          and present(current["authority_file"]) and current["authority_file"] != rule["authority_file"]
          and same(current, dict(rule, authority_file=current["authority_file"], limit=limit)))
    # Reprojection verifies each event's actor, ordinal, decision, and outcome.
    # An attempted read has spent its allowance even when it got no result.
    spent = sum(event["outcome"] != "denied" for row in rows for event in row.get("limited_reads", []))
    check(0 < limit <= rule["limit"] - spent)


def _prior_stop(layout, project, read, scope, plan, keys, first):
    from .task_progress import _verified_run
    ref = dict(scope["chrome_continuation"])
    retry = ref.pop("retry_after")
    check(isinstance(retry, dict) and set(retry) == {"run_id", *keys}
          and all(re.fullmatch("[0-9a-f]{64}", retry[k]) for k in keys)
          and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,127}", retry["run_id"])
          and retry["run_id"] not in (ref["run_id"], plan["run_id"]))
    stage, run = "explore-chrome", retry["run_id"]
    folder = layout.run_dir(stage, run)
    previous = read(folder / "interactive-reservation.json")
    check(same(previous["scope"]["chrome_continuation"], ref)
          and previous["scope"]["approval_ref"] != scope["approval_ref"]
          and all(previous[k] == retry[k] for k in keys[:2]))
    prior = read(folder / "chrome-plan.json", retry["plan_sha256"])
    check(prior["order"] == plan["order"] and not any(folder.glob("interactive-write-*.json"))
          and not any(folder.glob("interactive-result-*.json")))
    end = read(folder / "interactive-end.json")
    rows = [read(folder / rec["file"], rec["sha256"]) for rec in end["records"]]
    _undispatched_tail(end, prior, first, rows)
    check(read(folder / "observations.json", retry["observations_sha256"])["stop"] == end["stop"])
    # The original reservation must remain independently replayable, including
    # all raw evidence, dispatch claims, the registered delivery and its seal.
    _verified_run(project, stage, run)
    _remaining_reads(previous["scope"], scope, rows)
    return folder


def _successor(layout, project, read, ref, plan, claim, owner):
    # Replaying a stopped predecessor after a successor's effect. This never
    # authorizes a new reservation. The predecessor still has its original pin.
    check(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,127}", owner))
    prior = layout.run_dir("explore-chrome", plan["run_id"])
    successor = read(layout.run_dir("explore-chrome", owner) / "interactive-reservation.json")
    link = dict(successor["scope"]["chrome_continuation"])
    expected = dict(claim, run_id=plan["run_id"],
                    observations_sha256=digest((prior / "observations.json").read_bytes()))
    if "retry_after" not in link:
        # A later, separately pinned edit lookup can own the deletion. This
        # check is only for replaying its predecessor, never for new dispatch.
        check(successor["run_id"] == owner and link.pop("step_id") in plan["order"]
              and same(link, expected) and read(marker(project, expected)) ==
              {k: successor[k] for k in ("request_sha256", "plan_sha256")})
        return True
    check("retry_after" not in ref and successor["run_id"] == owner
          and same(link.pop("retry_after"), expected) and same(link, ref)
          and read(marker(project, dict(ref, retry_after=expected))) ==
          {k: successor[k] for k in ("request_sha256", "plan_sha256")})
    return True


def verify(project, scope, plan, current, claim, *, existing=False):
    try:
        return _verify(project, scope, plan, current, claim, existing)
    except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError) as exc:
        raise ValueError("E_INTERACTIVE_CHROME_CONTINUATION") from exc


def _verify(project, scope, plan, current, claim, existing):
    from .artifact_layout import ProjectLayout
    from .interactive_publish import verify_sealed
    ref = scope["chrome_continuation"]
    keys = ("request_sha256", "plan_sha256", "observations_sha256")
    check(isinstance(ref, dict) and set(ref) - {"retry_after"} == {"run_id", "step_id", *keys}
          and all(re.fullmatch("[0-9a-f]{64}", ref[k]) for k in keys)
          and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,127}", ref["run_id"])
          and plan["run_id"] != ref["run_id"] and scope.get("poc")
          and plan["executor"] == "chrome" and plan.get("serial_batch") is True)
    layout = ProjectLayout(project)
    stage, run = "explore-chrome", ref["run_id"]
    folder = layout.run_dir(stage, run)
    trace = project / "临时" / "workflow"
    def read(path, sha=None):
        validate_existing_path_containment(project, path)
        check(path.is_relative_to(project) and path.resolve() == path and path.is_file()
              and (sha is None or digest(path.read_bytes()) == sha))
        return load_strict_json(path)

    h = read(folder / "interactive-reservation.json")
    if "task_binding" in h:
        check(same(h["task_binding"], read(trace / run / "task-binding.json")))
    previous = {k: ref[k] for k in keys[:2]}
    check(h["project"] == str(project) and h["stage"] == stage and h["run_id"] == run
          and h["output"] == str(folder) and h["plan"] == str(folder / "chrome-plan.json")
          and all(h[k] == v for k, v in previous.items()))
    old = read(folder / "chrome-plan.json", ref["plan_sha256"])
    request = read(Path(h["request"]), ref["request_sha256"])
    original, exp = request["scope"], request["explore"]
    check(same(original, h["scope"])
          and request["project"] == str(project) and request["suite"] == h["suite"]
          and exp["run_id"] == run and exp["executor"] == "chrome" and exp["mode"] == "interactive"
          and request["plan"]["kind"] == "packets" and same(exp["files"], h["files"])
          and exp["files"][exp["steps"]] == ref["plan_sha256"]
          and str(path_in(project, exp["runner"])) == h["runner"])
    for name in h["files"]:
        validate_existing_path_containment(project, project / name)
    verify_files(project, h["files"], [exp["runner"], exp["steps"], request["plan"]["file"]])
    packets = read(trace / run / "packet.json")
    approval = digest(original["approval_ref"].encode())
    check(same(packets, read(path_in(project, request["plan"]["file"])))
          and read(trace / run / "explore-claim.json") == previous
          and read(trace / ("interactive-" + approval + ".json")) == previous)
    # An edit may be in the initial run or in the sealed continuation of
    # a creation. Do not follow arbitrary, possibly cyclic, reservation links.
    prior = None
    if "chrome_continuation" in original:
        root = original["chrome_continuation"]["run_id"]
        check(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,127}", root)
              and root not in (run, plan["run_id"])
              and "chrome_continuation" not in read(layout.run_dir(stage, root) / "interactive-reservation.json")["scope"])
        prior = runtime(h)
        check(not prior.get("edited"))
        ancestor = read(layout.run_dir(stage, root) / "interactive-reservation.json")
        check(ancestor["task_binding"]["task_id"] == h["task_binding"]["task_id"])
        from .task_progress import _effect_path
        create_lock = read(_effect_path(project, h["task_binding"]["task_id"], prior["object"], "create"))
        check(same(create_lock, read(intent_file(project, original, prior["subject"], "create"))))
    steps = authorized(old, packets, original, "chrome", run, continuation=prior, historical=True)
    step = steps[ref["step_id"]][1]
    last = step["actions"][-1]["write"]
    names = original["writes"]
    consumed = names[:names.index(last)+1]
    tail = names[len(consumed):]
    create = names[0]
    targets = original["write_targets"]
    obj = targets[create]["object"]
    effects = [targets[k]["effect"] for k in names]
    edited = targets[last]["effect"] == "edit"
    check(effects in ([["edit", "delete"]] if prior else [["create", "edit"], ["create", "edit", "delete"]])
          and tail and (not edited or "retry_after" not in ref and effects[-1] == "delete"))
    expected_scope = dict(original)
    if edited:
        from .task_progress import task_identity
        binding = h["task_binding"]
        check(task_identity(h) == binding["task_id"])
        if prior:
            del expected_scope["chrome_continuation"]
            expected_scope["task_id"] = binding["task_id"]
    rule = original.get("limited_read")
    if isinstance(rule, dict) and rule.get("phase") in ("p1-before", "p1-after"):
        # Check the new snapshot against the original grant and sealed usage below.
        expected_scope["limited_read"] = scope["limited_read"]
    check(scope["approval_ref"] != original["approval_ref"]
          and all(t["object"] == obj for t in targets.values())
          and same(scope, dict(expected_scope, chrome_continuation=ref, approval_ref=scope["approval_ref"],
                               writes=tail, write_targets={k: targets[k] for k in tail})))
    permission = step["permission"]
    check(permission["account"] == original["account_ref"] and permission["entry"] == original["target_ref"])
    for _, item in steps.values():
        if any(a.get("write") for a in item["actions"]):
            check(item.get("readonly_steps") and all(item["permission"].get(k) == permission.get(k) for k in
                      ("account", "environment", "entry", "object", "project", "recipients")))
    delivery, obs = load_exploration(layout, run, stage)
    check(delivery["observations_sha256"] == ref["observations_sha256"] and obs["stop"])
    for key in ("observations", "report", "stage", "evidence"):
        validate_existing_path_containment(project, Path(delivery[key]))
    verify_sealed(folder, old, steps, stage, previous, original)
    items = sorted((s for c in obs["cases"] for s in c["steps"]), key=lambda s: s["sequence"])
    _remaining_reads(original, scope, items)
    writes = [item for item in items if item.get("write")]
    check([w["write"]["id"] for w in writes] == consumed and writes[-1]["step_id"] == step["step_id"])
    if edited:
        check(obs["task_progress"]["task_id"] == binding["task_id"]
              and obs["task_progress"]["candidate"] == binding["candidate"])
    for index, item in enumerate(writes):
        sid = item["step_id"]
        action = steps[sid][1]
        raw = item["source_record"]
        row = read(folder / raw["file"], raw["sha256"])
        subject = row["object_ref"]
        name = consumed[index]
        effect = targets[name]["effect"]
        claim_file = read(intent_file(project, scope, subject, effect))
        check(claim_file["step_id"] == sid and claim_file["run_id"] == run and claim_file["id"] == name
              and claim_file["action_id"] == row["write"]["action_id"])
        if edited:
            from .task_progress import _effect_path
            check(same(read(_effect_path(project, binding["task_id"], obj, effect)), claim_file))
            check(row["actions"][-1]["evidence"]["actor"] == "chrome-devtools-mcp")
        if effect == "create":
            prior = _created(read, folder, row, item, action, original, targets[name])
        else:
            prior = _edited(read, folder, prior, row, item, action, targets[name], items)
    cut = dict(step, readonly_steps=step["readonly_steps"][:1]) if prior.get("pending") else step
    compare_plan(old, packets, plan, current, cut)
    if edited:
        # A prefix can re-establish login and reach the list, never replay a
        # prior query, form edit, first-return comparison or other action.
        boundary = old["order"].index(step["step_id"]) + 1 + len(cut["readonly_steps"])
        first = old["order"][boundary]
        for key in plan["order"][:plan["order"].index(first)]:
            prefix = steps[key][1]
            check(_navigation(prefix) and key not in step["readonly_steps"])
    for name in tail:
        path = intent_file(project, scope, subject, targets[name]["effect"])
        validate_existing_path_containment(project, path)
        if path.exists():
            owner = read(path)
            check(existing and owner["id"] == name and (owner["run_id"] == plan["run_id"] or
                  _successor(layout, project, read, ref, plan, claim, owner["run_id"])))
    retry = None
    if "retry_after" in ref:
        retry = _prior_stop(layout, project, read, scope, plan, keys,
                            old["order"][old["order"].index(step["step_id"]) + 1 + len(step["readonly_steps"])])
    # A missing temporary claim does not free an existing continuation.
    if not existing:
        for other in layout.stage_folders(stage):
            reservation = other / "interactive-reservation.json"
            validate_existing_path_containment(project, reservation)
            if reservation.is_file():
                spent = read(reservation)["scope"].get("chrome_continuation")
                check(spent is None or spent["request_sha256"] != ref["request_sha256"] or other == retry)
    pin = marker(project, ref)
    validate_existing_path_containment(project, pin)
    check((existing and read(pin) == claim) or (not existing and not pin.exists()))
    return prior


def _navigation(step):
    actions = step["actions"]
    return (not any(a.get("write") for a in actions) and (
        step.get("operation") == "login" or step.get("operation") == "read" and not actions
        or step.get("operation") == "query" and tuple(a["id"].split(".")[-1] for a in actions)
        == ("ops", "messages", "notices") and all(a["kind"] == "click" for a in actions)
        and step["query_ids"] == [actions[-1]["id"]]))


def _created(read, folder, row, write, step, original, target):
    from .visible_identity import track
    check(write["write_state"] == "accepted" and write["write"]["outcome"] == "unknown")
    proof = write["reconciliation"]
    create, *remaining = original["writes"]
    check(proof["basis"] == "durable_readback" and proof["steps"] == step["readonly_steps"] and proof["id"] == create)
    subject, permission = row["object_ref"], step["permission"]
    entry = row["actions"][-1]
    guards = [a for a in row["effect_checks"] if a["action"] == entry["id"]]
    before, after = guards
    account = before["fields"]["account"]["actual"]
    identity = after["fields"]["identity"]["actual"]
    guard_fields(row, step, before, "before", original["writes"],
                 dict(object=subject, account=account, state=step["effect_guard"]["state"]),
                 row["signals"]["started_at"], read(folder / "interactive-write-01.json")["at"])
    guard_fields(row, step, after, "after", remaining, dict(object=subject, identity=identity),
                 entry["evidence"]["ended_at"], row["signals"]["ended_at"])
    receipt = proof["evidence_ref"]
    facts = read(folder / receipt["file"], receipt["sha256"])
    tracked = track(None, row, target, proof["object_id"], subject, facts["queries"])
    check(tracked and tracked["record"]["published"] == " ".join(identity.split()))
    return dict(object=target["object"], account=account, identity=identity, subject=subject, scope=permission,
                object_id=proof["object_id"], record=tracked["record"], write=create)


def _edited(read, folder, previous, row, item, step, target, items):
    """Carry the actual write, never an adapter-assigned success or a new edit."""
    write = row["write"]
    request = write["pending_readback"]
    subject = previous["subject"]
    stable = previous["object_id"]
    check(not row["stop"] and previous["object"] == target["object"] and subject == row["object_ref"]
          and write["outcome"] == "unknown" and request["object_id"] == stable
          and all(previous["scope"].get(k) == step["permission"].get(k)
                  for k in ("account", "environment", "entry", "object", "project", "recipients")))
    title = subject
    if "rename" in target:
        change = target["rename"]
        check(subject.count(change["from"]) == 1)
        title = subject.replace(change["from"], change["to"])
    check(title == request["title"] and request["steps"] == step["readonly_steps"])
    after = items[row["sequence"]:]
    refs = [item["source_record"]]
    settled = item["write_state"] == "accepted"
    count = len(request["steps"]) if settled else 1
    if len(after) > count:
        last, = after[count:]
        raw = read(folder / last["source_record"]["file"], last["source_record"]["sha256"])
        check(raw["stop"] and not raw["write"] and not raw.get("reconciliation")
              and (not raw["actions"] or len(raw["actions"]) == 1
                   and raw["actions"][0]["dispatched"] is False
                   and raw["actions"][0]["disposition"] == "not-dispatched"
                   and not raw["actions"][0].get("evidence")))
    if settled:
        from .visible_identity import track
        proof = item["reconciliation"]
        check(proof["id"] == write["id"] and proof["object_id"] == stable and proof["basis"] == "durable_readback"
              and proof["steps"] == request["steps"])
        receipt = proof["evidence_ref"]
        facts = read(folder / receipt["file"], receipt["sha256"])
        context = {k: row[k] for k in ("run_id", "request_sha256", "plan_sha256", "binding", "stage", "object_ref")}
        seed = dict(id=stable, record=previous["record"], scope=context, sequence=0)
        latest = track(seed, row, target, stable, title, facts["queries"])
        check(latest)
        return dict(previous, edited=title, record=latest["record"])
    expected = request["expected"]
    ids = request["steps"][1:]
    check(item["write_state"] == "unknown" and "reconciliation" not in item and ids
          and expected["form_step"] in ids and expected["query_steps"] and expected["query_steps"][0] == ids[0]
          and all(key in ids for key in expected["query_steps"]))
    check(len(expected["query_steps"]) == 2 and expected["query_steps"][-1] == ids[-1]
          and expected["form_step"] not in expected["query_steps"] and title != subject)
    if after:
        first = after[0]
        check(first["step_id"] == request["steps"][0] and not first.get("write"))
        refs.append(first["source_record"])
    return dict(previous, edited=title, pending=dict(source=row, target=target, refs=refs,
                record=previous["record"], object_id=stable))


def runtime(h):
    """Called by the selected Node executor. Never accept runner-supplied facts."""
    from .artifact_layout import ProjectLayout
    project = Path(h["project"]).resolve()
    folder = ProjectLayout(project).run_dir("explore-chrome", h["run_id"])
    check(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,127}", h["run_id"])
          and same(h, load_strict_json(folder / "interactive-reservation.json")))
    req = Path(h["request"])
    validate_existing_path_containment(project, req)
    check(digest(req.read_bytes()) == h["request_sha256"] and h["stage"] == "explore-chrome")
    current = load_strict_json(req)
    exp = current["explore"]
    check(same(current["scope"], h["scope"]) and exp["run_id"] == h["run_id"]
          and exp["executor"] == "chrome" and exp["mode"] == "interactive"
          and exp["files"][exp["steps"]] == h["plan_sha256"])
    manifest = current["plan"]["file"]
    verify_files(project, exp["files"], [exp["steps"], manifest, exp["runner"]])
    packets = load_strict_json(path_in(project, manifest))
    plan = load_strict_json(path_in(project, exp["steps"]))
    check(digest((folder / "chrome-plan.json").read_bytes()) == h["plan_sha256"])
    claim = {k: h[k] for k in ("request_sha256", "plan_sha256")}
    trace = project / "临时" / "workflow"
    approval = digest(h["scope"]["approval_ref"].encode())
    for path in (trace / h["run_id"] / "explore-claim.json", trace / ("interactive-" + approval + ".json")):
        validate_existing_path_containment(project, path)
        check(load_strict_json(path) == claim)
    prior = verify(project, h["scope"], plan, packets, claim, existing=True)
    approval_doc = read_approval(project, h["scope"], exp["files"], h["plan_sha256"])
    authorized(plan, packets, h["scope"], "chrome", h["run_id"], continuation=prior, approval=approval_doc)
    return prior

def seed(h, binding, batch, state):
    prior = runtime(h)
    obj = prior["object"]
    context = {k: h[k] for k in ("stage", "run_id", "request_sha256", "plan_sha256")}
    context.update(binding=binding, object_ref=prior["subject"])
    # Sequence zero is a prerequisite, never a dispatched step in this run.
    record = dict(id=prior["object_id"], record=prior["record"], sequence=0, scope=context)
    state.update(continuation=prior, continuation_checks=[], subjects={obj: prior["subject"]},
                 readback_visible={obj: prior["identity"]}, readback_ids={obj: prior["object_id"]},
                 readback_accounts={obj: prior["account"]}, selection_records={obj: record})
    if prior.get("pending"):
        from .interactive_projection import seed_pending
        seed_pending(state, prior["pending"], {k: context[k] for k in context if k != "object_ref"})
    batch["chrome_continuation"] = h["scope"]["chrome_continuation"]


def replay(project, state, row, scope, step):
    from .interactive_projection import within
    prior = state["continuation"]
    checks = state["continuation_checks"]
    obj = prior["object"]
    proof = row.get("continuation_check")
    if prior.get("pending") and state.get("readback", {}).get("prior") and not row.get("stop"):
        expected = prior["pending"]["source"]["write"]["pending_readback"]["expected"]
        key = row["step_id"]
        kind = "list" if key == expected["query_steps"][0] else "form" if key == expected["form_step"] else None
        check(proof and proof["kind"] == kind if kind else proof is None)
    if proof is not None:
        selected = state["selection_records"][obj]
        settled = prior.get("edited") and not prior.get("pending")
        title = prior.get("edited", selected["record"]["title"])
        check(not row["write"] and any(a["dispatched"] for a in row["actions"])
              and row["object_ref"] == prior["subject"] and proof["object_id"] == prior["object_id"]
              and len(checks) < 3 and proof["kind"] == ("list", "form", "list")[len(checks)]
              and (not checks if settled else (len(checks) == 2) == (selected["sequence"] > 0)))
        lower = within(row["signals"]["started_at"], proof["at"], row["signals"]["ended_at"])
        expected = {"object": title, "account": prior["account"]}
        if proof["kind"] == "list":
            expected["identity"] = prior["identity"]
        else:
            action = row["actions"][-1]
            evidence = action["evidence"]
            check(action["dispatched"] and evidence["tool"] == "click" and
                  same(proof["entry"], dict(action=action["id"], uid=evidence["uid"],
                                            snapshot_ref=evidence["snapshot_ref"])))
        for key, value in expected.items():
            field = proof["fields"][key]
            check(field["actual"] == field["expected"] == value and field["actor"] == "playwright"
                  and field["id"] == key and field["kind"] in ("value", "text") and field["passed"] is True
                  and field["private"] is False and field["phase"] == "after" and present(field["source"]))
            within(lower, field["at"], row["signals"]["ended_at"])
        checks.append(proof["kind"])
    write = row["write"]
    if not write:
        return
    effect = scope["write_targets"][write["id"]]["effect"]
    check(checks == (["list"] if prior.get("edited") and not prior.get("pending") else
                     ["list", "form"] if effect == "edit" else ["list", "form", "list"]))
    path = intent_file(project, scope, prior["subject"], effect)
    validate_existing_path_containment(project, path)
    saved = load_strict_json(path)
    check(saved["id"] == write["id"] and saved["run_id"] == row["run_id"]
          and saved["step_id"] == step["step_id"] and saved["action_id"] == write["action_id"])
    check(write["outcome"] == "unknown" and
          (row["stop"] or write["pending_readback"]["object_id"] == prior["object_id"]))
    target = scope["write_targets"][scope["writes"][0]]
    title = prior.get("edited", prior["subject"])
    if "rename" in target:
        title = title.replace(target["rename"]["from"], target["rename"]["to"])
    expected = dict(object=title, account=prior["account"], state=step["effect_guard"]["state"])
    if effect == "delete":
        expected["identity"] = prior["identity"]
    guard, = [p for p in row["effect_checks"] if p["action"] == write["action_id"]]
    guard_fields(row, step, guard, "before", scope["writes"][state["writes"]-1:], expected,
                 row["signals"]["started_at"], saved["at"])
