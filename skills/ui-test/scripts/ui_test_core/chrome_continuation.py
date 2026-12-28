"""Reopen a sealed, reconciled Chrome creation before reserving its untouched tail."""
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
    return project / "临时" / "workflow" / ("chrome-continuation-" + ref["request_sha256"] + ".json")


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
    check(isinstance(ref, dict) and set(ref) == {"run_id", "step_id", *keys}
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
    check("chrome_continuation" not in original and same(original, h["scope"])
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
    steps = authorized(old, packets, original, "chrome", run, historical=True)
    create, *tail = original["writes"]
    targets = original["write_targets"]
    obj = targets[create]["object"]
    expected_scope = dict(original)
    rule = original.get("limited_read")
    if isinstance(rule, dict) and rule.get("phase") in ("p1-before", "p1-after"):
        # Every run has its own approval document. The permission itself stays identical.
        current_rule = scope.get("limited_read")
        check(isinstance(current_rule, dict) and present(current_rule.get("authority_file")))
        expected_scope["limited_read"] = dict(rule, authority_file=current_rule["authority_file"])
    check(scope["approval_ref"] != original["approval_ref"]
          and [targets[k]["effect"] for k in original["writes"]] in (["create", "edit"], ["create", "edit", "delete"])
          and all(t["object"] == obj for t in targets.values())
          and same(scope, dict(expected_scope, chrome_continuation=ref, approval_ref=scope["approval_ref"],
                               writes=tail, write_targets={k: targets[k] for k in tail})))
    step = steps[ref["step_id"]][1]
    check(step["actions"][-1]["write"] == create)
    permission = step["permission"]
    check(permission["account"] == original["account_ref"] and permission["entry"] == original["target_ref"])
    for _, item in steps.values():
        if any(a.get("write") for a in item["actions"]):
            check(item.get("readonly_steps") and all(item["permission"].get(k) == permission.get(k) for k in
                      ("account", "environment", "entry", "object", "project", "recipients")))
    compare_plan(old, packets, plan, current, step)
    delivery, obs = load_exploration(layout, run, stage)
    check(delivery["observations_sha256"] == ref["observations_sha256"] and obs["stop"])
    for key in ("observations", "report", "stage", "evidence"):
        validate_existing_path_containment(project, Path(delivery[key]))
    verify_sealed(folder, old, steps, stage, previous, original)
    write, = [s for case in obs["cases"] for s in case["steps"] if s.get("write")]
    proof = write["reconciliation"]
    check(write["step_id"] == step["step_id"] and write["write_state"] == "accepted"
          and write["write"]["outcome"] == "unknown" and proof["basis"] == "durable_readback"
          and proof["steps"] == step["readonly_steps"] and proof["id"] == create)
    row = read(folder / write["source_record"]["file"], write["source_record"]["sha256"])
    subject = row["object_ref"]
    effect = read(intent_file(project, scope, subject, "create"))
    check(effect["step_id"] == step["step_id"] and effect["run_id"] == run and effect["id"] == create
          and effect["action_id"] == row["write"]["action_id"])
    for name in tail:
        path = intent_file(project, scope, subject, targets[name]["effect"])
        validate_existing_path_containment(project, path)
        if path.exists():
            check(existing and read(path)["run_id"] == plan["run_id"] and read(path)["id"] == name)
    # A missing temporary claim does not free an existing continuation.
    if not existing:
        for other in layout.stage_folders(stage):
            reservation = other / "interactive-reservation.json"
            validate_existing_path_containment(project, reservation)
            if reservation.is_file():
                spent = read(reservation)["scope"].get("chrome_continuation")
                check(spent is None or spent["request_sha256"] != ref["request_sha256"])
    pin = marker(project, ref)
    validate_existing_path_containment(project, pin)
    check((existing and read(pin) == claim) or (not existing and not pin.exists()))
    entry = row["actions"][-1]
    guards = [a for a in row["effect_checks"] if a["action"] == entry["id"]]
    before, after = guards
    account = before["fields"]["account"]["actual"]
    identity = after["fields"]["identity"]["actual"]
    guard_fields(row, step, before, "before", original["writes"],
                 dict(object=subject, account=account, state=step["effect_guard"]["state"]),
                 row["signals"]["started_at"], read(folder / "interactive-write-01.json")["at"])
    guard_fields(row, step, after, "after", scope["writes"], dict(object=subject, identity=identity),
                 entry["evidence"]["ended_at"], row["signals"]["ended_at"])
    receipt = proof["evidence_ref"]
    facts = read(folder / receipt["file"], receipt["sha256"])
    from .visible_identity import track
    tracked = track(None, row, targets[create], proof["object_id"], subject, facts["queries"])
    check(tracked and tracked["record"]["published"] == " ".join(identity.split()))
    return dict(object=obj, account=account, identity=identity, subject=subject, scope=permission,
                object_id=proof["object_id"], record=tracked["record"], write=create)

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
    batch["chrome_continuation"] = h["scope"]["chrome_continuation"]


def replay(project, state, row, scope, step):
    from .interactive_projection import within
    prior = state["continuation"]
    checks = state["continuation_checks"]
    obj = prior["object"]
    proof = row.get("continuation_check")
    if proof is not None:
        selected = state["selection_records"][obj]
        check(not row["write"] and any(a["dispatched"] for a in row["actions"])
              and row["object_ref"] == prior["subject"] and proof["object_id"] == prior["object_id"]
              and len(checks) < 3 and proof["kind"] == ("list", "form", "list")[len(checks)]
              and (len(checks) == 2) == (selected["sequence"] > 0))
        lower = within(row["signals"]["started_at"], proof["at"], row["signals"]["ended_at"])
        expected = {"object": selected["record"]["title"], "account": prior["account"]}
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
    check(checks == (["list", "form"] if effect == "edit" else ["list", "form", "list"]))
    path = intent_file(project, scope, prior["subject"], effect)
    validate_existing_path_containment(project, path)
    saved = load_strict_json(path)
    check(saved["id"] == write["id"] and saved["run_id"] == row["run_id"]
          and saved["step_id"] == step["step_id"] and saved["action_id"] == write["action_id"])
    check(write["outcome"] == "unknown" and
          (row["stop"] or write["pending_readback"]["object_id"] == prior["object_id"]))
    target = scope["write_targets"][scope["writes"][0]]
    title = prior["subject"]
    if "rename" in target:
        title = title.replace(target["rename"]["from"], target["rename"]["to"])
    expected = dict(object=title, account=prior["account"], state=step["effect_guard"]["state"])
    if effect == "delete":
        expected["identity"] = prior["identity"]
    guard, = [p for p in row["effect_checks"] if p["action"] == write["action_id"]]
    guard_fields(row, step, guard, "before", scope["writes"][state["writes"]-1:], expected,
                 row["signals"]["started_at"], saved["at"])
