"""Bind verified stage originals to relative URLs at their final reading location."""
import hashlib
import os
from pathlib import Path
from urllib.parse import quote

from ui_test_core.artifact_layout import checked_path
from ui_test_core.path_utils import canonical_display_path
from ui_test_core.path_planner import validate_existing_path_containment

from .image_viewer import local_io_path, read_bitmap


def persist(folder, pixels, mime):
    """Reuse only byte-identical files. Never replace an existing original."""
    suffix = mime.split("/")[1]
    digest = hashlib.sha256(pixels).hexdigest()
    path = folder / "review-images" / (digest[:32] + "." + suffix)
    if folder.parent.name == "运行":
        checked_path(path)
    local_io_path(folder).mkdir(parents=True, exist_ok=True)
    validate_existing_path_containment(folder, path)
    local_io_path(path.parent).mkdir(exist_ok=True)
    try:
        with local_io_path(path).open("xb") as stream:
            stream.write(pixels)
    except FileExistsError:
        pass
    if local_io_path(path).read_bytes() != pixels:
        raise ValueError("E_STAGE_PERSISTED_IMAGE_CONFLICT")
    return path


def durable_source(path, owner, image):
    # Only files with the same stage lifetime can be referenced without copying.
    if (not path.is_relative_to(owner) or image.get("temporary") or image.get("expires_at")
            or image.get("cleanup_before_report") or image.get("lifetime") in {"temporary", "transient"}):
        return False
    return not any(part.casefold() in {"临时", "temp", "tmp", "staging"}
                   for part in path.relative_to(owner).parts[:-1])


class DailyImages:
    def __init__(self, folder, source_folder, owner):
        self.folder = canonical_display_path(folder).resolve()
        self.source_folder = canonical_display_path(source_folder).resolve()
        self.owner = canonical_display_path(owner).resolve()
        self.entries = []

    def resolve(self, case, step, image, ref):
        source = image.get("path")
        if source and image.get("data_uri"):
            raise ValueError("E_STAGE_IMAGE_AMBIGUOUS")
        if source and not Path(source).is_absolute() and "://" not in str(source):
            target = (self.source_folder / source).resolve()
            if not target.is_relative_to(self.source_folder):
                raise ValueError("E_STAGE_IMAGE_REF")
            image = {**image, "path": str(target)}
        pixels, kind = read_bitmap(image)
        href, reason = None, None
        if image.get("missing_reason") and image.get("full_page"):
            reason = image["missing_reason"]  # Raw rejected pixels remain in the original run.
        elif pixels is not None:
            path = canonical_display_path(image["path"]).resolve() if source else None
            if (path is None or path.drive != self.folder.drive
                    or not durable_source(path, self.owner, image)):
                path = persist(self.owner, pixels, kind)
            href = "./" + quote(Path(os.path.relpath(path, self.folder)).as_posix(), safe="/")
        else:
            reason = image.get("missing_reason") or kind
        identity = {key: case[key] for key in ("run_id", "case_id", "branch_id", "attempt_ref",
                                               "session_id", "node_id") if key in case}
        capture = {key: image[key] for key in ("sha256", "capture_id", "point", "moment_ref",
                                                "object_ref", "state_ref", "full_page", "captured_at",
                                                "completed_at", "revealed", "width", "height",
                                                "request_id", "revisit_of", "revisit") if key in image}
        if image.get("support", "direct") != "direct":
            capture["support"] = "context"
        self.entries.append(dict(identity, **capture, step_id=step.get("step_id"), anchor=ref,
                                 source_ref=image.get("source_ref") or source or ("embedded" if pixels else None),
                                 href=href, missing_reason=reason))
        return href, reason
