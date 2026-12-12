"""Reserve and publish a Chrome exploration executed by the current Codex host."""
import argparse
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5


STAGE = "explore-chrome"
TOOLS = {"read": "take_snapshot", "fill": "fill", "click": "click"}
STATUSES = {"passed", "failed", "blocked", "unknown"}
APPROVAL = ".chrome-plan-approval.json"
CASE_KEYS = ("case_id", "branch_id", "attempt_ref")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value)


def case_identity(row):
    return tuple(row[key] for key in CASE_KEYS)


def case_plans(plan):
    if "cases" not in plan:
        return [plan]
    cases = plan["cases"]
    if (not isinstance(cases, list) or not cases or
            any(not isinstance(row, dict) for row in cases) or
            any(key in plan for key in (*CASE_KEYS, "steps", "stopped_before"))):
        raise ValueError("E_CHROME_PLAN_CASES")
    return [{"target_url": plan.get("target_url"), **row} for row in cases]


def valid_response(response):
    origin = response.get("origin")
    if not text(origin):
        return False
    url = urlsplit(origin)
    obj, business = response.get("object"), response.get("business")
    timeout = response.get("timeoutMs", 1500)
    if (url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or
            origin != f"{url.scheme}://{url.netloc}" or not str(response.get("pathname", "")).startswith("/") or
            not re.fullmatch(r"[A-Z]+", str(response.get("method", ""))) or
            type(timeout) is not int or not 1 <= timeout <= 60000 or
            not isinstance(obj, dict) or not isinstance(business, dict) or
            obj.get("source") not in {"query", "json"}):
        return False
    for field in (obj, business):
        if not text(field.get("key")) or "value" not in field:
            return False
        value = field["value"]
        if value is not None and (type(value) not in (str, bool, int, float) or
                                  type(value) in (int, float) and not math.isfinite(value)):
            return False
    return obj["source"] != "query" or isinstance(obj["value"], str)


def validate_case(plan):
    for key in CASE_KEYS:
        if not valid_id(plan.get(key)):
            raise ValueError("E_CHROME_PLAN_IDENTITY: " + key)
    if not text(plan.get("target_url")):
        raise ValueError("E_CHROME_PLAN_TARGET")
    url = urlsplit(plan["target_url"])
    if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
        raise ValueError("E_CHROME_PLAN_TARGET")
    steps = plan["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError("E_CHROME_PLAN_STEPS")
    guard = plan.get("read_guard")
    if "read_guard" in plan and (not isinstance(guard, dict) or set(guard) != {"selector", "text"}
                                 or not all(text(value) for value in guard.values())):
        raise ValueError("E_CHROME_READ_PLAN")
    ids = set()
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("E_CHROME_PLAN_STEP")
        step_id = step.get("step_id")
        if (not valid_id(step_id) or step_id in ids or step.get("action") not in TOOLS or
                not all(text(step.get(k)) for k in ("intent", "expected_result"))):
            raise ValueError("E_CHROME_PLAN_STEP: " + str(step_id))
        ids.add(step_id)
        verify = step.get("verify")
        if (not isinstance(verify, dict) or set(verify) - {"control", "visible", "response"} or
                not all(isinstance(value, dict) for value in verify.values())):
            raise ValueError("E_CHROME_PLAN_VERIFICATION: " + step_id)
        control, visible = verify.get("control", {}), verify.get("visible", {})
        if ("control" in verify and not (
                text(control.get("selector")) and all(isinstance(control[k], str) for k in ("label", "value") if k in control)) or
                "visible" in verify and not (
                    text(visible.get("selector")) and text(visible.get("text")) and
                    ("before_text" not in visible or isinstance(visible["before_text"], str))) or
                not (visible or any(key in control for key in ("label", "value"))) or
                "response" in verify and not valid_response(verify["response"])):
            raise ValueError("E_CHROME_PLAN_VERIFICATION: " + step_id)
        if step["action"] == "fill" and (not isinstance(step.get("value"), str)
                                          or not isinstance(control.get("value"), str)):
            raise ValueError("E_CHROME_PLAN_INPUT: " + step_id)
        target = step.get("target")
        if target is not None:
            if not isinstance(target, dict) or type(step.get("capture_viewport", False)) is not bool:
                raise ValueError("E_CHROME_PLAN_TARGET_SCOPE: " + step_id)
            strategy = target.get("strategy")
            snapshot = strategy == "snapshot" and all(text(target.get(key)) for key in ("selector", "role", "name"))
            viewport = (strategy == "viewport" and step["action"] == "click" and step.get("capture_viewport") is True
                        and text(visible.get("before_text")) and visible["before_text"] != visible.get("text"))
            if not (snapshot or viewport) or snapshot and step["action"] == "fill" and target["selector"] != control["selector"]:
                raise ValueError("E_CHROME_PLAN_TARGET_SCOPE: " + step_id)
        if type(step.get("display_only", False)) is not bool or step.get("display_only") and not guard:
            raise ValueError("E_CHROME_READ_PLAN")
        if guard and (step["action"] != "read" or not target or target["strategy"] != "snapshot"
                      or set(verify) != {"visible"} or "before_text" in visible):
            raise ValueError("E_CHROME_READ_PLAN")
    if plan.get("stopped_before") is not None and plan["stopped_before"] not in ids:
        raise ValueError("E_CHROME_PLAN_STOP")


def validate_plan(raw, approved_sha256):
    if hashlib.sha256(raw).hexdigest() != approved_sha256:
        raise ValueError("E_CHROME_PLAN_APPROVAL")
    plan = json.loads(raw)
    if not isinstance(plan, dict) or not valid_id(plan.get("run_id")) or not text(plan.get("approval_ref")):
        raise ValueError("E_CHROME_PLAN_IDENTITY")
    cases = case_plans(plan)
    for case in cases:
        validate_case(case)
    if len({case_identity(case) for case in cases}) != len(cases):
        raise ValueError("E_CHROME_PLAN_CASES")
    return plan


def prepare(suite, project, plan_path, approved_sha256):
    from ui_test_core.artifact_layout import ProjectLayout

    raw = plan_path.read_bytes()
    plan = validate_plan(raw, approved_sha256)
    if suite.load_package("execution-report").scan_sensitive(plan):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    output = ProjectLayout(project).reserve_run(STAGE, plan["run_id"], exclusive=True)
    source = output / "chrome-plan.json"
    source.write_bytes(raw)
    (output / APPROVAL).write_text(json.dumps({
        "run_id": plan["run_id"], "plan_sha256": approved_sha256, "approval_ref": plan["approval_ref"],
    }), encoding="utf8")
    return dict(status="prepared", output=str(output), plan=str(source),
                plan_sha256=approved_sha256, approval_ref=plan["approval_ref"],
                run_id=plan["run_id"], execution_method=STAGE)


def image_source(output, image):
    relative = Path(image)
    path = (output / relative).resolve(strict=True)
    if relative.is_absolute() or not path.is_relative_to(output) or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
    return relative, path


def image_evidence(output, case, step_id, row, *, point, role):
    image = row.get("image")
    if image is None:
        if point == "after" and row.get("action_tool") == "take_snapshot" and not row.get("image_missing_reason"):
            return []
        return [dict(point=point, role=role, missing_reason=row.get("image_missing_reason") or "宿主未交付本步可保存的原图")]
    relative, path = image_source(output, image)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    owner = [case, step_id, relative.as_posix(), sha]
    if point == "before":
        owner.append(point)
    capture_id = str(uuid5(NAMESPACE_URL, json.dumps(owner, sort_keys=True)))
    evidence = dict(stage=STAGE, **case, step_id=step_id, path=str(path), sha256=sha,
                    capture_id=capture_id, point=point, role=role)
    if text(row.get("image_receipt_ref")):
        evidence["source_ref"] = row["image_receipt_ref"]
    return [evidence]


def matches_passed_expectations(spec, readback, *, require_origin):
    control = spec.get("control", {})
    expected = {key:control[key] for key in ("label", "value") if key in control}
    if expected:
        result = readback.get("control_result", {})
        actual = result.get("actual", {})
        if (result.get("status") != "passed" or actual.get("selector") != control["selector"] or
                any(actual.get(key) != value for key, value in expected.items())):
            return False
    visible = spec.get("visible")
    if visible:
        result = readback.get("page_result", {})
        if (result.get("status") != "passed" or result.get("actual") != visible["text"] or
                result.get("selector") != visible["selector"]):
            return False
    response = spec.get("response")
    if response:
        result = readback.get("interface_result", {})
        if (result.get("status") != "passed" or result.get("field") != response["business"]["key"] or
                result.get("actual") != response["business"]["value"] or
                any(result.get(key) != response[key] for key in ("method", "pathname", "object")) or
                (require_origin or "origin" in result) and result.get("origin") != response.get("origin")):
            return False
    return True


def coordinate_image(output, case, step_id, locator):
    coordinates = (locator.get(key) for key in ("x", "y", "image_x", "image_y", "device_pixel_ratio"))
    if not all(type(value) in (int, float) and math.isfinite(value) and value >= 0 for value in coordinates):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    image, receipt = locator.get("viewport_image"), locator.get("viewport_receipt_ref")
    if not text(image) or not text(receipt):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    _, source = image_source(output, image)
    with source.open("rb") as stream:
        header = stream.read(24)
    if not header.startswith(b"\x89PNG\r\n\x1a\n") or header[12:16] != b"IHDR":
        raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
    width, height = int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")
    ratio = locator["device_pixel_ratio"]
    if (ratio <= 0 or locator["image_x"] >= width or locator["image_y"] >= height
            or not math.isclose(locator["x"] * ratio, locator["image_x"], abs_tol=1e-6)
            or not math.isclose(locator["y"] * ratio, locator["image_y"], abs_tol=1e-6)):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    return image_evidence(output, case, step_id, dict(image=image, image_receipt_ref=receipt), point="before", role="normal")


def recorded_step(plan_step, row, binding, output, case, *, require_origin):
    step_id, action = plan_step["step_id"], plan_step["action"]
    status = row["status"]
    locator, actor, readback = row.get("locator"), row.get("action_tool"), row.get("readback")
    if status not in STATUSES or status != "passed" and not text(row.get("reason")):
        raise ValueError("E_CHROME_STEP_RESULT: " + step_id)
    target = plan_step.get("target") or {}
    strategy = target.get("strategy", "snapshot")
    expected_tool = "click_at" if strategy == "viewport" else TOOLS[action]
    if actor is not None and actor != expected_tool:
        raise ValueError("E_CHROME_STEP_ACTOR: " + step_id)
    if "missing_capability" in row:
        required = (expected_tool, "take_screenshot" if strategy == "viewport" else "take_snapshot")
        if row["missing_capability"] not in required or actor or status != "blocked":
            raise ValueError("E_STEP_MATERIAL_REQUIRED: " + step_id)
    candidates = row.get("candidates")
    if "candidates" in row and candidates is None:
        raise ValueError("E_STEP_MATERIAL_REQUIRED: " + step_id)
    if candidates is not None and (not binding or not isinstance(candidates, list)
                                   or not all(text(value) for value in candidates) or status == "passed"):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    if "candidate_receipt_ref" in row and (candidates is None or not text(row["candidate_receipt_ref"])):
        raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    if "dispatch_outcome" in row and (row["dispatch_outcome"] != "not-dispatched" or status != "blocked"
            or not actor or action == "read" or not text(row.get("action_receipt_ref")) or readback is not None):
        raise ValueError("E_CHROME_ACTION_RECEIPT: " + step_id)
    images = []
    needs_locator = status == "passed" or actor is not None and (action != "read" or not target)
    if locator is not None or needs_locator:
        if (not binding or not isinstance(locator, dict) or locator.get("pageId") != binding["pageId"] or
                locator.get("strategy", "snapshot") != strategy):
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        if strategy == "viewport":
            images.extend(coordinate_image(output, case, step_id, locator))
            if row.get("image") and image_source(output, row["image"])[1] == Path(images[0]["path"]):
                raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
        elif not text(locator.get("uid")) or not text(locator.get("snapshot_excerpt")):
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
        elif target and (locator.get("selector") != target["selector"] or not text(locator.get("snapshot_receipt_ref"))):
            raise ValueError("E_CHROME_STEP_TARGET: " + step_id)
    if target and row.get("image") and (plan_step.get("capture_viewport") is not True or not text(row.get("image_receipt_ref"))):
        raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
    if target and status != "passed" and not row.get("image") and not text(row.get("image_missing_reason")):
        raise ValueError("E_CHROME_STEP_SCREENSHOT: " + step_id)
    if status == "passed" and (actor is None or readback is None):
        raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
    if target and status == "passed" and not text(row.get("action_receipt_ref")):
        raise ValueError("E_CHROME_ACTION_RECEIPT: " + step_id)
    verification = {}
    if strategy == "viewport" and actor:
        visible = plan_step["verify"]["visible"]
        before = dict(selector=visible["selector"], actual=visible["before_text"], verification_actor="playwright")
        if row.get("before_readback") != before:
            raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
        verification["before_readback"] = before
    if readback is not None:
        if (not binding or readback.get("binding") != binding or readback.get("verification_actor") != "playwright" or
                readback.get("status") != status or not text(readback.get("actual_result")) or
                status == "passed" and not matches_passed_expectations(plan_step["verify"], readback,
                                                                      require_origin=require_origin)):
            raise ValueError("E_CHROME_STEP_VERIFICATION: " + step_id)
        verification.update({key: readback[key] for key in ("verification_actor", "actual_result", "control",
                             "control_result", "page_result", "interface_result") if key in readback})
    failure = status != "passed"
    images.extend(image_evidence(output, case, step_id, row, point="failure" if failure else "after",
                                 role="key" if failure else "normal"))
    observation_method = "take_screenshot" if strategy == "viewport" else "take_snapshot"
    return dict(step_id=step_id, action=plan_step["intent"], expected_result=plan_step["expected_result"],
                phase="control", status=status, reason=row.get("reason"), action_actor="chrome-devtools-mcp" if actor else None,
                operation=action, target_actor="codex" if locator else None,
                observation_actor="chrome-devtools-mcp" if locator else None,
                observation_method="chrome-devtools-mcp." + observation_method if locator else None, action_tool=actor,
                locator=locator, action_receipt_ref=row.get("action_receipt_ref"),
                images=images, **{key: row[key] for key in ("candidates", "candidate_receipt_ref", "dispatch_outcome",
                                                            "missing_capability")
                                  if key in row},
                **({"write_state": "write_outcome_unknown"} if status == "unknown" and actor and action != "read" else {}),
                **verification)


def guarded_reads(plan, rows, recorded):
    """Reconcile the approved read-only sequence independently of executor claims."""
    guard = plan["read_guard"]
    expected = dict(selector=guard["selector"], actual=guard["text"], verification_actor="playwright")
    for index, (step, row, item) in enumerate(zip(plan["steps"], rows, recorded)):
        more = index + 1 < len(rows)
        before = row.get("guard_before")
        if before != expected:
            if (index or more or item["status"] != "blocked" or item["action_tool"] is not None
                    or item["action_receipt_ref"] or item["locator"] or "readback" in row or
                    not isinstance(before, dict) or before.get("selector") != guard["selector"] or
                    before.get("verification_actor") != "playwright" or "actual" not in before or
                    before["actual"] == guard["text"] or
                    (before["actual"] is not None and not isinstance(before["actual"], str))):
                raise ValueError("E_CHROME_READ_PRECONDITION")
            item.update(guard_before=before, disposition="stop", decision_reason=item["reason"])
            return False
        item["guard_before"] = expected
        page = item.get("page_result", {})
        visible = step["verify"]["visible"]
        mismatch = (item["status"] == "failed" and page.get("status") == "failed" and
                    page.get("cause") == "mismatch" and page.get("selector") == visible["selector"] and
                    page.get("expected") == visible["text"] and isinstance(page.get("actual"), str) and
                    page["actual"].strip() != visible["text"])
        observed = item["status"] == "passed" or mismatch
        if observed:
            ref = item["action_receipt_ref"]
            target, locator = step["target"], item["locator"] or {}
            name = json.dumps(target["name"], ensure_ascii=False)
            excerpt = f'uid={locator.get("uid")} {target["role"]} {name}'
            if (not text(ref) or item["action_tool"] != "take_snapshot" or
                    locator.get("snapshot_receipt_ref") != ref or locator.get("snapshot_excerpt") != excerpt or
                    item.get("interface_result", {}).get("status", "not-required") != "not-required" or
                    "control_result" in item):
                raise ValueError("E_CHROME_READ_EVIDENCE")
        bound = row.get("guard_after") == expected
        if bound:
            item["guard_after"] = expected
        if more and not (bound and observed and (not mismatch or step.get("display_only") is True)):
            raise ValueError("E_CHROME_STEP_AFTER_FAILURE")
        item["read_verified"] = observed and bound
        if more:
            item["disposition"] = "continue"
            item["decision_reason"] = ("仅展示文字不符，" if mismatch else "本步符合预期，") + (
                f'同页对象 {guard["text"]} 已复核，按批准顺序继续只读检查 {rows[index+1]["step_id"]}')
        elif item["read_verified"] and len(rows) == len(plan["steps"]):
            item["disposition"] = "finish"
            item["decision_reason"] = "已在同一对象完成计划末步回读"
        else:
            item["disposition"] = "stop"
    return bool(recorded and recorded[-1]["disposition"] == "finish")


def build_case(output, plan, receipt, run_id, *, require_origin, legacy_stop=False):
    identity = {"run_id": run_id, **{key: plan[key] for key in CASE_KEYS}}
    planned = plan["steps"]
    rows = receipt.get("steps")
    if not isinstance(rows, list):
        raise ValueError("E_STEP_MATERIAL_REQUIRED: " + identity["case_id"])
    if not rows:
        plan_only = {*CASE_KEYS, "run_id", "plan_sha256", "started_at", "ended_at", "official_guides",
                     "steps", "reason", "status", "binding", "dispatch_count", "attempted"}
        if (set(receipt) - plan_only or receipt.get("binding") is not None or
                receipt.get("status", "not_executed") not in {"not_executed", "not-executed"} or
                receipt.get("dispatch_count", 0) != 0 or receipt.get("attempted", False) is not False):
            raise ValueError("E_STEP_MATERIAL_REQUIRED: " + identity["case_id"])
    elif receipt.get("status") in {"not-executed", "not_executed"} or receipt.get("attempted") is False:
        raise ValueError("E_CHROME_RECEIPT_CASES")
    if [step["step_id"] for step in rows] != [step["step_id"] for step in planned[:len(rows)]]:
        raise ValueError("E_CHROME_STEP_ORDER")
    if "read_guard" not in plan and any(step["status"] != "passed" for step in rows[:-1]):
        raise ValueError("E_CHROME_STEP_AFTER_FAILURE")
    before = planned[len(rows)]["step_id"] if len(rows) < len(planned) else None
    if plan.get("stopped_before") in {step["step_id"] for step in rows}:
        raise ValueError("E_CHROME_PLAN_STOP")
    last = rows[-1] if rows else {}
    binding = receipt.get("binding")
    if binding is not None and (binding.get("url") != plan["target_url"] or not text(binding.get("targetId"))
                                or type(binding.get("pageId")) is not int or binding["pageId"] < 0
                                or type(binding.get("timeOrigin")) not in (int, float)
                                or not math.isfinite(binding["timeOrigin"]) or binding["timeOrigin"] <= 0):
        raise ValueError("E_CHROME_RECEIPT_PAGE")
    if "read_guard" in plan:
        validate_case(plan)
    recorded = [recorded_step(step, row, binding, output, identity, require_origin=require_origin)
                for step, row in zip(planned, rows)]
    reached = before is None and last.get("status") == "passed"
    if "read_guard" in plan:
        reached = guarded_reads(plan, rows, recorded)
        if (not legacy_stop and before and before == plan.get("stopped_before")
                and recorded and recorded[-1].get("read_verified")):
            reached = True
            recorded[-1].update(disposition="finish", decision_reason=f"已完成批准范围内的回读，停在 {before} 之前")
    for item in recorded:
        # A reason and a missing-image note alone do not document a real check.
        if not binding or not (item["action_tool"] or item["locator"] or "candidates" in item
                               or item.get("guard_before") or item.get("verification_actor")
                               or item.get("missing_capability") or any(pic.get("capture_id") for pic in item["images"])):
            raise ValueError("E_STEP_MATERIAL_REQUIRED: " + identity["case_id"] + "/" + item["step_id"])
    passed = reached and all(step["status"] == "passed" for step in recorded)
    reason = receipt.get("reason") or next((step["reason"] for step in recorded if step["reason"]), None)
    if before and before == plan.get("stopped_before") and reached and not reason:
        reason = recorded[-1]["decision_reason"]
    if not passed and not text(reason):
        raise ValueError("E_CHROME_STOP_REASON")
    # A verified prefix can pass its approved scope without authorizing downstream execution.
    status = "not_executed" if not rows else "observed" if passed and not before else "blocked"
    return dict(**identity, status=status, **({"reason": reason} if reason else {}),
                dispatch_count=sum(row.get("action_tool") is not None
                                   and row.get("dispatch_outcome") != "not-dispatched" for row in rows),
                stopped_before=before, browser_binding=binding,
                planned_steps=[dict(step_id=step["step_id"], action=step["intent"],
                                    expected_result=step["expected_result"]) for step in planned],
                steps=recorded, attempt_progress="not_started" if not rows else "complete" if reached else "interrupted")


def build_batch(output, plan, plan_sha256, receipt, *, require_origin=False, legacy_stop=False):
    if receipt["plan_sha256"] != plan_sha256:
        raise ValueError("E_CHROME_RECEIPT_PLAN")
    started, ended = (datetime.fromisoformat(receipt[key]) for key in ("started_at", "ended_at"))
    if started.utcoffset() is None or ended.utcoffset() is None or ended < started:
        raise ValueError("E_CHROME_RECEIPT_TIME")
    cases = case_plans(plan)
    if "cases" in plan:
        rows = receipt.get("cases")
        if (not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows) or
                [case_identity(row) for row in rows] !=
                [case_identity(case) for case in cases]):
            raise ValueError("E_CHROME_RECEIPT_CASES")
    else:
        if "cases" in receipt:
            raise ValueError("E_CHROME_RECEIPT_CASES")
        rows = [receipt]
    batch = dict(stage=STAGE, run_id=plan["run_id"], execution_method=STAGE,
                started_at=receipt["started_at"], ended_at=receipt["ended_at"], plan_sha256=plan_sha256,
                official_guides=receipt.get("official_guides", []),
                cases=[build_case(output, case, row, plan["run_id"], require_origin=require_origin, legacy_stop=legacy_stop)
                       for case, row in zip(cases, rows, strict=True)])
    refs = set()
    groups = {}
    for case in batch["cases"]:
        for step in case["steps"]:
            ref = step["action_receipt_ref"]
            if "guard_before" in step and ref:
                if ref in refs:
                    raise ValueError("E_CHROME_READ_EVIDENCE")
                refs.add(ref)
        groups.setdefault((case["case_id"], case["branch_id"]), []).append(case)
    completed = passed = 0
    for attempts in groups.values():
        progresses = {case["attempt_progress"] for case in attempts}
        progress = "complete" if "complete" in progresses else (
            "interrupted" if "interrupted" in progresses else "not_started")
        success = all(case["attempt_progress"] == "complete" and
                      all(step["status"] == "passed" for step in case["steps"]) for case in attempts)
        completed += progress == "complete"
        passed += success
        for case in attempts:
            case.update(progress=progress, final_passed=success)
    batch["summary"] = dict(completed=completed, passed=passed)
    return batch


def publish_image_receipts(output, batch, *, archived):
    from ui_test_core.codex_dispatch_state import publish

    directory = output / "images"
    if directory.resolve().parent != output:
        raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
    pending = {}
    for case in batch["cases"]:
        for step in case["steps"]:
            for image in step["images"]:
                if "capture_id" not in image:
                    continue
                path = directory / (image["capture_id"] + ".json")
                if path.resolve().parent != directory:
                    raise ValueError("E_CHROME_SCREENSHOT_SOURCE")
                if path.exists():
                    if image != json.loads(path.read_bytes()):
                        raise ValueError("E_CHROME_IMAGE_RECEIPT_CONFLICT")
                elif archived or path in pending and pending[path] != image:
                    raise ValueError("E_CHROME_IMAGE_RECEIPT_CONFLICT")
                else:
                    pending[path] = image
    if pending:
        directory.mkdir(exist_ok=True)
        for path, image in pending.items():
            publish(path, image)


def existing_delivery(output):
    names = dict(report_html="report.html", execution_summary="execution-summary.json",
                 evidence_index="evidence-index.json", stage_record="stage.json",
                 observations="observations.json", step_evidence="step-evidence.json")
    paths = {key: output / name for key, name in names.items()}
    if all(path.is_file() for path in paths.values()):
        return dict(report_url=paths["report_html"].as_uri(), **{key: str(path) for key, path in paths.items()})
    return None


def seal(suite, project, receipt_path):
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.file_lock import exclusive_file_lock

    receipt = json.loads(receipt_path.read_bytes())
    output = ProjectLayout(project).run_dir(STAGE, receipt["run_id"])
    reporter = suite.load_package("execution-report")
    if reporter.scan_sensitive(receipt):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    with exclusive_file_lock(output / ".chrome-publish.lock"):
        original = output / "observations.json"
        archived = json.loads(original.read_bytes()) if original.is_file() else None
        approval_path = output / APPROVAL
        approved = json.loads(approval_path.read_bytes()) if approval_path.is_file() else None
        # Historical runs can retry only from an already sealed original, never from a new claim.
        authority = approved if approved is not None else archived
        if not isinstance(authority, dict) or authority.get("run_id") != receipt["run_id"]:
            raise ValueError("E_CHROME_PLAN_APPROVAL")
        plan_sha256 = authority["plan_sha256"]
        plan = validate_plan((output / "chrome-plan.json").read_bytes(), plan_sha256)
        if (plan["run_id"] != receipt["run_id"] or
                approved is not None and plan["approval_ref"] != approved.get("approval_ref")):
            raise ValueError("E_CHROME_RECEIPT_IDENTITY")
        batch = build_batch(output, plan, plan_sha256, receipt, require_origin=approved is not None)
        if archived is not None and batch != archived and any(
                case["stopped_before"] and case["attempt_progress"] == "complete" for case in batch["cases"]):
            # Compare the previous stop projection only for re-delivery of a sealed record.
            batch = build_batch(output, plan, plan_sha256, receipt, require_origin=approved is not None,
                                legacy_stop=True)
        if archived is not None and "summary" not in archived:
            # Older sealed originals did not store derived progress. Compare their exact original shape.
            batch.pop("summary")
            for case in batch["cases"]:
                for key in ("attempt_progress", "progress", "final_passed"):
                    case.pop(key)
        if archived is not None and all("dispatch_count" not in case for case in archived["cases"]):
            # Reconstruct the legacy shape solely for the existing immutable delivery comparison.
            for case in batch["cases"]:
                case.pop("dispatch_count")
                if case["status"] == "not_executed":
                    case["status"] = "blocked"
        if archived is not None and batch != archived:
            raise ValueError("E_CHROME_RECEIPT_ALREADY_SEALED")
        if reporter.scan_sensitive(batch):
            raise ValueError("E_STAGE_SENSITIVE_FIELDS")
        publish_image_receipts(output, batch, archived=archived is not None)
        if archived is not None:
            existing = existing_delivery(output)
            if existing is not None:
                return existing
            if approved is None:
                raise ValueError("E_CHROME_LEGACY_DELIVERY_INCOMPLETE")
        return reporter.deliver_observations(suite, batch, output, archived=archived is not None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path)
    parser.add_argument("--project", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("prepare")
    start.add_argument("plan", type=Path)
    start.add_argument("--approved-sha256", required=True)
    finish = commands.add_parser("publish")
    finish.add_argument("receipt", type=Path)
    check = commands.add_parser("check-plan")
    check.add_argument("--approved-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "check-plan":
            validate_plan(sys.stdin.buffer.read(), args.approved_sha256)
            return
        if args.suite is None or args.project is None:
            parser.error("prepare and publish require --suite and --project")
        root = runpy.run_path(str(args.suite / "scripts/ui_test_suite.py"))["activate"](args.suite)
        os.environ["UI_TEST_SUITE"] = str(root)
        from ui_test_core.suite import selected_suite

        project = args.project.resolve(strict=True)
        suite = selected_suite(root)
        result = (prepare(suite, project, args.plan, args.approved_sha256) if args.command == "prepare"
                  else seal(suite, project, args.receipt))
        print(json.dumps(result, ensure_ascii=True))
    except (TypeError, ValueError, KeyError, OSError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
