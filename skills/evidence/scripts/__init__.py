"""Project redacted step evidence from original Midscene or Playwright records."""
import base64
import hashlib
from ui_test_core.artifact_layout import EXPLORATION_STAGES
from pathlib import Path
import re

from ui_test_core.case_contracts import canonical_hash, validate_document
from ui_test_core.stage_delivery import formal_step
from ui_test_core.strict_json import loads_strict


VERSION = "ui-test.step-evidence.v1"
IDENTITY = ("run_id", "case_id", "branch_id", "attempt_ref", "step_id")
DIAGNOSTICS = {"locator_drift", "stale_source", "data_stale", "browser_disconnected",
               "environment_unavailable", "business_assertion_mismatch", "contract_mismatch",
               "permission_denied", "timeout"}
SENSITIVE = re.compile(r"password|secret|token|cookie|authorization|api[_-]?key|bearer", re.I)


def safe_identity(value):
    if (not isinstance(value, str) or not re.fullmatch(r"[\w./:-]{1,180}", value)
            or SENSITIVE.search(value) or ".." in value or value.startswith("/")):
        raise ValueError("E_STEP_IDENTITY")
    return value


def network_summary(fact, owner, session):
    """Only matched, current-session observations qualify as network evidence."""
    if not isinstance(fact, dict) or not session or not (
            fact.get("source") == "page-response" and fact.get("session_id") == session
            and fact.get("run_id") == owner["run_id"] and fact.get("request_matched") is True
            and fact.get("response_matched") is True and type(fact.get("status")) is int
            and 100 <= fact["status"] <= 599
            and all(fact.get(k, v) == v for k, v in owner.items())):
        return None
    return {"source": "page-response", "status": fact["status"],
            "evidence_ref": safe_identity(fact.get("evidence_ref"))}


def chrome_write_summary(case, step, pointer):
    """Use only a same-document, uniquely matched passive response from this write."""
    binding, document = case.get("browser_binding") or {}, step.get("document") or {}
    receipt, write = step.get("interface_result") or {}, step.get("write_result") or {}
    timing = step.get("timing") or {}
    request, response = timing.get("request_ms"), timing.get("response_ms")
    identity = {key: binding.get(key) for key in ("url", "timeOrigin")}
    status, obj = receipt.get("http_status"), write.get("object_id")
    if (not binding.get("targetId") or not identity["url"] or not identity["timeOrigin"]
            or document.get("before") != identity or document.get("after") != identity
            or type(binding.get("pageId")) is not int or (step.get("locator") or {}).get("pageId") != binding["pageId"]
            or step.get("action_actor") != "chrome-devtools-mcp" or step.get("verification_actor") != "playwright"
            or step.get("action_tool") != "click" or type(step.get("dispatch_count")) is not int
            or step["dispatch_count"] != 1 or type(request) not in (int, float)
            or type(response) not in (int, float) or not 0 <= request <= response
            or type(receipt.get("matches")) is not int or receipt["matches"] != 1
            or receipt.get("status") not in {"passed", "failed"} or receipt.get("field") != "accepted"
            or type(receipt.get("actual")) is not bool or type(status) is not int or not 100 <= status <= 599
            or not obj or receipt.get("response_object") != obj or (receipt.get("object") or {}).get("value") != obj):
        return None
    return {"source": "page-response", "status": status,
            "evidence_ref": safe_identity(pointer.lstrip("/") + "/interface_result")}


def pictures(step, owner, root, formal_refs=None, *, archived_image=None):
    if formal_refs is not None:
        # Apply the same sealed-step bindings as the formal report before opening any image.
        items = formal_step(step, root, {"evidence_refs": formal_refs}).get("images", [])
        return picture_rows(items, owner, root)
    items = list(step.get("images") or ([step["ui_evidence"]] if step.get("ui_evidence") else []))
    seen = {img.get("path") for img in items}
    for ref in step.get("evidence_refs", []):
        if ref not in seen and Path(ref).suffix.lower() in {".png", ".gif", ".jpg", ".jpeg", ".webp", ".bmp"}:
            items.append({"path": ref, "sha256": step.get("screenshot_sha256") if ref == step.get("screenshot_ref") else None})
    return picture_rows(items, owner, root, archived_image=archived_image)


def relocated_capture(root, owner, image):
    """Resolve only the same registered capture in an isolated copy. Never open the old drive."""
    from ui_test_core.artifact_layout import run_leaf
    from ui_test_core.path_planner import validate_existing_path_containment
    from ui_test_core.strict_json import load_strict_json

    ref = Path(image["path"])
    if not ref.is_absolute() or ref.is_relative_to(root):
        return root / ref
    capture = image.get("capture_id", "")
    stage = owner["stage"]
    if (stage not in EXPLORATION_STAGES or root.parent.name != "运行"
            or root.name != run_leaf(stage, owner["run_id"]) or ".." in ref.parts
            or not re.fullmatch(r"[0-9a-f-]{36}", capture) or ref.name != capture + ".png"
            or ref.parts[-4:-1] != ("运行", root.name, "images")):
        raise ValueError("E_IMAGE_SCOPE")
    picture = root / "images" / ref.name
    proof = picture.with_suffix(".json")
    index = root / "step-evidence.json"
    source = root / "observations.json"
    for path in (picture, proof, index, source):
        validate_existing_path_containment(root, path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("E_IMAGE_SCOPE")
    receipt = load_strict_json(proof)
    steps = load_strict_json(index)
    matches = [row for row in steps["steps"] if all(row[k] == owner.get(k) for k in IDENTITY)]
    sha = hashlib.sha256(picture.read_bytes()).hexdigest()
    target = dict(path=picture.relative_to(root).as_posix(), sha256=sha)
    if (steps["source_sha256"] != hashlib.sha256(source.read_bytes()).hexdigest()
            or len(matches) != 1 or target not in matches[0]["screenshots"]
            or any(receipt.get(k) != owner.get(k) for k in (*IDENTITY, "stage"))
            or receipt.get("path") != image["path"] or image.get("sha256") != sha or receipt.get("sha256") != sha):
        raise ValueError("E_IMAGE_SCOPE")
    return picture


def picture_rows(items, owner, root, *, archived_image=None):
    rows = []
    for img in items:
        if not isinstance(img, dict) or any(img.get(k, v) != v for k, v in owner.items()):
            raise ValueError("E_IMAGE_OWNER")
        ref = img.get("path")
        if img.get("data_uri"):
            header, marker, payload = img["data_uri"].partition(",")
            if ref or not marker or header not in {"data:image/png;base64", "data:image/jpeg;base64", "data:image/webp;base64"}:
                raise ValueError("E_IMAGE_SOURCE")
            digest = hashlib.sha256(base64.b64decode(payload, validate=True)).hexdigest()
            if img.get("sha256") and digest != img["sha256"].removeprefix("sha256:"):
                raise ValueError("E_IMAGE_DIGEST")
            rows.append({"inline_in_original": True, "sha256": digest})
            continue
        if not ref:
            # Preserve the original reason by pointer; private text stays in its original file.
            rows.append({"missing_reason": "see-original" if img.get("missing_reason") else "not-produced"})
            continue
        if not isinstance(ref, str) or ref.startswith(("//", "\\")) or ".." in Path(ref).parts:
            raise ValueError("E_IMAGE_SCOPE")
        if archived_image:
            # The archive owns the path mapping. Never resolve an original drive on this host.
            relative, digest = archived_image(ref, owner, img)
            if (SENSITIVE.search(relative) or re.search(r"[?#=]", relative)
                    or (img.get("sha256") and img["sha256"].removeprefix("sha256:") != digest)):
                raise ValueError("E_IMAGE_ARCHIVE_MISMATCH")
            rows.append({"path": relative, "sha256": digest})
            continue
        candidate = relocated_capture(root, owner, img)
        if candidate.drive.casefold() != root.drive.casefold() or not candidate.is_relative_to(root):
            raise ValueError("E_IMAGE_SCOPE")
        path = candidate.resolve()
        if not path.is_relative_to(root):
            raise ValueError("E_IMAGE_SCOPE")
        relative = path.relative_to(root).as_posix()
        if SENSITIVE.search(relative) or re.search(r"[?#=]", relative):
            raise ValueError("E_IMAGE_PRIVATE_PATH")
        row = {"path": relative}
        if not path.is_file():
            row["missing_reason"] = "file-missing"
        else:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if img.get("sha256") and img["sha256"].removeprefix("sha256:") != digest:
                raise ValueError("E_IMAGE_DIGEST")
            row["sha256"] = digest
        rows.append(row)
    return rows


def source_cases(doc):
    if doc.get("schema_version") == "ui-test.run-result.v5":
        if (validate_document(doc, "run-result-v5.schema.json")
                or doc["run_result_hash"] != canonical_hash({k: v for k, v in doc.items() if k != "run_result_hash"})):
            raise ValueError("E_RUN_RESULT_INVALID")
        yield doc, doc["step_results"], "/step_results"
    elif doc.get("stage") in EXPLORATION_STAGES and doc.get("cases"):
        for i, case in enumerate(doc["cases"]):
            if case.get("run_id") != doc.get("run_id"):
                raise ValueError("E_STEP_IDENTITY")
            yield case, case.get("steps"), f"/cases/{i}/steps"
    else:
        raise ValueError("E_STEP_SOURCE_REQUIRED")


def _capture_stop(case, step):
    """Preserve a sealed failed acquisition as a stop, never a dispatch or success."""
    ref = step.get("capture_stop_ref")
    if (not ref or step.get("status") != "blocked" or step.get("dispatch_count") != 0
            or step.get("action_tool") is not None or step.get("action_receipt_ref") is not None):
        return False
    matches = [image for image in step.get("images", []) if image.get("request_id") == ref]
    if len(matches) != 1:
        return False
    image = matches[0]
    event = image.get("onsite") or {}
    original = image.get("point") == "pre_submit" and event.get("decision") == "pause"
    if image.get("point") == "blocked" and not image.get("path") and not image.get("data_uri"):
        from ui_test_core.poc_evidence import confirmed_poc
        poc = image.get("poc")
        original = (step.get("poc_stop") in ("E_INTERACTIVE_POC_SCOPE", "E_INTERACTIVE_POC_CREDENTIALS")
                    and confirmed_poc(poc, poc) and event.get("decision") in ("missing", "pause")
                    and step.get("monitoring", {}).get("source") == "standard")
    return (image.get("stage") == "explore-chrome" and original
            and image.get("step_id") == step["step_id"] and image.get("full_page") is True
            and all(case.get(k) and image.get(k) == case[k] for k in
                    ("run_id", "case_id", "branch_id", "attempt_ref"))
            and image.get("missing_reason")
            and event.get("reason") == image["missing_reason"])


def _interactive_snapshot(step, binding):
    """An interrupted read can still have a bound snapshot, even if its image is missing."""
    trace = step.get("native_trace")
    if (step.get("operation") != "read" or step.get("observation_actor") != "chrome-devtools-mcp"
            or step.get("verification_actor") != "codex" or step.get("subactions") != []
            or step.get("dispatch_count") != 0 or not isinstance(trace, dict)):
        return False
    ref = trace.get("execution_ref")
    digest = trace.get("snapshot_sha256")
    source = step.get("source_record")
    return (isinstance(source, dict) and isinstance(source.get("file"), str)
            and isinstance(source.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
            and trace.get("native_version") == 2 and trace.get("tool") == "take_snapshot"
            and type(trace.get("pageId")) is int and trace["pageId"] == binding["pageId"]
            and isinstance(ref, str) and bool(ref.strip()) and ref == trace.get("action_receipt_ref")
            and isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) is not None)


def chrome_case_attempted(case, prefix):
    """An approved attempt reference alone is a reservation, never proof of execution."""
    gap = ValueError("E_STEP_MATERIAL_REQUIRED: " + prefix)
    steps, plan = case.get("steps"), case.get("planned_steps")
    if not isinstance(steps, list) or any(
            not isinstance(step, dict) or step.get("recorded") is False
            or step.get("status") in {"not-executed", "not_executed", "skipped"}
            for step in steps):
        raise gap
    if plan is not None:
        if not isinstance(plan, list) or not plan or any(not isinstance(step, dict) for step in plan):
            raise gap
        ids = [step.get("step_id") for step in plan]
        if ([step.get("step_id") for step in steps] != ids[:len(steps)]
                or case.get("stopped_before") != (ids[len(steps)] if len(steps) < len(ids) else None)):
            raise gap
    count = 0
    for step in steps:
        outcome = step.get("dispatch_outcome")
        if "dispatch_outcome" in step:
            refused = (outcome == "not-dispatched" and step.get("status") == "blocked"
                       and step.get("action_receipt_ref") and step.get("action_tool") in {"click", "click_at", "fill"})
            uncertain = (outcome == "unconfirmed" and step.get("status") == "unknown"
                         and step.get("action_tool") == "click" and step.get("dispatch_count") == 1)
            if not (refused or uncertain):
                raise gap
        if "subactions" in step:
            children = step["subactions"]
            if not isinstance(children, list) or any(not isinstance(child, dict)
                    or type(child.get("dispatched")) is not bool for child in children):
                raise gap
            count += sum(child["dispatched"] for child in children)
        elif step.get("operation") == "read" and step.get("action_tool") == "take_snapshot" and "dispatch_count" in step:
            # 旧原生快照只记录观察。第二版把计划中的读取计为一次调用，不计成写入。
            trace = step.get("native_trace") or {}
            if not isinstance(trace, dict):
                raise gap
            dispatched = int(trace.get("native_version") == 2 or (
                not trace and step.get("status") != "passed" and step.get("dispatch_count") == 1))
            if type(step["dispatch_count"]) is not int or step["dispatch_count"] != dispatched:
                raise gap
            count += dispatched
            locator = step.get("locator")
            binding = case.get("browser_binding")
            if (not isinstance(locator, dict) or locator.get("strategy") != "semantic"
                    or not isinstance(binding, dict) or locator.get("pageId") != binding.get("pageId")):
                raise gap
            # 已停止的读取可能没有回复。已完成的观察须引用本次快照，业务结果由判定器核对。
            if step.get("status") == "passed" or "native_trace" in step:
                trace = step.get("native_trace")
                ref = step.get("action_receipt_ref")
                if (not isinstance(trace, dict) or trace.get("tool") != "take_snapshot"
                        or step.get("verification_actor") != "codex" or not isinstance(ref, str) or not ref.strip()
                        or trace.get("execution_ref") != ref or trace.get("action_receipt_ref") != ref
                        or trace.get("pageId") != binding.get("pageId")):
                    raise gap
        elif step.get("from_step") and step.get("operation") == "read":
            if step.get("dispatch_count") != 0:
                raise gap
        else:
            count += int(step.get("action_tool") is not None and outcome != "not-dispatched")
    if "dispatch_count" in case and (type(case["dispatch_count"]) is not int or case["dispatch_count"] != count):
        raise gap
    unstarted = case.get("status") in {"not-executed", "not_executed"}
    if steps:
        if unstarted or case.get("attempted") is False or case.get("attempt_progress") == "not_started":
            raise gap
        binding = case.get("browser_binding")
        for step in steps:
            if "dispatch_count" not in case and not plan and step.get("actual_result"):
                continue  # Older standalone observations can lack binding and tool metadata.
            if (not isinstance(binding, dict) or not binding.get("targetId")
                    or type(binding.get("pageId")) is not int):
                raise gap
            candidates = step.get("candidates")
            if "candidates" in step and (not isinstance(candidates, list) or any(
                    not isinstance(value, str) or not value.strip() for value in candidates)):
                raise gap
            if "capture_stop_ref" in step and not _capture_stop(case, step):
                raise gap
            if step.get("action_tool") is None and not (
                    step.get("capture_stop_ref") or candidates is not None or step.get("locator") or step.get("guard_before")
                    or step.get("selection_evidence", {}).get("candidates") is not None
                    or step.get("target_evidence", {}).get("attempts") or step.get("visual_evidence", {}).get("host")
                    or step.get("subactions") or step.get("missing_capability") in ("take_snapshot", "take_screenshot", "click_at", "click", "fill")
                    or _interactive_snapshot(step, binding)
                    or (step.get("verification_actor") == "playwright" and step.get("actual_result"))
                    or any(image.get("capture_id") for image in step.get("images", []))):
                raise gap
        return True
    # Legacy Chrome emitted blocked even before binding. Require its original first-step stop.
    legacy = case.get("status") == "blocked" and plan and "dispatch_count" not in case
    allowed = {"run_id", "case_id", "branch_id", "attempt_ref", "status", "reason", "stopped_before",
               "planned_steps", "browser_binding", "steps", "dispatch_count", "attempted",
               "attempt_progress", "progress", "final_passed", "start_module", "topic"}
    # A frozen source describes requirements only. It never proves an attempt.
    original = case.get("original_requirements")
    if (unstarted and isinstance(original, dict) and original.get("version") == "1.3"
            and original.get("case_id") == case["case_id"] and isinstance(original.get("steps"), list)
            and [s.get("step_id") for s in original["steps"] if isinstance(s, dict)] ==
                [s["step_id"] for s in case.get("planned_steps", [])]):
        allowed.add("original_requirements")
    # A planned cross-case reference survives a stop before entering the other case.
    # It cannot provide an attempt, a browser binding or an action receipt.
    relation = case.get("linked_call")
    if (unstarted and isinstance(relation, dict) and set(relation) == {"index", "role"}
            and type(relation["index"]) is int and relation["index"] >= 0
            and relation["role"] in ("caller", "callee")):
        allowed.add("linked_call")
    if (not (unstarted or legacy) or case.get("browser_binding") is not None or set(case) - allowed
            or case.get("attempted", False) is not False or case.get("final_passed", False) is not False
            or case.get("attempt_progress", "not_started") != "not_started"
            or not isinstance(case.get("reason"), str) or not case["reason"].strip()):
        raise gap
    return False


def build_index(source, *, run_root=None, allow_empty_attempts=False):
    source = Path(source).resolve()
    root = Path(run_root or source.parent).resolve()
    return _project_index(source.read_bytes(), source.name, root, allow_empty_attempts)


def archived_chrome_index(raw, archived_image):
    """Project sealed bytes using only the verified archive image resolver."""
    if not callable(archived_image) or loads_strict(raw.decode("utf8")).get("stage") != "explore-chrome":
        raise ValueError("E_ARCHIVED_CHROME_REQUIRED")
    return _project_index(raw, "observations.json", None, False, archived_image)


def archived_midscene_index(raw, archived_image):
    """Match the original Midscene projection, including attempts stopped before a step."""
    if not callable(archived_image) or loads_strict(raw.decode("utf8")).get("stage") != "midscene":
        raise ValueError("E_ARCHIVED_MIDSCENE_REQUIRED")
    return _project_index(raw, "observations.json", None, True, archived_image)


def _project_index(raw, source_name, root, allow_empty_attempts, archived_image=None):
    doc = loads_strict(raw.decode("utf-8"))
    rows, seen, cases = [], set(), []
    for case, steps, prefix in source_cases(doc):
        if doc.get("stage") == "explore-chrome":
            owner = {key: safe_identity(case.get(key)) for key in ("run_id", "case_id", "attempt_ref")}
            owner["branch_id"] = safe_identity(case.get("branch_id", owner["case_id"]))
            pointer = prefix.removesuffix("/steps")
            attempted = chrome_case_attempted(case, prefix)
            progress = case.get("attempt_progress", case.get("progress"))
            if not attempted:
                owner["planned_attempt_ref"] = owner.pop("attempt_ref")
                progress = "not_started"
            cases.append(dict(**owner, pointer=pointer, attempted=attempted,
                              progress=progress if progress in {"interrupted", "complete", "not_started"} else None,
                              dispatch_count=case.get("dispatch_count"),
                              reason_pointer=pointer + "/reason" if case.get("reason") else None))
            if not attempted:
                continue
        elif (allow_empty_attempts and doc.get("stage") in EXPLORATION_STAGES and steps == []
                and case.get("status") in {"blocked", "not-executed"}):
            continue  # The stage retains the stopping point; no observation exists for this attempt.
        if not isinstance(steps, list) or not steps:
            raise ValueError("E_STEP_MATERIAL_REQUIRED")
        for i, step in enumerate(steps):
            owner = {k: safe_identity(case.get(k)) for k in ("run_id", "case_id", "attempt_ref")}
            owner.update(branch_id=safe_identity(case.get("branch_id", owner["case_id"])),
                         step_id=safe_identity(step.get("step_id")))
            key = tuple(owner[k] for k in IDENTITY)
            if key in seen or any(step.get(k, v) != v for k, v in owner.items()):
                raise ValueError("E_STEP_IDENTITY")
            seen.add(key)
            capture_owner = {**owner, "stage": doc.get("stage", "playwright")}
            for field in ("session_id", "node_id"):
                if field in case or field in doc:
                    capture_owner[field] = case.get(field, doc.get(field))
            formal_refs = doc["evidence_refs"] if doc.get("schema_version") == "ui-test.run-result.v5" else None
            images = pictures(step, capture_owner, root, formal_refs, archived_image=archived_image)
            if images and step.get("status") in {"not_executed", "not-executed"}:
                raise ValueError("E_UNEXECUTED_IMAGE")
            network = network_summary(step.get("network_evidence"), owner, case.get("session_id", doc.get("session_id")))
            if (doc.get("stage") == "explore-chrome" and formal_refs is None
                    and "network_evidence" not in step and step.get("write_result")):
                network = chrome_write_summary(case, step, f"{prefix}/{i}")
            reason = step.get("reason")
            # Existing checkpoint observations can carry a separately evidenced diagnosis.
            attribution = step.get("failure_attribution")
            if isinstance(attribution, dict) and attribution.get("evidence_refs"):
                refs = step.get("evidence_refs", [])
                if all(ref in refs for ref in attribution["evidence_refs"]):
                    reason = attribution.get("failure_type")
            status = step.get("status")
            rows.append({**owner, "pointer": f"{prefix}/{i}", "screenshots": images,
                         "screenshot_missing": None if images else "not-produced",
                         "network": network, "network_missing": None if network else "no-matched-page-response",
                         "status": status if status in {"passed", "failed", "blocked", "degraded", "observed",
                                                        "not-executed", "not_executed", "timeout"} else "unknown",
                         "diagnostic": reason if isinstance(reason, str) and reason in DIAGNOSTICS else None})
    return {"schema_version": VERSION, "source_name": safe_identity(source_name), "source_sha256": hashlib.sha256(raw).hexdigest(),
            "steps": rows, **({"cases": cases} if cases else {})}
