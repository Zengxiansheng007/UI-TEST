"""Call only the explicitly configured adapter after the host owns its stage."""
import json
import os
from pathlib import Path
import subprocess
import sys


def finish_case_delivery(batch, output, delivery):
    if not any("case_binding" in step for case in batch["cases"]
               for step in case.get("planned_steps", [])):
        return delivery
    adapter = Path(os.environ.get("UI_TEST_CASE_ADAPTER", ""))
    entry = adapter / "scripts/ui_test_suite.py"
    if not adapter.is_absolute() or not entry.is_file():
        raise ValueError("E_CASE_ADAPTER_REQUIRED")
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(entry),
                             "case-delivery", str(output / "observations.json")],
                            capture_output=True, encoding="utf8", timeout=120)
    if result.returncode:
        raise ValueError("E_CASE_DELIVERY: " + result.stderr.strip()[:300])
    return {**delivery, **json.loads(result.stdout)}
