"""Export a digest-verified daily stage with its original reader layout."""
import hashlib
import html
import json
import re
from urllib.parse import unquote

from ui_test_core.artifact_layout import ProjectLayout, checked_path
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json
from .image_viewer import local_image_path, resolve_image_source
from .generate_report import scan_sensitive
from .module_report import destination


def daily_source(source):
    if len(source.parents) < 3 or source.name != "stage.json" or source.parent.parent.name != "运行":
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    folder, root = source.parent, source.parents[2]
    validate_existing_path_containment(root, source)
    record = load_strict_json(source)
    stage, run = record["stage_type"], record["stage_id"]
    owner = record.get("report_owner")
    if not owner or folder != ProjectLayout(root).run_dir(stage, run):
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    report = destination(root, stage, run, owner["day"], owner["start_module"], owner["topic"])
    if report.relative_to(root).as_posix() != record["report_ref"]:
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    data = report.read_bytes()
    if hashlib.sha256(data).hexdigest() != owner["sha256"]:
        raise ValueError("E_STAGE_REPORT_DIGEST")
    index = folder / "evidence-index.json"
    validate_existing_path_containment(root, index)
    evidence = load_strict_json(index)
    if (evidence["stage"], evidence["run_id"]) != (stage, run):
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    return report, data.decode("utf8"), evidence["images"]


# Match only the controlled HTML emitted by render_step and render_image_evidence.
PICTURE = re.compile(
    r'(?P<prefix><(?:figure|li|div) id="(?P<anchor>case-\d+-step-\d+-image-\d+)">[^<]*)'
    r'(?P<viewer><div class="ui-image-evidence"><button [^>]*data-image-metadata="(?P<meta>[^"]+)">'
    r'<span>[^<]*</span><img class="ui-image-thumb" src="(?P<src>[^"]+)" [^>]*></button></div>)'
)


def portable_document(document, report, folder, rows):
    daily = '<meta name="ui-test-delivery" content="daily">'
    if document.count(daily) != 1:
        raise ValueError("E_STAGE_PORTABLE_FORMAT")
    entries = {row["anchor"]: row for row in rows}
    if len(entries) != len(rows):
        raise ValueError("E_STAGE_PORTABLE_INDEX")

    gaps = []
    if scan_sensitive(rows):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")

    def gap(row, reason):
        timing = row.get("point") or row.get("moment_ref") or "本步执行时"
        labels = [row.get("case_id"), row.get("branch_id"), row.get("attempt_ref"),
                  row.get("step_id") or row["anchor"], timing, reason]
        text = html.escape(" · ".join(str(value) for value in labels if value))
        gaps.append(f'<li><a style="color:inherit" href="#{row["anchor"]}">{text}</a></li>')
        return f'<p class="ui-image-missing">{text}</p>'

    def embed(match):
        row = entries.pop(match["anchor"], None)
        info = json.loads(html.unescape(match["meta"]))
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
    for anchor, row in entries.items():
        if (row.get("href") or not re.fullmatch(r"case-\d+-step-\d+-image-\d+", anchor)
                or f'id="{anchor}"><div class="ui-image-missing"' not in document):
            raise ValueError("E_STAGE_PORTABLE_INDEX")
        gap(row, "执行时缺图 · " + (row.get("missing_reason") or "未记录取图结果"))
    if document.count('class="ui-image-missing"') != len(gaps) or re.search(r'<img [^>]*src="(?!data:image/)', document):
        raise ValueError("E_STAGE_PORTABLE_INDEX")
    document = document.replace(daily, daily.replace("daily", "portable"))
    document = re.sub(r'<a href="(?!#)[^"]*">([^<]*)</a>', r'\1（原件另查）', document)
    note = '<p>便携审阅副本 · 仅含本次可用审阅图，原件与正式归档请查原项目。</p>'
    if gaps:
        note += '<aside role="alert"><h2>证据不全</h2><ul>' + "".join(gaps) + '</ul></aside>'
    return document.replace("</header><nav", note + "</header><nav", 1), len(gaps)


def export_portable(stage_record, output):
    source = local_image_path(stage_record).absolute()
    report, document, rows = daily_source(source)
    path = local_image_path(output).absolute()
    validate_existing_path_containment(path.parent, path)
    target = checked_path(path.resolve())
    if target.suffix.lower() != ".html" or target.is_relative_to(source.parents[2].resolve()):
        raise ValueError("E_STAGE_PORTABLE_OUTPUT")
    document, missing = portable_document(document, report, source.parent, rows)
    encoded = document.encode("utf8")
    try:
        with target.open("xb") as stream:
            stream.write(encoded)
    except FileExistsError:
        if target.read_bytes() != encoded:
            raise ValueError("E_STAGE_PORTABLE_COLLISION") from None
    return dict(report_html=str(target), report_url=target.as_uri(), missing=missing)
