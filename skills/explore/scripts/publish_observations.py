"""Publish validated Midscene observations through the selected report owner."""
import json
import sys
import os
import runpy
from pathlib import Path


def runtime():
    # Legacy commands use the source distribution layout when no installed suite is selected.
    configured = os.environ.get("UI_TEST_SUITE")
    default = Path(__file__).resolve().parents[2] / "ui-test"
    first = Path(configured.split(os.pathsep)[0]) if configured else default
    launcher = first / "scripts/ui_test_suite.py"
    if not launcher.is_file():
        raise ValueError("E_SUITE_MISSING: " + str(first))
    root = runpy.run_path(str(launcher))["activate"]()
    from ui_test_core.suite import selected_suite
    return selected_suite(root)

suite = runtime()
owner = suite.load_package("execution-report")
from ui_test_core.artifact_layout import ProjectLayout
scan_sensitive = owner.scan_sensitive


def deliver(batch, output, *, archived=False):
    if batch.get("stage") != "midscene":
        raise ValueError("E_EXPLORATION_BATCH_IDENTITY")
    return owner.deliver_observations(suite, batch, output, archived=archived, require_product=not archived)


if __name__ == "__main__":
    if sys.argv[1] == "--prepare-monitor":
        from stage_monitor import validation
        from ui_test_core.case_delivery import validate_case_sources
        plans = json.load(sys.stdin)
        root = validation(suite, plans)
        if any((p.get("original_case") or {}).get("version") == "1.3" for p in plans):
            validate_case_sources(Path(sys.argv[2]), "midscene", sys.argv[3], plans)
        print(json.dumps(str(root)))
    elif sys.argv[1] == "--bind-plans":
        from ui_test_core.execution_version import bind_exploration
        print(json.dumps([bind_exploration(sys.argv[2], plan) for plan in json.load(sys.stdin)]))
    elif sys.argv[1] == "--bind-plan":
        from ui_test_core.execution_version import bind_exploration
        print(json.dumps(bind_exploration(sys.argv[2], json.load(sys.stdin))))
    elif sys.argv[1] == "--event":
        from ui_test_core.stage_events import stage_started, record_attempt

        output = Path(sys.argv[2]).resolve()
        root = output.parent.parent
        run_id, event = sys.argv[3:5]
        data = json.load(sys.stdin)
        if ProjectLayout(root).run_dir("midscene", run_id) != output or scan_sensitive(data):
            raise ValueError("E_EXPLORATION_CHECKPOINT")
        if event == "start":
            result = stage_started(root, "midscene", run_id, data["started_at"], data["owners"])
        elif event == "attempt":
            attempt = {k: data[k] for k in ("attempt_ref", "status", "version", "binding") if k in data}
            result = record_attempt(root, "midscene", run_id, data, attempt, observation=data)
        else:
            raise ValueError("E_EXPLORATION_EVENT")
        print(json.dumps(result))
    elif sys.argv[1] == "--reserve":
        try:
            reserved = ProjectLayout(sys.argv[2]).reserve_run("midscene", sys.argv[3], exclusive=True)
        except FileExistsError:
            reserved = None
        print(json.dumps(str(reserved) if reserved else None))
    elif sys.argv[1] == "--allocate":
        print(json.dumps(str(ProjectLayout(sys.argv[2]).run_dir("midscene", sys.argv[3]))))
    elif sys.argv[1] == "--archive":
        source = Path(sys.argv[2]).resolve(strict=True)
        if source.name != "observations.json":
            raise ValueError("E_EXPLORATION_ARCHIVE")
        print(json.dumps(deliver(json.loads(source.read_text(encoding="utf8")), source.parent, archived=True)))
    else:
        from stage_monitor import project
        output = Path(sys.argv[1]).resolve()
        batch = project(suite, output, sys.stdin.buffer.read())
        delivery = deliver(batch, output)
        if any(case["status"] == "blocked" for case in batch["cases"]):
            delivery["review_required"] = True
        if "summary" in batch:
            delivery["summary"] = batch["summary"]
        print(json.dumps(delivery))
