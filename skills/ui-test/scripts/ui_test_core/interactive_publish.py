"""Reconcile the reserved interactive attempt before the shared stage publisher sees it."""
import runpy
import json
import re

from .interactive_flow import cancelled_source, require, resume_source, verified_resume
from .strict_json import loads_strict
from .workflow import digest
from .interactive_projection import (attribute_late, late_responses, link_cases, owner, project,
                                     reconcile_readback, same, text, within)
from .suite import selected_suite


def original(folder, name, hashes):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}", name), "REF")
    path = folder / name
    require(not path.is_symlink() and path.is_file() and path.resolve().parent == folder.resolve()
            and name.lower() not in hashes, "SOURCE")
    data = path.read_bytes()
    hashes[name.lower()] = digest(data)
    return loads_strict(data.decode("utf8"))


def reconcile(folder, plan, steps, stage, claim, scope):
    try:
        batch = _reconcile(folder, plan, steps, stage, claim, scope)
        # Earlier seals kept native notices pending unless both the picture
        # and transport proved success. Reproduce that version only when its
        # entire independently reconstructed projection matches the old seal.
        stamp = projection_stamp(folder, stage)
        if stage == "midscene" and stamp.is_file() and not stamp.is_symlink():
            saved = stamp.read_bytes()
            if saved != projection_digest(batch) and any(
                    (s.get("write") or {}).get("pending_readback") and s.get("reconciliation")
                    and any(r.get("source") == "midscene-receipt" for r in s.get("results", []))
                    for case in batch["cases"] for s in case["steps"]):
                prior = _reconcile(folder, plan, steps, stage, claim, scope, legacy_readback=True)
                if projection_digest(prior) == saved:
                    return prior
        return batch
    except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as exc:
        raise ValueError("E_INTERACTIVE_MATERIAL") from exc


def prior_readback(folder, reservation, prior, state, keys):
    """Rebuild the pending edit exclusively from the sealed original, never a caller snapshot."""
    from .artifact_layout import ProjectLayout
    from .path_planner import validate_existing_path_containment
    from .strict_json import load_strict_json

    scope = reservation["scope"]
    ref = scope["resume_prefix"][-1]
    root = folder.parent.parent
    run = scope["resume_create"]["run_id"]
    directory = ProjectLayout(root).run_dir("midscene", run)
    steps = prior["segments"][0]["steps"]
    records = {s["step_id"]: s["source_record"] for s in steps}

    def raw(pointer):
        path = directory / pointer["file"]
        validate_existing_path_containment(root, path)
        require(path.resolve().parent == directory and not path.is_symlink()
                and digest(path.read_bytes()) == pointer["sha256"], "RESUME_BINDING")
        return load_strict_json(path)

    from .visible_identity import track
    selections = state.setdefault("selection_records", {})
    for event in prior["writes"]:
        if event["state"] != "accepted":
            continue
        source = raw(records[event["step_id"]])
        obj = event["object"]
        readback = source["write"].get("pending_readback")
        if not readback:
            selections.pop(obj, None)
            continue
        closure = raw(records[readback["steps"][-1]])["reconciliation"]
        evidence = raw(closure["evidence_ref"])
        stable = closure["object_id"]
        require(text(stable) and evidence["object_id"] == stable and
                closure["id"] == event["id"] == evidence["id"], "RESUME_BINDING")
        target = next(r for r in [dict(scope["resume_create"], effect="create"), *scope["resume_prefix"]]
                      if r["write"] == event["id"])
        seed = track(selections.get(obj), source, target, stable, readback["title"], evidence["queries"])
        if seed:
            selections[obj] = seed
        else:
            selections.pop(obj, None)
    for obj, saved in selections.items():
        saved.update(sequence=0, scope=dict(keys, object_ref=state["subjects"][obj]))
        state.setdefault("readback_ids", {})[obj] = saved["id"]
    if not ref.get("pending"):
        return
    item = records[ref["step_id"]]
    row = raw(item)
    request = row["write"]["pending_readback"]
    ids = request["steps"]
    index = row["sequence"] - 1
    suffix = steps[index+1:]
    require(len(ids) > 1 and len(suffix) in (1, 2)
            and [step["step_id"] for step in suffix] == ids[:len(suffix)]
            and row["object_ref"] == ref["subject"] and row["write"]["id"] == ref["write"]
            and row["write"]["outcome"] == "unknown" and row["step_id"] == ref["step_id"], "RESUME_BINDING")
    saved = selections.get(ref["object"])
    stable = request["object_id"]
    require(saved and saved["id"] == stable, "RESUME_BINDING")
    record = saved["record"]
    target = {k: ref[k] for k in ("object", "effect", "rename") if k in ref}
    return dict(source=row, target=target, refs=[item] + [s["source_record"] for s in suffix[:-1]],
                record=record, object_id=stable)


def _reconcile(folder, plan, steps, stage, claim, scope, *, legacy_readback=False):
    hashes = {}
    read = lambda name: original(folder, name, hashes)
    reservation = read("interactive-reservation.json")
    start, end = read("interactive-start.json"), read("interactive-end.json")
    keys = dict(run_id=plan["run_id"], stage=stage, **claim)
    require(same(reservation["scope"], scope) and reservation["output"] == str(folder)
            and all(reservation.get(k) == v for k, v in keys.items()), "RESERVATION")
    binding = start["binding"]
    if stage == "midscene":
        require(text(binding["page_ref"]), "PAGE")
    if stage == "explore-chrome" or scope.get("credential_entry"):
        require(type(binding["pageId"]) is int and binding["pageId"] >= 0 and text(binding["targetId"]), "PAGE")
    keys["binding"] = binding
    require(same(start, dict(keys, started_at=end["started_at"]))
            and all(same(v, end[k]) for k, v in start.items())
            and end["start_sha256"] == hashes["interactive-start.json"], "START")
    lower, upper = start["started_at"], end["ended_at"]
    within(lower, lower, upper)
    within(lower, upper, upper)
    records, order, stop = end["records"], plan["order"], end["stop"]
    require(isinstance(records, list) and 0 < len(records) <= len(order)
            and (stop is None and len(records) == len(order) or text(stop) and re.fullmatch("E_[A-Z0-9_]+", stop)),
            "PREFIX")
    batch = dict(keys, started_at=lower, ended_at=upper, stop=stop, cases=[], timeline=[], source_files=hashes,
                 observation_version=1)
    cases = {}
    for spec in plan["cases"]:
        planned = [dict(step_id=s["step_id"], action=s["intent"], expected_result=s["expected_result"],
                        case_version=spec["case_version"]) for s in spec["steps"]]
        case = dict(owner(spec), run_id=plan["run_id"], steps=[], planned_steps=planned, dispatch_count=0)
        from .case_results import original_requirements
        case.update(original_requirements(spec))
        if "original_requirements" in case:
            for item, step in zip(planned, spec["steps"], strict=True):
                item.update({k:step[k] for k in ("operation", "result_checks", "case_binding", "case_plan_sha256",
                                                "observe_if_skipped", "negative_probe")
                             if k in step})
        for k in ("start_module", "topic"):
            if k in spec:
                case[k] = spec[k]
        batch["cases"].append(case)
        cases[spec["case_id"]] = case

    source = selected_suite().root / "scripts/observer" / "monitoring.py"
    resolve = runpy.run_path(str(source))["required_steps"]
    required = {s["step_id"]: s["no_error_basis"] for c in plan["cases"]
                for s in resolve(c) if "no_error_basis" in s}
    require(required == reservation["required_steps"], "REQUIRED")
    state = dict(files=hashes, sdk=0, tasks=set(), images=set(), writes=0, legacy_readback=legacy_readback)
    if "resume_cancelled" in scope:
        batch["resume_cancelled"] = cancelled_source(scope, plan["run_id"], steps)
    if "resume_create" in scope:
        source = resume_source(scope, plan["run_id"], stage, plan.get("serial_batch"))
        attempt = reservation.get("attempt")
        verified_resume(scope, plan["run_id"], claim, attempt, reservation["model_decision"])
        require(attempt["dispatch_ref"] == reservation["dispatch_ref"] and attempt["files"] == reservation["files"],
                "RESUME_BINDING")
        batch["resume_create"] = source
        state["native_resume"] = "task_binding" in reservation and "snapshot" in attempt
        state["subjects"] = {source["object"]: source["subject"]}
        if "resume_prefix" in scope:
            from .interactive_flow import checked_prefix
            from .task_progress import prior_segment
            prior = prior_segment(reservation, preflight=True)
            checked_prefix(scope, prior, reservation["task_binding"]["candidate"])
            batch["resume_prefix"] = scope["resume_prefix"]
            for row in scope["resume_prefix"]:
                if row["effect"] == "create":
                    state["subjects"][row["object"]] = row["subject"]
            pending = prior_readback(folder, reservation, prior, state, keys)
            if pending:
                from .interactive_projection import seed_pending
                seed_pending(state, pending, keys)
        if "resume_second" in scope:
            other = resume_source(scope, plan["run_id"], stage, plan.get("serial_batch"), "resume_second")
            batch["resume_second"] = other
            state["subjects"][other["object"]] = other["subject"]
    if "chrome_continuation" in scope:
        from .chrome_continuation import seed, replay
        seed(reservation, binding, batch, state)
    indexed = {}
    tail = None
    if "late_responses" in end:
        require(isinstance(end["late_responses"], list) and end["late_responses"], "LATE_RESPONSE")
        tail = dict(late_responses=end["late_responses"], ended_at=upper)
    for n, (key, ref) in enumerate(zip(order, records), 1):
        filename = f"interactive-{n:02}.json"
        row = read(filename)
        spec, step = steps[key]
        case = cases[spec["case_id"]]
        expected = dict(keys, **owner(spec), sequence=n, step_id=key)
        require(ref == dict(file=filename, sha256=hashes[filename])
                and all(same(row[k], v) for k, v in expected.items())
                and (row["stop"] == (stop if n == len(records) else None)
                     or n == len(records) and tail and not row["stop"] and stop == "E_INTERACTIVE_LATE_RESPONSE"), "STEP")
        begin = within(lower, row["started_at"], upper)
        lower = within(begin, row["ended_at"], upper)
        require(text(row["object_ref"]) and text(row["actual_result"]), "OBSERVATION")
        item = project(folder, row, spec, step, scope, required.get(key), state, read)
        if "receipt_conflict" in row.get("native_readback", {}):
            from .native_results import verify_receipt_conflict
            reading = row["native_readback"]["receipt_conflict"]
            verify_receipt_conflict(case, item, step, reading, folder.parent.parent)
            item["decision_reason"] += " · " + item["results"][0]["reason"]
        if n == len(records) and "actor_cleanup" in end:
            cleanup = end["actor_cleanup"]
            require(stage == "midscene" and row["stop"] and cleanup in (
                "E_MIDSCENE_BUSY", "E_MIDSCENE_CLOSE", "E_MIDSCENE_CLOSE_TIMEOUT"), "CLEANUP")
            item["decision_reason"] += " · 中断时执行器清理未确认 " + cleanup
            for r in item.get("results", []):
                if r["status"] in ("not-run", "unreadable") and text(r.get("reason")):
                    item["decision_reason"] += f' · {r["result_id"]} {r["reason"]}'
        item["source_record"] = ref
        if tail and n == len(records):
            blocked = late_responses(row, state, tail=tail)
            require(stop == (row["stop"] or ("E_INTERACTIVE_LATE_RESPONSE" if blocked else None)), "LATE_RESPONSE")
        if "chrome_continuation" in scope:
            replay(folder.parent.parent, state, row, scope, step)
        reconcile_readback(row, step, item, scope, state, read)
        indexed[key] = item
        case.update(browser_binding=binding, case_version=spec["case_version"])
        case["steps"].append(item)
        case["dispatch_count"] += item["dispatch_count"]
        batch["timeline"].append(dict(owner(spec), step_id=key, sequence=n, started_at=begin, ended_at=lower))
    require(all(file.name.lower() in hashes for file in folder.iterdir()
                if re.fullmatch(r"interactive-(?:(?:write|result|readback)-)?\d+\.json", file.name, re.I)), "UNTRACKED")
    require("readback" not in state or stop, "READBACK")
    # The last authorized read may complete a first-return comparison. Never amend the sealed rows.
    for order in state.get("clock_orders", []):
        from .display_order import project_order
        project_order(*order)
    attribute_late(indexed, steps, plan["run_id"], tail=tail)
    if "linked_call" in plan:
        link_cases(batch, plan, indexed)
    for case in batch["cases"]:
        rows, planned = case["steps"], case["planned_steps"]
        next_id = planned[len(rows)]["step_id"] if len(rows) < len(planned) else None
        progress = "not_started" if not rows else "interrupted" if next_id or rows[-1]["stop"] else "complete"
        passed = progress == "complete" and all(
            s["status"] == "passed" and s["monitoring"].get("verdict") != "insufficient"
            and all(f["status"] == "note" for f in s["findings"]) for s in rows)
        case.update(stopped_before=next_id, attempt_progress=progress, progress=progress, final_passed=passed,
                    status="not-executed" if not rows else "observed" if passed else "blocked",
                    reason=None if passed else stop or "本次独立核验未通过")
    batch["summary"] = dict(total=len(cases), completed=sum(c["progress"] == "complete" for c in cases.values()),
                            passed=sum(c["final_passed"] for c in cases.values()))
    if "task_binding" in reservation:
        from .task_progress import progress
        batch["task_progress"] = progress(selected_suite(), folder, reservation, plan, batch)
    return batch


def projection_stamp(folder, stage):
    return folder / (".midscene-projection.sha256" if stage == "midscene" else ".chrome-projection.sha256")


def projection_digest(batch):
    return digest(json.dumps(batch, sort_keys=True).encode()).encode()


def seal(folder, batch, *, create):
    stamp = projection_stamp(folder, batch["stage"])
    expected = projection_digest(batch)
    if create and not stamp.exists():
        with stamp.open("xb") as file:
            file.write(expected)
    require(not stamp.is_symlink() and stamp.read_bytes() == expected, "PROJECTION")
    if not create or (folder / "observations.json").exists():
        require(same(original(folder, "observations.json", {}), batch), "SEALED")


def finish(suite, project, output, plan, steps, stage, claim, scope):
    # The publisher can start in a new process long after the last browser action.
    # Only the original candidate may issue the first assessment for a bound run.
    from .task_progress import bind
    reservation = original(output, "interactive-reservation.json", {})
    # Registration can fail after both originals have been saved. In that
    # case require the same read-only verification as a registered reopening.
    retry = (output / "observations.json").is_file() and projection_stamp(output, stage).is_file()

    def verify_candidate():
        if not retry and "task_binding" in reservation:
            require(same(bind(suite, reservation), reservation["task_binding"]), "TASK_CANDIDATE")

    verify_candidate()
    batch = reconcile(output, plan, steps, stage, claim, scope)
    reporter = suite.load_package("execution-report")
    require(not reporter.scan_sensitive(batch), "SENSITIVE")
    verify_candidate()
    seal(output, batch, create=not retry)
    return reporter.deliver_observations(suite, batch, output, archived=retry or (output / "observations.json").is_file())


def verify_sealed(output, plan, steps, stage, claim, scope):
    batch = reconcile(output, plan, steps, stage, claim, scope)
    seal(output, batch, create=False)
