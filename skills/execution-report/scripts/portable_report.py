"""Export a digest-verified daily stage with its original reader layout."""
import html
import json
import re
from urllib.parse import unquote

from ui_test_core.artifact_layout import checked_path
from ui_test_core.path_planner import validate_existing_path_containment
from .image_viewer import local_image_path, resolve_image_source
from .generate_report import scan_sensitive
from .module_report import registered_report, report_data, stage_location
from .stage_report import AUXILIARY_LIMIT


def daily_source(source):
    folder, root = stage_location(source)
    report, record, owner = registered_report(source, folder, root)
    document, evidence = report_data(root, report, folder, record, owner)
    return report, document, evidence["images"]


# Match only the controlled HTML emitted by render_step and render_image_evidence.
PICTURE = re.compile(
    r'(?P<prefix><(?:figure|li|(?P<ordinary>div)) id="(?P<anchor>case-\d+-step-\d+-image-\d+)">'
    # Keep the exact ordinary-image warning even when export replaces the viewer with a gap.
    rf'(?(ordinary)(?:{re.escape(AUXILIARY_LIMIT)}|[^<]*)|[^<]*))'
    r'(?P<viewer><div class="ui-image-evidence"><button [^>]*data-image-metadata="(?P<meta>[^"]+)">'
    r'<span>[^<]*</span><img class="ui-image-thumb" src="(?P<src>[^"]+)" [^>]*></button></div>)'
)


MISSING = re.compile(
    r'<div id="(?P<anchor>case-\d+-step-\d+-image-\d+)"><div class="ui-image-missing" '
    r'data-ui-image-missing="(?P<reason>[^"]*)">[^<]*<details><summary>证据引用</summary><pre>(?P<meta>[^<]+)</pre>'
)


def verify_identity(row, info):
    fields = ("case_id", "branch_id", "attempt_ref", "step_id", "run_id", "node_id", "session_id",
              "point", "capture_id", "moment_ref")
    if not row or any(row.get(field) != info.get(field) for field in fields):
        raise ValueError("E_STAGE_PORTABLE_INDEX")


def portable_document(document, report, folder, rows, losses=None):
    daily = '<meta name="ui-test-delivery" content="daily">'
    if document.count(daily) != 1:
        raise ValueError("E_STAGE_PORTABLE_FORMAT")
    entries = {row["anchor"]: row for row in rows}
    if len(entries) != len(rows):
        raise ValueError("E_STAGE_PORTABLE_INDEX")

    gaps = []
    if losses is None:
        losses = {}
    if scan_sensitive(rows):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")

    def gap(row, reason):
        losses[row["anchor"]] = reason
        timing = row.get("point") or row.get("moment_ref") or "本步执行时"
        labels = [row.get("case_id"), row.get("branch_id"), row.get("attempt_ref"),
                  row.get("step_id") or row["anchor"], timing, reason]
        text = html.escape(" · ".join(str(value) for value in labels if value))
        gaps.append(f'<li><a style="color:inherit" href="#{row["anchor"]}">{text}</a></li>')
        return f'<p class="ui-image-missing">{text}</p>'

    def embed(match):
        row = entries.pop(match["anchor"], None)
        info = json.loads(html.unescape(match["meta"]))
        verify_identity(row, info)
        href = html.unescape(match["src"])
        if (not row or href != row["href"] or href != info["path"] or not href.startswith("./")
                or not info.get("sha256") or info["sha256"] != row.get("sha256")):
            raise ValueError("E_STAGE_PORTABLE_INDEX")
        path = report.parent / unquote(href)
        validate_existing_path_containment(folder, path)
        # Extended Windows paths cannot contain the module URL’s parent segments.
        try:
            uri, reason = resolve_image_source(dict(path=path.resolve(), sha256=info["sha256"]))
        except ValueError as error:
            if str(error) != "E_UI_IMAGE_HASH_MISMATCH":
                raise
            return match["prefix"] + gap(row, "导出时原图内容不符")
        if not uri:
            reason = "导出时原图丢失或无法读取" if reason == "image-unavailable" else "导出时原图格式不支持"
            return match["prefix"] + gap(row, reason)
        return match["prefix"] + match["viewer"].replace('src="' + match["src"] + '"', 'src="' + uri + '"')

    document = PICTURE.sub(embed, document)
    for match in MISSING.finditer(document):
        row = entries.pop(match["anchor"], None)
        verify_identity(row, json.loads(html.unescape(match["meta"])))
        if row.get("href") or row.get("missing_reason") != html.unescape(match["reason"]):
            raise ValueError("E_STAGE_PORTABLE_INDEX")
        reason = row.get("missing_reason") or "未记录取图结果"
        archived = row.get("source_ref") and reason == "image-unavailable"
        gap(row, ("归档原图遗失或无法读取 · " if archived else "执行时缺图 · ") + reason)
    if entries or document.count('class="ui-image-missing"') != len(gaps) or re.search(r'<img [^>]*src="(?!data:image/)', document):
        raise ValueError("E_STAGE_PORTABLE_INDEX")
    document = document.replace(daily, daily.replace("daily", "portable"))
    document = re.sub(r'<a href="(?!#)[^"]*">([^<]*)</a>', r'\1（原件另查）', document)
    note = '<p>便携审阅副本 · 仅含本次可用审阅图，原件与正式归档请查原项目。</p>'
    gaps = [gap for gap in gaps if not any(r.get("history") and r["history"]["repair_anchor"] not in losses
                                         and not r.get("rejected_original") and f'#{r["anchor"]}"' in gap for r in rows)]
    if gaps:
        note += '<aside role="alert"><h2>证据不全</h2><ul>' + "".join(gaps) + '</ul></aside>'
    return document.replace("</header><nav", note + "</header><nav", 1), len(gaps)


def render_portable(stage_record):
    source = local_image_path(stage_record).absolute()
    from .dual_review import _read
    from .portable_review import seal_edition
    from .review_repairs import review_images
    from .business_review import digest
    from pathlib import Path
    delivery, state, _, document, summary, index, log = _read(source)
    report = Path(delivery["report_html"])
    original = source.with_name("observations.json") if "observations" in delivery else None
    if original and digest(original.read_bytes()) != index["review_material"]["observation_sha256"]:
        raise ValueError("E_REVIEW_ORIGINAL_MISMATCH")
    try:
        rows = review_images(original, index)
    except (ValueError, OSError):
        # If a repair cannot be corroborated, no row can stand in for its original.
        rows = [{k: v for k, v in r.items() if k not in ("history", "rejected_original")} for r in index["images"]]
    losses = {}
    document, _ = portable_document(document, report, source.parent, rows, losses)
    return seal_edition(document, delivery, state, index, summary, rows, losses, log)


def export_portable(stage_record, output):
    source = local_image_path(stage_record).absolute()
    path = local_image_path(output).absolute()
    validate_existing_path_containment(path.parent, path)
    target = checked_path(path.resolve())
    if target.suffix.lower() != ".html" or target.is_relative_to(source.parents[2].resolve()):
        raise ValueError("E_STAGE_PORTABLE_OUTPUT")
    document, result = render_portable(source)
    encoded = document.encode("utf8")
    try:
        with target.open("xb") as stream:
            stream.write(encoded)
    except FileExistsError:
        if target.read_bytes() != encoded:
            raise ValueError("E_STAGE_PORTABLE_COLLISION") from None
    return dict(report_html=str(target), report_url=target.as_uri(), **result)
