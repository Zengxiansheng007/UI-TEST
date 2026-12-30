"""Call only the explicitly configured adapter after the host owns its stage."""
import json
import os
from pathlib import Path
import subprocess
import sys


def adapter_entry():
    adapter = Path(os.environ.get("UI_TEST_CASE_ADAPTER", ""))
    entry = adapter / "scripts/ui_test_suite.py"
    if not adapter.is_absolute() or not entry.is_file():
        raise ValueError("E_CASE_ADAPTER_REQUIRED")
    return entry


def validate_case_sources(project, stage, run_id, plans):
    """Validate bound sources before reservation, independently of the report."""
    from .case_results import original_requirements

    cases = []
    for plan in plans:
        raw = plan.get("original_case")
        if not isinstance(raw, dict) or raw.get("version") != "1.3":
            continue
        original = original_requirements(plan)["original_requirements"]
        steps = plan["steps"]
        if not any("case_binding" in step for step in steps):
            if original.get("source_branch_id"):
                raise ValueError("E_CASE_BINDING_MISSING")
            continue
        branch = original.get("source_branch_id")
        if not branch or not all(step.get("case_binding", {}).get("branch_id") == branch for step in steps):
            raise ValueError("E_CASE_BRANCH_MISMATCH")
        fields = ("step_id", "result_checks", "case_plan_sha256", "case_binding")
        items = [{k: step[k] for k in fields} for step in steps]
        cases.append(dict(case_id=plan["case_id"], branch_id=plan["branch_id"],
                          attempt_ref=plan["attempt_ref"], source_branch_id=branch, planned_steps=items))
    if not cases:
        return
    payload = dict(stage=stage, run_id=run_id, cases=cases)
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(adapter_entry()),
                             "case-validate", str(project)], input=json.dumps(payload), capture_output=True,
                            encoding="utf8", timeout=120)
    if result.returncode or json.loads(result.stdout).get("validated") is not True:
        raise ValueError("E_CASE_SOURCE_UNVERIFIED")


def finish_case_delivery(batch, output, delivery):
    if not any("case_binding" in step for case in batch["cases"]
               for step in case.get("planned_steps", [])):
        return delivery
    entry = adapter_entry()
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(entry),
                             "case-delivery", str(output / "observations.json")],
                            capture_output=True, encoding="utf8", timeout=120)
    if result.returncode:
        raise ValueError("E_CASE_DELIVERY: " + result.stderr.strip()[:300])
    return {**delivery, **json.loads(result.stdout)}
