"""Read-only lookup of one approved, sealed stable-state observation."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

IDENTITY = ("stage", "run_id", "case_id", "branch_id", "attempt_ref", "step_id", "request_id")


def eligible(step, image):
    proof = image.get("onsite", {}).get("proof", {})
    return (step.get("status") == "passed" and step.get("recorded", True)
            and step.get("monitoring", {}).get("source") == "standard"
            and step.get("evidence_required") != "original-page"
            and image.get("missing_reason") and image.get("full_page") is True
            and image.get("point") in ("query", "final", "ordinary")
            and image.get("support") == "direct"
            and image.get("onsite", {}).get("decision") == "revisit"
            and proof.get("verification_actor") == "playwright"
            and proof.get("object_ref") == image.get("object_ref")
            and all(isinstance(proof.get(k), str) and proof[k].strip()
                    for k in ("object_ref", "version", "result", "permission_ref", "url_sha256", "checked_at"))
            and set(proof.get("selectors", {})) == {"object", "version", "result"}
            and len(set(proof["selectors"].values())) == 3)


def lookup(output, request):
    source = output / "observations.json"
    raw = source.read_bytes()
    batch = json.loads(raw)
    stage = batch["stage"]
    name = {"explore-chrome": "chrome", "midscene": "midscene"}[stage]
    stamp = output / f".{name}-projection.sha256"
    if (source.is_symlink() or stamp.is_symlink() or
            stamp.read_bytes() != sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest().encode()
            or not re.fullmatch("[0-9a-f-]{36}", request)):
        raise ValueError("E_REVISIT_SOURCE")
    matches = [(case, step, image) for case in batch["cases"] for step in case["steps"]
               for image in step.get("images", []) if image.get("request_id") == request]
    if len(matches) != 1:
        raise ValueError("E_REVISIT_OWNER")
    case, step, original = matches[0]
    owner = dict(stage=stage, run_id=batch["run_id"], case_id=case["case_id"], branch_id=case["branch_id"],
                 attempt_ref=case["attempt_ref"], step_id=step["step_id"], request_id=request)
    if (case["run_id"] != batch["run_id"] or not eligible(step, original)
            or any(not owner[k] or original.get(k) != owner[k] for k in IDENTITY)):
        raise ValueError("E_REVISIT_DENIED")
    return dict(original=original, owner=owner, source_sha256=sha256(raw).hexdigest())


if __name__ == "__main__":
    print(json.dumps(lookup(Path(sys.argv[1]), sys.argv[2])))
