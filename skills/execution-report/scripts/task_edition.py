"""Read a stage's sealed task and related receipts in the selected project, including relocated copies."""
from pathlib import Path

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.interactive_flow import require
from ui_test_core.interactive_projection import same
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json
from ui_test_core.task_progress import prior_segment, related_effects, restore_lineage, task_identity
from ui_test_core.workflow import digest, load_exploration


def _source(folder, name, sha=None):
    path = folder / name
    require(path.parent == folder and path.resolve() == path and ":" not in name, "TASK_SOURCE")
    validate_existing_path_containment(folder, path)
    if sha is not None:
        require(digest(path.read_bytes()) == sha, "TASK_SOURCE")
    return path


def _registered(root, stage, run):
    """No reservation replay or use of paths outside this copy."""
    from ui_test_core.interactive_publish import seal
    layout = ProjectLayout(root)
    delivery, batch = load_exploration(layout, run, stage)
    folder = layout.run_dir(stage, run)
    for key in ("stage", "report", "observations", "evidence"):
        validate_existing_path_containment(root, Path(delivery[key]))
    seal(folder, batch, create=False)
    view = batch["task_progress"]
    segment = view["segments"][-1]
    require((segment["stage"], segment["run_id"]) == (stage, run), "TASK_IDENTITY")
    _sources(root, batch)
    binding = root / "临时" / "workflow" / run / "task-binding.json"
    validate_existing_path_containment(root, binding)
    h, steps = _context(folder, batch)
    require(same(h["task_binding"], load_strict_json(binding)), "TASK_IDENTITY")
    return dict(h, output=str(folder)), restore_lineage(dict(h, project=str(root)), view), steps


def _context(folder, batch):
    h = load_strict_json(_source(folder, "interactive-reservation.json"))
    view = batch["task_progress"]
    require(all(h[k] == batch[k] for k in ("run_id", "stage", "plan_sha256", "request_sha256"))
            and task_identity(h) == view["task_id"] and all(h["task_binding"][k] == view[k]
            for k in ("candidate", "task_id")), "TASK_IDENTITY")
    filename = "chrome-plan.json" if batch["stage"] == "explore-chrome" else "midscene-plan.json"
    plan = load_strict_json(_source(folder, filename, batch["plan_sha256"]))
    return h, {s["step_id"]: (c, s) for c in plan["cases"] for s in c["steps"]}


def _sources(root, batch):
    folder = ProjectLayout(root).run_dir(batch["stage"], batch["run_id"])
    for name, sha in batch["source_files"].items():
        if not name.startswith("images/"):  # Page and auxiliary gaps have their own quality assessment.
            _source(folder, name, sha)


def native_source(root, folder, proof):
    relative = Path(proof["file"])
    require(not relative.anchor and ".." not in relative.parts and relative.suffix == ".json"
            and (root / relative).parent == folder, "TASK_SOURCE")
    return _source(folder, relative.name, proof["sha256"])


def _missing_values(root, batch, segment, checked=()):
    """Recheck the distinct business evidence files. A damaged observation affects only its own step."""
    folder = ProjectLayout(root).run_dir(batch["stage"], batch["run_id"])
    rows = {s["step_id"]: s for case in batch["cases"] for s in case["steps"]}
    required = {(s["step_id"], c["id"]) for case in batch["cases"]
                for s in case.get("planned_steps", []) for c in s.get("result_checks", [])
                if c.get("kind", "business") == "business"}
    missing = set()
    for item in segment["steps"]:
        sid = item["step_id"]
        if not item["covered"] and sid not in checked:
            continue
        for result in rows[sid].get("results", []):
            if (sid, result["result_id"]) not in required or not isinstance(result.get("evidence"), dict):
                continue
            try:
                native_source(root, folder, result["evidence"])
            except (ValueError, OSError, KeyError, TypeError):
                missing.add(sid)
    return missing


def effective_reviews(root, view, *, include_current=False):
    """Replay registered adverse judgments on their original attempt, leaving sealed rows intact."""
    from .four_results import apply_counterevidence, assess_batch
    from ui_test_core.suite import selected_suite

    failures = []
    owned = [segment for segment in view["segments"] if not segment.get("external")]
    for segment in owned if include_current else owned[:-1]:
        if segment.get("historical") or segment["candidate"] != view["candidate"]:
            continue
        folder = ProjectLayout(root).run_dir(segment["stage"], segment["run_id"])
        record = load_strict_json(_source(folder, "stage.json"))
        if not record.get("anomaly_review") and not (folder / "anomaly-decisions.json").exists():
            continue
        source = _source(folder, "observations.json")
        latest = selected_suite().load_package("review").review_anomalies(source)
        require(not latest.get("sync_required"), "TASK_REVIEW")
        if not any(a["decision"] == "confirm_fail" for a in latest["effective"].values()):
            continue
        cases = assess_batch(load_strict_json(source), folder)
        apply_counterevidence(cases, latest["effective"])
        for case in cases:
            for step in case["assessment"]["steps"]:
                if step.get("counterevidence"):
                    failures.append(dict(run_id=segment["run_id"], revision=latest["revision"],
                                         case_id=case["case_id"], branch_id=case["branch_id"],
                                         attempt_ref=case["attempt_ref"], step_id=step["step_id"]))
    return dict(view, business="failed", reviewed_failures=failures) if failures else view


def task_edition(batch, folder, cases):
    """A report may show another actor's effect but can never grant continuation rights."""
    from .observations import projection_matches
    if not batch.get("task_progress") or folder.parent.name != "运行" or not projection_matches(batch, folder):
        return None
    root = folder.parent.parent
    view = batch["task_progress"]
    try:
        h, steps = _context(folder, batch)
        _sources(root, batch)
        h = dict(h, project=str(root))
        view = restore_lineage(h, view)
        missing = _missing_values(root, batch, view["segments"][-1])
        for i, segment in enumerate(view["segments"][:-1]):
            if segment.get("historical"):
                # The unbound creation is verified against its direct successor,
                # even if this report belongs to a much later run.
                successor = view["segments"][i + 1]
                owner = h if successor["run_id"] == batch["run_id"] else _registered(
                    root, successor["stage"], successor["run_id"])[0]
                prior = prior_segment(dict(owner, project=str(root)))
                require(i == 0 and prior and same(prior["segments"], [segment]), "TASK_SOURCE")
                continue
            prior = _registered(root, segment["stage"], segment["run_id"])[1]
            prior_folder = ProjectLayout(root).run_dir(segment["stage"], segment["run_id"])
            missing.update(_missing_values(root, load_strict_json(prior_folder / "observations.json"), segment, view["checked"]))
            require(prior["task_id"] == view["task_id"] and
                    same(prior["segments"], view["segments"][:i + 1]), "TASK_SOURCE")
        view = related_effects(root, h, view, steps, read_run=_registered)
        view = effective_reviews(root, view)
    except (ValueError, KeyError, OSError, TypeError, IndexError, AttributeError):
        # Historical decisions stay visible but missing sources cannot prove independent completion.
        return dict(view, independent=False, complete=False, continuous=False,
                    business="failed" if view["business"] == "failed" else "undetermined",
                    checked=[], remaining=list(view["required"]), source_unavailable=True,
                    limitations=[*view["limitations"], "原件或分段归属无法核实，仅列封存历史，不能据此续验"])
    if missing:
        checked = [sid for sid in view["checked"] if sid not in missing]
        failed = bool(view.get("reviewed_failures")) or any(s["business"] == "failed" and s["step_id"] not in missing
                     for seg in view["segments"] if not seg.get("external") and seg["candidate"] == view["candidate"]
                     for s in seg["steps"])
        view = dict(view, independent=False, complete=False, continuous=False, checked=checked,
                    remaining=[sid for sid in view["required"] if sid not in checked],
                    business="failed" if failed else "undetermined",
                    limitations=[*view["limitations"], "读值原件缺失或冲突 · " + "、".join(sorted(missing))])
    if any(c.get("assessment", {}).get("case_business") == "failed" for c in cases):
        view = dict(view, business="failed")
    return view
