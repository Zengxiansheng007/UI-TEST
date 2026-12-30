"""Offline stage reader. Original paths are lookup keys and are never opened."""
import hashlib
import json
import os
import re
import struct
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import url2pathname

from ui_test_core.asset_revision import digest
from ui_test_core.artifact_layout import EXPLORATION_STAGES
from .artifact_inventory import capture_key, durable_review_image
from ui_test_core.case_contracts import canonical_hash
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json


class ArchiveFiles:
    def __init__(self, folder, manifest):
        self.folder, self.manifest = folder, manifest
        self.roots = [Path(p) for p in (manifest["project"],manifest.get("original_project_root")) if p]
        self.keys = {Path(key):key for key in manifest["files"]}

    def path(self, name):
        name = Path(name)
        if name.anchor or not name.parts or ".." in name.parts:
            raise ValueError("E_ARCHIVE_PACKAGE_REF")
        target = self.folder / name
        validate_existing_path_containment(self.folder, target)
        return target

    def key(self, base, value):
        if not isinstance(value, str) or not value:
            raise ValueError("E_ARCHIVE_MISSING_REFERENCE")
        name = Path(os.path.normpath(Path(base) / value))
        if name.is_absolute():
            for root in self.roots:
                if name.is_relative_to(root):
                    name = name.relative_to(root)
                    break
        if name not in self.keys:
            raise ValueError("E_ARCHIVE_MISSING_REFERENCE " + str(name))
        return self.keys[name]

    def row(self, base, value):
        return self.manifest["files"][self.key(base, value)]

    def json(self, key):
        return load_strict_json(self.path(self.row("",key)["archived_ref"]))


class ReportReader(HTMLParser):
    def __init__(self, archive, origin, document=None, images=None):
        super().__init__(convert_charrefs=False)
        self.archive, self.origin = archive, origin
        self.document = document or archive.manifest["report_ref"]
        self.base = (archive.roots[0] / self.document).as_uri()
        self.anchor, self.pending, self.thumbnail = None, None, None
        if images is not None:
            self.pending = {item["anchor"]: item for item in images}
            if len(self.pending) != len(images):
                raise ValueError("E_ARCHIVE_DUPLICATE_IMAGE_ANCHOR")
        self.parts, self.photo, self.images = [], None, []
        self.cases, self.case, self.in_header, self.field = [], None, False, None

    def link_target(self, raw):
        parsed = urlsplit(urljoin(self.base, raw))
        if parsed.scheme != "file" or parsed.netloc not in {"", "localhost"}:
            raise ValueError("E_ARCHIVE_NONLOCAL_REPORT_REFERENCE")
        return Path(url2pathname(parsed.path)), parsed.fragment

    def image_error(self, code, row, meta):
        sid = self.archive.manifest["stage"]["stage_id"]
        raise ValueError(f"{code} {sid} {row['original_ref']} {meta.get('step_id')}")

    def check_daily_image(self, row, meta, attrs):
        item = self.pending.pop(self.anchor, None)
        href = meta["path"]
        fields = ("case_id", "branch_id", "attempt_ref", "step_id", "run_id", "point", "capture_id")
        if (not item or item.get("href") != href or attrs.get("data-image-path") != href
                or not href.startswith("./") or not item.get("sha256")
                or item["sha256"] != meta.get("sha256")
                or any(meta.get(k) is not None and item.get(k) != meta[k] for k in fields)):
            self.image_error("E_ARCHIVE_IMAGE_INDEX", row, meta)
        users = row["consumers"]
        if not any(user.get("stage_id") == self.archive.manifest["stage"]["stage_id"]
                   and all(user.get(k) == item[k] for k in ("case_id", "branch_id", "attempt_ref", "step_id")
                           if item.get(k)) for user in users):
            self.image_error("E_ARCHIVE_IMAGE_OWNER", row, item)
        self.thumbnail = (row, meta.copy())
        self.anchor = None

    def close(self):
        super().close()
        if self.pending or self.thumbnail:
            raise ValueError("E_ARCHIVE_UNRESOLVED_IMAGES " + str(list(self.pending or {})))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if self.pending is not None and attrs.get("id") in self.pending:
            self.anchor = attrs["id"]
            entry = self.pending[self.anchor]
            if not entry.get("href") and entry.get("missing_reason"):
                self.pending.pop(self.anchor)
                self.anchor = None
        if tag == "img" and self.thumbnail:
            row, meta = self.thumbnail
            if attrs.get("src") != meta["path"]:
                self.image_error("E_ARCHIVE_IMAGE_THUMBNAIL", row, meta)
            self.thumbnail = None
        if tag == "section" and re.fullmatch(r"case-[0-9]+", attrs.get("id","")):
            self.case = {"label":"", "status":""}
            self.cases.append(self.case)
        elif tag == "header" and self.case is not None:
            self.in_header = True
        elif self.in_header and tag in {"h2","strong"}:
            self.field = "label" if tag == "h2" else "status"
        if tag == "base":
            self.base = urljoin(self.base,attrs.get("href",""))
            return
        meta = json.loads(attrs["data-image-metadata"]) if attrs.get("data-image-metadata") else {}
        if meta.get("path"):
            ref = meta["path"]
            target = Path(ref) if Path(ref).is_absolute() else self.link_target(ref)[0]
            row = self.archive.row("", str(target))
            if meta.get("sha256") and meta["sha256"].removeprefix("sha256:") != row["sha256"]:
                self.image_error("E_ARCHIVE_IMAGE_DIGEST", row, meta)
            if self.pending is not None:
                self.check_daily_image(row, meta, attrs)
            self.photo = row["archived_ref"]
            self.images.append(dict(original_ref=row["original_ref"],case_id=meta.get("case_id"),step_id=meta.get("step_id")))
            meta["path"] = self.photo
            attrs.update({"data-image-path":self.photo,"data-image-metadata":json.dumps(meta,ensure_ascii=False)})
        for key in ("href","src"):
            raw = attrs.get(key)
            if not raw or raw.startswith("#"):
                continue
            if tag=="img" and key=="src" and self.photo:
                attrs[key] = self.photo
                continue
            if raw.startswith("data:"):
                continue
            target, fragment = self.link_target(raw)
            if fragment.startswith("stage-") and any(target == root/"index.html" for root in self.archive.roots):
                attrs[key] = "#archive-info" if self.document == self.archive.manifest["report_ref"] else "index.html#archive-info"
                continue
            row = self.archive.row("",str(target))
            if self.origin.get("kind")=="exploration" and row["original_ref"]==self.origin.get("report"):
                attrs[key] = "related.html" + ("#" + fragment if fragment else "")
            else:
                attrs[key] = row["archived_ref"] + ("#" + fragment if fragment else "")
        rendered = "".join(" " + key + ('="' + escape(value,quote=True) + '"' if value is not None else "")
                           for key,value in attrs.items())
        self.parts.append("<"+tag+rendered+">")

    def handle_endtag(self, tag):
        if tag in {"h2","strong"}:
            self.field = None
        elif tag=="header":
            self.in_header = False
        elif tag=="section":
            self.case = None
        if tag == "button":
            if self.thumbnail:
                self.image_error("E_ARCHIVE_IMAGE_THUMBNAIL", *self.thumbnail)
            self.photo = None
        self.parts.append("</"+tag+">")

    def handle_data(self, value):
        if self.case is not None and self.field:
            self.case[self.field] += value
        self.parts.append(value)

    def handle_entityref(self, name):
        if self.case is not None and self.field:
            self.case[self.field] += unescape("&"+name+";")
        self.parts.append("&"+name+";")

    def handle_charref(self, name):
        if self.case is not None and self.field:
            self.case[self.field] += unescape("&#"+name+";")
        self.parts.append("&#"+name+";")

    def handle_decl(self, value):
        self.parts.append("<!"+value+">")

    def handle_comment(self, value):
        self.parts.append("<!--"+value+"-->")


def verify_attempt(files, source, case, attempt, stage_index, durable, plans):
    sid = source["stage_id"]
    key = files.key("",attempt.get("execution_ref"))
    result = files.json(key)
    files.key("",attempt.get("evidence_ref"))
    binding = attempt.get("binding") or {}
    version = attempt.get("version")
    if plans:
        plan = plans.get((case["case_id"], case["branch_id"], attempt["attempt_ref"], key))
        if source["stage_type"] == "explore-chrome" and "binding" not in attempt and plan:
            binding = plan
            version = version or plan["version"]
        if not plan or binding != plan:
            raise ValueError("E_ARCHIVE_VERSION_BINDING " + case["case_id"])
    if not binding or binding.get("version") != version:
        raise ValueError("E_ARCHIVE_VERSION_BINDING " + case["case_id"])
    for item in [binding,*binding.get("dependencies",[])]:
        if files.row("",item["entry"])["sha256"] != item["sha256"]:
            raise ValueError("E_ARCHIVE_VERSION_DIGEST " + item["entry"])
    if source["stage_type"] in EXPLORATION_STAGES:
        if (result.get("stage"),result.get("run_id")) != (source["stage_type"], sid):
            raise ValueError("E_ARCHIVE_OBSERVATION_IDENTITY")
        owners = [row for row in result["cases"] if (row["case_id"],row.get("branch_id",row["case_id"]),row["attempt_ref"])
                  == (case["case_id"],case["branch_id"],attempt["attempt_ref"])]
        if len(owners)!=1 or owners[0]["status"] != attempt["status"]:
            raise ValueError("E_ARCHIVE_OBSERVATION_RESULT " + case["case_id"])
        if owners[0].get("binding") and owners[0]["binding"] != binding:
            raise ValueError("E_ARCHIVE_OBSERVATION_VERSION " + case["case_id"])
        if (stage_index.get("case_id") != case["case_id"] or stage_index.get("branch_id",case["branch_id"]) != case["branch_id"]
                or files.key(Path(files.manifest["source_ref"]).parent,stage_index["source"]) != key):
            raise ValueError("E_ARCHIVE_OBSERVATION_INDEX " + case["case_id"])
        for step in owners[0].get("steps",[]):
            images = step.get("images") or ([step["ui_evidence"]] if step.get("ui_evidence") else [])
            for image in images:
                if image.get("path"):
                    if source.get("report_owner"):
                        owner = dict(stage_id=sid, case_id=case["case_id"], branch_id=case["branch_id"],
                                     step_id=step["step_id"], attempt_ref=attempt["attempt_ref"])
                        target = durable.get(capture_key(owner, image))
                        if target:
                            image = dict(image, path=str(target))
                    check_image(files, Path(key).parent, image, step["step_id"], case, attempt)
    elif result.get("schema_version") == "ui-test.run-result.v5":
        if (result.get("case_id"),result.get("branch_id"),result.get("attempt_ref"),result["overall_status"]) != (
                case["case_id"],case["branch_id"],attempt["attempt_ref"],attempt["status"]):
            raise ValueError("E_ARCHIVE_V5_RESULT " + case["case_id"])
        directory = Path(key).parent
        if directory.name == "objects" and directory.parent.name == "finalization":
            directory = directory.parent.parent
        index = files.json(attempt["evidence_ref"])
        if (index != stage_index or canonical_hash({k:v for k,v in result.items() if k != "run_result_hash"}) != result["run_result_hash"]
                or index.get("run_result_hash") != result.get("run_result_hash") or index.get("run_id") != result["run_id"]
                or files.key(Path(key).parent.parent, index["run_result_ref"]) != key):
            raise ValueError("E_ARCHIVE_V5_EVIDENCE_INDEX")
        context = Path(result["execution_context_ref"])
        matches = [ref for ref in files.manifest["files"] if Path(ref).parts[-len(context.parts):] == context.parts]
        contexts = [files.json(ref) for ref in matches]
        if not any(canonical_hash(ctx) == result.get("execution_context_hash")
                   and ctx.get("runner_digest","").removeprefix("sha256:")==binding["sha256"]
                   and ctx.get("binding",binding)==binding for ctx in contexts):
            raise ValueError("E_ARCHIVE_V5_CONTEXT " + case["case_id"])
        for name in ("approval_ref","resolved_test_data_ref"):
            if result.get(name):
                files.key(directory,result[name])
        for ref in result.get("evidence_refs",[]):
            files.key(directory,ref)
        for step in result["step_results"]:
            for ref in step.get("evidence_refs",[]):
                files.key(directory,ref)
            for image in step.get("images",[]):
                if image.get("path"):
                    check_image(files,directory,image,step["step_id"],case,attempt)
    else:
        raise ValueError("E_ARCHIVE_EXECUTION_FORMAT " + case["case_id"])


def check_image(files, base, image, step, case, attempt):
    row = files.row(base,image["path"])
    scoped = (case["case_id"],case["branch_id"],attempt["attempt_ref"],step)
    if not any(tuple(c.get(k) for k in ("case_id","branch_id","attempt_ref","step_id"))==scoped for c in row["consumers"]):
        raise ValueError("E_ARCHIVE_IMAGE_OWNER " + " / ".join(scoped))
    if image.get("sha256") and row["sha256"] != image["sha256"].removeprefix("sha256:"):
        raise ValueError("E_ARCHIVE_IMAGE_DIGEST " + step)
    with files.path(row["archived_ref"]).open("rb") as stream:
        header = stream.read(24)
        if header.startswith(b"\x89PNG\r\n\x1a\n"):
            if len(header)!=24 or header[12:16]!=b"IHDR":
                raise ValueError("E_ARCHIVE_IMAGE_HEADER " + step)
            width,height = struct.unpack(">II",header[16:24])
            if not min(width,height) or (image.get("width",width),image.get("height",height)) != (width,height):
                raise ValueError("E_ARCHIVE_IMAGE_DIMENSIONS " + step)
        elif not (header.startswith((b"\xff\xd8\xff", b"GIF87a", b"GIF89a")) or
                  (header.startswith(b"RIFF") and header[8:12] == b"WEBP")):
            raise ValueError("E_ARCHIVE_IMAGE_HEADER " + step)


def related_document(files, origin):
    """Resolve a single registered correction, never a general HTML redirect."""
    entry = origin["report"]
    first = files.row("", entry)
    raw = files.path(first["archived_ref"]).read_bytes()
    record = Path(origin["observations"]).with_name("stage.json")
    if record not in files.keys:
        if b"<script>location.replace(" in raw:
            raise ValueError("E_ARCHIVE_LINEAGE_UNBOUND_REDIRECT")
        return entry, raw
    saved = files.json(record.as_posix())
    if (saved.get("stage_id") != origin["stage_id"] or saved.get("stage_type") not in EXPLORATION_STAGES
            or saved["stage_type"] != origin.get("stage_type", saved["stage_type"])):
        raise ValueError("E_ARCHIVE_LINEAGE_IDENTITY")
    owner = saved.get("report_owner") or {}
    target = saved["report_ref"]
    if target != entry:
        from ui_test_core.suite import selected_suite

        reports = selected_suite().load_package("execution-report")
        root = files.roots[0]
        if (not owner.get("previous_sha256") or owner.get("entry_refs", []).count(entry) != 1
                or Path(entry).parent != Path("report/待归类") or Path(target).parent.parent != Path("report")
                or Path(target).parent == Path(entry).parent
                or raw != reports.module_report.redirect(root, root / target, corrected=True).encode()):
            raise ValueError("E_ARCHIVE_LINEAGE_REDIRECT")
        raw = files.path(files.row("", target)["archived_ref"]).read_bytes()
        if not owner.get("sha256"):
            raise ValueError("E_ARCHIVE_LINEAGE_DIGEST")
    if (b"<script>location.replace(" in raw or
            owner.get("sha256") and owner["sha256"] != hashlib.sha256(raw).hexdigest()):
        raise ValueError("E_ARCHIVE_LINEAGE_DIGEST")
    return target, raw


def archive_view(folder, manifest):
    files = ArchiveFiles(folder,manifest)
    if len({row["archived_ref"] for row in manifest["files"].values()}) != len(manifest["files"]):
        raise ValueError("E_ARCHIVE_OBJECT_COLLISION")
    for key,row in manifest["files"].items():
        raw = files.path(row["archived_ref"])
        if (key != row["original_ref"] or raw.stat().st_size != row["size"] or not re.fullmatch(
                r"objects/[a-f0-9]{24}\.[a-z0-9]{1,8}",row["archived_ref"])):
            raise ValueError("E_ARCHIVE_FILE_IDENTITY " + key)
        with raw.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest() != row["sha256"]:
                raise ValueError("E_ARCHIVE_FILE_DIGEST " + key)
    source = files.json(manifest["source_ref"])
    sid = manifest["stage"]["stage_id"]
    if (source["stage_id"],source["stage_type"],source["status"],source["report_ref"]) != (
            sid,manifest["stage"]["stage_type"],manifest["stage"]["status"],manifest["report_ref"]):
        raise ValueError("E_ARCHIVE_STAGE_IDENTITY")
    projection = [dict(case_id=c["case_id"],branch_id=c["branch_id"],status=c["status"],
                       attempts=[{k:a.get(k) for k in ("attempt_ref","status","version")} for a in c["attempts"]])
                  for c in source["cases"]]
    if projection != manifest["stage"]["cases"] or any(source.get(k)!=manifest["stage"].get(k) for k in ("started_at","ended_at")):
        raise ValueError("E_ARCHIVE_STAGE_PROJECTION")
    run = Path(manifest["source_ref"]).parent
    summary = files.json((run/"execution-summary.json").as_posix())
    index = files.json((run/"evidence-index.json").as_posix())
    if (any((record["stage"],record["run_id"]) != (source["stage_type"],sid) for record in (summary,index))
            or len(summary["cases"])!=len(index["cases"])):
        raise ValueError("E_ARCHIVE_STAGE_RESULTS")
    origin = source.get("origin") or {"kind":"unknown"}
    related = None
    if origin.get("kind")=="exploration":
        files.key("",origin["report"])
        if files.json(origin["observations"])["run_id"]!=origin["stage_id"]:
            raise ValueError("E_ARCHIVE_LINEAGE_IDENTITY")
        document, content = related_document(files, origin)
        upstream = ReportReader(files, {}, document)
        upstream.feed(content.decode("utf-8-sig"))
        upstream.close()
        if document != origin["report"] and not upstream.cases:
            raise ValueError("E_ARCHIVE_LINEAGE_REPORT_CASES")
        related = "".join(upstream.parts).encode("utf8")
    durable = {}
    resolver = ReportReader(files, origin)
    for entry in index.get("images", []):
        if entry.get("capture_id") and entry.get("href") and entry.get("sha256"):
            key = capture_key(dict(entry, stage_id=sid), entry)
            if key in durable:
                raise ValueError("E_ARCHIVE_DUPLICATE_CAPTURE " + entry["capture_id"])
            target = resolver.link_target(entry["href"])[0]
            if durable_review_image(target, files.roots[0] / run, entry["sha256"]):
                durable[key] = target
    plans, review = {}, None
    # Preserve the verification projection of packages sealed before history was tracked.
    histories = None
    if manifest.get("evidence_history") == 1:
        from .evidence_history import verify_history
        histories = verify_history(files, run, source, index)
    if source["stage_type"] == "explore-chrome" or (histories is not None and source["stage_type"] == "midscene"):
        from .archive_review import verify_review
        plans, review = verify_review(files, run, source, summary, durable)
    results = []
    unused = list(summary["cases"])
    for case in source["cases"]:
        attempts = case["attempts"] or [None]
        for attempt in attempts:
            matches = [row for row in unused if row.get("case_id",row.get("node_id"))==case["case_id"]
                       and row.get("branch_id",case["branch_id"])==case["branch_id"]
                       and (not attempt or (row.get("attempt_ref") or row.get("run_id"))==attempt["attempt_ref"])]
            status = attempt["status"] if attempt else case["status"]
            if len(matches)!=1 or matches[0]["status"].replace("-","_")!=status.replace("-","_"):
                raise ValueError("E_ARCHIVE_CASE_RESULT " + case["case_id"])
            unused.remove(matches[0])
            if attempt:
                verify_attempt(files,source,case,attempt,index["cases"][summary["cases"].index(matches[0])],durable,plans)
            results.append(dict(case_id=case["case_id"],branch_id=case["branch_id"],status=status,
                                attempt_ref=attempt["attempt_ref"] if attempt else None))
    if unused:
        raise ValueError("E_ARCHIVE_UNMATCHED_CASE")
    report_row = files.row("", source["report_ref"])
    owner = source.get("report_owner") or {}
    if owner.get("sha256") and owner["sha256"] != report_row["sha256"]:
        raise ValueError("E_ARCHIVE_REPORT_DIGEST " + source["report_ref"])
    reader = ReportReader(files, origin, images=index.get("images"))
    reader.feed(files.path(files.row("",source["report_ref"])["archived_ref"]).read_text("utf-8-sig"))
    reader.close()
    html = "".join(reader.parts)
    if escape(sid) not in html or len(reader.cases)!=len(results):
        raise ValueError("E_ARCHIVE_REPORT_CASES")
    remaining = list(reader.cases)
    for item in results:
        expected_status = item["status"]
        if review:
            position = next(i for i, row in enumerate(summary["cases"])
                            if row["case_id"] == item["case_id"] and row["branch_id"] == item["branch_id"]
                            and (not item["attempt_ref"] or row["attempt_ref"] == item["attempt_ref"]))
            expected_status = review["labels"][position]
        labels = {item["case_id"], item["case_id"] + " / " + item["branch_id"]}
        matched = next((c for c in remaining if c["label"].strip() in labels and
                        c["status"].split(" · ",1)[0].strip().replace("-","_")==expected_status.replace("-","_")), None)
        if matched is None:
            raise ValueError("E_ARCHIVE_REPORT_RESULT " + item["case_id"])
        remaining.remove(matched)
    info = ['<aside id="archive-info"><h2>阶段归档原件</h2><p>阶段 '+escape(sid)+'</p>']
    if origin.get("kind")=="exploration":
        info.append('<p>来源探索 <a href="related.html">'+escape(origin["stage_id"])+'</a> · <a href="'+files.row("",origin["observations"])["archived_ref"]+'">探索观察原件</a></p>')
    if review:
        counts = review["summary"]
        verdict = "业务通过" if "total" in counts else "最终通过"
        if (not owner.get("sha256") or f'执行完整 {counts["completed"]} · {verdict} {counts["passed"]}' not in html
                or (review["revision"] and f'人工复核 · 第 {review["revision"]} 版' not in html)):
            raise ValueError("E_ARCHIVE_REVIEW_REPORT " + sid)
        info.append(f'<p>归档时原判待审 {review["original_groups"]} 组，{review["original_occurrences"]} 次 · '
                    f'答复历史 {review["revision"]} 次 · 仅供历史查阅，不授权任何操作。</p>')
    for child in manifest.get("downstream",[]):
        info.append("<p>关联正式执行 " + escape(child) + "</p>")
    info.append("<ul>")
    for ref,row in sorted(manifest["files"].items()):
        archived = quote(row["archived_ref"])
        users = sorted({" / ".join(str(c[k]) for k in ("stage_id","linked_stage_id","case_id","branch_id","attempt_ref","step_id") if c.get(k)) for c in row["consumers"]})
        download = " download" if ref.lower().endswith((".html",".htm")) else ""
        info.append(f'<li><a href="{archived}"{download}>{escape(ref)}</a> · {escape("，".join(filter(None,users)))}</li>')
    info.append("</ul></aside>")
    body = html.replace("</body>","".join(info)+"</body>",1) if "</body>" in html else html+"".join(info)
    checks = dict(stage_id=sid, cases=results, images=reader.images, origin=origin)
    if histories is not None:
        checks["evidence_history"] = histories
    if review:
        checks["review"] = review
    return body.encode("utf8"), checks, related


def verify_archive(archive_dir):
    folder = Path(archive_dir).absolute()
    file = folder/"manifest.json"
    validate_existing_path_containment(folder,file)
    manifest = load_strict_json(file)
    if manifest.get("schema_version")!="ui-test.stage-archive.v1":
        raise ValueError("E_ARCHIVE_MANIFEST_VERSION")
    _, checks, related = archive_view(folder,manifest)
    view = folder/"index.html"
    validate_existing_path_containment(folder,view)
    if checks!=manifest["verification"] or digest(view.read_bytes())!=manifest["reader_sha256"]:
        raise ValueError("E_ARCHIVE_READER_DIGEST")
    if related is not None:
        link = folder/"related.html"
        validate_existing_path_containment(folder,link)
        if digest(link.read_bytes()) != manifest.get("related_sha256"):
            raise ValueError("E_ARCHIVE_LINEAGE_READER_DIGEST")
    return manifest
