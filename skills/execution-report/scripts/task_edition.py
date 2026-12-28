"""Read a stage's sealed task and related receipts in the selected project, including relocated copies."""
from pathlib import Path

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.interactive_flow import require
from ui_test_core.interactive_projection import same
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json
from ui_test_core.task_progress import (UNKNOWN_EFFECT, prior_segment, related_effects, restore_lineage,
                                        summarize, task_identity)
from ui_test_core.workflow import digest, load_exploration


def _source(folder, name, sha=None):
    path = folder / name
    require(path.parent == folder and path.resolve() == path and ":" not in name, "TASK_SOURCE")
    validate_existing_path_containment(folder, path)
    if sha is not None:
        require(digest(path.read_bytes()) == sha, "TASK_SOURCE")
    return path


def _registered(root, stage, run, *, missing=None):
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
    _sources(root, batch, missing)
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


def _sources(root, batch, missing=None):
    folder = ProjectLayout(root).run_dir(batch["stage"], batch["run_id"])
    for name, sha in batch["source_files"].items():
        if not name.startswith("images/"):  # Page and auxiliary gaps have their own quality assessment.
            try:
                _source(folder, name, sha)
            except (ValueError, OSError):
                # Only the report reader can isolate a damaged step receipt. Shared inputs
                # and calls from the effect/identity verifier still require every source.
                if missing is None:
                    raise
                rows = batch["task_progress"]["segments"][-1]["steps"]
                affected = [r["step_id"] for r in rows if r["source_record"] == dict(file=name, sha256=sha)]
                if not affected:
                    raise
                missing.update(affected)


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


_UNAVAILABLE = (ValueError, KeyError, OSError, TypeError, IndexError, AttributeError)


def _historical_prefix(root, batch, h, view, end):
    """The first bound successor owns the complete pre-binding prefix."""
    segments = view["segments"]
    require(end < len(segments), "TASK_SOURCE")
    successor = segments[end]
    if end == len(segments) - 1:
        _sources(root, batch, missing=set())
        owner = h
    else:
        owner, progress, _ = _registered(root, successor["stage"], successor["run_id"], missing=set())
        require(same(progress["segments"], segments[:end + 1]), "TASK_SOURCE")
    require(owner["task_binding"]["task_id"] == view["task_id"], "TASK_SOURCE")
    # Reopen every original recursively, including any cancelled attempt.
    prior = prior_segment(dict(owner, project=str(root)))
    require(prior and same(prior["segments"], segments[:end]), "TASK_SOURCE")


def _segment_sources(root, batch, view, i, missing):
    segment = view["segments"][i]
    require(not segment.get("historical"), "TASK_SOURCE")
    if i == len(view["segments"]) - 1:
        _sources(root, batch, missing)
        return batch
    prior = _registered(root, segment["stage"], segment["run_id"], missing=missing)[1]
    require(prior["task_id"] == view["task_id"] and
            same(prior["segments"], view["segments"][:i + 1]), "TASK_SOURCE")
    folder = ProjectLayout(root).run_dir(segment["stage"], segment["run_id"])
    return load_strict_json(_source(folder, "observations.json"))


def _unavailable(view, verified, limitations, checked, failed):
    """Keep the original count, but revoke readback credit if either endpoint was lost."""
    def key(event):
        return event["run_id"], event["step_id"], event["id"]
    resolved = {key(w) for w in verified if w.get("readback_run")}
    original = {key(w): w for segment in view["segments"] for w in segment["writes"]}
    writes = [original[key(w)] if w.get("readback_run") and key(w) not in resolved else w
              for w in view["writes"]]
    reasons = [*view["limitations"], *limitations]
    if any(w["state"] == "unknown" for w in writes) and UNKNOWN_EFFECT not in reasons:
        reasons.append(UNKNOWN_EFFECT)
    return dict(view, independent=False, complete=False, continuous=False, checked=checked, writes=writes,
                remaining=[sid for sid in view["required"] if sid not in checked],
                business="failed" if failed else "undetermined", source_unavailable=True,
                limitations=reasons)


def _partial(view, verified, limitations):
    """Recount surviving attempts. Both ends of a deferred readback must survive."""
    available = {(seg["run_id"], row["step_id"]) for seg in verified for row in seg["steps"]}
    for seg in verified:
        proof = seg.get("prior_reconciliation")
        if proof and ((proof["run_id"], proof["step_id"]) not in available or
                      (seg["run_id"], proof["readback_step"]) not in available):
            del seg["prior_reconciliation"]
    binding = {key: view[key] for key in ("task_id", "candidate")}
    facts = summarize(binding, view["executor"], view["required"], verified, limitations.copy())
    checked = [sid for sid in view["checked"] if sid in facts["checked"]]
    failed = view.get("reviewed_failures") or facts["business"] == "failed"
    return _unavailable(view, facts["writes"], limitations, checked, failed)


def task_edition(batch, folder, cases):
    """A report may show another actor's effect but can never grant continuation rights."""
    from .observations import projection_matches
    if not batch.get("task_progress") or folder.parent.name != "运行" or not projection_matches(batch, folder):
        return None
    root = folder.parent.parent
    view = batch["task_progress"]
    try:
        h, steps = _context(folder, batch)
        h = dict(h, project=str(root))
        view = restore_lineage(h, view)
        verified, failures, gaps = [], [], []
        segments = view["segments"]
        first = next((i for i, s in enumerate(segments) if not s.get("historical")), len(segments))
        if first:
            try:
                _historical_prefix(root, batch, h, view, first)
            except _UNAVAILABLE:
                gaps.append("原件或分段归属无法核实 · " + "、".join(s["run_id"] for s in segments[:first]))
        for i, segment in enumerate(segments[first:], first):
            missing = set()
            try:
                original = _segment_sources(root, batch, view, i, missing)
                missing.update(_missing_values(root, original, segment, view["checked"]))
                if i < len(view["segments"]) - 1:
                    review = effective_reviews(root, dict(candidate=view["candidate"], segments=[segment]),
                                               include_current=True)
                    failures.extend(f for f in review.get("reviewed_failures", []) if f["step_id"] not in missing)
            except _UNAVAILABLE:
                gaps.append("原件或分段归属无法核实 · " + segment["run_id"])
                continue
            if missing:
                gaps.append("步骤或读值原件缺失或冲突 · " + segment["run_id"] + " · " + "、".join(sorted(missing)))
            verified.append(dict(segment, steps=[s for s in segment["steps"] if s["step_id"] not in missing]))
        view = related_effects(root, h, view, steps, read_run=_registered)
        if failures:
            view = dict(view, business="failed", reviewed_failures=failures)
        if gaps:
            view = _partial(view, verified, gaps)
    except _UNAVAILABLE:
        # No trustworthy task identity or lineage for an independent recount.
        return _unavailable(view, [], ["原件或分段归属无法核实，仅列封存历史，不能据此续验"],
                            [], view["business"] == "failed")
    if any(c.get("assessment", {}).get("case_business") == "failed" for c in cases):
        view = dict(view, business="failed")
    return view
