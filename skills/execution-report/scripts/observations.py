from collections import Counter
import hashlib
import json
import re
from pathlib import Path
from ui_test_core.artifact_layout import EXPLORATION_STAGES, run_leaf
from .generate_report import scan_sensitive
from .image_viewer import local_image_path, read_bitmap
from .stage_report import check_image_identity, publish_stage_report, step_images


def verify_capture(image, owner, output):
    if not image.get("path") and not image.get("data_uri") and image.get("missing_reason"):
        return
    capture_id = image.get("capture_id", "")
    if (not isinstance(capture_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", capture_id)
            or not re.fullmatch(r"[0-9a-f]{64}", str(image.get("sha256", "")))):
        raise ValueError("E_EXPLORATION_IMAGE_RECEIPT")
    receipt_path = (output / "images" / (capture_id + ".json")).resolve()
    if not receipt_path.is_relative_to(output.resolve()):
        raise ValueError("E_EXPLORATION_IMAGE_RECEIPT")
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        raise ValueError("E_EXPLORATION_IMAGE_RECEIPT") from None
    expected = {**owner, "sha256": image["sha256"]}
    if image.get("full_page") or receipt.get("full_page"):
        # 新版回执已经保存了文档与状态身份。旧回执不补造缺失字段。
        keys = ("document_time_origin", "state_ref", "document_extent", "document_extent_after")
        if not receipt.get("state_ref"):
            keys += ("observation",)
        for key in keys:
            if key in receipt and image.get(key) != receipt[key]:
                raise ValueError("E_EXPLORATION_IMAGE_IDENTITY")
        for key in ("full_page", "point", "object_ref", "moment_ref", "captured_at", "completed_at", "capture_id",
                    "missing_reason", "width", "height", "support", "revealed", "request_id", "repair_of", "visual_review", "original_origin", "feedback_ref"):
            if receipt.get(key) != image.get(key) and ("full_page" in receipt or image.get("captured_at")):
                raise ValueError("E_EXPLORATION_IMAGE_IDENTITY")
    if receipt.get("branch_id") != image.get("branch_id") or any(
            image.get(k) != v or receipt.get(k) != v for k, v in expected.items()):
        raise ValueError("E_EXPLORATION_IMAGE_IDENTITY")
    if image.get("path"):
        candidate = local_image_path(image["path"])
        if candidate.is_absolute() and not candidate.is_relative_to(output):
            from ui_test_core.suite import selected_suite
            evidence = selected_suite().load_package("evidence")
            path = evidence.relocated_capture(output, owner, image).resolve()
            recorded = path  # The resolver checked the sealed receipt path and original index.
        else:
            path = (output / candidate).resolve()
            recorded = (output / local_image_path(receipt["path"])).resolve()
        if image.get("data_uri") or path != recorded or not path.is_relative_to(output.resolve()):
            raise ValueError("E_EXPLORATION_IMAGE_SOURCE")
        image = {**image, "path": str(path)}
    pixels, _ = read_bitmap(image)
    if image.get("data_uri") and pixels is None:
        raise ValueError("E_EXPLORATION_IMAGE_SOURCE")
    return image.get("path")


def projection_matches(batch, output):
    """No marker, an unreadable marker and an incorrect digest all withhold trust."""
    names = {"midscene": ".midscene-projection.sha256", "explore-chrome": ".chrome-projection.sha256"}
    stamp = output / names[batch["stage"]]
    try:
        return (not stamp.is_symlink() and stamp.is_file()
                and stamp.read_bytes() == hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest().encode())
    except OSError:
        return False


def verified_coverage(batch, output):
    """Downgrade unverified imported projections for both exploration methods."""
    if batch["stage"] not in ("explore-chrome", "midscene"):
        return batch
    if projection_matches(batch, output):
        return batch
    cases = []
    changed = False
    for case in batch["cases"]:
        # Keep malformed attempts intact for the existing material diagnostics.
        if not isinstance(case.get("steps"), list) or any(not isinstance(s, dict) for s in case["steps"]):
            cases.append(case)
            continue
        steps = []
        affected = False
        for step in case["steps"]:
            if "monitoring" in step:
                missing = dict(status="missing", events=None, reason="未核实本次标准执行来源")
                monitoring = dict(source="conflict", feedback=missing, technical=missing,
                                  kind="read" if step.get("operation") == "read" else "action",
                                  verdict="insufficient")
                step = {k: v for k, v in step.items() if k not in ("technical", "feedback")}
                step["monitoring"] = monitoring
                if batch["stage"] == "midscene":
                    for key in ("action_actor", "observation_actor", "verification_actor"):
                        if key in step:
                            step[key] = "external"
                    step.pop("action_receipt_ref", None)
                if "findings" in step:
                    step["findings"] = [dict(item, impact="未核实来源 · " + item.get("impact", ""))
                                        for item in step["findings"]]
                affected = True
            steps.append(step)
        if affected:
            case = dict(case, steps=steps, final_passed=False, status="blocked",
                        reason=case.get("reason") or "未核实本次标准执行来源")
            changed = True
        cases.append(case)
    if not changed:
        return batch
    result = dict(batch, cases=cases)
    if "summary" in result:
        result["summary"] = dict(result["summary"], passed=sum(
            c.get("final_passed") is True for c in cases))
    return result


def observation_cases(batch, output):
    return _observation_cases(verified_coverage(batch, output), output)


def _observation_cases(batch, output):
    run_id = batch["run_id"]
    stage = batch["stage"]
    cases = batch["cases"]
    if (stage not in EXPLORATION_STAGES or output.name not in (run_id, run_leaf(stage, run_id)) or not cases
            or any(case["run_id"] != run_id for case in cases)):
        raise ValueError("E_EXPLORATION_BATCH_IDENTITY")
    if scan_sensitive(batch):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    source = output / "observations.json"
    from .four_results import assess_batch
    cases = assess_batch(batch, output)
    if stage == "explore-chrome":
        from ui_test_core.suite import selected_suite
        evidence = selected_suite().load_package("evidence")
        cases = [case if evidence.chrome_case_attempted(batch["cases"][i], f"/cases/{i}/steps")
                 else dict(case, status="not_executed", attempt_progress="not_started")
                 for i, case in enumerate(cases)]
    remapped = {}
    identities = set()
    legacy_owners = Counter((case["case_id"], case["attempt_ref"]) for case in cases)
    for case in cases:
        identity = (case["case_id"], case.get("branch_id", case["case_id"]), case["attempt_ref"])
        if not all(isinstance(v, str) and v for v in identity) or identity in identities:
            raise ValueError("E_EXPLORATION_ATTEMPT_IDENTITY")
        identities.add(identity)
        if any("result_checks" in s for s in case.get("planned_steps", [])):
            from ui_test_core.case_results import validate_case_results
            validate_case_results(case, output.parent.parent)
        for step in case["steps"]:
            check_image_identity(stage, case, step)
            owner = dict(stage=stage, run_id=run_id, case_id=case["case_id"],
                         attempt_ref=case["attempt_ref"], step_id=step.get("step_id"))
            for image in step_images(step):
                # Older captures omitted the branch. Their case/attempt must have a single owner.
                expected = dict(owner)
                if "branch_id" in image or legacy_owners[case["case_id"], case["attempt_ref"]] > 1:
                    expected["branch_id"] = identity[1]
                resolved = verify_capture(image, expected, output)
                if resolved and local_image_path(image["path"]).is_absolute() and resolved != image["path"]:
                    remapped[id(image)] = dict(image, path=resolved)
    from .revisit_evidence import project_revisits
    cases = project_revisits(batch, [project_case(case) for case in cases], output)
    if remapped:
        def relocated(step):
            if step.get("images"):
                return dict(step, images=[remapped.get(id(i), i) for i in step["images"]])
            if id(step.get("ui_evidence")) in remapped:
                return dict(step, ui_evidence=remapped[id(step["ui_evidence"])])
            return step
        cases = [dict(c, steps=[relocated(s) for s in c["steps"]]) for c in cases]
    from .timeline import bind_timeline
    bind_timeline(batch, cases)
    if stage == "explore-chrome":
        from .chrome_order import project_orders
        project_orders(cases, output)
    if output.parent.name == "运行":
        project = output.parent.parent
        from ui_test_core.suite import selected_suite
        catalog = selected_suite().load_package("run-catalog")
        plans = catalog.exploration_bindings(project, dict(stage_type=stage, stage_id=run_id), batch=batch)
        record = output / "stage.json"
        if plans and record.is_file():
            from ui_test_core.strict_json import load_strict_json
            # Rebuilds must not fill gaps in an already delivered registration.
            previous = load_strict_json(record)
            sealed = {(c["case_id"], c["branch_id"], a["attempt_ref"], a["execution_ref"]): a
                      for c in previous["cases"] for a in c["attempts"]}
            plans = {key: plan for key, plan in plans.items()
                     if sealed.get(key, {}).get("binding") == plan
                     and sealed[key].get("version") == plan["version"]}
        for case in cases:
            if (batch.get("plan_sha256") or
                    (case.get("binding") or {}).get("source") in {"chrome-plan.json", "midscene-plan.json"}):
                # Only the approved file and the observed identity establish the actual plan.
                case.pop("binding", None)
                case.pop("version", None)
            if case["status"] in {"not_executed", "not-executed"}:
                continue
            identity = (case["case_id"], case.get("branch_id"), case["attempt_ref"],
                        source.relative_to(project).as_posix())
            binding = plans.get(identity)
            if binding:
                case.update(binding=binding, version=binding["version"])
    for case in cases:
        case.update(execution_source=str(source), evidence_source=str(source))
        ref_key = "planned_attempt_ref" if case.get("attempt_progress") == "not_started" else "attempt_ref"
        case["evidence_index"] = {"source": str(source), "case_id": case["case_id"],
                                  "branch_id": case.get("branch_id", case["case_id"]), ref_key: case["attempt_ref"]}
    return cases


def project_case(case):
    """Only an explicit stop boundary or an unstarted case proves an unexecuted plan item."""
    steps = list(case["steps"])
    recorded = {step.get("step_id") for step in steps}
    beyond_stop = case["status"] in {"not-executed", "not_executed"}
    for step in case.get("planned_steps", []):
        beyond_stop |= step["step_id"] == case.get("stopped_before")
        if step["step_id"] in recorded:
            if beyond_stop:
                raise ValueError("E_EXPLORATION_PLAN_CONFLICT")
            continue
        if step.get("reference_only") is True:
            steps.append(dict(step_id=step["step_id"], action=step["action"], reference_only=True,
                              expected_result=step.get("expected_result"), recorded=False,
                              status="referenced", reason="只引用已有事实，无本步新动作"))
            continue
        steps.append(dict(step_id=step["step_id"], action=step["action"],
                          expected_result=step.get("expected_result"), recorded=False,
                          status="not_executed" if beyond_stop else "unknown",
                          reason=case.get("reason") if beyond_stop else "本次观察未记录该步骤"))
    return {**case, "steps": steps}


def deliver_observations(suite, batch, output, *, archived=False, require_product=True):
    """Publish the same original, evidence index and report for either exploration."""
    from ui_test_core.codex_dispatch_state import publish

    stage, run_id = batch["stage"], batch["run_id"]
    source, steps = output / "observations.json", output / "step-evidence.json"
    if archived and source.is_file() and json.loads(source.read_bytes()) != batch:
        raise ValueError("E_EXPLORATION_ARCHIVE_CONFLICT")
    verified = verified_coverage(batch, output)
    imported = verified is not batch
    batch = verified
    cases = _observation_cases(batch, output)
    if not archived:
        # The original is immutable. Index and report publication can be recovered from it.
        with source.open("x", encoding="utf8") as stream:
            json.dump(batch, stream, ensure_ascii=False, indent=2)
    if require_product and output.parent.name != "运行":
        raise ValueError("E_STAGE_PRODUCT_REQUIRED: 请确认产品目录，保留观察原件后继续交付")
    if not archived or not steps.is_file():
        index = suite.load_package("evidence").build_index(source, allow_empty_attempts=True)
        if stage == "explore-chrome":
            from .chrome_order import add_order_evidence
            add_order_evidence(index, cases)
        publish(steps, index)
    view = None
    if not imported and all("attempt_progress" in c for c in batch["cases"]):
        from .review_report import project_review
        view = suite.load_package("review").review_anomalies(source)
        if view.get("sync_required"):
            raise ValueError("E_REVIEW_SYNC_REQUIRED")
        if view["history"]:
            from ui_test_core.strict_json import load_strict_json
            # A retry must preserve the verified same-batch registration in both outputs.
            view["registration"] = load_strict_json(output / "stage.json")["anomaly_review"]
        project_review(cases, view)
    delivery = publish_stage_report(stage, run_id, cases, output, started_at=batch.get("started_at"),
                                    anomaly_review=view)
    if output.parent.name == "运行":
        from ui_test_core.catalog_delivery import catalog_delivery

        if view:
            delivery["review_summary"] = view["summary"]
            if view["groups"]:
                delivery["review_handoff"] = dict(skill="review", report=delivery["report_html"],
                                                  revision=view["revision"])
        if view and view.get("registration"):
            delivery["anomaly_review"] = view["registration"]
        stopped = {"blocked", "not_executed", "not-executed"} if stage == "explore-chrome" else {"blocked"}
        status = "blocked" if any(case["status"] in stopped for case in cases) else "observed"
        catalog_delivery(output.parent.parent, run_id, stage, cases, delivery,
                         started_at=batch.get("started_at"), ended_at=batch.get("ended_at"), status=status)
        record = output / "stage.json"
        if record.is_file():
            delivery["stage_record"] = str(record)
    if cases[0].get("native_replay_url"):
        delivery["native_replay_url"] = cases[0]["native_replay_url"]
    from ui_test_core.case_delivery import finish_case_delivery
    return finish_case_delivery(batch, output, dict(delivery, observations=str(source), step_evidence=str(steps)))
