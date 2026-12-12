"""Scoped, advisory citations of effective decisions from a sealed Chrome run."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.file_lock import exclusive_file_lock
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json
from ui_test_core.stage_origin import report_path
from ui_test_core.suite import selected_suite

from .strategy_learning import _publish


_PRIVATE = re.compile(r"password|secret|token|cookie|authorization|api[_-]?key|bearer|"
                      r"https?://|[a-z]:[\\/]|[\w.+-]+@[\w.-]+\.\w+|\b1[3-9]\d{9}\b", re.I)
_UNKNOWN = re.compile(r"^(?:unknown|unverified|none|null|n/a|[-?*]+|待确认|待归类|未明确)$"
                      r"|未知|不明|未证实|影响待核|无法确定|尚未确认|不确定", re.I)


def _known(label):
    return (isinstance(label, str) and 0 < len(label) <= 500 and label.strip() == label
            and not _PRIVATE.search(label) and not _UNKNOWN.search(label))


def _check_scope(scope, *, registration):
    required = {"project", "project_group", "product", "system", "module", "function",
                "checkpoint", "environment", "risk_level"}
    limits = {"version", "valid_until"}
    if (not isinstance(scope, dict) or not required <= set(scope) <= required | limits
            or not all(map(_known, scope.values())) or registration and not limits.intersection(scope)):
        raise ValueError("incomplete-scope")
    if "valid_until" in scope and _time(scope["valid_until"]) <= datetime.now(timezone.utc):
        raise ValueError("expired")


def _digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def _time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("missing-time-zone")
    return parsed


def _path(project, path):
    validate_existing_path_containment(project, path)
    return path


def _facts(project, run_id, occurrence_id):
    folder = ProjectLayout(project).run_dir("explore-chrome", run_id)
    stage = load_strict_json(_path(project, folder / "stage.json"))
    review = selected_suite().load_package("review")
    view = review.review_anomalies(folder / "stage.json")
    original = _path(project, folder / "observations.json").read_bytes()
    index = load_strict_json(_path(project, folder / "step-evidence.json"))
    if (view["run_id"] != run_id or view.get("sync_required")
            or view["source_sha256"] != sha256(original).hexdigest()
            or view["source_sha256"] != index.get("source_sha256")):
        raise ValueError("unverified-source")
    if not stage.get("report_owner", {}).get("sha256") or not report_path(folder, "explore-chrome", run_id).is_file():
        raise ValueError("unsealed-report")
    batch = json.loads(original)
    if not _time(batch["started_at"]) <= _time(batch["ended_at"]) <= datetime.now(timezone.utc):
        raise ValueError("invalid-observation-time")
    rows = [(case, step, item) for case in batch["cases"] for step in case["steps"]
            for item in step.get("findings", []) if item.get("occurrence_id") == occurrence_id]
    if len(rows) != 1:
        raise ValueError("ambiguous-or-missing-occurrence")
    case, step, item = rows[0]
    source = dict(run_id=run_id, occurrence_id=occurrence_id, source_sha256=view["source_sha256"],
                  case_id=case["case_id"], branch_id=case["branch_id"], attempt_ref=case["attempt_ref"],
                  step_id=step["step_id"], status=item["status"])
    reply = view["effective"].get(occurrence_id)
    if reply:
        source.update(reply_id=reply["reply_id"], decision=reply["decision"], reply_sha256=_digest(reply))
    if not all(map(_known, source.values())):
        raise ValueError("incomplete-or-private")
    if item["status"] != "pending":
        return source, {}, batch

    # Grouping already verified the causal source, the observed step and its evidence pointers.
    group, = [g for g in view["original_groups"] if any(
        m["occurrence_id"] == occurrence_id for m in g["members"])]
    if not group["mergeable"] or "event_index" not in item:
        raise ValueError("unverified-source-or-impact")
    observed, = [s for s in case["steps"] if s["step_id"] == item.get("observed_step_id", step["step_id"])]
    feedback = observed["feedback"]
    event = feedback["events"][item["event_index"]]
    if not event["visible"] or not group.get("source_ref") or event["source"] != group["source_ref"]:
        raise ValueError("unverified-event")
    if (case["dispatch_count"] <= 0 or case["attempt_progress"] != "complete"
            or not case["browser_binding"].get("url") or feedback["coverage"]["termination"] != "complete"
            or feedback["coverage"].get("gap") or step["status"] != "passed"
            or step["page_result"]["status"] != "passed" or review.write_outcome_unknown(step)
            or step.get("interface_result", {}).get("status", "not-required") not in ("passed", "not-required")
            or any(value != "passed" for value in step.get("write_result", {}).get("required", {}).values())
            or any(f["status"] in ("failed", "insufficient") for f in step.get("findings", []))):
        raise ValueError("conflicting-business-evidence")

    match = dict(project_sha256=_digest(os.path.normcase(str(project))),
                 environment_sha256=_digest(case["browser_binding"]["url"]),
                 module=case.get("start_module") or stage["report_owner"]["start_module"],
                 source=item["source"], source_ref=event["source"], phenomenon=event["text"],
                 impact=item["impact"], recommendation=item["recommendation"],
                 expectation=step["expected_result"], monitoring=feedback["expectation"],
                 business_sha256=_digest([step.get(field) for field in (
                     "action", "actual_result", "write_result", "write_state", "operation", "action_actor",
                     "verification_actor")] + [step["page_result"].get("actual"), feedback.get("frame")]))
    if not all(map(_known, [*source.values(), *match.values()])):
        raise ValueError("incomplete-or-private")
    return source, match, batch


def remember_anomaly(*, project, scope, run_id, occurrence_id, reply_id, remember, request_id):
    """Only on a separate, explicit user request for this decision and scope."""
    project = Path(project).resolve(strict=True)
    folder = _path(project, project / "reuse-experiences" / "anomalies")
    guard = _path(project, ProjectLayout(project).run_dir("explore-chrome", run_id) / ".report.lock")
    _check_scope(scope, registration=True)
    if remember is not True or not _known(request_id):
        raise ValueError("explicit-request-required")
    if not guard.parent.is_dir():
        raise ValueError("missing-run")
    with exclusive_file_lock(guard):
        source, match, batch = _facts(project, run_id, occurrence_id)
        if source.get("decision") not in ("defect", "unrelated") or source.get("reply_id") != reply_id:
            raise ValueError("effective-decision-required")
        if scope["module"] != match["module"]:
            raise ValueError("unverified-scope")
        entry = dict(request_id=request_id, scope=scope, source=source, decision=source["decision"], match=match)
        path = _path(project, folder / (_digest(request_id) + ".json"))
        stamp = load_strict_json(path)["remembered_at"] if path.exists() else datetime.now(timezone.utc).isoformat()
        if _time(batch["ended_at"]) > _time(stamp):
            raise ValueError("invalid-source-time")
        document = dict(entry, remembered_at=stamp)
        _publish(path, dict(document, sha256=_digest(document)))
        return dict(document, advisory_only=True, business_attempts_added=0)


def _reason(error):
    # Do not expose exception arguments, raw source labels, paths or page content.
    allowed = {"expired", "incomplete-scope", "incomplete-or-private", "unverified-source-or-impact",
               "conflicting-business-evidence", "ambiguous-or-missing-occurrence", "unverified-event"}
    return str(error) if str(error) in allowed else "unverified-evidence"


_INVALID = (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError)


def _read_entry(project, path):
    entry = load_strict_json(_path(project, path))
    if (entry.pop("sha256") != _digest(entry) or _digest(entry["request_id"]) != path.stem
            or entry["source"]["decision"] != entry["decision"]
            or entry["decision"] not in ("defect", "unrelated") or not _known(entry["request_id"])):
        raise ValueError("invalid-record")
    return entry


def citations(project, scope, run_id, occurrence_id):
    records, reasons = [], []
    result = dict(current=None, match={}, records=records, reasons=reasons, advisory_only=True)
    try:
        project = Path(project).resolve(strict=True)
        current, match, batch = _facts(project, run_id, occurrence_id)
        result.update(current=current, match=match)
        if current["status"] != "pending" or "reply_id" in current:
            reasons.append("current-verdict:" + current["status"])
            return result
        _check_scope(scope, registration=False)
        if match["module"] != scope["module"]:
            reasons.append("mismatch:module")
            return result
        folder = _path(project, project / "reuse-experiences" / "anomalies")
        for path in sorted(folder.glob("*.json")):
            entry = _read_entry(project, path)
            previous = entry["scope"]
            mismatches = [key for key in previous if key != "valid_until" and previous[key] != scope.get(key)]
            mismatches.extend(key for key in match if entry["match"].get(key) != match[key])
            if mismatches:
                reasons.extend("mismatch:" + key for key in mismatches)
                continue
            if "valid_until" in previous and _time(previous["valid_until"]) <= datetime.now(timezone.utc):
                reasons.append("expired")
                continue
            try:
                _check_scope(previous, registration=True)
            except ValueError as error:
                if str(error) != "incomplete-scope":
                    raise
                reasons.append("incomplete-scope")
                continue
            origin = entry["source"]
            stamp = _time(entry["remembered_at"])
            if origin["run_id"] == run_id or _time(batch["started_at"]) <= stamp:
                reasons.append("not-subsequent")
                continue
            old, evidence, original = _facts(project, origin["run_id"], origin["occurrence_id"])
            if origin != old or entry["match"] != evidence or _time(original["ended_at"]) > stamp:
                reasons.append("source-decision-changed")
                records.clear()
                return result
            records.append(entry)
        if len({entry["decision"] for entry in records}) > 1:
            records.clear()
            reasons.append("conflicting-decisions")
        if not records and not reasons:
            reasons.append("no-remembered-decision")
    except _INVALID as error:
        records.clear()
        reasons.append(_reason(error))
    return result
