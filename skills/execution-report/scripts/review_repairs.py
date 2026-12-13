"""Reconcile missing-file history against the sealed execution, never a note on a picture."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import unpack
import json

from ui_test_core.strict_json import load_strict_json
from .image_viewer import read_bitmap
from .observations import verify_capture
from .revisit_evidence import Revisit, project_revisits


def onsite_pair(first, replacement):
    event = first.get("onsite", {})
    origin = first.get("document_time_origin")
    return (first.get("point") in ("ordinary", "query", "final", "pre_submit")
            and event.get("decision") == "retake" and event.get("repair")
            and event.get("reason") == first.get("missing_reason") and event.get("repaired_at")
            and origin and origin == replacement.get("document_time_origin") == replacement.get("original_origin")
            and replacement.get("captured_at", "") >= event["repaired_at"])


def bound_rows(source, batch, images):
    root = source.parent
    # A later addition cannot turn a previous edition into an already repaired one.
    cases = batch["cases"]
    if any(i.get("revisit_of") for i in images):
        cases = project_revisits(batch, cases, root)
    counts = Counter(i.get("request_id") for i in images)
    by_anchor = {i["anchor"]: i for i in images}
    for c, case in enumerate(cases, 1):
        identity = {key: case.get(key) for key in ("case_id", "branch_id", "attempt_ref", "run_id")}
        if not all(identity.values()) or identity["run_id"] != batch["run_id"]:
            continue
        for n, step in enumerate(case["steps"], 1):
            owner = dict(identity, step_id=step["step_id"])
            refs = {}
            for j, proof in enumerate(step.get("images", []), 1):
                row = by_anchor.get(f"case-{c}-step-{n}-image-{j}")
                request = proof.get("request_id")
                if (not row or not request or counts[request] != 1 or proof.get("full_page") is not True
                        or any(row.get(k) != v or proof.get(k) != v for k, v in owner.items())
                        or any(proof.get(k) != row.get(k) for k in
                               ("request_id", "capture_id", "point", "moment_ref", "object_ref",
                                "full_page", "sha256", "captured_at", "missing_reason", "revisit_of", "revisit"))):
                    continue
                path = None
                if not isinstance(proof, Revisit):
                    path = verify_capture(proof, dict(owner, stage=batch["stage"]), root)
                refs[request] = (proof, row)
                if proof.get("missing_reason") and proof.get("path") and not row["href"]:
                    # Rejected pixels remain a separate diagnostic, never a replacement or direct proof.
                    path = (root / (path or proof["path"])).resolve()
                    if path.parent == root / "images" and read_bitmap(dict(proof, path=str(path)))[0]:
                        row["rejected_original"] = str(path)
            if step.get("evidence_required") != "original-page":
                yield refs


def narrow_capture(first, gap):
    """Only the collector's deterministic geometry fault can be reviewed as a rejected original."""
    path = gap.get("rejected_original")
    if not path or first.get("missing_reason") != "整页过窄，无法核对":
        return False
    data, mime = read_bitmap(dict(path=Path(path), sha256=first["sha256"]))
    if mime != "image/png" or len(data) < 24:
        return False
    size = unpack(">II", data[16:24])
    return size == (first.get("width"), first.get("height")) and 0 < min(size) < 40


def review_images(source, index):
    images = [dict(item) for item in index["images"]]
    for image in images:
        image.pop("history", None)
        image.pop("rejected_original", None)
    if not source or not any(not i.get("href") and i.get("request_id") for i in images):
        return images
    batch = load_strict_json(source)
    stage = batch.get("stage")
    if stage not in ("explore-chrome", "midscene") or (stage, batch["run_id"]) != (index["stage"], index["run_id"]):
        return images
    stamp = source.parent / (".midscene-projection.sha256" if stage == "midscene" else ".chrome-projection.sha256")
    if (not stamp.is_file() or stamp.is_symlink() or
            stamp.read_bytes() != sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest().encode()):
        return images
    for refs in bound_rows(source, batch, images):
        for proof, row in refs.values():
            if (not row["href"] or not proof.get("visual_review") or proof.get("missing_reason")
                    or not proof.get("capture_id") or proof.get("support") != "direct"):
                continue
            revisit = isinstance(proof, Revisit)
            scope = "stable-result" if revisit else "same-document"
            prior = proof.get("revisit_of" if revisit else "repair_of")
            while prior in refs:
                first, gap = refs[prior]
                has_file = gap.get("source_ref") or first.get("capture_id") or first.get("path") or first.get("data_uri")
                if (not first.get("missing_reason") or gap.get("href")
                        or (has_file and not narrow_capture(first, gap))
                        or any(first.get(k) != proof.get(k) for k in ("point", "moment_ref", "object_ref"))):
                    break
                if not revisit and not onsite_pair(first, proof):
                    break
                gap["history"] = dict(repair_anchor=row["anchor"], request_id=prior, captured_at=row["captured_at"],
                                      scope=scope)
                if not revisit:
                    break
                # An in-place retry may itself have failed before the later, verified revisit.
                proof, prior, revisit = first, first.get("repair_of"), False
    return images
