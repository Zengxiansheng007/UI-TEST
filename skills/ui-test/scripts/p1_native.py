"""Read a sealed P0 once and requalify individual native results without publishing."""
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import sys

from ui_test_core.native_results import qualified_ids
from ui_test_core.suite import selected_suite


def inspect(file, expected, identity):
    data = file.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("P1 original changed")
    archive = json.loads(data)
    stage = archive["stage"]
    package = selected_suite(Path(__file__).resolve().parents[1]).load_package("execution-report")
    if not import_module(package.__name__ + ".observations").projection_matches(archive, file.parent):
        raise ValueError("P1 projection changed")
    case, = [row for row in archive["cases"]
             if [row[k] for k in ("run_id", "case_id", "branch_id", "attempt_ref")] == identity]
    original = case["original_requirements"]
    if original["case_id"] != case["case_id"] or original["version"] != "1.3":
        raise ValueError("P1 original case mismatch")
    facts = {}
    for step in case["steps"]:
        sid = step["step_id"]
        req, = [s for s in original["steps"] if s["step_id"] == sid]
        ids = qualified_ids(stage, case, step, req, file.parent.parent.parent)
        facts[sid] = sorted(ids)
    return facts


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1]), sys.argv[2], sys.argv[3:])))
