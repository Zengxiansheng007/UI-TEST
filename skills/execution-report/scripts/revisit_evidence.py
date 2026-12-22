"""Read sealed executor additions without replacing any observation or authorizing page access."""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
import runpy

from ui_test_core.strict_json import load_strict_json
from ui_test_core.suite import selected_suite
from .image_viewer import read_bitmap


class Revisit(dict):
    """Constructed only by the local evidence reader. Inline observations cannot grant a repair."""


def require(condition):
    if not condition:
        raise ValueError("E_REVISIT_EVIDENCE")


def verified_image(output, marker, lookup):
    request = marker.stem.removeprefix("revisit-")
    record = lookup(output, request)
    original, owner = record["original"], record["owner"]
    event = original["onsite"]
    proof = event["proof"]
    require(not marker.is_symlink() and marker.parent.resolve() == output.resolve())
    pointer = load_strict_json(marker)
    capture = pointer["capture_id"]
    require(re.fullmatch("[0-9a-f-]{36}", capture))
    folder = output / "images"
    receipt = folder / (capture + ".json")
    require(not receipt.is_symlink() and receipt.resolve().parent == output.resolve() / "images")
    raw = receipt.read_bytes()
    require(sha256(raw).hexdigest() == pointer["receipt_sha256"])
    image = load_strict_json(receipt)
    require(raw == receipt.read_bytes())
    data = image["revisit"]
    require(data["source_sha256"] == record["source_sha256"] and image["revisit_of"] == request
            and image["request_id"] != request and image["capture_id"] == capture
            and all(image[k] == owner[k] for k in owner if k != "request_id")
            and all(image.get(k) == original.get(k) for k in ("object_ref", "point", "moment_ref"))
            and image["document_time_origin"] != original["document_time_origin"]
            and image["full_page"] is True and image["support"] == "direct"
            and not image.get("missing_reason") and not image.get("repair_of")
            and data["repair"].strip() and image["visual_review"]["context"].strip())
    require(all(data[k] == proof[k] for k in ("permission_ref", "url_sha256", "object_ref", "version", "result",
                                              "verification_actor")))
    for values in (data["before"], data["after"]):
        require((values["object"], values["version"], values["result"]) ==
                (proof["object_ref"], proof["version"], proof["result"]))
    times = [datetime.fromisoformat(t.replace("Z", "+00:00")) for t in (
        original["requested_at"], proof["checked_at"], event["at"], data["repaired_at"],
        data["before"]["checked_at"], image["captured_at"], image["completed_at"],
        data["after"]["checked_at"], image["visual_review"]["at"])]
    require(all(t.tzinfo for t in times) and times == sorted(times))
    picture = folder / (capture + ".png")
    require(Path(image["path"]).name == picture.name and not picture.is_symlink() and not image.get("data_uri"))
    image["path"] = str(picture.resolve())
    require(re.fullmatch("[0-9a-f]{64}", image["sha256"]) and read_bitmap(image)[0] is not None)
    return Revisit(image)


def project_revisits(batch, cases, output):
    markers = sorted(output.glob("revisit-*.json"))
    if not markers:
        return cases
    source = output / "observations.json"
    require(load_strict_json(source) == batch)
    suite = selected_suite()
    script = suite.root / "scripts/observer/revisit_source.py"
    if not script.is_file():
        script = suite.skill_path("explore-chrome") / "scripts/revisit_source.py"
    lookup = runpy.run_path(str(script))["lookup"]
    result = [dict(case, steps=[dict(step) for step in case["steps"]]) for case in cases]
    for marker in markers:
        try:
            image = verified_image(output, marker, lookup)
            targets = [step for case in result for step in case["steps"] if any(
                i.get("request_id") == image["revisit_of"] for i in step.get("images", []))]
            require(len(targets) == 1)
            step, = targets
            step["images"] = [*step["images"], image]
        except (KeyError, TypeError, ValueError, OSError, AttributeError) as error:
            raise ValueError("E_REVISIT_EVIDENCE") from error
    return result
