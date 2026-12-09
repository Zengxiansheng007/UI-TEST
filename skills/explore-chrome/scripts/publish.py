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
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5


STAGE = "explore-chrome"
TOOLS = {"read": "take_snapshot", "fill": "fill", "click": "click"}
STATUSES = {"passed", "failed", "blocked", "unknown"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_plan(raw, approved_sha256):
    digest = hashlib.sha256(raw).hexdigest()
    if digest != approved_sha256:
        raise ValueError("E_CHROME_PLAN_APPROVAL")
    plan = json.loads(raw)
    for key in ("run_id", "case_id", "branch_id", "attempt_ref"):
        if not isinstance(plan.get(key), str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", plan[key]):
            raise ValueError("E_CHROME_PLAN_IDENTITY: " + key)
    url = urlsplit(plan["target_url"])
    if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
        raise ValueError("E_CHROME_PLAN_TARGET")
    steps = plan["steps"]
    if not text(plan["approval_ref"]) or not isinstance(steps, list) or not steps:
        raise ValueError("E_CHROME_PLAN_STEPS")
    ids = set()
    for step in steps:
        step_id = step["step_id"]
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", step_id) or step_id in ids or
                step["action"] not in TOOLS or not all(text(step.get(k)) for k in ("intent", "expected_result"))):
            raise ValueError("E_CHROME_PLAN_STEP: " + step_id)
        ids.add(step_id)
        verify = step["verify"]
        control, visible = verify.get("control", {}), verify.get("visible", {})
        if not (text(visible.get("selector")) and text(visible.get("text")) or
                text(control.get("selector")) and any(isinstance(control.get(k), str) for k in ("label", "value"))):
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
    if plan.get("stopped_before") is not None and plan["stopped_before"] not in ids:
        raise ValueError("E_CHROME_PLAN_STOP")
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
    receipts = output / "images"
    receipts.mkdir(exist_ok=True)
    (receipts / (capture_id + ".json")).write_text(json.dumps(evidence, ensure_ascii=False), encoding="utf8")
    return [evidence]


def matches_passed_expectations(spec, readback):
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
                any(result.get(key) != response[key] for key in ("method", "pathname", "object"))):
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


def recorded_step(plan_step, row, binding, output, case):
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
                status == "passed" and not matches_passed_expectations(plan_step["verify"], readback)):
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
                images=images,
                **({"write_state": "write_outcome_unknown"} if status == "unknown" and actor and action != "read" else {}),
                **verification)


def build_batch(output, plan, plan_sha256, receipt):
    if receipt["plan_sha256"] != plan_sha256:
        raise ValueError("E_CHROME_RECEIPT_PLAN")
    started, ended = (datetime.fromisoformat(receipt[key]) for key in ("started_at", "ended_at"))
    if started.utcoffset() is None or ended.utcoffset() is None or ended < started:
        raise ValueError("E_CHROME_RECEIPT_TIME")
    case_identity = {key:plan[key] for key in ("case_id", "branch_id", "attempt_ref", "run_id")}
    planned = plan["steps"]
    rows = receipt["steps"]
    if not isinstance(rows, list) or [step["step_id"] for step in rows] != [step["step_id"] for step in planned[:len(rows)]]:
        raise ValueError("E_CHROME_STEP_ORDER")
    if any(step["status"] != "passed" for step in rows[:-1]):
        raise ValueError("E_CHROME_STEP_AFTER_FAILURE")
    before = planned[len(rows)]["step_id"] if len(rows) < len(planned) else None
    if plan.get("stopped_before") in {step["step_id"] for step in rows}:
        raise ValueError("E_CHROME_PLAN_STOP")
    last = rows[-1] if rows else {}
    complete = before is None and last.get("status") == "passed"
    reason = receipt.get("reason") or last.get("reason")
    if not complete and not text(reason):
        raise ValueError("E_CHROME_STOP_REASON")
    binding = receipt.get("binding")
    if binding is not None and (binding.get("url") != plan["target_url"] or not text(binding.get("targetId"))
                                or type(binding.get("pageId")) is not int or binding["pageId"] < 0
                                or type(binding.get("timeOrigin")) not in (int, float)
                                or not math.isfinite(binding["timeOrigin"]) or binding["timeOrigin"] <= 0):
        raise ValueError("E_CHROME_RECEIPT_PAGE")
    case = dict(**case_identity, status="observed" if complete else "blocked", **({"reason": reason} if reason else {}),
                stopped_before=before, browser_binding=binding,
                planned_steps=[dict(step_id=step["step_id"], action=step["intent"],
                                    expected_result=step["expected_result"]) for step in planned],
                steps=[recorded_step(step, row, binding, output, case_identity) for step, row in zip(planned, rows)])
    return dict(stage=STAGE, run_id=plan["run_id"], execution_method=STAGE,
                started_at=receipt["started_at"], ended_at=receipt["ended_at"], plan_sha256=plan_sha256,
                official_guides=receipt.get("official_guides", []), cases=[case])


def seal(suite, project, receipt_path):
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.file_lock import exclusive_file_lock

    receipt = json.loads(receipt_path.read_bytes())
    output = ProjectLayout(project).run_dir(STAGE, receipt["run_id"])
    raw = (output / "chrome-plan.json").read_bytes()
    plan = validate_plan(raw, receipt["plan_sha256"])
    if plan["run_id"] != receipt["run_id"]:
        raise ValueError("E_CHROME_RECEIPT_IDENTITY")
    reporter = suite.load_package("execution-report")
    if reporter.scan_sensitive(receipt):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    with exclusive_file_lock(output / ".chrome-publish.lock"):
        batch = build_batch(output, plan, receipt["plan_sha256"], receipt)
        original = output / "observations.json"
        archived = original.is_file()
        if archived and batch != json.loads(original.read_bytes()):
            raise ValueError("E_CHROME_RECEIPT_ALREADY_SEALED")
        return reporter.deliver_observations(suite, batch, output, archived=archived)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("prepare")
    start.add_argument("plan", type=Path)
    start.add_argument("--approved-sha256", required=True)
    finish = commands.add_parser("publish")
    finish.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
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
