"""Read-only appearance handoff tied to one actual report and its indexed pixels."""
from pathlib import Path

from ui_test_core.strict_json import load_strict_json
from .business_review import digest, encoded, nonempty, preserve, snapshot, write_new


def _task(delivery, folder):
    stage = Path(delivery["evidence_index"]).resolve().parent
    if folder.is_relative_to(stage.parents[1] if stage.parent.name == "运行" else stage):
        raise ValueError("E_APPEARANCE_OUTPUT")
    blind, _, _ = snapshot(delivery)
    index = load_strict_json(stage / "evidence-index.json")
    images = index["images"]
    order = {s["anchor"]: i for i, s in enumerate(blind["steps"])}
    return dict(version=blind["version"], report_html=delivery["report_html"],
                evidence_index=delivery["evidence_index"], execution_summary=delivery["execution_summary"],
                cases=blind["cases"], steps=index["review_material"]["steps"],
                images=sorted(images, key=lambda row: order[row["anchor"].rsplit("-image-", 1)[0]]))


def prepare_appearance_review(delivery, directory):
    folder = Path(directory).resolve()
    task = _task(delivery, folder)
    folder.mkdir(parents=True, exist_ok=False)
    path = folder / "appearance-input.json"
    write_new(path, encoded(task))
    return dict(version=task["version"], input=str(path))


CHECKS = ("structure", "counts", "order", "attempts", "filter", "viewer", "focus", "index")
RESULTS = ("ok", "display", "source", "unseen", "na")


def _review(task, opinion, reviewer):
    from .generate_report import scan_sensitive
    keys = ("checks", "cases", "steps", "images")
    if (not nonempty(reviewer) or not isinstance(opinion, dict)
            or set(opinion) != {"version", *keys} or task["version"] != opinion["version"]
            or scan_sensitive([opinion, reviewer])):
        raise ValueError("E_APPEARANCE_OPINION")
    issues, gaps, coverage, kinds = [], [], {}, set()
    for key in keys:
        expected = list(CHECKS) if key == "checks" else [x["anchor"] for x in task[key]]
        rows = opinion[key]
        if (not isinstance(rows, list) or len(set(expected)) != len(expected)
                or len(rows) != len(expected)):
            raise ValueError("E_APPEARANCE_COVERAGE")
        coverage[key] = 0
        for i, (anchor, row) in enumerate(zip(expected, rows)):
            if (not isinstance(row, dict) or set(row) != {"anchor", "result", "basis"}
                    or row["anchor"] != anchor or not nonempty(row["basis"])
                    or row["result"] not in RESULTS):
                raise ValueError("E_APPEARANCE_COVERAGE")
            kind = row["result"]
            if kind == "na" and anchor not in ("filter", "viewer", "focus"):
                raise ValueError("E_APPEARANCE_SCOPE")
            if kind == "na" and (len(task["cases"]) > 1 if anchor == "filter" else
                                 any(x["href"] for x in task["images"])):
                raise ValueError("E_APPEARANCE_SCOPE")
            if key == "images" and not task[key][i]["href"] and kind not in ("source", "unseen"):
                raise ValueError("E_APPEARANCE_MISSING")
            kinds.add(kind)
            if kind in ("display", "source"):
                issues.append(anchor)
            if kind in ("source", "unseen"):
                gaps.append(anchor)
            if kind not in ("unseen", "na"):
                coverage[key] += 1
    action = ("collection" if "source" in kinds else "review" if "unseen" in kinds else
              "regenerate" if "display" in kinds else "none")
    return dict(version=task["version"], input_sha256=digest(encoded(task)), reviewer=reviewer,
                opinion=opinion, coverage=coverage, issues=issues, gaps=gaps, action=action,
                state="issues" if issues else "incomplete" if gaps else "checked")


def complete_appearance_review(delivery, directory, opinion, *, reviewer):
    """The coordinator records an independently obtained response, never a business verdict."""
    folder = Path(directory).resolve()
    task = _task(delivery, folder)
    source = folder / "appearance-input.json"
    if source.is_symlink() or source.read_bytes() != encoded(task):
        raise ValueError("E_APPEARANCE_INPUT")
    result = _review(task, opinion, reviewer)
    previous = folder / "previous.json"
    link = delivery.get("appearance_previous")
    if previous.is_symlink() or previous.exists() != (link is not None):
        raise ValueError("E_APPEARANCE_PREVIOUS")
    if link is not None:
        if previous.read_bytes() != encoded(link):
            raise ValueError("E_APPEARANCE_PREVIOUS")
        prior = Path(link["path"])
        if (prior.name != "appearance.json" or prior.is_symlink() or not prior.is_file()
                or digest(prior.read_bytes()) != link["sha256"]
                or load_strict_json(prior)["version"] != link["version"]):
            raise ValueError("E_APPEARANCE_PREVIOUS")
        result["previous"] = link
    preserve(folder / "appearance.json", result)
    return result


def _facts(delivery):
    """Only presentation URLs can move. Keep ordered source identities and every original hash."""
    index = load_strict_json(Path(delivery["evidence_index"]))
    for row in index["images"]:
        row.pop("href", None)
    return encoded([index, load_strict_json(Path(delivery["execution_summary"]))])


def prepare_appearance_recheck(delivery, directory, destination, *, session=None, task=None, batch_id=None):
    """Regenerate from the sealed stage. Never patch a verdict, a pixel or the original HTML."""
    from . import rebuild, rebuild_batch
    folder = Path(directory).resolve(strict=True)
    target = Path(destination).resolve()
    if target.is_relative_to(folder):
        raise ValueError("E_APPEARANCE_OUTPUT")
    prior = folder / "appearance.json"
    if prior.is_symlink():
        raise ValueError("E_APPEARANCE_INPUT")
    initial = load_strict_json(prior)
    verified = complete_appearance_review(delivery, folder, initial["opinion"], reviewer=initial["reviewer"])
    if verified["action"] != "regenerate":
        raise ValueError("E_APPEARANCE_COLLECTION_OR_REVIEW")
    source = delivery.get("observations")
    if sum(x is not None for x in (source, session, task)) != 1 or (task is None) != (batch_id is None):
        raise ValueError("E_APPEARANCE_SOURCE")
    before = _facts(delivery)
    _task(delivery, target)
    target.mkdir(parents=True, exist_ok=False)
    output = target / "report"
    corrected = (rebuild_batch(task, batch_id, output) if task is not None
                 else rebuild(source, session, output))
    if _facts(corrected) != before or corrected["review_version"] == verified["version"]:
        raise ValueError("E_APPEARANCE_SOURCE_OR_UNCHANGED")
    link = dict(version=verified["version"], sha256=digest(encoded(verified)), path=str(prior))
    corrected["appearance_previous"] = link
    ref = prepare_appearance_review(corrected, target / "review")
    write_new(target / "review" / "previous.json", encoded(link))
    return dict(**ref, delivery=corrected, previous=link)
