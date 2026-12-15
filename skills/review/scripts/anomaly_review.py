"""Read pending exploration occurrences independently of business step success."""
import hashlib
import json
from pathlib import Path
import re

from ui_test_core.artifact_layout import EXPLORATION_METHODS, run_leaf
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.stage_origin import report_path
from ui_test_core.strict_json import load_strict_json, loads_strict
from ui_test_core.suite import selected_suite


_UNKNOWN = re.compile(r"^(?:unknown|unverified|none|null|n/a|[-?]+|待确认|未知|不明|未明确)$"
                      r"|未知|不明|未证实|影响待核|无法确定|尚未确认|不确定", re.I)
_PRIVATE = re.compile(r"password|secret|token|cookie|authorization|api[_-]?key|bearer|"
                      r"https?://|[a-z]:[\\/]|[\w.+-]+@[\w.-]+\.\w+|\b1[3-9]\d{9}\b", re.I)


def _label(value):
    if isinstance(value, str) and value.strip() and len(value) <= 500 and not _PRIVATE.search(value):
        return value
    return None


def _key(*parts):
    payload = json.dumps(parts, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def _basis(item, row, observed):
    """A UI selector identifies the observer, not the cause of a toast."""
    labels = {k: _label(item.get(k)) for k in ("source", "impact", "recommendation")}
    signal = item.get("signal_index")
    event = item.get("event_index")
    basis = dict(observed_step_id=observed["step_id"], observed_pointer=observed["pointer"],
                 screenshots=observed["screenshots"], image_missing_reason=_label(item.get("image_missing_reason")),
                 channels=[_label(x) for x in item.get("channels", [])])
    if item.get("source_step_id", row["step_id"]) not in (None, row["step_id"]):
        raise ValueError("E_REVIEW_OCCURRENCE_CONFLICT")
    if "event_index" in item:
        feedback = observed["record"].get("feedback", {})
        if type(event) is not int or not 0 <= event < len(feedback.get("events", [])):
            raise ValueError("E_REVIEW_EVENT_MISSING")
        basis["event_pointer"] = observed["pointer"] + f"/feedback/events/{event}"
        labels["source_ref"] = (_label(feedback["events"][event].get("source"))
                                if item.get("source_step_id") else None)
    elif "signal_index" in item:
        technical = observed["record"].get("technical", {})
        if type(signal) is not int or not 0 <= signal < len(technical.get("signals", [])):
            raise ValueError("E_REVIEW_SIGNAL_MISSING")
        basis["signal_pointer"] = observed["pointer"] + f"/technical/signals/{signal}"
        labels["source_ref"] = _label(technical["signals"][signal].get("source"))
    elif (("source_step_id" in item and not item["source_step_id"])
          or re.match(r"^(?:toast|notification|message|modal|dialog|alert)(?:\s|$)", labels["source"] or "")
          or labels["source"] in {"页面脚本", "控制台", "未归属网络"}):
        labels["source_ref"] = None
    return labels, basis


def _linked_observer(document, records, row, item):
    """Resolve the approved receiving Packet, even when both cases use the same step ID."""
    def require(ok):
        if not ok:
            raise ValueError("E_REVIEW_OCCURRENCE_CONFLICT")

    case = document["cases"][int(row["pointer"].split("/")[2])]
    call = case.get("linked_call") or {}
    index, links = call.get("index"), document.get("linked_calls", [])
    require(type(index) is int and 0 <= index < len(links))
    link = links[index]
    source = link.get(call.get("role"))
    owner = {k: row[k] for k in ("case_id", "branch_id", "attempt_ref")}
    require(source == dict(owner, packet_id=item.get("source_packet_id")) and item["source"] == "迟到自然响应")
    matches = [link[role] for role in ("caller", "callee")
               if link[role]["packet_id"] == item.get("observed_packet_id")]
    require(len(matches) == 1)
    target = matches[0]
    observed = records.get((row["run_id"], target["case_id"], target["branch_id"],
                            target["attempt_ref"], item.get("observed_step_id")))
    require(observed and observed["record"].get("sequence", 0) > row["record"].get("sequence", 0))
    peer = document["cases"][int(observed["pointer"].split("/")[2])]
    peer_link = peer.get("linked_call") or {}
    require(peer_link.get("index") == index and link.get(peer_link.get("role")) == target)
    ref = dict(source, run_id=row["run_id"], action_receipt_ref=row["record"].get("action_receipt_ref"))
    events = observed["record"].get("technical", {}).get("late_responses", [])
    indices = [i for i, event in enumerate(events)
               if event.get("source_ref") == ref and event.get("source_step_id") == row["step_id"]
               and event.get("request_index") == item.get("request_index")
               and event.get("offset_ms") == item.get("offset_ms")]
    require(ref["action_receipt_ref"] and len(indices) == 1)
    return observed, dict(observed_packet_id=target["packet_id"], observed_case_id=target["case_id"],
                          observed_branch_id=target["branch_id"], observed_attempt_ref=target["attempt_ref"],
                          event_pointer=observed["pointer"] + f"/technical/late_responses/{indices[0]}")


def _collect(document, index, evidence):
    records, gaps = {}, []
    for row in index["steps"]:
        _, _, case, _, step = row["pointer"].split("/")
        record = document["cases"][int(case)]["steps"][int(step)]
        records[tuple(row[k] for k in evidence.IDENTITY)] = dict(**row, record=record)
    occurrences, verdicts = {}, {}
    for owner, row in records.items():
        record = row["record"]
        if "findings" not in record and "feedback" not in record and "technical" not in record:
            gaps.append(dict(pointer=row["pointer"], reason="monitoring-not-recorded"))
        for pos, item in enumerate(record.get("findings", [])):
            ref = row["pointer"] + f"/findings/{pos}"
            identity = item.get("occurrence_id")
            if identity and verdicts.setdefault(identity, item.get("status")) != item.get("status"):
                raise ValueError("E_REVIEW_OCCURRENCE_CONFLICT")
            if item.get("status") in ("failed", "note", "insufficient"):
                continue
            if item.get("status") != "pending":
                gaps.append(dict(pointer=ref, reason="unknown-verdict"))
                continue
            if not identity:
                gaps.append(dict(pointer=ref, reason="missing-occurrence-id"))
                continue
            occurrence = evidence.safe_identity(identity)
            extra = {}
            if "observed_packet_id" in item or "source_packet_id" in item:
                observed, extra = _linked_observer(document, records, row, item)
            else:
                observed = records.get((*owner[:-1], item.get("observed_step_id", row["step_id"])))
            if not observed or any(item.get(k, row[k]) != row[k] for k in evidence.IDENTITY):
                raise ValueError("E_REVIEW_OCCURRENCE_CONFLICT")
            labels, basis = _basis(item, row, observed)
            basis.update(extra)
            if occurrence in occurrences:
                prior = occurrences[occurrence]
                if (any(prior[k] != row[k] for k in evidence.IDENTITY)
                        or prior["labels"] != labels or prior["observed_step_id"] != observed["step_id"]
                        or prior["evidence"][0]["observed_pointer"] != observed["pointer"]):
                    raise ValueError("E_REVIEW_OCCURRENCE_CONFLICT")
                member = prior
            else:
                member = {k: row[k] for k in evidence.IDENTITY}
                member.update(occurrence_id=occurrence, source_pointer=ref, status=item["status"],
                              observed_step_id=observed["step_id"], step_pointer=row["pointer"],
                              step_status=row["status"], page_status=_label((record.get("page_result") or {}).get("status")),
                              labels=labels, evidence=[])
                occurrences[occurrence] = member
            member["evidence"].append(dict(source_pointer=ref, **basis))
    return list(occurrences.values()), gaps


def _groups(run, members):
    result = {}
    for member in members:
        labels = member["labels"]
        known = all(v and not _UNKNOWN.search(v.strip()) for v in labels.values())
        key = tuple(labels.items()) if known else member["occurrence_id"]
        group = result.setdefault(key, dict(**labels, mergeable=known, representative=member, members=[]))
        group["members"].append(member)
    for group in result.values():
        rows = group["members"]
        group.update(count=len(rows), case_ids=list(dict.fromkeys(r["case_id"] for r in rows)),
                     group_id=_key(run, sorted(r["occurrence_id"] for r in rows)))
    return list(result.values())


def _from_report(source):
    """Match a registered report or module link. Never execute HTML or follow its links."""
    if source.parent.parent.name != "report" or not source.is_file():
        raise ValueError("E_REVIEW_STAGE_REQUIRED")
    root = source.parents[2]
    validate_existing_path_containment(root, source)
    ref = source.relative_to(root).as_posix()
    matches = []
    for path in (root / "运行").glob("[xm]*/stage.json"):
        validate_existing_path_containment(root, path)
        try:
            record = load_strict_json(path)
        except ValueError:
            continue  # Unrelated damaged registrations do not identify this report.
        if not isinstance(record, dict):
            continue
        owner = record.get("report_owner") or {}
        if not isinstance(owner, dict):
            continue
        entries = owner.get("entry_refs")
        if ref == record.get("report_ref") or (isinstance(entries, list) and ref in entries):
            matches.append((path, record, owner))
    if len(matches) != 1:
        raise ValueError("E_REVIEW_STAGE_AMBIGUOUS_OR_MISSING")
    stage, record, owner = matches[0]
    if not owner.get("sha256"):
        raise ValueError("E_REVIEW_REPORT_UNSEALED")
    target = report_path(stage.parent, record["stage_type"], record["stage_id"])
    if not target.is_file():
        raise ValueError("E_REVIEW_REPORT_MISSING")
    if target != source:
        from importlib import import_module
        package = selected_suite().load_package("execution-report")
        redirect = import_module(package.__name__ + ".module_report").redirect
        if source.read_bytes() not in (redirect(root, target, corrected=c).encode() for c in (False, True)):
            raise ValueError("E_REVIEW_REPORT_LINK")
    return stage


def _original(source):
    source = Path(source).absolute()
    if source.suffix.lower() == ".html":
        source = _from_report(source)
    if source.is_dir():
        source = source / "observations.json"
    if source.name not in ("stage.json", "observations.json"):
        raise ValueError("E_REVIEW_STAGE_REQUIRED")
    folder = source.parent
    original = folder / "observations.json"
    stage = folder / "stage.json"
    validate_existing_path_containment(folder, original)
    run = None
    if source == stage or stage.is_file():
        validate_existing_path_containment(folder, stage)
        record = load_strict_json(stage)
        run = record["stage_id"]
        if (record["stage_type"] not in EXPLORATION_METHODS or not run or
                (folder.parent.name == "运行" and folder.name != run_leaf(record["stage_type"], run))):
            raise ValueError("E_REVIEW_STAGE_IDENTITY")
    return original, run


def original_view(source):
    """Read a single registered report, stage directory, stage.json or observations.json."""
    source, expected = _original(source)
    raw = source.read_bytes()
    document = loads_strict(raw.decode("utf8"))
    if expected and document.get("run_id") != expected:
        raise ValueError("E_REVIEW_STAGE_IDENTITY")
    if document.get("stage") not in EXPLORATION_METHODS:
        raise ValueError("E_REVIEW_EXPLORATION_REQUIRED")
    if expected and load_strict_json(source.parent / "stage.json")["stage_type"] != document["stage"]:
        raise ValueError("E_REVIEW_STAGE_IDENTITY")
    evidence = selected_suite().load_package("evidence")
    index = evidence.build_index(source, allow_empty_attempts=document["stage"] == "midscene")
    digest = hashlib.sha256(raw).hexdigest()
    if index["source_sha256"] != digest:
        raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
    return indexed_view(document, index, evidence)


def indexed_view(document, index, evidence):
    digest = index["source_sha256"]
    members, gaps = _collect(document, index, evidence)
    groups = _groups(document["run_id"], members)
    schema = ("ui-test.chrome-anomaly-review.v1" if document["stage"] == "explore-chrome"
              else "ui-test.midscene-anomaly-review.v1")
    return dict(schema_version=schema, stage=document["stage"], run_id=document["run_id"],
                source_sha256=digest, groups=groups, group_count=len(groups),
                occurrence_count=len(members), gaps=gaps), document
