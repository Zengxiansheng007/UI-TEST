"""Versioned hand-off for two reads by the same independent business reviewer."""
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import unquote

from ui_test_core.strict_json import load_strict_json
from .business_step import public_inputs
from .generate_report import scan_sensitive
from .image_viewer import local_io_path


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2).encode()


def digest(data):
    return sha256(data).hexdigest()


def fields(source, *names):
    if not isinstance(source, dict):
        return {}
    return {key: source[key] for key in names if isinstance(source.get(key), (str, bool, float, int))}


def expected_text(fact):
    """Some expect-only observations store the fallback check as JSON, including selectors."""
    raw = fact.get("expected_result")
    if not isinstance(raw, str) or not raw.lstrip().startswith("{"):
        return
    try:
        spec = json.loads(raw)
    except ValueError:
        return
    if not isinstance(spec, dict):
        return
    if "selector" in spec:
        fact["expected_result"] = fields(spec, "visible", "value", "text", "label")
    elif any(k in spec for k in ("control", "visible", "response")):
        fact["expected_result"] = {key: fields(spec[key], "text", "label", "value", "field")
                                   for key in ("control", "visible", "response") if isinstance(spec.get(key), dict)}


def typed_reads(fact, step):
    """Take only typed observations. A locator diagnostic can have actual text but no key."""
    for name, item in (("initial_readback", step.get("first_attempt") or {}), ("expect_readback", step)):
        read = item.get("readback") or {}
        if read.get("key") in ("visible", "text", "value") and isinstance(read.get("actual"), (str, bool)):
            fact[name] = fields(read, "key", "actual")
    actual = (step.get("control_result") or {}).get("actual")
    if isinstance(actual, dict):
        values = fields(actual, "label", "value")
        for key in ("label", "value"):
            if key in actual and actual[key] is None:
                values[key] = None
        if values:
            control = fields(step.get("control"), "label", "accessible_name")
            label = control.get("label") or control.get("accessible_name")
            if label:
                values.setdefault("label", label)
            fact["control_readback"] = values


def interactive_facts(fact, step, references):
    """Only observed scalars, never the write proof, conclusions or raw body."""
    signals = step.get("signals") or {}
    if (step.get("monitoring") or {}).get("source") == "conflict":
        return
    for index, frame in enumerate(signals.get("feedback", [])):
        channels = frame.get("channels", [])
        for event in frame.get("events", []):
            if not event.get("visible"):
                continue
            item = fields(event, "text", "at_ms", "change", "node")
            channel = event.get("channel")
            if type(channel) is int and 0 <= channel < len(channels):
                item.update(fields(channels[channel], "kind"))
            fact.setdefault("visible_feedback", []).append(dict(item, frame_index=index))
    if signals.get("native"):
        fact["native"] = fields(signals["native"], "type", "at")
    for signal in (signals.get("technical") or {}).get("signals", []):
        item = fields(signal, "http_status")
        item["channels"] = [v for v in signal.get("channels", []) if v in
                            ("pageerror", "error", "log", "info", "warning", "debug", "failed", "cancelled", "http")]
        item["offsets_ms"] = [v for v in signal.get("offsets_ms", []) if type(v) in (float, int)]
        fact.setdefault("technical_signals", []).append(item)
    # Only the approved writes and requests actually referenced by a later
    # event are needed. Preserve source order and do not duplicate a write.
    requests = {}
    writes = (step.get("write") or {}).get("traffic", [])
    write_indices = {row["index"] for row in writes if type(row.get("index")) is int}
    for row in signals.get("traffic", []):
        index = row.get("index")
        if type(index) is int and (index in write_indices or (step.get("step_id"), index) in references):
            requests.setdefault(index, row)
    for position, row in enumerate(writes):
        # Legacy write receipts may lack both a signals array and request indices.
        index = row.get("index")
        requests.setdefault(index if type(index) is int else ("write", position), row)
    # A verified non-dispatch can coexist with matches from the snapshot
    # refresh. Keep their timestamps and source indices outside direct proof.
    actions = step.get("subactions") or []
    terminal = actions[-1] if actions else {}
    if (writes and step.get("write_state") == "not-dispatched"
            and terminal.get("dispatch_outcome") == "not-dispatched"
            and terminal.get("action_receipt_ref") and terminal.get("actor") == "chrome-devtools-mcp"):
        fact["tool_dispatch"] = "not-dispatched"
    for row in requests.values():
        event = fields(row, "index", "method", "started_at", "response_at", "ended_at", "transport",
                       "http_status", "accepted")
        if fact.get("tool_dispatch") == "not-dispatched" and row.get("index") in write_indices:
            fact.setdefault("unattributed_requests", []).append(event)
        else:
            fact.setdefault("response", {}).setdefault("events", []).append(event)
    for row in signals.get("late_responses", []):
        event = fields(row, "source_step_id", "request_index", "response_at", "ended_at", "http_status", "accepted", "transport")
        fact.setdefault("late_responses", []).append(event)


def readback_reference(cases, step):
    """Expose only the stable ID and bound read steps, never the executor's conclusion."""
    closure = step.get("reconciliation")
    if not isinstance(closure, dict) or closure.get("basis") != "durable_readback":
        return None
    write = step.get("write")
    pending = write.get("pending_readback") if isinstance(write, dict) else None
    ids, identity = closure.get("steps"), closure.get("object_id")
    start = step.get("sequence")
    if (not isinstance(pending, dict) or not nonempty(identity) or pending.get("object_id") not in (None, identity)
            or type(start) is not int or start < 1 or not isinstance(ids, list) or not ids
            or not all(nonempty(key) for key in ids) or len(set(ids)) != len(ids) or pending.get("steps") != ids
            or not nonempty(write.get("id")) or closure.get("id") != write["id"]
            or not nonempty(write.get("subject")) or closure.get("subject") != write["subject"]):
        return None
    # A suffix can cross case boundaries. Resolve each reference to exactly one observation.
    linked = [row for case in cases for row in case["steps"] if row.get("step_id") in ids]
    if len(linked) != len(ids) or any(type(row.get("sequence")) is not int for row in linked):
        return None
    linked.sort(key=lambda row: row["sequence"])
    for offset, row in enumerate(linked, 1):
        if (row["sequence"] != start + offset or row["step_id"] != ids[offset-1] or row.get("write")
                or row.get("object_ref") != write["subject"] or row.get("verification_actor") != "playwright"
                or not fields(row.get("page_result"), "actual")):
            return None
    records = [row.get("source_record") for row in [step, *linked]]
    if (not all(isinstance(ref, dict) and nonempty(ref.get("file")) and nonempty(ref.get("sha256")) for ref in records)
            or closure.get("prior_records") != records[:-1] or closure.get("final_record") != records[-1]):
        return None
    return dict(object_id=identity, step_ids=list(ids))


def review_material(cases, *, exploration=True):
    """Whitelist raw facts only. Keep the verdicts on the coordinator's side."""
    owners, steps, original = [], [], []
    references = {(r["source_step_id"], r["request_index"])
                  for case in cases for step in case["steps"]
                  if (step.get("monitoring") or {}).get("source") != "conflict"
                  for r in (step.get("signals") or {}).get("late_responses", [])
                  if isinstance(r.get("source_step_id"), str) and type(r.get("request_index")) is int}
    for i, case in enumerate(cases, 1):
        anchor = f"case-{i}"
        owner = fields(case, "case_id", "branch_id", "attempt_ref")
        owner.setdefault("case_id", case.get("node_id") or anchor)
        owner.setdefault("attempt_ref", case.get("run_id") or anchor)
        owners.append(dict(owner, anchor=anchor))
        verdict = dict(anchor=anchor, **fields(case, "status", "final_passed", "progress"))
        pending = [dict(anchor=f"{anchor}-step-{j}", **fields(row, "occurrence_id", "source", "impact",
                                                              "recommendation", "status"))
                   for j, step in enumerate(case["steps"], 1) for row in step.get("findings", [])
                   if row.get("status") == "pending"]
        if pending:
            verdict["pending_findings"] = pending
            if case.get("attempt_progress") == "complete" and verdict.get("final_passed") is False:
                from ui_test_core.suite import selected_suite
                if selected_suite().load_package("review").passed_without_extras(case):
                    verdict.update(business_status="passed", final_reason="pending_extra_findings")
        original.append(verdict)
        planned = {s["step_id"]: s for s in case.get("planned_steps", [])}
        for j, step in enumerate(case["steps"], 1):
            ref = f"{anchor}-step-{j}"
            spec = planned.get(step.get("step_id"), step)
            fact = fields(step, "step_id", "action", "expected_result")
            fact.update(fields(spec, "action", "expected_result"))
            # Unlike expectations, observed inputs can never come from the plan.
            if exploration and (inputs := public_inputs(step)) is not None:
                reserved = {"status", "reason", "verdict", "final_passed", "actual_result", "decision",
                            "recommendation", "判定", "原判", "执行结论", "实际结果"}
                visible = {k: v for k, v in inputs.items() if k.strip().casefold() not in reserved}
                if visible or not inputs:
                    fact["business_data"] = visible
            expected_text(fact)
            typed_reads(fact, step)
            fact.update(anchor=ref, owner=anchor, images=[])
            fact.update(fields(step, "operation", "recorded", "reference_only"))
            fact.update(fields(step.get("timing"), "started_at"))
            fact.update(fields(step.get("interval"), "started_at", "ended_at"))
            fact.update(fields(case.get("chronology", {}).get(j, {}), "sequence", "started_at", "ended_at"))
            fact.update(fields(step.get("write_result") or step.get("prior_write"), "object_id"))
            if exploration and (reference := readback_reference(cases, step)):
                fact["readback_reference"] = reference
            before = fields(step.get("before_readback"), "actual")
            if before:
                fact["before_readback"] = before["actual"]
            presentation = fields(step.get("presentation"), "text", "at_ms")
            if presentation:
                fact["presentation"] = presentation
            feedback = step.get("feedback")
            if isinstance(feedback, dict):
                visible = [fields(e, "text", "at_ms", "change") for e in feedback.get("events", [])
                           if e.get("visible") and e.get("text")]
                if visible:
                    fact["visible_feedback"] = visible
            page = step.get("page_result") or {}
            if "actual" in fields(page, "actual"):
                fact["readback"] = page["actual"]
            response = step.get("interface_result") or {}
            observed = fields(response, "http_status", "field", "actual", "accepted", "object_id", "response_object")
            if isinstance(response, dict) and response.get("events"):
                observed["events"] = [fields(event, "start_ms", "response_ms", "end_ms", "http_status", "accepted")
                                      for event in response["events"]]
            if observed:
                fact["response"] = observed
            late = (step.get("technical") or {}).get("late_responses") or []
            if late and not (step.get("signals") or {}).get("late_responses"):
                fact["late_responses"] = [fields(r, "source_step_id", "http_status", "accepted",
                                                 "object_id", "response_object") for r in late]
            interactive_facts(fact, step, references)
            steps.append(fact)
            original.append(dict(anchor=ref, **fields(step, "status")))
    steps.sort(key=lambda r: r.get("sequence", float("inf")))
    return dict(cases=owners, steps=steps, original=original)


def review_version(document, index, summary):
    # Refreshing the validation badge is not a new execution or a correction.
    body = re.sub(r'<strong id="validation-status">[^<]*</strong>', "", document, count=1)
    from .review_panel import STAMP, bind_decisions, journal, strip_progress
    material = strip_progress(body)
    version = digest(encoded([digest(material.encode()), index, summary]))
    # Older reports stamped even an unresolved deferral. Only reconcile a genuine
    # full-history stamp to an exact original receipt, never across a body/index
    # change or in preference to an opinion already issued for the stored edition.
    if STAMP.search(material):
        log = journal(document)
        received = {event["result"]["version"] for event in log["events"]}
        old = "<!--decisions:" + digest(encoded(log["history"])) + "-->"
        if version not in received and STAMP.findall(material) == [old]:
            canonical = bind_decisions(material, log)
            if canonical != material:
                prior = digest(encoded([digest(canonical.encode()), index, summary]))
                if prior in received:
                    return prior
    return version


def _versioned_facts(material, summary, batch):
    """Add approved targets and observed values, without leaking verdicts into a first read."""
    from .business_step import authentication
    rows = {r["anchor"]: r for r in material["steps"]}
    original = {r["anchor"]: r for r in material["original"]}
    for case, result, source in zip(material["cases"], summary["cases"], batch["cases"], strict=True):
        if not (assessment := result.get("assessment")):
            continue
        if any(case.get(k) != source.get(k) for k in ("case_id", "branch_id", "attempt_ref")):
            raise ValueError("E_BUSINESS_REVIEW_SOURCE")
        owner = case["anchor"]
        requirements = {r["step_id"]: r for r in source["original_requirements"]["steps"]}
        facts = {r["step_id"]: r for r in source["steps"]}
        current = {r["step_id"]: r for r in assessment["steps"]}
        original[owner]["business_status"] = assessment["business"]
        for anchor, row in rows.items():
            if row["owner"] != owner or row.get("step_id") not in current:
                continue
            sid = row["step_id"]
            step = facts.get(sid, {})
            if authentication(step) or authentication(requirements[sid]):
                continue
            observed = current[sid]
            row.update(fields(step, "object_id", "object_ref", "action_actor", "observation_actor",
                              "verification_actor", "started_at", "ended_at"))
            row["requirement_source"] = assessment["source"]
            row["requirement_action"] = requirements[sid]["action"]
            specs = {c["id"]: c for c in requirements[sid].get("result_checks", [])}
            assertions = []
            for check in observed["checks"]:
                if check["id"] in specs:
                    target = fields(specs[check["id"]], "area", "target", "label", "attribute", "write_level")
                    target.update(fields(check, "id", "kind", "expected", "compare", "actual"))
                    assertions.append(target)
            row["assertions"] = assertions
            original[anchor]["business_status"] = observed["business"]


def snapshot(delivery, *, include_images=False):
    path = Path(delivery["evidence_index"]).resolve(strict=True)
    root = path.parent
    report = Path(delivery["report_html"]).resolve(strict=True)
    summary = Path(delivery["execution_summary"]).resolve(strict=True)
    if path.name != "evidence-index.json" or summary != root / "execution-summary.json":
        raise ValueError("E_BUSINESS_REVIEW_SOURCE")
    index = load_strict_json(path)
    material = index["review_material"]
    saved = load_strict_json(summary)
    current = review_version(report.read_bytes().decode(), index, saved)
    if current != delivery["review_version"]:
        raise ValueError("E_BUSINESS_REVIEW_VERSION")
    source = None
    if material.get("observation_sha256"):
        source = Path(delivery["observations"]).resolve(strict=True)
        if source.name != "observations.json" or digest(source.read_bytes()) != material["observation_sha256"]:
            raise ValueError("E_BUSINESS_REVIEW_SOURCE")
        if "assessment_summary" in saved and not include_images:
            _versioned_facts(material, saved, load_strict_json(source))
    rows = {row["anchor"]: row for row in material["steps"]}
    originals = {}
    from .review_repairs import review_images
    images = review_images(source, index)
    linked = {r["history"]["repair_anchor"] for r in images if r.get("history")}
    for n, image in enumerate(images, 1):
        row = rows[image["anchor"].rsplit("-image-", 1)[0]]
        step_anchor = row["anchor"]
        case = next((item for item in material["cases"] if item["anchor"] == row["owner"]), None)
        if (not case or any(image.get(k) != case.get(k) for k in ("case_id", "branch_id", "attempt_ref")
                            if image.get(k) is not None)
                or image.get("step_id") != row.get("step_id")):
            raise ValueError("E_BUSINESS_REVIEW_IMAGE_OWNER: " + step_anchor)
        picture = fields(image, "captured_at", "full_page", "object_ref")
        if image.get("history") or image["anchor"] in linked:
            picture["anchor"] = image["anchor"]
        if image.get("history"):
            picture["history"] = image["history"]
        if image.get("revisit_of"):
            picture["revisit"] = fields(image["revisit"], "object_ref", "version", "result")
        if (image.get("support") == "context" or image.get("moment_ref") in ("before", "locator")
                or image.get("point") == "locator"):
            picture["support"] = "context"
        if image.get("point") in ("before", "locator", "after", "pre_submit", "notice", "receipt", "final", "query"):
            picture["point"] = image["point"]
        row["images"].append(picture)
        if not image.get("href"):
            picture["available"] = False
            if image.get("rejected_original"):
                path = Path(image["rejected_original"])
                raw = local_io_path(path).read_bytes()
                if digest(raw) != image["sha256"]:
                    raise ValueError("E_BUSINESS_REVIEW_IMAGE")
                # Retain rejected originals for inspection, but never as a direct evidence reference.
                suffix = path.suffix.lower()
                name = f"{n:04d}" + (suffix if suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"} else ".png")
                picture["rejected_file"] = name
                originals[name] = raw
            continue
        path = (report.parent / unquote(image["href"])).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("E_BUSINESS_REVIEW_IMAGE")
        data = local_io_path(path).read_bytes()
        if digest(data) != image["sha256"].removeprefix("sha256:").lower():
            raise ValueError("E_BUSINESS_REVIEW_IMAGE: " + step_anchor)
        suffix = path.suffix.lower()
        name = f"{n:04d}" + (suffix if suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"} else ".png")
        picture.update(file=name, sha256=digest(data))
        originals[name] = data
    blind = dict(version=current, cases=material["cases"], steps=material["steps"])
    if scan_sensitive(blind) or scan_sensitive(material["original"]):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    from .review_scope import restrict
    blind, originals, images, original = restrict(
        delivery, "appearance" if include_images else "business", blind, originals, images, material["original"])
    result = blind, originals, original
    return (*result, images) if include_images else result


def write_new(path, data):
    with local_io_path(path).open("xb") as target:
        target.write(data)


def prepare_business_review(delivery, directory):
    """Only the returned blind directory may be passed to the first reader."""
    blind, images, _ = snapshot(delivery)
    folder = Path(directory).resolve()
    stage = Path(delivery["evidence_index"]).resolve().parent
    if folder.is_relative_to(stage.parents[1] if stage.parent.name == "运行" else stage):
        raise ValueError("E_BUSINESS_REVIEW_OUTPUT")
    folder.mkdir(parents=True, exist_ok=False)
    target = folder / "input"
    target.mkdir()
    for name, data in images.items():
        write_new(target / name, data)
    write_new(target / "facts.json", encoded(blind))
    return dict(blind=str(target / "facts.json"), version=blind["version"])


VERDICTS = {"passed", "failed", "insufficient", "not_executed", "referenced"}
DIFFERENCES = {"agree", "false_pass", "false_fail", "missing_evidence", "other"}


def nonempty(text):
    return isinstance(text, str) and bool(text.strip())


def validate_opinion(input_data, opinion, *, seal=None):
    first = seal is None
    expected = {"version", "cases", "steps"} if first else {"version", "cases", "steps", "seal"}
    if (not isinstance(opinion, dict) or set(opinion) != expected or opinion.get("seal") != seal
            or opinion["version"] != input_data["version"] or scan_sensitive(opinion)):
        raise ValueError("E_BUSINESS_REVIEW_OPINION")
    refs = {case["anchor"]: set() for case in input_data["cases"]}
    direct = set()
    for step in input_data["steps"]:
        anchor = step["anchor"]
        available = set(step) - {"anchor", "owner"}
        available.update(image["file"] for image in step["images"] if image.get("file"))
        refs[anchor] = {anchor + "/" + field for field in available}
        refs[step["owner"]].update(refs[anchor])
        direct.update(anchor + "/" + key for key in ("readback", "response", "late_responses",
                                                      "visible_feedback", "presentation", "before_readback",
                                                        "technical_signals", "native")
                      if key in step)
        if any("actual" in row for row in step.get("assertions", [])):
            direct.add(anchor + "/assertions")
        if "expect_readback" in step:
            direct.add(anchor + "/expect_readback")
        control = step.get("control_readback", {})
        if control.get("value" if "value" in control else "label") is not None:
            direct.add(anchor + "/control_readback")
        for image in step["images"]:
            if (image.get("file") and image.get("support", "direct") == "direct"
                    and image.get("point") not in ("before", "locator", "pre_submit")
                    and image.get("full_page") is not False):
                direct.update((anchor + "/" + image["file"], anchor + "/images"))
    for key in ("cases", "steps"):
        required = {item["anchor"] for item in input_data[key]}
        rows = opinion[key]
        if not isinstance(rows, list) or len(rows) != len(required):
            raise ValueError("E_BUSINESS_REVIEW_COVERAGE")
        for item in rows:
            anchor = item.get("anchor") if isinstance(item, dict) else None
            names = {"anchor", "basis", "verdict", "evidence"} if first else {"anchor", "basis", "difference"}
            if (not nonempty(anchor) or anchor not in required or set(item) != names
                    or not nonempty(item["basis"])):
                raise ValueError("E_BUSINESS_REVIEW_COVERAGE")
            required.remove(anchor)
            if first:
                evidence = item["evidence"]
                if (not nonempty(item["verdict"]) or item["verdict"] not in VERDICTS
                        or not isinstance(evidence, list) or not evidence and refs[anchor]
                        or any(not nonempty(r) or r not in refs[anchor] for r in evidence)
                        or item["verdict"] in {"passed", "failed"} and direct.isdisjoint(evidence)):
                    raise ValueError("E_BUSINESS_REVIEW_EVIDENCE")
            elif not nonempty(item["difference"]) or item["difference"] not in DIFFERENCES:
                raise ValueError("E_BUSINESS_REVIEW_DIFFERENCE")


def verify_input(delivery, folder):
    blind, images, original = snapshot(delivery)
    target = folder / "input"
    # Previously sealed blind packets omitted image object references. Only
    # reuse their exact recorded bytes, never downgrade a new first read.
    seal = folder / "sealed.json"
    if seal.is_file() and not seal.is_symlink():
        stored = load_strict_json(seal)
        if isinstance(stored, dict) and stored.get("input_sha256") != digest(encoded(blind)):
            # Old, already sealed packets did not describe locator images.
            # Only accept their byte-exact shape, never weaken a new first read.
            for step in blind["steps"]:
                for image in step["images"]:
                    image.pop("support", None)
                    if image.get("point") == "locator":
                        image.pop("point")
            if digest(encoded(blind)) != stored.get("input_sha256"):
                for step in blind["steps"]:
                    for image in step["images"]:
                        image.pop("object_ref", None)
            if digest(encoded(blind)) != stored.get("input_sha256"):
                raise ValueError("E_BUSINESS_REVIEW_INPUT")
    expected = dict(images, **{"facts.json": encoded(blind)})
    if (not target.is_dir() or target.is_symlink() or set(p.name for p in target.iterdir()) != set(expected)
            or any((target / name).is_symlink() or local_io_path(target / name).read_bytes() != data
                   for name, data in expected.items())):
        raise ValueError("E_BUSINESS_REVIEW_INPUT")
    return blind, original


def preserve(path, data):
    """A retry may only return byte-identical material."""
    content = encoded(data)
    try:
        write_new(path, content)
    except FileExistsError:
        if path.is_symlink() or local_io_path(path).read_bytes() != content:
            raise ValueError("E_BUSINESS_REVIEW_CONFLICT") from None


def sealed_input(blind, opinion, reviewer):
    if not nonempty(reviewer) or scan_sensitive(reviewer):
        raise ValueError("E_BUSINESS_REVIEW_REVIEWER")
    validate_opinion(blind, opinion)
    return dict(reviewer=reviewer, input_sha256=digest(encoded(blind)), initial=opinion)


def seal_business_review(delivery, directory, opinion, *, reviewer):
    """The coordinator records a real context ID and its actual reply. No self-certification."""
    folder = Path(directory).resolve()
    blind, original = verify_input(delivery, folder)
    first = sealed_input(blind, opinion, reviewer)
    path = folder / "sealed.json"
    preserve(path, first)
    seal = digest(encoded(first))
    if digest(path.read_bytes()) != seal:
        raise ValueError("E_BUSINESS_REVIEW_SEAL")
    comparison = folder / "compare.json"
    preserve(comparison, dict(version=blind["version"], seal=seal, initial=opinion, original=original))
    return dict(compare=str(comparison), seal=seal, version=blind["version"])


def complete_business_review(delivery, directory, opinion, *, reviewer):
    """Validate the two independent reads, without altering reports or source evidence."""
    folder = Path(directory).resolve()
    blind, original = verify_input(delivery, folder)
    path, comparison = folder / "sealed.json", folder / "compare.json"
    if any(p.is_symlink() or not p.is_file() for p in (path, comparison)):
        raise ValueError("E_BUSINESS_REVIEW_SEAL")
    first = load_strict_json(path)
    if not isinstance(first, dict) or first != sealed_input(blind, first.get("initial"), reviewer):
        raise ValueError("E_BUSINESS_REVIEW_REVIEWER")
    seal = digest(encoded(first))
    release = dict(version=blind["version"], seal=seal, initial=first["initial"], original=original)
    if digest(path.read_bytes()) != seal or comparison.read_bytes() != encoded(release):
        raise ValueError("E_BUSINESS_REVIEW_SEAL")
    validate_opinion(blind, opinion, seal=seal)
    # Only explicit opposites are mechanically decidable. Do not infer a verdict from completion.
    recorded = {row["anchor"]: row for row in original}
    for key in ("steps", "cases"):
        initial = {row["anchor"]: row["verdict"] for row in first["initial"][key]}
        for item in opinion[key]:
            anchor = item["anchor"]
            prior = recorded[anchor]
            if prior.get("final_reason") == "pending_extra_findings":
                if (item["difference"] == "false_fail"
                        or item["difference"] == "agree" and initial[anchor] == "failed"):
                    raise ValueError("E_BUSINESS_REVIEW_CONTRADICTION: " + anchor)
                continue
            if item["difference"] != "agree" or initial[anchor] not in {"passed", "failed"}:
                continue
            opposite = "failed" if initial[anchor] == "passed" else "passed"
            if "business_status" in prior:
                if prior["business_status"] == opposite:
                    raise ValueError("E_BUSINESS_REVIEW_CONTRADICTION: " + anchor)
                continue
            if (prior.get("status") == opposite
                    or prior.get("final_passed") is (opposite == "passed")):
                raise ValueError("E_BUSINESS_REVIEW_CONTRADICTION: " + anchor)
    issues = [row["anchor"] for key in ("cases", "steps") for row in opinion[key]
              if row["difference"] != "agree"]
    gaps = [row["anchor"] for key in ("cases", "steps") for row in first["initial"][key]
            if row["verdict"] == "insufficient"]
    result = dict(**release, reviewer=reviewer, comparison=opinion, issues=issues, gaps=gaps,
                  state="issues" if issues or gaps else "checked",
                  coverage={key: len(opinion[key]) for key in ("cases", "steps")})
    preserve(folder / "business.json", result)
    return result
