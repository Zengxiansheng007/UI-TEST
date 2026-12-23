"""Verify a single-file edition using only its embedded index, image bytes and host packets."""
import base64
import html
from pathlib import Path
import re

from ui_test_core.strict_json import loads_strict
from .appearance_review import _review
from .business_review import digest, encoded, preserve, write_new
from .generate_report import scan_sensitive
from .portable_report import PICTURE, verify_identity
from .review_panel import strip_progress

INDEX = re.compile(r'<pre id="portable-index">([^<]+)</pre>')
STAMP = re.compile(r'<!--portable-version:([0-9a-f]{64})-->')
STATUS = re.compile(r'<!--portable-review-->.*?<!--/portable-review-->', re.S)
PENDING = '<!--portable-review--><p>便携格式待校验</p><!--/portable-review-->'


def _version(doc):
    return digest(STATUS.sub("", STAMP.sub("", doc)).encode())


def _pixels(doc, rows):
    by_anchor = {row["anchor"]: row for row in rows}
    result = {}
    for picture in PICTURE.finditer(doc):
        key = picture["anchor"]
        meta = loads_strict(html.unescape(picture["meta"]))
        row = by_anchor.get(key)
        verify_identity(row, meta)
        uri = picture["src"]
        header, _, content = uri.partition(",")
        if not re.fullmatch(r"data:image/(png|jpeg|webp|gif);base64", header):
            raise ValueError("E_PORTABLE_IMAGE")
        try:
            raw = base64.b64decode(content, validate=True)
        except ValueError:
            raise ValueError("E_PORTABLE_IMAGE") from None
        if (key in result or row.get("sha256") != meta.get("sha256")
                or digest(raw) != row["sha256"].removeprefix("sha256:").lower()):
            raise ValueError("E_PORTABLE_IMAGE")
        result[key] = (header[11:-7], raw)
    if len(result) != doc.count('<img class="ui-image-thumb"'):
        raise ValueError("E_PORTABLE_IMAGE")
    return result


def seal_edition(doc, delivery, state, index, summary, rows, losses, log):
    """Replace daily progress. A reused opinion stays bound to the source version only."""
    doc = strip_progress(doc)
    # Older daily editions counted anomaly replies under a generic heading.
    # Change the display only in this new edition. Preserve the source digest.
    doc = re.sub(r'(href="#anomaly-review">待确认 \d+ 次</a> · )用户决定 (\d+ 次</p>)',
                 r'\1原异常答复 \2', doc, count=1)
    doc = doc.replace('次 · 未提供用户决定</p>', '次 · 未提供原异常答复</p>', 1)
    marker = '</strong></header>'
    pos = doc.index(marker, doc.index('id="validation-status"')) + len(marker)
    doc = doc[:pos] + f'<p>业务复判裁决 {len(log["history"])} 次</p>' + doc[pos:]
    # Local evidence paths are diagnostic metadata, not portable links.
    doc = re.sub(r'(&quot;source&quot;:\s*&quot;)(?:[A-Za-z]:[\\/]|/)[^<\n]*?(&quot;[,\n])', r'\1原件另查\2', doc)
    doc = re.sub(r'<strong id="validation-status">[^<]*</strong>',
                 '<strong id="validation-status">便携审阅副本</strong>', doc, count=1)
    material = index["review_material"]
    pixels = _pixels(doc, rows)
    entries = []
    for row in rows:
        item = {k: v for k, v in row.items() if k not in ("href", "source_ref", "rejected_original", "revisit")}
        key = item["anchor"]
        item["href"] = ("#" + key) if key in pixels else None
        if key in losses:
            item["export_issue"] = losses[key]
        if item.get("history") and (item["history"]["repair_anchor"] not in pixels or row.get("rejected_original")):
            item.pop("history")
        entries.append(item)
    if len(pixels) + len(losses) != len(entries):
        raise ValueError("E_STAGE_PORTABLE_INDEX")
    missing = sum(not i["href"] and not i.get("history") for i in entries)
    business = state["results"].get("business")
    # The daily business opinion is about the sealed source. Original gaps and
    # export losses remain visible and still require a separate edition check.
    reuse = bool(business and business["state"] == "checked" and not state["groups"]
                 and business["version"] == delivery["review_version"])
    dispatches = [event["dispatch"] for event in log["events"] if "dispatch" in event]
    reviewers = [e["result"]["reviewer"] for e in log["events"] if "dispatch" in e]
    order = {row["anchor"]: i for i, row in enumerate(material["steps"])}
    entries.sort(key=lambda x: order[x["anchor"].rsplit("-image-", 1)[0]])
    data = dict(daily_version=delivery["review_version"], business_reused=reuse,
                business=business if reuse else None, reviewers=reviewers, dispatches=dispatches,
                history=log["history"], effective_passed=state["effective_passed"], missing=missing,
                cases=material["cases"], steps=material["steps"], images=entries, execution_summary=summary)
    if scan_sensitive(data):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    label = "沿用同版业务复判" if reuse else "未沿用业务复判"
    if reuse and missing:
        label += "（仅针对日常版原材料，缺图部分无法在副本核实）"
    note = (f'<section><h2>便携校验</h2><p>{label} · 缺图 {missing} · 日常版裁决后可计通过 {state["effective_passed"]}</p>'
            f'{PENDING}<details><summary>便携图片索引、执行摘要与复判依据</summary>'
            f'<pre id="portable-index">{html.escape(encoded(data).decode())}</pre></details></section>')
    doc = doc.replace("</main>", note + "</main>", 1)
    version = _version(doc)
    return doc + f"<!--portable-version:{version}-->", dict(review_version=version, business_reused=reuse, missing=missing)


def _read(path, *, stage_record=None):
    doc = Path(path).read_bytes().decode()
    if stage_record is not None:
        _compare_daily(doc, stage_record)
    stamps, indices = STAMP.findall(doc), INDEX.findall(doc)
    if len(stamps) != 1 or len(indices) != 1 or stamps[0] != _version(doc) or len(STATUS.findall(doc)) != 1:
        raise ValueError("E_PORTABLE_VERSION")
    data = loads_strict(html.unescape(indices[0]))
    pixels = _pixels(doc, data["images"])
    if set(pixels) != {r["anchor"] for r in data["images"] if r["href"]}:
        raise ValueError("E_PORTABLE_IMAGE")
    return doc, dict(data, review_version=stamps[0]), pixels


def inspect_portable(path):
    return _read(path)[1]


def _compare_daily(doc, stage_record):
    """Compare the delivered bytes against the same export path, without publishing anything."""
    from .portable_report import render_portable
    expected, _ = render_portable(stage_record)
    if expected == doc:
        return
    # Name the affected steps even when someone refreshed the portable digest
    # or damaged a picture before the embedded index could be decoded.
    def parts(text):
        marker = r'(?:id="|href="#)(case-\d+-step-\d+(?:-image-\d+)?)"'
        chunks = re.split(marker, text.split('<pre id="portable-index">', 1)[0])
        result = {}
        for key, body in zip(chunks[1::2], chunks[2::2]):
            result.setdefault(key, []).append(body)
        return result

    before, after = parts(expected), parts(doc)
    affected = {key for key in before if before[key] != after.get(key)}
    references, embedded = INDEX.findall(expected), INDEX.findall(doc)
    if len(embedded) == 1:
        origin = loads_strict(html.unescape(references[0]))
        actual = loads_strict(html.unescape(embedded[0]))
        for name in ("steps", "images"):
            rows = actual.get(name) if isinstance(actual, dict) else None
            for i, row in enumerate(origin[name]):
                if not isinstance(rows, list) or i >= len(rows) or rows[i] != row:
                    affected.add(row["anchor"])
    if affected:
        raise ValueError("E_PORTABLE_STEP_MISMATCH: " + ", ".join(sorted(affected)))
    raise ValueError("E_PORTABLE_EDITION_MISMATCH")


def _task(path, folder, *, create=False, stage_record=None):
    path, folder = Path(path).resolve(strict=True), Path(folder).resolve()
    doc, data, pixels = _read(path, stage_record=stage_record)
    if STATUS.findall(doc) != [PENDING]:
        raise ValueError("E_PORTABLE_REVIEWED")
    template = Path(__file__).resolve().parents[1] / "references" / "appearance-task.md"
    text = template.read_text("utf8").strip()
    text += ("\n这是便携单文件校验。执行摘要和证据索引内嵌在 portable-index。图片 href 为本页锚点，"
             "原图请看随本清单按导出件实际字节提取的 embedded_file，逐张与弹窗实见对照。"
             "历史缺图有 history 时核对原请求、补拍时点和关联，确认后仅历史行填 ok、repair_anchor，"
             "original 和 viewer 均填 null，comparison 填 unseen。未证实填 unseen，冲突或无图填 source。")
    if scan_sensitive(data):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    if create:
        folder.mkdir(parents=True, exist_ok=False)
    for image in data["images"]:
        if image["href"]:
            mime, raw = pixels[image["anchor"]]
            target = folder / (digest(raw) + "." + mime)
            if create and not target.exists():
                write_new(target, raw)
            if target.is_symlink() or target.read_bytes() != raw:
                raise ValueError("E_PORTABLE_IMAGE")
            image["embedded_file"] = str(target)
    paired = {"daily_version": data["daily_version"]} if stage_record is not None else {}
    return dict(instructions=text, review_protocol="portable-appearance-v1", report_html=str(path), **paired,
                version=data["review_version"], **{k: data[k] for k in ("cases", "steps", "images", "missing")})


def prepare_portable_review(path, folder, *, stage_record=None):
    task = _task(path, folder, create=True, stage_record=stage_record)
    target = Path(folder) / "appearance-input.json"
    write_new(target, encoded(task))
    return dict(input=str(target), version=task["version"],
                **({"daily_version": task["daily_version"]} if stage_record is not None else {}))


def receive_portable_review(path, folder, opinion, output, *, context, dispatch, stage_record=None):
    task = _task(path, folder, stage_record=stage_record)
    directory = Path(folder)
    packet = directory / "appearance-input.json"
    if packet.is_symlink() or packet.read_bytes() != encoded(task):
        raise ValueError("E_PORTABLE_INPUT")
    doc, data, _ = _read(path)
    if (not all(isinstance(v, str) and v and v.strip() == v for v in (context, dispatch))
            or context in data["reviewers"] or dispatch in data["dispatches"] or scan_sensitive([context, dispatch])):
        raise ValueError("E_DUAL_REVIEW_INDEPENDENT")
    if task["version"] != data["review_version"]:
        raise ValueError("E_PORTABLE_VERSION")
    result = dict(_review(task, opinion, context), dispatch=dispatch)
    preserve(directory / "appearance.json", result)
    ok = result["state"] == "checked" and not data["missing"]
    label = "便携格式已校验" if ok else "便携格式未通过或未完成"
    status = (f'<!--portable-review--><p>{label}</p><details><summary>本导出件的格式意见</summary>'
              f'<pre>{html.escape(encoded(result).decode())}</pre></details><!--/portable-review-->')
    destination = Path(output).resolve()
    if destination.suffix.lower() != ".html":
        raise ValueError("E_STAGE_PORTABLE_OUTPUT")
    write_new(destination, doc.replace(PENDING, status, 1).encode())
    return dict(report_html=str(destination), review_version=task["version"], appearance_checked=ok,
                business_reused=data["business_reused"], report_sha256=digest(destination.read_bytes()))
