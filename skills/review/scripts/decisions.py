"""Replay scoped replies against a single sealed batch. Only extra findings are reviewable."""
import hashlib
import json
import sqlite3

from ui_test_core.stage_origin import report_path
from ui_test_core.suite import selected_suite
from ui_test_core.file_lock import exclusive_file_lock
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json

from .anomaly_review import _original, _label, original_view, indexed_view


DECISIONS = {"confirm_fail", "reopen", "defect", "unrelated", "defer", "request_evidence"}
FIELDS = {"run_id", "source_sha256", "revision", "reply_id", "group_id",
          "displayed", "selected", "decision", "revise", "basis"}
JOURNAL = "anomaly-decisions.json"


def _verified_deletion(step, result):
    """Only the sealed, reconciled deletion can settle a missing interface decision."""
    write = step.get("write") or {}
    closure = step.get("reconciliation") or {}
    request = write.get("pending_readback") or {}
    deletion = (request.get("expected") or {}).get("deletion") or {}
    ref = closure.get("evidence_ref") or {}
    return (step.get("write_state") == "deleted" and write.get("outcome") == "unknown"
            and closure.get("basis") == "durable_readback" and deletion.get("network") == "unattributed"
            and bool(write.get("subject")) and write["subject"] == closure.get("subject") == result.get("object_id")
            and bool(write.get("id")) and write["id"] == closure.get("id")
            and bool(request.get("object_id")) and request["object_id"] == closure.get("object_id") == deletion.get("object_id")
            and bool(request.get("steps")) and request["steps"] == closure.get("steps")
            and bool(ref.get("file")) and len(ref.get("sha256") or "") == 64)


def write_outcome_unknown(step):
    """A verified sent/delivered target need not assert an earlier acceptance layer."""
    result = step.get("write_result") or {}
    if (step.get("write_state") in {"write_outcome_unknown", "write_unknown", "write_unconfirmed", "unknown"}
            or result.get("acceptance") == "conflict" or "unknown" in result.get("required", {}).values()):
        return True
    level = result.get("level")
    verified = level in ("sent", "delivered") and result.get(level) == "verified"
    return result.get("acceptance") == "unknown" and not verified and not _verified_deletion(step, result)


def _passed(step, effective):
    required = (step.get("write_result") or {}).get("required", {})
    return (step["status"] == "passed" and not write_outcome_unknown(step)
            and all((step.get(field) or {}).get("status", "not-required") not in {"failed", "unknown", "blocked", "error"}
                    for field in ("readback", "page_result", "interface_result", "control_result"))
            and (step.get("monitoring") or {}).get("verdict") != "insufficient"
            and all(value == "passed" for value in required.values())
            and all(f["status"] == "note" or f["status"] == "pending"
                    and effective.get(f.get("occurrence_id"), {}).get("decision") == "unrelated"
                    for f in step.get("findings", [])))


def passed_without_extras(case):
    """Separate successful required checks from unresolved extra findings, without deciding them."""
    return (case.get("attempt_progress") == "complete" and case.get("status") != "failed"
            and bool(case["steps"]) and all(_passed(dict(step, findings=[
                row for row in step.get("findings", []) if row["status"] != "pending"
            ]), {}) for step in case["steps"]))


def _progress(cases, effective):
    owners = {}
    for case in cases:
        owners.setdefault((case["case_id"], case.get("branch_id", case["case_id"])), []).append(case)
    rows = []
    for (case_id, branch_id), attempts in owners.items():
        states = {a.get("attempt_progress") for a in attempts}
        state = "complete" if "complete" in states else "not_started" if states == {"not_started"} else "interrupted"
        passed = states == {"complete"} and all(
            a["steps"] and all(_passed(s, effective) for s in a["steps"]) for a in attempts)
        assessed = all("assessment" in a for a in attempts)
        if assessed:
            state, passed = attempts[0]["progress"], attempts[0]["final_passed"]
        rows.append(dict(case_id=case_id, branch_id=branch_id, progress=state, final_passed=passed,
                         unknown_write=any(write_outcome_unknown(s) for a in attempts for s in a["steps"])))
        if assessed:
            rows[-1]["business"] = attempts[0]["assessment"]["case_business"]
    return rows


def _check_reply(answer, view, index, effective, seen, *, choices=DECISIONS):
    fields = FIELDS
    if choices is DECISIONS and isinstance(answer, dict) and answer.get("decision") == "confirm_fail":
        fields = FIELDS | {"counterevidence"}
        proof = answer.get("counterevidence")
        if (not isinstance(proof, dict) or set(proof) != {"required_id", "observed_id"}
                or not all(_label(value) for value in proof.values())):
            raise ValueError("E_REVIEW_COUNTEREVIDENCE")
    if choices is DECISIONS and isinstance(answer, dict) and "reuse" in answer:
        reference = answer["reuse"]
        if (not isinstance(reference, dict) or answer.get("decision") not in ("defect", "unrelated")
                or set(reference) != {"request_ref", "source_sha256", "run_id", "occurrence_id", "reply_id"}
                or not all(_label(value) for value in reference.values())):
            raise ValueError("E_REVIEW_REUSE")
        fields = FIELDS | {"reuse"}
    if (not isinstance(answer, dict) or set(answer) != fields
            or not _label(answer["reply_id"]) or not _label(answer["basis"])
            or not isinstance(answer["decision"], str) or answer["decision"] not in choices
            or type(answer["revise"]) is not bool or type(answer["revision"]) is not int):
        raise ValueError("E_REVIEW_REPLY_REQUIRED")
    group = next((g for g in view["groups"] if g["group_id"] == answer["group_id"]), None)
    if (not group or answer["run_id"] != view["run_id"] or answer["source_sha256"] != view["source_sha256"]
            or answer["revision"] != index or answer["reply_id"] in seen):
        raise ValueError("E_REVIEW_REPLY_BINDING")
    displayed, selected = answer["displayed"], answer["selected"]
    for keys in (displayed, selected):
        if (not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys)
                or len(keys) != len(set(keys))):
            raise ValueError("E_REVIEW_REPLY_SCOPE")
    members = {m["occurrence_id"] for m in group["members"]}
    if not set(selected) <= set(displayed) <= members:
        raise ValueError("E_REVIEW_REPLY_SCOPE")
    if ("reuse" in answer or "counterevidence" in answer) and len(selected) != 1:
        raise ValueError("E_REVIEW_REPLY_SCOPE")
    if answer["decision"] == "reopen" and (not answer["revise"] or not set(selected) <= effective.keys()):
        raise ValueError("E_REVIEW_EXPLICIT_REVISION_REQUIRED")
    if not answer["revise"] and any(effective.get(key, {}).get("decision") in choices - {"defer", "request_evidence", "reopen"}
                                    for key in selected):
        raise ValueError("E_REVIEW_EXPLICIT_REVISION_REQUIRED")


def _view(source, history):
    view, batch = original_view(source)
    if any("original_requirements" in c for c in batch["cases"]):
        reports = selected_suite().load_package("execution-report")
        batch = dict(batch, cases=reports.assess_batch(batch, source.parent))
    return _replay(view, batch, history)


def archived_review(batch, index, history, registration):
    """Replay a verified archive index and its frozen journal without a live registration."""
    evidence = selected_suite().load_package("evidence")
    view = _replay(*indexed_view(batch, index, evidence), history)
    if registration != (_registration(view) if history else None):
        raise ValueError("E_REVIEW_JOURNAL_CONFLICT")
    return view


def _replay(view, document, history):
    if not isinstance(history, list):
        raise ValueError("E_REVIEW_REPLY_REQUIRED")
    original = view["groups"]
    effective = {}
    seen = set()
    pending, cases, summary = _statistics(original, document, effective)
    original_cases, summaries = cases, [summary]
    for index, answer in enumerate(history):
        _check_reply(answer, view, index, effective, seen)
        seen.add(answer["reply_id"])
        for key in answer["selected"]:
            effective[key] = answer
        pending, cases, summary = _statistics(original, document, effective)
        summaries.append(summary)
    return dict(view, groups=pending, original_groups=original, group_count=len(pending),
                occurrence_count=summary["pending_occurrences"], revision=len(history), history=history,
                effective=effective, original_cases=original_cases, cases=cases, summary=summary,
                summary_history=summaries)


def _statistics(original, document, effective):
    pending = []
    for group in original:
        members = [m for m in group["members"] if effective.get(m["occurrence_id"], {}).get("decision")
                   not in {"defect", "unrelated", "confirm_fail"}]
        if members:
            pending.append(dict(group, count=len(members), representative=members[0], members=members,
                                case_ids=list(dict.fromkeys(m["case_id"] for m in members))))
    attempts = document["cases"]
    if any(a["decision"] == "confirm_fail" for a in effective.values()):
        if not all("assessment" in c for c in attempts):
            raise ValueError("E_REVIEW_COUNTEREVIDENCE")
        from copy import deepcopy
        attempts = [dict(c, assessment=deepcopy(c["assessment"])) for c in attempts]
        selected_suite().load_package("execution-report").apply_counterevidence(attempts, effective)
    cases = _progress(attempts, effective)
    total = sum(g["count"] for g in pending)
    summary = dict(completed=sum(c["progress"] == "complete" for c in cases),
                   interrupted=sum(c["progress"] == "interrupted" for c in cases),
                   not_started=sum(c["progress"] == "not_started" for c in cases),
                   passed=sum(c["final_passed"] for c in cases), pending_groups=len(pending),
                   pending_occurrences=total, confirmed_defects=sum(a["decision"] == "defect" for a in effective.values()),
                   unknown_writes=sum(c["unknown_write"] for c in cases))
    if cases and all("business" in row for row in cases):
        reports = selected_suite().load_package("execution-report")
        counts = reports.assessment_summary(attempts)
        summary = {**counts, **summary}
    return pending, cases, summary


def _digest(history):
    return hashlib.sha256(json.dumps(history, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def _registration(view):
    return dict(source_sha256=view["source_sha256"], revision=view["revision"], summary=view["summary"],
                history_sha256=_digest(view["history"]), journal=JOURNAL)


def review_anomalies(source):
    original, run = _original(source)
    journal = original.parent / JOURNAL
    root = original.parents[2] if run and original.parent.parent.name == "运行" else original.parent
    for path in (original, journal):
        validate_existing_path_containment(root, path)
    view = _view(original, load_strict_json(journal) if journal.is_file() else [])
    if run:
        registered = load_strict_json(original.parent / "stage.json").get("anomaly_review")
        if registered:
            version = registered["revision"]
            if (type(version) is not int or not 0 <= version <= view["revision"] or registered["source_sha256"] != view["source_sha256"]
                    or registered["history_sha256"] != _digest(view["history"][:version])):
                raise ValueError("E_REVIEW_JOURNAL_CONFLICT")
        if view["history"] and registered != _registration(view):
            view["sync_required"] = True
        elif view["history"]:
            try:
                reporter = selected_suite().load_package("execution-report")
                view["review_version"] = reporter.registered_review_version(original, registered)
            except (OSError, ValueError):
                view["sync_required"] = True
    return view


def _check_registration(original, view):
    """Match each attempted case to the registered source before recording a new answer."""
    from ui_test_core.artifact_layout import ProjectLayout

    folder, root = original.parent, original.parents[2]
    record = load_strict_json(folder / "stage.json")
    if (not record.get("report_owner", {}).get("sha256")
            or folder != ProjectLayout(root).run_dir(view["stage"], view["run_id"])):
        raise ValueError("E_REVIEW_STAGE_IDENTITY")
    ref = original.relative_to(root).as_posix()
    expected = {}
    for case in load_strict_json(original)["cases"]:
        key = (case["case_id"], case.get("branch_id", case["case_id"]))
        attempts = expected.setdefault(key, [])
        if (case.get("attempt_progress") != "not_started" and case["steps"]
                or view["stage"] == "midscene" and case["status"] == "blocked" and not case["steps"]):
            attempts.append((case["attempt_ref"], ref))
    actual = [((case["case_id"], case["branch_id"]),
               [(a["attempt_ref"], a.get("execution_ref")) for a in case["attempts"]])
              for case in record["cases"]]
    if actual != list(expected.items()):
        raise ValueError("E_REVIEW_STAGE_IDENTITY")


def _scope(source, view, occurrence):
    member = next((m for g in view["original_groups"] if g["mergeable"]
                   for m in g["members"] if m["occurrence_id"] == occurrence), None)
    if not member or "total" not in view["summary"]:
        raise ValueError("E_REVIEW_REUSE_SCOPE")
    batch = load_strict_json(source)
    _, _, i, _, j = member["step_pointer"].split("/")
    case = batch["cases"][int(i)]
    step = case["steps"][int(j)]
    if not (step.get("object_id") or step.get("object_ref")):
        raise ValueError("E_REVIEW_REUSE_SCOPE")
    fields = ("step_id", "object_id", "object_ref", "operation", "action", "business_data", "action_target")
    return _digest([case["case_id"], case["branch_id"], case["original_requirements"],
                    member["labels"], {k: step.get(k) for k in fields}])


def _verify_reuse(original, view, answer):
    """Bind one fresh answer to an explicit request and a still-effective, same-project decision."""
    from ui_test_core.artifact_layout import ProjectLayout

    ref = answer["reuse"]
    if ref["run_id"] == view["run_id"]:
        raise ValueError("E_REVIEW_REUSE")
    prior = ProjectLayout(original.parents[2]).run_dir(view["stage"], ref["run_id"]) / "stage.json"
    if not prior.is_file():
        raise ValueError("E_REVIEW_REUSE")
    old = catalog_review(prior)
    decision = (old or {}).get("effective", {}).get(ref["occurrence_id"], {})
    if (not old or old["unsynced"] or old["run_id"] != ref["run_id"] or old["source_sha256"] != ref["source_sha256"]
            or decision.get("reply_id") != ref["reply_id"] or decision.get("decision") != answer["decision"]
            or _scope(prior.with_name("observations.json"), old, ref["occurrence_id"])
            != _scope(original, view, answer["selected"][0])):
        raise ValueError("E_REVIEW_REUSE_SCOPE")


def _sync(source, answer):
    from ui_test_core.codex_dispatch_state import publish

    original, run = _original(source)
    folder = original.parent
    if not run or folder.parent.name != "运行":
        raise ValueError("E_REVIEW_STAGE_REQUIRED")
    guard = folder / ".report.lock"
    root = folder.parent.parent
    index = folder / "step-evidence.json"
    for path in (guard, index, original, folder / "stage.json"):
        validate_existing_path_containment(root, path)
    with exclusive_file_lock(guard):
        view = review_anomalies(original)
        if load_strict_json(index).get("source_sha256") != view["source_sha256"]:
            raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
        _check_registration(original, view)
        if answer is not None and not any(_digest(answer) == _digest(a) for a in view["history"]):
            if view.get("sync_required"):
                raise ValueError("E_REVIEW_SYNC_REQUIRED")
            report_path(folder, view["stage"], run)
            view = _view(original, [*view["history"], answer])
            if "reuse" in answer:
                _verify_reuse(original, view, answer)
            publish(folder / JOURNAL, view["history"])
        elif not view["history"] or answer is not None and not view.get("sync_required"):
            return view
        reporter = selected_suite().load_package("execution-report")
        view["review_version"] = reporter.refresh_review(original, view, _registration(view))
        view.pop("sync_required", None)
        try:
            selected_suite().load_package("run-catalog").refresh_catalog(root)
        except (OSError, sqlite3.Error) as exc:
            # The reply and daily report are already durable. Never retry the business action.
            view.update(sync_required=True, unsynced=["runs.sqlite3", "index.html"],
                        catalog_error=type(exc).__name__)
        return view


def decide_anomalies(source, reply):
    if not isinstance(reply, dict):
        raise ValueError("E_REVIEW_REPLY_REQUIRED")
    return _sync(source, reply)


def sync_anomalies(source):
    return _sync(source, None)


def initial_summary(saved, stage, view, batch):
    """V1 stored only two counters. Require the exact original attempt-level verdicts."""
    if (view["history"] or stage.get("anomaly_review") is not None or "anomaly_review" in saved
            or view["stage"] != "midscene" or "page_quality" in saved
            or set(saved) != {"run_id", "stage", "cases", "summary"}):
        return False
    compact = {key: view["summary"][key] for key in ("completed", "passed")}
    if saved["summary"] != compact or not all(type(v) is int for v in saved["summary"].values()):
        return False
    rows, cases = saved["cases"], batch["cases"]
    projected = {(c["case_id"], c["branch_id"]): c for c in view["original_cases"]}
    if not isinstance(rows, list) or len(rows) != len(cases):
        return False
    for row, case in zip(rows, cases):
        identity = ("case_id", "branch_id", "attempt_ref", "run_id", "status", "attempt_progress")
        state = projected[(case["case_id"], case.get("branch_id", case["case_id"]))]
        if (not isinstance(row, dict) or any(row.get(k) != case.get(k) for k in identity)
                or row.get("progress") != state["progress"] or row.get("final_passed") is not state["final_passed"]
                or row.get("final_passed") is not case.get("final_passed")):
            return False
    return True


def catalog_review(stage):
    """Read effective counts through the same reply validation used by review."""
    original = stage.with_name("observations.json")
    root = stage.parents[2]
    evidence = stage.with_name("step-evidence.json")
    summary = stage.with_name("execution-summary.json")
    for path in (original, evidence, summary):
        validate_existing_path_containment(root, path)
    batch = load_strict_json(original)
    if not all("attempt_progress" in c for c in batch["cases"]):
        return None  # No review contract in historical attempts.
    view = review_anomalies(stage)
    _check_registration(original, view)
    if load_strict_json(evidence).get("source_sha256") != view["source_sha256"]:
        raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
    unsynced = ["stage.json", "report"] if view.get("sync_required") else []
    try:
        if not report_path(stage.parent, view["stage"], view["run_id"]).is_file():
            unsynced.append("report")
    except ValueError as exc:
        if str(exc) != "E_STAGE_REPORT_DIGEST":
            raise
        unsynced.append("report")
    try:
        saved = load_strict_json(summary)
        if (saved.get("run_id") != view["run_id"] or saved.get("stage") != view["stage"]
                or (saved.get("summary") != view["summary"] and not initial_summary(
                    saved, load_strict_json(stage), view, batch))
                or (not view["history"] and (saved.get("anomaly_review") is not None
                                             or load_strict_json(stage).get("anomaly_review") is not None))
                or (view["history"] and saved.get("anomaly_review") != _registration(view))):
            unsynced.append(summary.name)
    except (OSError, ValueError, AttributeError):
        unsynced.append(summary.name)
    record = load_strict_json(stage)
    entries = record["report_owner"].get("entry_refs", [])
    if entries:
        from importlib import import_module
        package = selected_suite().load_package("execution-report")
        redirect = import_module(package.__name__ + ".module_report").redirect
        target = root / record["report_ref"]
        allowed = {redirect(root, target, corrected=c).encode() for c in (False, True)}
        for ref in entries:
            entry = root / ref
            validate_existing_path_containment(root, entry)
            if (entry.parent.parent != root / "report" or entry.suffix != ".html" or
                    not entry.is_file() or entry.read_bytes() not in allowed):
                unsynced.append("E_REVIEW_REPORT_LINK")
    return dict(view, unsynced=list(dict.fromkeys(unsynced)))
