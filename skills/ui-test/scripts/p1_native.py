"""Re-check the sealed P0 with the selected report owner's original assessment."""
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import sys

from ui_test_core.native_results import TOOLS
from ui_test_core.suite import selected_suite


def original_page(report, observations, archive, case, step, folder):
    """Require direct, reviewed originals with the same ownership and intact bytes."""
    if not step.get("images"):
        return False
    proof = import_module(report + ".page_proof")
    try:
        if not proof.required_original(step):
            return False
        owner = {k: case[k] for k in ("run_id", "case_id", "attempt_ref")}
        owner.update(stage=archive["stage"], step_id=step["step_id"])
        ambiguous = sum(c["case_id"] == case["case_id"] and c["attempt_ref"] == case["attempt_ref"]
                        for c in archive["cases"]) > 1
        for image in step["images"]:
            if image.get("full_page") is not True or not proof.direct_picture(image):
                continue
            observations.check_image_identity(archive["stage"], case, dict(step, images=[image]))
            expected = dict(owner)
            if "branch_id" in image or ambiguous:
                expected["branch_id"] = case["branch_id"]
            path = observations.verify_capture(image, expected, folder)
            if path:
                pixels, _ = observations.read_bitmap(dict(image, path=path))
                if not pixels:
                    return False
            elif not image.get("missing_reason"):
                return False
        return True
    except (AttributeError, KeyError, TypeError, ValueError, OSError):
        return False


def inspect(file, expected, identity):
    data = file.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("P1 original changed")
    archive = json.loads(data)
    stage = archive["stage"]
    suite = selected_suite()
    report = suite.load_package("execution-report").__name__
    observations = import_module(report + ".observations")
    if not observations.projection_matches(archive, file.parent):
        raise ValueError("P1 projection changed")
    index, = [i for i, row in enumerate(archive["cases"])
              if [row[k] for k in ("run_id", "case_id", "branch_id", "attempt_ref")] == identity]
    case = archive["cases"][index]
    original = case["original_requirements"]
    if original["case_id"] != case["case_id"] or original["version"] != "1.3":
        raise ValueError("P1 original case mismatch")
    # Do not accept cached assessments or the status of the overall attempt.
    assessed = import_module(report + ".four_results").assess_batch(archive, file.parent)[index]["assessment"]
    facts = {}
    actor = "chrome-devtools-mcp" if stage == "explore-chrome" else "midscene"
    for step in case["steps"]:
        sid = step["step_id"]
        row, = [s for s in assessed["steps"] if s["step_id"] == sid]
        # Distinguish an ineligible source from an eligible read missing one value.
        if (step.get("reference_only") or step.get("verification_actor") != TOOLS[stage][0]
                or (step.get("monitoring") or {}).get("source", "standard") != "standard"
                or step.get("dispatch_outcome") == "not-dispatched"
                or row["operation"] in ("read", "aiQuery") and row["observation_actor"] != actor):
            continue
        facts[sid] = dict(ids=[c["id"] for c in row["checks"]
                               if c["kind"] in ("business", "technical") and c["status"] in ("passed", "mismatch")],
                          original_page=original_page(report, observations, archive, case, step, file.parent),
                          effective=(row.get("write_effect") or {}).get("effective"))
    return facts


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1]), sys.argv[2], sys.argv[3:])))
