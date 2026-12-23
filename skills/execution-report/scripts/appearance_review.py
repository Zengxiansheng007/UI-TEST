"""Read-only appearance handoff tied to one actual report and its indexed pixels."""
from pathlib import Path
import re

from ui_test_core.strict_json import load_strict_json
from .business_review import digest, encoded, nonempty, preserve, snapshot, write_new


# The first appearance-v2 prompt predates the extra write-image guidance.
# Only completed, byte-bound reviews may use this exact archived base text.
_V2_ORIGINAL = "ddc036e4aede5b59d1470a9a93fa94f6448888b8d2a17a8568aa25db211958ef"


def _task(delivery, folder, *, sealed_prompt=None):
    stage = Path(delivery["evidence_index"]).resolve().parent
    if folder.is_relative_to(stage.parents[1] if stage.parent.name == "运行" else stage):
        raise ValueError("E_APPEARANCE_OUTPUT")
    blind, _, _, images = snapshot(delivery, include_images=True)
    index = load_strict_json(stage / "evidence-index.json")
    order = {s["anchor"]: i for i, s in enumerate(blind["steps"])}
    instructions = Path(__file__).resolve().parents[1] / "references" / "appearance-task.md"
    text = instructions.read_text("utf8").strip()
    suffix = ""
    if any(i.get("history") or i.get("rejected_original") for i in images):
        suffix = ("\n例外只适用于明确标记的历史记录。history 表示已核实同请求的补拍关联。"
                 "按原步骤、尝试、对象、时点和实际补拍时间核查原故障与补图。same-document 限原地修复，"
                 "stable-result 只补足同对象、同版本的稳定结果。核实后在历史行返回 ok、repair_anchor 和依据，"
                 "无原文件时 original 为 null，viewer 为 null，comparison 为 unseen。未核实填 unseen，冲突填 source。"
                 "补图仍须单独查看原图和弹窗。rejected_original 是已拒绝的原文件，另行打开并记录实见，"
                 "极窄原图有 history 时须填写 original.head 和 tail 的实见特征，不能只记尺寸，仍须另查补图。其他错图和未查项按 source 或 unseen 处理。")
    if sealed_prompt is not None:
        text = sealed_prompt.removesuffix(suffix)
        if digest(text.encode()) != _V2_ORIGINAL:
            raise ValueError("E_APPEARANCE_INPUT")
    return dict(instructions=text + suffix, review_protocol="appearance-v2",
                version=blind["version"], report_html=delivery["report_html"],
                evidence_index=delivery["evidence_index"], execution_summary=delivery["execution_summary"],
                cases=blind["cases"], steps=[s for s in index["review_material"]["steps"] if s["anchor"] in order],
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


_PARAMETER = re.compile(
    r"(?:sha256:)?[0-9a-f]{64}|(?:[\d\s×x.%+−:=，,、-]|px|像素|宽度?|高度?|尺寸|"
    r"滚动|上限|范围|为|缩放|放大|到底部?|scroll(?:top|height|width)|zoom|width|height)+|"
    r"未查(?:看)?|未核实|未确认|未知|unseen|unknown|null|n/a",
    re.I,
)


def _observed_image(row):
    """A file description or scroll extent alone never attests to rendered content."""
    for name in ("original", "viewer"):
        view = row.get(name)
        if view is None:
            return False
        if not isinstance(view, dict) or set(view) - {"head", "tail"}:
            raise ValueError("E_APPEARANCE_VIEW")
        for edge in ("head", "tail"):
            text = view.get(edge)
            if not nonempty(text) or _PARAMETER.fullmatch(text.strip()):
                return False
    comparison = row.get("comparison")
    if comparison not in (None, "same", "different", "unseen"):
        raise ValueError("E_APPEARANCE_COMPARISON")
    if row["result"] == "ok" and comparison == "different":
        raise ValueError("E_APPEARANCE_COMPARISON")
    return comparison in ("same", "different")


def _review(task, opinion, reviewer):
    from .generate_report import scan_sensitive
    keys = ("checks", "cases", "steps", "images")
    if (not nonempty(reviewer) or not isinstance(opinion, dict)
            or set(opinion) != {"version", *keys} or task["version"] != opinion["version"]
            or scan_sensitive([opinion, reviewer])):
        raise ValueError("E_APPEARANCE_OPINION")
    issues, gaps, coverage, kinds = [], [], {}, set()
    unseen, repairs, rejected = [], [], []
    for key in keys:
        required = {"anchor", "result", "basis"}
        allowed = required | {"original", "viewer", "comparison"} if key == "images" else required
        expected = list(CHECKS) if key == "checks" else [x["anchor"] for x in task[key]]
        rows = opinion[key]
        if (not isinstance(rows, list) or len(set(expected)) != len(expected)
                or len(rows) != len(expected)):
            raise ValueError("E_APPEARANCE_COVERAGE")
        coverage[key] = 0
        for i, (anchor, row) in enumerate(zip(expected, rows)):
            history = task[key][i].get("history") if key == "images" else None
            row_fields = allowed | {"repair_anchor"} if history else allowed
            if (not isinstance(row, dict) or not required <= set(row) <= row_fields
                    or row["anchor"] != anchor or not nonempty(row["basis"])
                    or row["result"] not in RESULTS):
                raise ValueError("E_APPEARANCE_COVERAGE")
            kind = row["result"]
            if kind == "na" and anchor not in ("filter", "viewer", "focus"):
                raise ValueError("E_APPEARANCE_SCOPE")
            if kind == "na" and (len(task["cases"]) > 1 if anchor == "filter" else
                                 any(x["href"] for x in task["images"])):
                raise ValueError("E_APPEARANCE_SCOPE")
            if history and kind == "ok":
                if (row.get("repair_anchor") != history["repair_anchor"] or row.get("viewer") is not None
                        or row.get("comparison", "unseen") != "unseen"):
                    raise ValueError("E_APPEARANCE_REPAIR")
                seen = row.get("original")
                if task[key][i].get("rejected_original"):
                    if (not isinstance(seen, dict) or set(seen) != {"head", "tail"}
                            or not all(nonempty(v) and not _PARAMETER.fullmatch(v.strip()) for v in seen.values())):
                        raise ValueError("E_APPEARANCE_REPAIR")
                    rejected.append(anchor)
                elif seen is not None:
                    raise ValueError("E_APPEARANCE_REPAIR")
                repairs.append(anchor)
                continue
            if key == "images" and not task[key][i]["href"] and kind not in ("source", "unseen"):
                raise ValueError("E_APPEARANCE_MISSING")
            if key == "images" and kind != "unseen":
                if not task[key][i]["href"] or not _observed_image(row):
                    # Keep a reported source fault even when the image cannot be viewed.
                    if kind == "source":
                        issues.append(anchor)
                        kinds.add(kind)
                    kind = "unseen"
            if kind == "unseen":
                unseen.append(anchor)
            kinds.add(kind)
            if kind in ("display", "source"):
                issues.append(anchor)
            if kind in ("source", "unseen"):
                gaps.append(anchor)
            if kind not in ("unseen", "na"):
                coverage[key] += 1
    action = ("collection" if "source" in kinds else "review" if "unseen" in kinds else
              "regenerate" if "display" in kinds else "none")
    return dict(review_protocol=task["review_protocol"], unseen=unseen,
                **({"reviewed_repairs": repairs} if repairs else {}),
                **({"reviewed_rejected": rejected} if rejected else {}),
                version=task["version"], input_sha256=digest(encoded(task)), reviewer=reviewer,
                opinion=opinion, coverage=coverage, issues=issues, gaps=gaps, action=action,
                state="issues" if issues else "incomplete" if gaps else "checked")


def complete_appearance_review(delivery, directory, opinion, *, reviewer):
    """The coordinator records an independently obtained response, never a business verdict."""
    folder = Path(directory).resolve()
    task = _task(delivery, folder)
    source = folder / "appearance-input.json"
    if source.is_symlink():
        raise ValueError("E_APPEARANCE_INPUT")
    raw = source.read_bytes()
    if raw != encoded(task):
        prior = folder / "appearance.json"
        if (prior.is_symlink() or not prior.is_file()
                or load_strict_json(prior).get("input_sha256") != digest(raw)):
            raise ValueError("E_APPEARANCE_INPUT")
        archived = load_strict_json(source)
        prompt = archived.get("instructions") if isinstance(archived, dict) else None
        if not isinstance(prompt, str):
            raise ValueError("E_APPEARANCE_INPUT")
        # Reconstruct the history suffix, protocol and all evidence from the
        # actual delivery. Never adopt them from the old input.
        task = _task(delivery, folder, sealed_prompt=prompt)
        if raw != encoded(task):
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
