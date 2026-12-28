"""Advance an explicitly approved UI workflow using the selected suite's stage owners."""
import hashlib
from importlib import import_module
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from .artifact_layout import ProjectLayout, batch_stage_id, dispatch_task_ref
from .stage_origin import report_path
from .routing import select_exploration, select_packet


def digest(content):
    return hashlib.sha256(content).hexdigest()


def path_in(project, relative):
    path = (project / relative).resolve()
    path.relative_to(project)
    if Path(relative).is_absolute() or path == project:
        raise ValueError("E_WORKFLOW_PROJECT_PATH")
    return path


def verify_files(project, bindings, required):
    if not isinstance(bindings, dict) or not set(required) <= bindings.keys():
        raise ValueError("E_WORKFLOW_FILE_BINDINGS: " + ", ".join(required))
    for name, expected in bindings.items():
        if digest(path_in(project, name).read_bytes()) != expected:
            raise ValueError("E_WORKFLOW_FILE_CHANGED: " + name)


def owned(suite, skill, module):
    return import_module(suite.load_package(skill).__name__ + "." + module)


def take_claim(path, identity):
    try:
        with path.open("x", encoding="utf8") as stream:
            json.dump(identity, stream)
        return True
    except FileExistsError:
        if json.loads(path.read_bytes()) != identity:
            raise ValueError("E_WORKFLOW_PREVIOUS_ATTEMPT: " + path.name)
        return False


def invoke(argv, project, env):
    # Native logs stay with the stage owner; the workflow returns its registered deliverables.
    return subprocess.run(argv, cwd=project, env=env, stdout=sys.stderr, check=False).returncode


def check_recorded_batch_approval(layout, approval_ref):
    """An original reservation can veto a new handoff, never authorize one."""
    from .path_planner import validate_existing_path_containment
    from .strict_json import load_strict_json, loads_strict

    # Never follow paths from previous commands or inspect business evidence.
    for folder in layout.stage_folders("explore-chrome"):
        for name in (".chrome-plan-approval.json", "interactive-reservation.json"):
            source = folder / name
            validate_existing_path_containment(layout.root, source)
            if not source.is_file():
                continue
            reservation = load_strict_json(source)
            standard = name == ".chrome-plan-approval.json"
            scope = reservation if standard else reservation["scope"]
            if scope["approval_ref"] != approval_ref:
                continue
            if folder != layout.run_dir("explore-chrome", reservation["run_id"]):
                raise ValueError("E_WORKFLOW_PREVIOUS_ATTEMPT: inconsistent reservation")
            if standard:
                # Standard single-case plans did not reserve batch approvals.
                plan = folder / "chrome-plan.json"
                validate_existing_path_containment(layout.root, plan)
                raw = plan.read_bytes()
                if digest(raw) == reservation["plan_sha256"]:
                    original = loads_strict(raw.decode("utf-8-sig"))
                    if (isinstance(original, dict) and "case_id" in original and "cases" not in original
                            and original.get("run_id") == reservation["run_id"]
                            and original.get("approval_ref") == approval_ref):
                        continue
            raise ValueError("E_WORKFLOW_PREVIOUS_ATTEMPT: recorded batch approval")


def reopening_chrome(layout, trace, approval, claim, *, batch_ref=None):
    """A bound attempt can only finish or reopen. Never create missing claims on that path."""
    from .path_planner import validate_existing_path_containment
    from .strict_json import load_strict_json

    run_claim = trace / "explore-claim.json"
    for path in (run_claim, approval):
        if path is not None:
            validate_existing_path_containment(layout.root, path)
    if run_claim.exists():
        for path in (run_claim, approval):
            if path is not None and (not path.is_file() or load_strict_json(path) != claim):
                raise ValueError("E_WORKFLOW_PREVIOUS_ATTEMPT: " + path.name)
        return True
    # The serial batch entry can change, but the concrete approval cannot
    # fund a second run. Existing deliveries use only their original claims.
    folder = layout.run_dir("explore-chrome", trace.name)
    if folder.exists() or (approval is not None and approval.exists()):
        raise ValueError("E_WORKFLOW_PREVIOUS_ATTEMPT: incomplete reservation")
    if batch_ref is not None:
        other = "interactive" if approval.name.startswith("chrome-") else "chrome"
        alternate = trace.parent / (other + "-" + digest(batch_ref.encode("utf8")) + ".json")
        validate_existing_path_containment(layout.root, alternate)
        if alternate.exists():
            raise ValueError("E_WORKFLOW_PREVIOUS_ATTEMPT: incomplete reservation")
        layout.check_stage_id("explore-chrome", trace.name)
        check_recorded_batch_approval(layout, batch_ref)
    return False


def load_exploration(layout, run_id, stage="midscene"):
    folder = layout.run_dir(stage, run_id)
    files = {key: folder / name for key, name in [
        ("observations", "observations.json"), ("evidence", "step-evidence.json"),
        ("stage", "stage.json")]}
    files["report"] = report_path(folder, stage, run_id)
    for path in files.values():
        if not path.is_file():
            raise ValueError("E_WORKFLOW_EXPLORATION_INCOMPLETE: " + str(path))
    record = json.loads(files["stage"].read_bytes())
    raw = files["observations"].read_bytes()
    obs = json.loads(raw)
    if (record["stage_type"], record["stage_id"], obs["stage"], obs["run_id"]) != (
            stage, run_id, stage, run_id):
        raise ValueError("E_WORKFLOW_EXPLORATION_IDENTITY")
    delivery = {key: str(path) for key, path in files.items()}
    return dict(delivery, observations_sha256=digest(raw), status=record["status"]), obs


def project_exploration(suite, delivery, obs):
    """Keep the sealed attempt status separate from the effective v1.3 handoff."""
    view = None
    if all("attempt_progress" in case for case in obs["cases"]):
        view = suite.load_package("review").review_anomalies(delivery["observations"])
        if view.get("sync_required"):
            raise ValueError("E_REVIEW_SYNC_REQUIRED")
        delivery["summary"] = view["summary"]
        if view["groups"]:
            delivery["review_handoff"] = dict(skill="review", report=delivery["report"],
                                              revision=view["revision"])
    if view and "total" in view["summary"]:
        counts = view["summary"]
        delivery["assessment_summary"] = counts
        delivery["recorded_status"] = delivery["status"]
        # Extra feedback alone cannot turn a verified case into a stop. A missing
        # prerequisite or an unconfirmed side effect still blocks dependent work.
        safe = (counts["total"] == counts["completed"] == counts["passed"]
                and not counts["unknown_writes"] and not counts["technical_gaps"]
                and not any(s.get("status") == "unknown" or s.get("stop")
                            for c in obs["cases"] for s in c["steps"]))
        delivery["status"] = "observed" if safe else "blocked"
    elif any("original_requirements" in case for case in obs["cases"]):
        reports = suite.load_package("execution-report")
        rows = reports.assess_batch(obs, Path(delivery["observations"]).parent)
        if view:
            reports.project_review(rows, view)
        if counts := reports.assessment_summary(rows):
            delivery["assessment_summary"] = counts
    return view


def verify_checks(suite, observations, checks):
    review = owned(suite, "verify", "review_action").review_recorded_step
    return [review(observations, check) for check in checks]


def build_script(suite, build, project, env, observations, delivery):
    if not build.get("approval_ref") or build.get("observations_sha256") != delivery["observations_sha256"]:
        raise ValueError("E_WORKFLOW_BUILD_AUTHORIZATION_OR_OBSERVATIONS")
    keys = ["source", "test_data", "dependencies", "module_registry"]
    if build.get("runtime_material"):
        keys.append("runtime_material")
    verify_files(project, build["files"], [build[key] for key in keys] + ["ui-test.project.yaml"])
    checks = build["checks"]
    source = json.loads(path_in(project, build["source"]).read_bytes())
    if not checks or any((row["case_id"], row["branch_id"]) != (source["case_id"], source["branch_id"])
                         for row in checks):
        raise ValueError("E_WORKFLOW_BUILD_CASE_IDENTITY")
    reviews = verify_checks(suite, observations, checks)
    if any(review["status"] != "passed" for review in reviews):
        raise ValueError("E_WORKFLOW_BUILD_VERIFICATION_FAILED")
    argv = [sys.executable, str(suite.skill_path("script-build") / "scripts/compile_project_case.py"),
            "--project", str(project), "--display-name", build["display_name"]]
    for key in keys:
        argv += ["--" + key.replace("_", "-"), str(path_in(project, build[key]))]
    child = subprocess.run(argv, cwd=project, env=env, capture_output=True)
    if child.returncode:
        codes = re.findall(rb"\bE_[A-Z][A-Z0-9_]+", child.stderr)
        cause = codes[-1].decode("ascii") if codes else f"exit={child.returncode}"
        raise ValueError("E_WORKFLOW_BUILD_FAILED: " + cause)
    output = json.loads(child.stdout)
    release = Path(output["release_path"]).resolve()
    script = release / "playwright-test.py"
    return dict(release=str(release), script=str(script), sha256=digest(script.read_bytes()), checks=reviews)


def finish_formal(suite, project, layout, trace, env, formal, obs, delivery, fingerprint, result):
    from .codex_dispatch_state import publish
    nodes = formal["nodes"]
    selected = [row["node"] for row in nodes]
    if len(set(selected)) != len(selected) or any("::" not in node for node in selected):
        raise ValueError("E_WORKFLOW_FORMAL_NODE_IDENTITY")
    verify_files(project, formal["files"], [node.split("::")[0] for node in selected] + [
        name for name in ("conftest.py", "ui-test.project.yaml") if (project/name).exists()])
    checks = formal["checks"]
    if {(r["case_id"], r["branch_id"]) for r in nodes} != {(r["case_id"], r["branch_id"]) for r in checks}:
        raise ValueError("E_WORKFLOW_FORMAL_CASE_COVERAGE")
    reviews = verify_checks(suite, obs, checks)
    result["deliveries"]["verify"] = reviews
    if any(row["status"] != "passed" for row in reviews):
        raise ValueError("E_WORKFLOW_VERIFICATION_FAILED")
    batch = formal["batch"]
    task = trace / "formal-task.json"
    argv = [sys.executable, str(suite.skill_path("playwright-run")/"scripts/run.py"),
            "--task-ref", str(task), "--batch-ref", batch]
    for node in selected:
        argv += ["--node", node]
    if formal.get("parallel_intent"):
        intent = formal["parallel_intent"]
        verify_files(project, formal["files"], [intent])
        argv += ["--parallel-intent", str(path_in(project, intent))]
    if formal.get("r2_approved") is True:
        if not formal.get("write_budget_ref") or formal["write_budget_ref"] not in formal["files"]:
            raise ValueError("E_WORKFLOW_FORMAL_WRITE_BUDGET")
        from .formal_write_budget import read_budget
        budget_path = path_in(project, formal["write_budget_ref"])
        budget_sha = formal["files"][formal["write_budget_ref"]]
        # Closed historic claims only read their existing results. They never dispatch again.
        closed = (trace / "formal-claim.json").is_file() and (trace / "formal-exit.json").is_file()
        limits = {} if closed else read_budget(budget_path, budget_sha, batch, dispatch_task_ref(task))
        for row in nodes:
            limit = limits.get(row["node"])
            if limit and limit[:2] != (row["case_id"], row["branch_id"]):
                raise ValueError("E_FORMAL_BUDGET_NODE")
        argv += ["--", "--ui-r2-approved", "--ui-write-budget", str(budget_path),
                 "--ui-write-budget-sha256", budget_sha]
    fresh = take_claim(trace / "formal-claim.json", dict(request_sha256=fingerprint, observed=delivery["observations_sha256"]))
    if fresh:
        code = invoke(argv, project, env)
        publish(trace / "formal-exit.json", {"exit": code})
    formal_stage = batch_stage_id(dispatch_task_ref(task), batch)
    folder = layout.run_dir("playwright", formal_stage)
    report = report_path(folder, "playwright", formal_stage)
    result["deliveries"]["playwright-run"] = dict(stage_id=formal_stage, task=str(task), nodes=selected,
                                                  report=str(report) if report.is_file() else None)
    if not (trace / "formal-exit.json").is_file():
        raise ValueError("E_WORKFLOW_FORMAL_EXIT_UNCONFIRMED: inspect current task before continuing")
    code = json.loads((trace / "formal-exit.json").read_bytes())["exit"]
    if code or not report.is_file():
        raise ValueError(f"E_WORKFLOW_FORMAL_INCOMPLETE: exit={code}")
    summary_path = folder / "execution-summary.json"
    summary = json.loads(summary_path.read_bytes())
    identities = {(row["node_id"], row["case_id"], row["branch_id"]) for row in summary["cases"]}
    wanted = {(row["node"], row["case_id"], row["branch_id"]) for row in nodes}
    if (summary["run_id"] != formal_stage or summary["stage"] != "playwright" or identities != wanted
            or len(summary["cases"]) != len(nodes) or not all(
                row["status"] == "passed" and row.get("run_result_hash") for row in summary["cases"])):
        raise ValueError("E_WORKFLOW_FORMAL_V5_IDENTITY")
    result["deliveries"]["playwright-run"]["summary"] = str(summary_path)


CHROME_ACTIONS = {
    "query": "read", "assert": "read", "verify": "read", "screenshot": "read", "observe-network": "read",
    "fill": "fill", "select": "fill",
    "navigate": "click", "module-ready": "click", "click": "click", "check": "click", "login": "click",
    "submit": "click", "update": "click", "delete": "click", "approve": "click", "publish": "click",
}
CHROME_WRITES = {"fill", "select", "submit", "update", "delete", "approve", "publish"}


def confirm_chrome_steps(confirmed, approved):
    for planned, step in zip(confirmed, approved, strict=True):
        action = step["action"]
        postcondition = step.get("postcondition")
        intended = step.get("intent")
        risk = step["risk_level"]
        # The semantic step retains its Packet risk. Legacy fill plans keep their original write checks.
        if planned["action"] == "select":
            mismatch = action != "select"
        else:
            mismatch = (CHROME_ACTIONS.get(action) != planned["action"] or
                        action in CHROME_WRITES and risk not in {"r2-ui-write-test", "r3-high-impact"})
        if (mismatch or
                planned.get("risk_level", risk) != risk or
                intended is not None and planned["intent"] != intended or
                postcondition is not None and planned["expected_result"] != postcondition):
            raise ValueError("E_WORKFLOW_CHROME_STEP_SCOPE: " + step["step_id"])

        # A legacy non-assert step can rely on the expectation validated in the approved Chrome plan.
        if postcondition is None:
            continue
        # Packet stores structured postconditions as strings and may also use business prose.
        try:
            checks = json.loads(postcondition)
        except ValueError:
            continue
        if isinstance(checks, dict) and checks != planned["verify"]:
            raise ValueError("E_WORKFLOW_CHROME_STEP_SCOPE: " + step["step_id"])


def confirm_chrome_batch(chrome, plan, entries, scope, run_id):
    """按顺序核对原 Packet，不给重新分组、换窗或换尝试追加授权。"""
    if ("cases" not in plan or plan["run_id"] != run_id or plan["approval_ref"] != scope["approval_ref"]
            or not isinstance(entries, list) or len(entries) != len(plan["cases"])):
        raise ValueError("E_WORKFLOW_CHROME_BATCH")
    seen, writes = set(), set()
    for case, entry in zip(chrome.case_plans(plan), entries, strict=True):
        packet = entry["packet"]
        choice = select_packet(packet, exploration_executor="chrome")
        if (not choice["ok"] or choice["route"] != "explore" or packet["state"] in {"blocked", "done"}
                or packet["run"]["run_id"] != run_id or packet["packet_id"] in seen
                or (case["packet_id"], case["case_id"], case["branch_id"], case["approval_ref"]) !=
                (packet["packet_id"], packet["case"]["case_id"], packet["branch"]["branch_id"], plan["approval_ref"])
                or not chrome.text(case["case_version"])
                or any(case[key] != entry[key] for key in ("case_version", "attempt_ref", "target_url",
                                                            "approval_ref", "depends_on", "session_guard"))
                or case.get("linked_call") != entry.get("linked_call")
                or case.get("stopped_before") != entry.get("stopped_before")
                or [s["step_id"] for s in case["steps"]] != [s["step_id"] for s in packet["steps"]]):
            raise ValueError("E_WORKFLOW_CHROME_PLAN_IDENTITY")
        guard = case["session_guard"]
        if (not isinstance(case["depends_on"], list) or not set(case["depends_on"]) <= seen
                or not isinstance(guard, dict) or set(guard) != {"selector", "text"}
                or not all(chrome.text(value) for value in guard.values())):
            raise ValueError("E_WORKFLOW_CHROME_DEPENDENCY")
        seen.add(packet["packet_id"])
        confirm_chrome_steps(case["steps"], packet["steps"])
        for step, source in zip(case["steps"], packet["steps"], strict=True):
            if (not isinstance(step.get("target"), dict) or step.get("risk_level") != source["risk_level"]
                    or step.get("max_actions", 1) != 1
                    or ("write" in step["verify"]) != (source["action"] in {"submit", "update", "delete", "approve", "publish"})):
                raise ValueError("E_WORKFLOW_CHROME_STEP_SCOPE: " + step["step_id"])
            if "write" in step["verify"]:
                identity = (step["verify"]["response"]["object"]["value"], source["action"])
                if identity in writes:
                    raise ValueError("E_WORKFLOW_CHROME_BATCH_BUDGET")
                writes.add(identity)
    if type(scope.get("writes")) is not int or scope["writes"] != len(writes):
        raise ValueError("E_WORKFLOW_CHROME_BATCH_BUDGET")
    return choice


def initial_consent(suite, project, request, result, packets, cases, *, interactive=False):
    """Check the verified execution file against the selected Packet before taking a run claim."""
    exp = request["explore"]
    if interactive:
        # authorized() has already checked every sealed action against the original packets.
        targets = request["scope"].get("write_targets", {})
        cases = [{"id": case["case_id"], "branch_id": case["branch_id"], "steps": [
            dict(step_id=s["step_id"], action=s["intent"], permission=s.get("permission", {}),
                 operation="local" if s.get("credential_entry") else "aiAction"
                 if any(not a.get("focused") for a in s["actions"]) else "read",
                 native_verification=((case.get("original_case") or {}).get("version") == "1.3"
                                      and not s.get("credential_entry") and bool(s.get("result_checks"))),
                 observe={"write": next((targets.get(a["write"], {}).get("effect", a["write"])
                                         for a in s["actions"] if a.get("write")), None)})
            for s in case["steps"]]} for case in cases]
    writes = {"publish":{"publish","send"}, "submit":{"create","submit","send"},
              "approve":{"approve"}, "update":{"edit"}, "delete":{"delete"}}
    for packet, case in zip(packets, cases, strict=True):
        if (case["id"], case.get("branch_id", case["id"])) != (
                packet["case"]["case_id"], packet["branch"]["branch_id"]):
            raise ValueError("E_CONSENT_CASE")
        for action, step in zip(packet["steps"], case["steps"], strict=True):
            scope = step.get("permission", {})
            if (action["step_id"] != step["step_id"] or action.get("intent", step["action"]) != step["action"]
                    or scope.get("project", packet["scope"]["product"]) != packet["scope"]["product"]
                    or "module" in scope and scope["module"] not in packet["scope"]["module_path"]
                    or scope.get("environment", packet["scope"]["environment"]) != packet["scope"]["environment"]
                    or action["action"] in writes and scope.get("effect") not in writes[action["action"]]
                    or action["action"] == "assert" and scope.get("effect") != "read"):
                raise ValueError("E_CONSENT_PACKET")
    data = dict(consent=request.get("midscene_consent"), cases=cases, runId=exp["run_id"], outputRoot=str(project))
    if "model_calls" in request["scope"]:
        data["requestLimit"] = request["scope"]["model_calls"]
    data["execution"] = dict(plan=request["plan"], explore=exp, scope=request["scope"],
                             packets=packets, request_sha256=result["request_sha256"])
    evaluate_consent(suite, project, data, result)
    return data


def evaluate_consent(suite, project, data, result):
    script = suite.skill_path("explore") / "scripts/first_consent.cjs"
    try:
        child = subprocess.run([shutil.which("node") or "node", str(script)], cwd=project,
                               input=json.dumps(data).encode(), capture_output=True, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("E_CONSENT_TIMEOUT") from exc
    if child.returncode:
        raise ValueError("E_CONSENT_INPUT")
    result["consent"] = json.loads(child.stdout)
    if result["consent"].get("stop_reason"):
        raise ValueError(result["consent"]["stop_reason"])
    if "attempt" in result["consent"]:
        data["attempt"] = result["consent"]["attempt"]


def workflow(suite, request_path, approved_sha256):
    from .codex_dispatch_state import publish
    raw = request_path.read_bytes()
    fingerprint = digest(raw)
    result = {"status": "stopped", "request_sha256": fingerprint, "deliveries": {}}
    if approved_sha256 != fingerprint:
        return dict(result, reason="E_WORKFLOW_APPROVAL_REQUIRED")
    request = json.loads(raw)
    try:
        project = Path(request["project"]).resolve(strict=True)
        if not Path(request["project"]).is_absolute() or Path(request["suite"]).resolve() != suite.root:
            raise ValueError("E_WORKFLOW_SELECTED_INSTALLATION")
        consent = request.get("midscene_consent")
        if (isinstance(consent, dict) and isinstance(consent.get("instruction"), dict)
                and consent["instruction"].get("mode") in {"inspect", "change"}):
            evaluate_consent(suite, project, {"consent": consent, "outputRoot": str(project)}, result)
            return dict(result, status=result["consent"]["status"])
        if not isinstance(request["scope"], dict) or not request["scope"].get("approval_ref"):
            raise ValueError("E_WORKFLOW_AUTHORIZATION_SCOPE")
        exp = request["explore"]
        run_id = exp["run_id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", run_id):
            raise ValueError("E_WORKFLOW_RUN_ID")
        layout = ProjectLayout(project)
        plan = request["plan"]
        executor = exp.get("executor")
        _, method = select_exploration(executor)
        if {"resume_create", "resume_prefix", "resume_cancelled", "resume_second", "chrome_continuation"} & request["scope"].keys() and exp.get("mode") != "interactive":
            raise ValueError("E_INTERACTIVE_RESUME")
        if exp.get("mode") == "interactive":
            from .interactive_flow import interactive_workflow
            return interactive_workflow(suite, project, layout, request, result, request_path)
        runner_file = exp["steps"] if method == "explore-chrome" else exp["runner"]
        verify_files(project, exp["files"], [plan["file"], runner_file])
        source = json.loads(path_in(project, plan["file"]).read_bytes())
        batch = plan["kind"] == "packets" and method == "explore-chrome"
        consent_batch = plan["kind"] == "packets" and method != "explore-chrome" and "midscene_consent" in request
        if plan["kind"] == "source":
            packet, missing = owned(suite, "plan", "build_plan").build(source)
            if missing:
                return dict(result, reason="E_WORKFLOW_PLAN_MISSING", missing=missing)
        elif plan["kind"] == "packet" or batch or consent_batch:
            packet = source
        else:
            raise ValueError("E_WORKFLOW_PLAN_KIND")
        packets = [item["packet"] for item in packet] if batch else packet if consent_batch else [packet]
        poc = request["scope"].get("poc")
        if "poc" in request["scope"] or any("poc" in item["scope"] for item in packets):
            from .poc_evidence import confirmed_poc, original_policy
            if not packets or any(not confirmed_poc(poc, item["scope"]) or poc != item["scope"].get("poc")
                                  or not original_policy(item["evidence_policy"]) for item in packets):
                raise ValueError("E_WORKFLOW_POC_SCOPE")
            if method != "explore-chrome" and not exp.get("steps"):
                raise ValueError("E_WORKFLOW_POC_STEPS_REQUIRED")
        for current in (packet if consent_batch else [] if batch else [packet]):
            choice = select_packet(current, exploration_executor=executor)
            if not choice["ok"] or choice["route"] != "explore" or current["state"] in {"blocked", "done"}:
                raise ValueError("E_WORKFLOW_PACKET_NOT_READY_FOR_EXPLORATION")
            if current["run"]["run_id"] != run_id:
                raise ValueError("E_WORKFLOW_PACKET_IDENTITY")
        consent_data = None
        if method != "explore-chrome" and ("midscene_consent" in request or "steps" in exp):
            if not exp.get("steps"):
                return dict(result, reason="E_WORKFLOW_PLAN_MISSING", missing=["explore.steps"])
            verify_files(project, exp["files"], [exp["steps"]])
            cases = json.loads(path_in(project, exp["steps"]).read_bytes())
            consent_data = initial_consent(suite, project, request, result, packet if consent_batch else [packet], cases)
            if poc:
                consent_data["poc"] = poc
            if not result["consent"]["allowed"]:
                return dict(result, reason="E_MIDSCENE_CONSENT")
        trace = project / "临时" / "workflow" / run_id
        path_in(project, str(trace.relative_to(project)))
        identity = dict(plan=plan, explore=exp, suite=str(suite.root), scope=request["scope"])
        if consent_data:
            identity["consent"] = request["midscene_consent"]
        binding = digest(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode("utf8"))
        claim = {"binding_sha256": binding}
        reopen = False
        stage = "midscene"
        chrome_plan = None
        if method == "explore-chrome":
            stage = method
            chrome = owned(suite, "explore-chrome", "publish")
            chrome_plan = path_in(project, runner_file)
            chrome_sha = exp["files"][runner_file]
            approval_ref = request["scope"]["approval_ref"]
            if not isinstance(approval_ref, str):
                raise ValueError("E_WORKFLOW_AUTHORIZATION_SCOPE")
            approval = digest(approval_ref.encode("utf8"))
            reservation = trace.parent / ("chrome-" + approval + ".json")
            if not batch and not reservation.exists():
                reservation = None  # Standard single-case runs have no batch approval file.
            reopen = reopening_chrome(layout, trace, reservation, claim, batch_ref=approval_ref if batch else None)
            validate = chrome.validate_recorded_plan if batch and reopen else chrome.validate_plan
            confirmed = validate(chrome_plan.read_bytes(), chrome_sha)
            if batch:
                choice = confirm_chrome_batch(chrome, confirmed, packet, request["scope"], run_id)
            else:
                if ("cases" in confirmed or
                        (confirmed["run_id"], confirmed["case_id"], confirmed["branch_id"], confirmed["approval_ref"]) !=
                        (run_id, packet["case"]["case_id"], packet["branch"]["branch_id"], request["scope"]["approval_ref"])
                        or [step["step_id"] for step in confirmed["steps"]] != [step["step_id"] for step in packet["steps"]]):
                    raise ValueError("E_WORKFLOW_CHROME_PLAN_IDENTITY")
                confirm_chrome_steps(confirmed["steps"], packet["steps"])
        new = False
        if not reopen:
            trace.mkdir(parents=True, exist_ok=True)
            if chrome_plan and reservation is not None:
                take_claim(reservation, claim)
            new = take_claim(trace / "explore-claim.json", claim)
        result["deliveries"]["plan"] = str(trace / "packet.json")
        env = dict(os.environ, UI_TEST_SUITE=str(suite.root), UI_TEST_PROJECT=str(project),
                   UI_TEST_EXPLORATION_RUN_ID=run_id, UI_TEST_PYTHON=sys.executable,
                   PYTHONPATH=os.pathsep.join([str(suite.root), str(suite.root/"scripts"), os.environ.get("PYTHONPATH", "")]))
        if new:
            publish(trace / "explore-authorization.json", {"request_sha256": fingerprint, "binding_sha256": binding})
            if consent_data:
                attempt = consent_data["attempt"]
                publish(trace / "midscene-attempt.json", attempt)
                for p in packet if consent_batch else [packet]:
                    p.setdefault("artifact_refs", []).append("midscene-attempt.json")
            publish(trace / "packet.json", packet)
            if chrome_plan:
                handoff = chrome.prepare(suite, project, chrome_plan, chrome_sha, poc=poc)
                if batch:
                    handoff.update(batch_entry=str(suite.root / "scripts/chrome_batch.cjs"),
                                   packet_sha256=digest((trace / "packet.json").read_bytes()))
                return dict(result, reason="E_WORKFLOW_CHROME_HANDOFF_REQUIRED",
                            exploration_handoff={**handoff, "child_skill": choice["skill"],
                                                 "packet": str(trace / "packet.json")})
            env["UI_TEST_EXPLORE_ENTRY"] = str(suite.skill_path("explore") / "scripts/exploration_stage.cjs")
            env.pop("UI_TEST_CONSENT_FILE", None)
            env.pop("UI_TEST_EXPLORE_STEPS", None)
            if consent_data:
                handoff = trace / "midscene-consent.json"
                publish(handoff, consent_data)
                env["UI_TEST_CONSENT_FILE"] = str(handoff)
                env["UI_TEST_EXPLORE_STEPS"] = str(path_in(project, exp["steps"]))
            if consent_data:
                verify_files(project, exp["files"], [plan["file"], runner_file, exp["steps"]])
            code = invoke([shutil.which("node") or "node", str(path_in(project, runner_file))], project, env)
            publish(trace / "explore-exit.json", {"exit": code})
        if chrome_plan:
            if not (layout.run_dir(stage, run_id) / "stage.json").is_file():
                raise ValueError("E_WORKFLOW_EXPLORATION_EXIT_UNCONFIRMED: inspect current attempt before continuing")
        elif not (trace / "explore-exit.json").is_file():
            raise ValueError("E_WORKFLOW_EXPLORATION_EXIT_UNCONFIRMED: inspect current attempt before continuing")
        delivery, obs = load_exploration(layout, run_id, stage)
        if chrome_plan and obs.get("plan_sha256") != chrome_sha:
            raise ValueError("E_WORKFLOW_CHROME_PLAN_IDENTITY")
        if chrome_plan:
            evidence = suite.load_package("evidence")
            for index, case in enumerate(obs["cases"]):
                evidence.chrome_case_attempted(case, f"/cases/{index}/steps")
        result["deliveries"]["explore"] = delivery
        delivery["execution_method"] = method
        view = project_exploration(suite, delivery, obs)
        if view and view["summary"]["unknown_writes"]:
            raise ValueError("E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN")
        if not chrome_plan and json.loads((trace / "explore-exit.json").read_bytes())["exit"]:
            raise ValueError("E_WORKFLOW_EXPLORATION_REVIEW")
        if any(step.get("write_state") in {"unknown", "write_unconfirmed", "write_unknown", "write_outcome_unknown"}
               or step.get("status") == "unknown" for case in obs["cases"] for step in case["steps"]):
            raise ValueError("E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN")
        if "recorded_status" in delivery:
            if delivery["status"] != "observed":
                raise ValueError("E_WORKFLOW_EXPLORATION_REVIEW")
            if not request.get("build") and not request.get("formal"):
                return dict(result, status="completed", reason="E_WORKFLOW_EXPLORATION_ONLY")
        if delivery["status"] != "observed":
            blocked = [{key: case.get(key) for key in ("case_id", "branch_id", "attempt_ref", "reason")}
                       for case in obs["cases"] if case["status"] == "blocked" or
                       chrome_plan and case["status"] in {"not_executed", "not-executed"}]
            formal_review = (request.get("formal") or {}).get("reviewed_blockers")
            result["exploration_blockers"] = blocked
            if view and view["history"]:
                # Keep the original blocker binding for authorization. Never ask
                # again about a settled occurrence when reopening this batch.
                reason = owned(suite, "execution-report", "stage_report").case_reason
                rows = {(c["case_id"], c["branch_id"], c["attempt_ref"]): c for c in obs["cases"]}
                result["exploration_blockers"] = [
                    dict(b, reason=reason(rows[b["case_id"], b["branch_id"], b["attempt_ref"]], view))
                    for b in blocked]
            if chrome_plan or not blocked or formal_review != blocked or request.get("build"):
                if view and view["history"] and not view["groups"] and all(c["final_passed"] for c in view["cases"]):
                    return dict(result, reason="E_WORKFLOW_EXPLORATION_REVIEWED")
                raise ValueError("E_WORKFLOW_EXPLORATION_REVIEW")
        if request.get("build"):
            result["deliveries"]["script-build"] = build_script(suite, request["build"], project, env, obs, delivery)
        if not request.get("formal"):
            return dict(result, reason="E_WORKFLOW_FORMAL_MISSING", missing=["formal authorization, checks and selected nodes"])
        formal = request["formal"]
        if not formal.get("approval_ref") or not formal.get("checks") or not formal.get("nodes"):
            raise ValueError("E_WORKFLOW_FORMAL_PREREQUISITES: approval_ref, checks, nodes")
        if formal.get("observations_sha256") and formal["observations_sha256"] != delivery["observations_sha256"]:
            raise ValueError("E_WORKFLOW_FORMAL_OBSERVATIONS_CHANGED")
        finish_formal(suite, project, layout, trace, env, formal, obs, delivery, fingerprint, result)
        result["status"] = "completed"
    except (ValueError, KeyError, TypeError, OSError) as exc:
        result["reason"] = str(exc)
    return result
