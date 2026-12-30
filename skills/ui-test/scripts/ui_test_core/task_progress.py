"""W033. Reconcile serial attempts without promoting an imported verdict or authorizing dispatch."""
import json
import re
import subprocess
from pathlib import Path

from .artifact_layout import ProjectLayout
from .interactive_flow import authorized, require, present
from .interactive_projection import same
from .path_planner import validate_existing_path_containment
from .strict_json import load_strict_json
from .workflow import digest, load_exploration, owned


UNKNOWN_EFFECT = "写入效果未知，只读核实，停止依赖项"


def candidate(suite, child):
    """Fingerprint installed executable bytes, independently of case labels and approvals."""
    entries = []
    # four_results._attempt and its report helpers decide which steps count.
    for root in (suite.root, child, suite.skill_path("execution-report")):
        for file in (root / "scripts").rglob("*"):
            if file.suffix in {".py", ".cjs", ".js", ".mjs", ".json"} and file.is_file():
                entries.append([root.name + "/" + file.relative_to(root).as_posix(), digest(file.read_bytes())])
    return digest(json.dumps(sorted(entries), ensure_ascii=False, separators=(",", ":")).encode())


def task_identity(command):
    scope = command["scope"]
    task = command.get("attempt", {}).get("task_id")
    origin = scope.get("chrome_continuation", {}).get("request_sha256", command["request_sha256"])
    requested = scope.get("task_id", task or origin)
    require(present(requested) and (not task or task == requested), "TASK_IDENTITY")
    return requested


def bind(suite, command):
    return dict(task_id=task_identity(command), candidate=candidate(suite, Path(command["child_skill"])))


def prior_segment(h, *, preflight=False, original_format=False):
    """Read only the immediate predecessor. Its sealed projection owns earlier segments."""
    scope = h["scope"]
    key = next((k for k in ("chrome_continuation", "resume_second", "resume_cancelled", "resume_create")
                if k in scope), None)
    if not key:
        return None
    ref = scope[key]
    if key == "chrome_continuation" and not original_format:
        ref = ref.get("retry_after", ref)
    root = Path(h["project"])
    layout = ProjectLayout(root)
    stage = h["stage"]
    folder = layout.run_dir(stage, ref["run_id"])
    # An abbreviated historical record must never grant independent completion.
    if not preflight and not (folder / "stage.json").is_file() and stage == "midscene":
        return {}
    delivery, source = load_exploration(layout, ref["run_id"], stage)
    for name in ("observations", "stage", "report", "evidence"):
        validate_existing_path_containment(root, Path(delivery[name]))
    from .interactive_publish import seal
    seal(folder, source, create=False)
    if key == "chrome_continuation":
        require(delivery["observations_sha256"] == ref["observations_sha256"] and
                all(ref[k] == source[k] for k in ("request_sha256", "plan_sha256")), "TASK_SOURCE")
    previous = load_strict_json(folder / "interactive-reservation.json")
    require(previous["run_id"] == ref["run_id"] and previous["stage"] == stage and
            (key == "chrome_continuation" or previous["dispatch_ref"] == ref["dispatch_ref"])
            and previous["request_sha256"] == source["request_sha256"]
            and previous["plan_sha256"] == source["plan_sha256"] and source["stop"], "TASK_SOURCE")
    for name, sha in source["source_files"].items():
        path = folder / name
        validate_existing_path_containment(root, path)
        require(not Path(name).is_absolute() and ".." not in Path(name).parts
                and path.resolve().is_relative_to(folder) and not path.is_symlink()
                and digest(path.read_bytes()) == sha, "TASK_SOURCE")
    if stage == "midscene":
        from .interactive_publish import verify_sealed
        plan_file = folder / "midscene-plan.json"
        validate_existing_path_containment(root, plan_file)
        require(digest(plan_file.read_bytes()) == previous["plan_sha256"], "TASK_SOURCE")
        plan = load_strict_json(plan_file)
        packets_file = root / "临时" / "workflow" / ref["run_id"] / "packet.json"
        validate_existing_path_containment(root, packets_file)
        packets = load_strict_json(packets_file)
        source_scope = previous["scope"]
        require(previous["attempt"]["task_id"] == h["task_binding"]["task_id"]
                and source_scope.get("resume_second") is None and
                (key != "resume_create" or "resume_create" not in source_scope) and
                (key != "resume_cancelled" or "resume_cancelled" not in source_scope) and
                (key == "resume_create" or same(source_scope.get("resume_create"), scope["resume_create"])),
                "TASK_SOURCE")
        steps = authorized(plan, packets, source_scope, stage, ref["run_id"], historical=True)
        claim = {k: previous[k] for k in ("request_sha256", "plan_sha256")}
        verify_sealed(folder, plan, steps, stage, claim, source_scope)
    binding = previous.get("task_binding")
    if key == "chrome_continuation" and not original_format:
        predecessor = dict(scope[key])
        retry = predecessor.pop("retry_after", None)
        require(not retry or same(previous["scope"].get(key), predecessor), "TASK_SOURCE")
        if "task_binding" not in previous:
            # The Chrome continuation verifier has replayed the approved creation,
            # its durable readback and effect receipt. No candidate can be inferred.
            require(not retry and "task_progress" not in source and
                    task_identity(previous) == h["task_binding"]["task_id"], "TASK_IDENTITY")
            return historical_creation(root, folder, previous, source, ref)
    if not binding:
        if stage == "midscene" and "resume_prefix" not in scope and not original_format:
            require("task_binding" not in previous and "task_progress" not in source and
                    all(previous["scope"].get(k) == scope.get(k) for k in
                        ("account_ref", "target_ref", "environment", "case_version", "poc")), "TASK_IDENTITY")
            if key == "resume_create":
                return historical_creation(root, folder, previous, source, ref)
            # This stopped segment predates candidate markers. Reopen its own
            # verified predecessor; never borrow the caller's candidate or verdict.
            from .suite import selected_suite
            context = dict(previous, project=str(root), task_binding={"task_id": previous["attempt"]["task_id"]})
            prior = prior_segment(context, preflight=True)
            if key == "resume_cancelled":
                segment = current_segment(None, folder, previous, plan, source, historical=True)
                segment["historical"] = True
            else:
                segment = historical_creation(root, folder, previous, source, ref)["segments"][0]
                _fulfillment(selected_suite(), context, source, segment, prior)
            return dict(executor="midscene", required=prior["required"], limitations=prior["limitations"],
                        segments=prior["segments"] + [segment])
        return {}
    marker_file = root / "临时" / "workflow" / ref["run_id"] / "task-binding.json"
    validate_existing_path_containment(root, marker_file)
    require(same(load_strict_json(marker_file), binding), "TASK_IDENTITY")
    progress = source["task_progress"]
    require(all(binding[k] == progress[k] for k in ("task_id", "candidate")) and
            progress["task_id"] == h["task_binding"]["task_id"] and
            all(previous["scope"].get(k) == scope.get(k) for k in
                ("account_ref", "target_ref", "environment", "case_version", "poc")) and
            progress["segments"][-1]["run_id"] == ref["run_id"], "TASK_IDENTITY")
    if not original_format and (key in ("resume_cancelled", "resume_second") or
                                key == "chrome_continuation" and retry):
        return restore_lineage(dict(previous, project=str(root)), progress)
    return progress


def current_segment(suite, folder, h, plan, batch, *, historical=False):
    """Only called after the interactive publisher rechecked each original and receipt."""
    from .case_results import validate_case_results
    report = None if historical else owned(suite, "execution-report", "four_results")
    records, events = [], []
    scope = h["scope"]
    for i, case in enumerate(batch["cases"]):
        assessed, gaps = {}, []
        if not historical and "original_requirements" in case:
            validate_case_results(case, folder.parent.parent)
            attempt = report._attempt(case, batch, True, i, folder)
            gaps = attempt["evidence"]["gaps"]
            assessed = {s["step_id"]: s for s in attempt["steps"]}
        for step in case["steps"]:
            sid = step["step_id"]
            fact = assessed.get(sid, {})
            business = fact.get("business") or "undetermined"
            if step["phase"] == "preparation" and fact.get("disposition") == "executed":
                business = "passed"
            checks = [c for c in fact.get("checks", []) if c["kind"] == "business"]
            covered = (business in ("passed", "failed") and not fact.get("operation_gap")
                       and all(c["status"] in ("passed", "mismatch") for c in checks)
                       and not any(gap.startswith((sid + " · ", sid + " / "))
                                   for gap in gaps))
            entry = {k: case[k] for k in ("case_id", "branch_id", "attempt_ref", "case_version")}
            records.append(dict(entry, step_id=sid, action_actor=step["action_actor"],
                                verification_actor=step.get("verification_actor"),
                                observation_actor=step.get("observation_actor"),
                                source_record=step["source_record"], business=business, covered=covered,
                                sequence=step["sequence"]))
            write = step.get("write")
            if write and step["write_state"] != "not-dispatched":
                target = scope["write_targets"][write["id"]]
                events.append(dict(id=write["id"], run_id=h["run_id"], step_id=sid,
                                   actor=step["action_actor"], object=target["object"], effect=target["effect"],
                                   state=step["write_state"], initial=write["outcome"]))
    relative = folder.relative_to(folder.parent.parent)
    return dict(run_id=h["run_id"], stage=h["stage"], candidate=None if historical else h["task_binding"]["candidate"],
                request_sha256=h["request_sha256"], plan_sha256=h["plan_sha256"],
                registration=(relative / "stage.json").as_posix(),
                observations=(relative / "observations.json").as_posix(),
                plan=(relative / Path(h["plan"]).name).as_posix(), stop=batch["stop"],
                steps=sorted(records, key=lambda r: r["sequence"]), writes=events)


def summarize(binding, executor, required, segments, limitations):
    """A failed check is evidence. A gap is not, and a later pass never erases a failure."""
    checked, events, spent = set(), [], set()
    failed = False
    stage = "midscene" if executor == "midscene" else "explore-chrome"
    actor = "midscene" if executor == "midscene" else "chrome-devtools-mcp"
    require(len({s["run_id"] for s in segments}) == len(segments), "TASK_DUPLICATE")
    for index, segment in enumerate(segments):
        successor = segments[index + 1] if index + 1 < len(segments) else {}
        for event in segment["writes"]:
            # The immutable stop remains unknown. Only the verified successor's
            # fulfillment accounts for this one claim in the aggregate.
            if "fulfilled_cancelled" in successor and same(successor["fulfilled_cancelled"], event):
                require(len(segment["writes"]) == 1 and event["state"] == "unknown"
                        and event["effect"] == "create" and successor["writes"]
                        and all(event[k] == successor["writes"][0][k] for k in
                                ("actor", "step_id", "id", "object", "effect")), "TASK_SOURCE")
                continue
            key = event["object"], event["effect"]
            require(key not in spent, "TASK_DUPLICATE")
            spent.add(key)
            events.append(event)
        if segment.get("historical"):
            limitations.append("历史创建段缺少候选身份，仅保留原件与已用写入，不计独立覆盖")
            continue
        if segment.get("external"):
            limitations.append("其他运行代办，仅记录实际归属、版本和写入，不计本段覆盖")
            continue
        if segment["stage"] != stage or any(w["actor"] != actor for w in segment["writes"]):
            limitations.append("写入执行者或路线不同，保留实际归属与效果")
            continue
        if segment["candidate"] != binding["candidate"]:
            limitations.append("候选版本不同，保留原执行者与写入，不合并为独立完成")
            continue
        for step in segment["steps"]:
            sid = step["step_id"]
            require(sid in required and all(required[sid][k] == step[k] for k in
                    ("case_id", "branch_id", "case_version")), "TASK_STEP")
            failed |= step["business"] == "failed"
            if step["covered"]:
                checked.add(sid)
    resolved = False
    for segment in segments:
        if segment.get("external") or not segment.get("prior_reconciliation"):
            continue
        proof = segment["prior_reconciliation"]
        i, = [i for i, w in enumerate(events) if all(w[k] == proof[k] for k in ("run_id", "step_id", "id"))]
        require(events[i]["state"] == "unknown" and events[i]["effect"] == "edit", "TASK_READBACK")
        events[i] = dict(events[i], state="accepted", readback_run=segment["run_id"],
                         readback_step=proof["readback_step"], evidence_ref=proof["evidence_ref"],
                         readback_candidate=segment["candidate"], observed_at=proof["observed_at"])
        # Only same-candidate evidence can close the original step's coverage.
        source, = [s for s in segments if s["run_id"] == proof["run_id"]]
        if (proof.get("verified_business") in ("passed", "failed") and
                source["candidate"] == segment["candidate"] == binding["candidate"] and
                source["stage"] == segment["stage"] == stage and not source.get("external")):
            checked.add(proof["step_id"])
            failed |= proof["verified_business"] == "failed"
        resolved = True
    remaining = [sid for sid in required if sid not in checked]
    if resolved or any(s.get("fulfilled_cancelled") for s in segments):
        limitations = [reason for reason in limitations if reason != UNKNOWN_EFFECT]
    if any(w["state"] == "unknown" for w in events):
        limitations.append(UNKNOWN_EFFECT)
    complete = not remaining and not limitations and bool(required)
    return dict(binding, executor=executor, required=required, segments=segments, writes=events,
                checked=[sid for sid in required if sid in checked], remaining=remaining, complete=complete,
                independent=complete, continuous=complete and len(segments) == 1 and not segments[0]["stop"],
                business="failed" if failed else "passed" if complete else "undetermined", limitations=list(dict.fromkeys(limitations)))


def _record(folder, ref):
    path = folder / ref["file"]
    validate_existing_path_containment(folder, path)
    require(path.parent == folder and path.resolve() == path and digest(path.read_bytes()) == ref["sha256"],
            "TASK_READBACK")
    return load_strict_json(path)


def _prior_receipt(folder, h, batch, prior, step):
    """The projector has verified the actual queries. Bind their receipt to exactly one earlier edit."""
    link = step["prior_reconciliation"]
    ref = link["evidence_ref"]
    require(prior and prior["task_id"] == h["task_binding"]["task_id"] and
            ref["file"] == "interactive-readback-00.json" and
            batch["source_files"][ref["file"]] == ref["sha256"], "TASK_READBACK")
    facts = _record(folder, ref)
    original, = [s for s in prior["segments"] if s["run_id"] == link["run_id"]]
    event, = [w for w in original["writes"] if w["id"] == link["id"] and w["step_id"] == link["step_id"]]
    actor = "midscene" if h["stage"] == "midscene" else "chrome-devtools-mcp"
    require(original["stage"] == h["stage"] and not original.get("external") and original["stop"]
            and event["actor"] == actor and event["effect"] == "edit" and event["state"] == "unknown"
            and step["action_actor"] in (actor, "none") and not step.get("write"), "TASK_READBACK")
    require(facts.get("prior_records") and present(facts.get("observed_at")), "TASK_READBACK")
    origin = facts["prior_records"][0]
    keys = ("run_id", "plan_sha256", "request_sha256")
    require(all(origin[k] == original[k] and facts[k] == h[k] for k in keys), "TASK_READBACK")
    records = origin["records"]
    old = ProjectLayout(folder.parent.parent).run_dir(h["stage"], origin["run_id"])
    rows = {s["step_id"]: s["source_record"] for s in original["steps"]}
    require(1 <= len(records) <= 2 and same(rows[link["step_id"]], records[0]), "TASK_READBACK")
    raw = _record(old, records[0])
    action = raw["actions"][-1]
    write = raw["write"]
    pending = write["pending_readback"]
    require(raw["step_id"] == facts["source_step_id"] == link["step_id"] and raw["run_id"] == origin["run_id"]
            and action["disposition"] == "dispatched" and action["dispatched"] is True
            and write["outcome"] == "unknown" and write["id"] == action["write"] == link["id"] == facts["id"]
            and action["id"] == write["action_id"] == facts["action_id"]
            and action["evidence"]["receipt"]["ref"] == facts["operation_ref"] and present(facts["operation_ref"])
            and pending["object_id"] == facts["object_id"] == link["object_id"] and present(link["object_id"])
            and pending["steps"] == facts["readonly_steps"] and pending["steps"][-1] == step["step_id"],
            "TASK_READBACK")
    if len(records) == 2:
        first_read = pending["steps"][0]
        require(same(rows[first_read], records[1]) and _record(old, records[1])["step_id"] == first_read,
                "TASK_READBACK")
    final = _record(folder, step["source_record"])
    closure = final.get("reconciliation") or {}
    require(final["run_id"] == h["run_id"] and final["step_id"] == step["step_id"]
            and closure.get("basis") == "durable_readback" and
            all(same(closure.get(key), link[key]) for key in ("id", "object_id", "evidence_ref")), "TASK_READBACK")
    proof = dict(link, readback_step=step["step_id"], observed_at=facts["observed_at"])
    if original["candidate"] == h["task_binding"]["candidate"]:
        verdict = _verified_edit(old, original, proof)
        if verdict:
            proof["verified_business"] = verdict
    return proof


def _verified_edit(folder, original, proof):
    """Replay the original assertions with only the verified write state resolved."""
    from .interactive_publish import seal
    from .suite import selected_suite
    path = folder / "observations.json"
    if not path.is_file():
        return None
    batch = load_strict_json(path)
    seal(folder, batch, create=False)
    require(same(batch["task_progress"]["segments"][-1], original), "TASK_SOURCE")
    sid = proof["step_id"]
    (index, case, step), = [(i, c, s) for i, c in enumerate(batch["cases"])
                            for s in c["steps"] if s["step_id"] == sid]
    if (not case.get("original_requirements") or step["write_state"] != "unknown"
            or step["write"]["id"] != proof["id"] or
            step.get("write_result", {}).get("acceptance") not in ("unknown", "accepted")):
        return None
    # Keep the original observation, page gaps, native comparisons and receipt
    # levels. A durable readback cannot replace an absent notice or first page.
    effective = dict(step, write_state="accepted")
    projected = dict(case, steps=[effective if s is step else s for s in case["steps"]])
    report = owned(selected_suite(), "execution-report", "four_results")
    result = report._attempt(projected, batch, True, index, folder)
    row, = [r for r in result["steps"] if r["step_id"] == sid]
    if (row["disposition"] == "executed" and row["business"] in ("passed", "failed")
            and not any(gap.startswith((sid + " · ", sid + " / ")) for gap in result["evidence"]["gaps"])):
        return row["business"]
    return None


def _required(plan):
    return {s["step_id"]: {k: c[k] for k in ("case_id", "branch_id", "case_version")}
            for c in plan["cases"] for s in c["steps"]}


def historical_creation(root, folder, h, batch, ref):
    """Identify a creation already replayed against its original receipts. Never import a verdict."""
    midscene = h["stage"] == "midscene"
    executor = "midscene" if midscene else "chrome"
    plan_file = folder / (executor + "-plan.json")
    validate_existing_path_containment(root, plan_file)
    require(digest(plan_file.read_bytes()) == h["plan_sha256"], "TASK_SOURCE")
    plan = load_strict_json(plan_file)
    segment = current_segment(None, folder, h, plan, batch, historical=True)
    event, = segment["writes"]
    require(event["effect"] == "create" and event["state"] == "accepted" and
            event["step_id"] == ref["step_id"] and
            event["actor"] == ("midscene" if midscene else "chrome-devtools-mcp"), "TASK_SOURCE")
    if midscene:
        dispatched, = [s for case in batch["cases"] for s in case["steps"] if s["step_id"] == ref["step_id"]]
        require(event["id"] == ref["write"] and event["object"] == ref["object"] and
                dispatched["write"]["subject"] == ref["subject"], "TASK_SOURCE")
        receipt = "interactive-result-01.json"
        event["receipt"] = dict(file=receipt, sha256=batch["source_files"][receipt])
    segment["historical"] = True
    return dict(executor=executor, required=_required(plan), segments=[segment], limitations=[])


def _compose(binding, executor, required, segment, prior):
    limitations = []
    if prior is not None and not prior:
        limitations.append("历史段缺少候选身份或封存登记，不计独立覆盖")
    if prior:
        require(prior["executor"] == executor and
                all(same(prior["required"].get(k), v) for k, v in required.items()), "TASK_STEP")
        required = prior["required"]
        limitations.extend(prior["limitations"])
    segments = (prior or {}).get("segments", []) + [segment]
    return summarize(binding, executor, required, segments, limitations)


def restore_lineage(h, view):
    """Read-only expansion of an old short projection, after its own verification."""
    scope = h["scope"]
    ref = scope.get("chrome_continuation")
    if not ref:
        if ("resume_create" in scope and "resume_prefix" not in scope and
                view["segments"][0]["run_id"] != scope["resume_create"]["run_id"]):
            prior = prior_segment(h)
            if prior and any(s.get("historical") for s in prior["segments"]):
                segment = dict(view["segments"][-1])
                if "resume_cancelled" in scope and segment["writes"]:
                    from .suite import selected_suite
                    folder = ProjectLayout(Path(h["project"])).run_dir("midscene", segment["run_id"])
                    _fulfillment(selected_suite(), h, load_strict_json(folder / "observations.json"), segment, prior)
                return _compose(h["task_binding"], view["executor"], view["required"], segment, prior)
        return view
    expected = [ref["run_id"]]
    if "retry_after" in ref:
        expected.append(ref["retry_after"]["run_id"])
    if [s["run_id"] for s in view["segments"][:-1]][-len(expected):] == expected:
        return view
    prior = prior_segment(h)
    require(prior and [s["run_id"] for s in prior["segments"]][-len(expected):] == expected, "TASK_SOURCE")
    return _compose(h["task_binding"], view["executor"], view["required"], view["segments"][-1], prior)


def _fulfillment(suite, h, batch, segment, prior):
    """Only the ledger owner can prove non-dispatch and one subsequent fulfillment."""
    ref = h["scope"].get("resume_cancelled")
    if not ref or not segment["writes"] or not prior and "snapshot" not in h.get("attempt", {}):
        return
    require(prior, "TASK_SOURCE")
    cancelled = prior["segments"][-1]
    old, = cancelled["writes"]
    event = segment["writes"][0]
    row, = [s for c in batch["cases"] for s in c["steps"] if s["step_id"] == ref["step_id"]]
    attempt = h["attempt"]
    require(cancelled["stop"] == "E_MIDSCENE_UNCONFIRMED" and old["state"] == old["initial"] == "unknown"
            and old["run_id"] == cancelled["run_id"] == ref["run_id"]
            and old["actor"] == event["actor"] == "midscene" and old["effect"] == event["effect"] == "create"
            and old["id"] == event["id"] == ref["write"] and old["object"] == event["object"]
            and old["step_id"] == event["step_id"] == ref["step_id"] and row["write"]["subject"] == ref["subject"]
            and same(attempt["scope"], h["scope"]) and attempt["task_id"] == h["task_binding"]["task_id"]
            and attempt["run_id"] == h["run_id"] and attempt["dispatch_ref"] == h["dispatch_ref"]
            and attempt["previous_ref"] == ref["dispatch_ref"], "TASK_SOURCE")
    verifier = suite.skill_path("explore") / "scripts" / "attempt_binding.cjs"
    script = ("const a=JSON.parse(require('node:fs').readFileSync(0,'utf8'));"
              "process.stdout.write(JSON.stringify(require(process.argv[1]).verifyCancelledProjection(process.argv[2],a)))")
    try:
        result = subprocess.run(["node", "-e", script, str(verifier), h["project"]],
                                input=json.dumps(attempt).encode(), capture_output=True, timeout=90)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("E_INTERACTIVE_TASK_SOURCE") from exc
    require(result.returncode == 0 and result.stdout == b"true", "TASK_SOURCE")
    segment["fulfilled_cancelled"] = old


def progress(suite, folder, h, plan, batch):
    segment = current_segment(suite, folder, h, plan, batch)

    prior = prior_segment(h)
    _fulfillment(suite, h, batch, segment, prior)
    proofs = [s for case in batch["cases"] for s in case["steps"] if "prior_reconciliation" in s]
    if proofs:
        step, = proofs
        segment["prior_reconciliation"] = _prior_receipt(folder, h, batch, prior, step)
    result = _compose(h["task_binding"], plan["executor"], _required(plan), segment, prior)
    if not {"chrome_continuation", "resume_create"} & h["scope"].keys():
        return result
    # Keep old editions replayable. Select the legacy representation only by
    # matching the complete original seal after all source checks have passed.
    suffix = "chrome" if h["stage"] == "explore-chrome" else "midscene"
    stamp = folder / ("." + suffix + "-projection.sha256")
    if stamp.is_file() and not stamp.is_symlink():
        expected = stamp.read_bytes()

        def matches(view):
            return digest(json.dumps(dict(batch, task_progress=view), sort_keys=True).encode()).encode() == expected

        if not matches(result):
            previous = prior_segment(h, original_format=True)
            legacy = dict(segment)
            legacy.pop("fulfilled_cancelled", None)
            if proofs:
                old_proof = dict(segment["prior_reconciliation"])
                old_proof.pop("verified_business", None)
                legacy["prior_reconciliation"] = old_proof
            old = _compose(h["task_binding"], plan["executor"], _required(plan), legacy, previous)
            if matches(old):
                return old
    return result


def _effect_path(root, task, obj, effect):
    key = json.dumps([task, obj, effect], ensure_ascii=False, separators=(",", ":"))
    path = root / "临时" / "workflow" / ("task-effect-" + digest(key.encode()) + ".json")
    validate_existing_path_containment(root, path)
    return path


def check_unspent(root, task, scope):
    """Early refusal only. The original atomic claim still controls dispatch."""
    for name, target in scope["write_targets"].items():
        if scope.get("resume_cancelled", {}).get("write") == name:
            continue  # Rechecked by the original non-dispatch ledger.
        for effect in {target["effect"], "delete"}:
            require(not _effect_path(root, task, target["object"], effect).exists(), "EFFECT_SPENT")


def _verified_run(root, stage, run):
    """Replay sealed sources only. Do not enter workflow, grant consent or reserve a run."""
    from .interactive_publish import verify_sealed
    from .chrome_continuation import runtime

    require(stage in ("explore-chrome", "midscene")
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", run), "TASK_SOURCE")
    layout = ProjectLayout(root)
    folder = layout.run_dir(stage, run)
    trace = root / "临时" / "workflow" / run

    def read(path, sha=None):
        validate_existing_path_containment(root, path)
        require(path.resolve() == path and path.is_relative_to(root) and path.is_file()
                and (sha is None or digest(path.read_bytes()) == sha), "TASK_SOURCE")
        return load_strict_json(path)

    h = read(folder / "interactive-reservation.json")
    binding = read(trace / "task-binding.json")
    executor = "chrome" if stage == "explore-chrome" else "midscene"
    plan_file = folder / (executor + "-plan.json")
    claim = {k: h[k] for k in ("request_sha256", "plan_sha256")}
    require(h["stage"] == stage and h["run_id"] == run and h["project"] == str(root)
            and h["output"] == str(folder) and h["plan"] == str(plan_file)
            and same(h["task_binding"], binding) and same(read(trace / "explore-claim.json"), claim),
            "TASK_IDENTITY")
    require(task_identity(h) == binding["task_id"], "TASK_IDENTITY")
    scope = h["scope"]
    approval = digest(h.get("dispatch_ref", scope["approval_ref"]).encode())
    require(same(read(trace.parent / ("interactive-" + approval + ".json")), claim), "TASK_SOURCE")
    plan = read(plan_file, h["plan_sha256"])
    packets = read(trace / "packet.json")
    continuation = runtime(h) if "chrome_continuation" in scope else None
    steps = authorized(plan, packets, scope, executor, run, continuation=continuation, historical=True)
    delivery, source = load_exploration(layout, run, stage)
    for name in ("observations", "stage", "report", "evidence"):
        validate_existing_path_containment(root, Path(delivery[name]))
    verify_sealed(folder, plan, steps, stage, claim, scope)
    view = source["task_progress"]
    require(plan["serial_batch"] and all(binding[k] == view[k] for k in ("candidate", "task_id"))
            and view["segments"][-1]["run_id"] == run, "TASK_SOURCE")
    return h, restore_lineage(h, view), steps


def _external_event(root, origin, source, receipt, key, account, created):
    """The task lock locates a dispatch. The original row and result determine its effect."""
    from .chrome_continuation import intent_file
    h, progress_view, steps = source
    scope = h["scope"]
    segment = progress_view["segments"][-1]
    require(progress_view["task_id"] == origin["task_binding"]["task_id"] and
            all(same(scope.get(k), origin["scope"].get(k)) for k in
                ("environment", "target_ref", "poc", "account_ref", "case_version")), "TASK_IDENTITY")
    event, = [w for w in segment["writes"] if (w["object"], w["effect"]) == key]
    # Generated object labels can be reused. A dependent effect must descend
    # from the same accepted creation, never an unrelated same-name record.
    if key[1] != "create":
        creation, = [w for w in progress_view["writes"] if w["object"] == key[0] and w["effect"] == "create"]
        require(creation["state"] == "accepted" and (created is None or same(created, creation)),
                "TASK_IDENTITY")
        claim = load_strict_json(_effect_path(root, progress_view["task_id"], key[0], "create"))
        require(all(claim[k] == creation[k] for k in ("run_id", "id", "step_id")), "TASK_SOURCE")
    step, = [s for s in segment["steps"] if s["step_id"] == event["step_id"]]
    require(steps[event["step_id"]][1]["permission"]["account"] == account, "TASK_IDENTITY")
    path = Path(h["output"]) / step["source_record"]["file"]
    validate_existing_path_containment(root, path)
    require(digest(path.read_bytes()) == step["source_record"]["sha256"], "TASK_SOURCE")
    row = load_strict_json(path)
    subject = row["write"]["subject"]
    lock = intent_file(root, scope, subject, key[1])
    validate_existing_path_containment(root, lock)
    require(same(load_strict_json(lock), receipt) and receipt["action_id"] == row["write"]["action_id"]
            and all(receipt[k] == event[k] for k in ("run_id", "id", "step_id"))
            and event["actor"] == ("midscene" if h["stage"] == "midscene" else "chrome-devtools-mcp"),
            "TASK_SOURCE")
    return segment, step, event


def _same_continuation(view, later):
    """Both projections were replayed from sealed originals, including prior_segment links."""
    prefix, chain = view["segments"], later["segments"]
    if not prefix or len(chain) <= len(prefix) or later.get("unverified_effects"):
        return False
    # An uncertain result still belongs to the actor. Only the later run carries that stop.
    if any(reason != UNKNOWN_EFFECT for reason in later["limitations"]):
        return False
    if not all(same(view[k], later[k]) for k in ("task_id", "candidate", "executor", "required")):
        return False
    # The plan digest belongs to each run. Compare every frozen segment, not just its run ID.
    if not same(prefix, chain[:len(prefix)]) or not all(s["stop"] for s in chain[:-1]):
        return False
    actor = "midscene" if view["executor"] == "midscene" else "chrome-devtools-mcp"
    return all(not s.get("external") and s["stage"] == prefix[0]["stage"]
               and s["candidate"] == view["candidate"]
               and all(w["actor"] == actor for w in s["writes"])
               for s in chain)


def related_effects(root, h, view, steps, *, read_run=None):
    """Read only this task's planned effects. Never add another run's coverage."""
    known = {(w["object"], w["effect"]): w for w in view["writes"]}
    accounts = {a["write"]: s["permission"]["account"] for _, s in steps.values()
                for a in s["actions"] if a.get("write")}
    runs, external, unresolved = {}, {}, []
    for name, target in h["scope"]["write_targets"].items():
        key = target["object"], target["effect"]
        if key in known:
            continue
        try:
            path = _effect_path(root, view["task_id"], *key)
            if not path.exists():
                continue
            receipt = load_strict_json(path)
            run = receipt["run_id"]
            require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", run), "TASK_SOURCE")
            require(run not in {s["run_id"] for s in view["segments"]}, "TASK_SOURCE")
            if run not in runs:
                layout = ProjectLayout(root)
                stage, = [s for s in ("midscene", "explore-chrome")
                          if (layout.run_dir(s, run) / "stage.json").is_file()]
                runs[run] = (read_run or _verified_run)(root, stage, run)
            segment, step, event = _external_event(root, h, runs[run], receipt, key, accounts[name],
                                                   known.get((key[0], "create")))
            # A verified descendant owns its later writes. Keep the queried stop as it was.
            if _same_continuation(view, runs[run][1]):
                continue
            item = external.setdefault(run, dict(segment, external=True, steps=[], writes=[]))
            item["steps"].append(step)
            item["writes"].append(event)
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            unresolved.append(dict(object=key[0], effect=key[1]))
    if not external and not unresolved:
        return view
    limitations = list(view["limitations"])
    if unresolved:
        limitations.append("写入占用缺少可核原件或归属冲突，停止依赖项")
    result = summarize(h["task_binding"], view["executor"], view["required"],
                       view["segments"] + list(external.values()), limitations)
    if unresolved:
        result["unverified_effects"] = unresolved
    return result


def effective_task(root, h, view, steps):
    from .suite import selected_suite
    result = related_effects(root, h, restore_lineage(h, view), steps)
    reporter = owned(selected_suite(), "execution-report", "task_edition")
    return reporter.effective_reviews(root, result, include_current=True)


def read_task_progress(project, stage, run_id):
    """Shared, read-only lookup for an authorized registered interactive run."""
    root = Path(project).resolve(strict=True)
    return effective_task(root, *_verified_run(root, stage, run_id))
