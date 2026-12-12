"""Choose a human-facing report location from approved business information only."""
import hashlib
import re
from pathlib import Path

from ui_test_core.artifact_layout import ProjectLayout, checked_path, run_leaf
from ui_test_core.path_planner import validate_existing_path_containment
from ui_test_core.strict_json import load_strict_json

STAGES = {"midscene": "Midscene探索", "explore-chrome": "Chrome探索", "playwright": "正式"}
PENDING = "待归类"


def units(value):
    return len(str(value).encode("utf-16-le")) // 2


def component(value, budget):
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    if not clean or re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(\..*)?", clean):
        clean = "_" + clean
    if clean != value or units(clean) > budget:
        suffix = "-" + hashlib.sha256(value.encode()).hexdigest()[:6]
        clean = clean.encode("utf-16-le")[:max(0, budget - len(suffix))*2].decode("utf-16-le", "ignore") + suffix
    return clean


def destination(root, stage, run_id, day, module, topic):
    suffix = f"-{STAGES[stage]}-{run_leaf(stage, run_id)[:11]}.html"
    budget = 220 - units(root / "report") - units(day + "-" + suffix) - 2
    if budget < 16:
        raise ValueError("E_ARTIFACT_PATH_BUDGET")
    subdir = component(module, min(40, budget - 8))
    theme = component(topic, min(32, budget - units(subdir)))
    path = checked_path(root / "report" / subdir / (day + "-" + theme + suffix))
    checked_path(path.parent / ".stage-xxxxxxxx")
    validate_existing_path_containment(root, path)
    return path


def attribution(root, folder, first):
    from .generate_report import scan_sensitive
    candidates = [first]
    for base in (folder, root):
        file = base / "report-owner.json"
        validate_existing_path_containment(root, file)
        if file.is_file():
            item = load_strict_json(file)
            candidates.append(item)
            candidates.extend(row for row in item.get("cases", [])
                              if row.get("case_id") == first.get("case_id") and
                              row.get("branch_id", first.get("branch_id")) == first.get("branch_id"))
    if scan_sensitive(candidates):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    modules = {row["start_module"].strip() for row in candidates
               if isinstance(row.get("start_module"), str) and row["start_module"].strip()}
    reason = None if len(modules) == 1 else ("业务起步模块冲突" if modules else "缺少业务起步模块")
    topic = next((row["topic"].strip() for row in candidates
                  if isinstance(row.get("topic"), str) and row["topic"].strip()), None)
    return dict(start_module=next(iter(modules)) if not reason else PENDING, reason=reason,
                topic=topic or first.get("case_id") or first["node_id"])


def publication(folder, stage, run_id, cases, started_at):
    from ui_test_core.run_catalog import instant, project_zone
    from ui_test_core.stage_origin import report_path

    root = folder.parent.parent
    if ProjectLayout(root).run_dir(stage, run_id) != folder:
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    if (folder / "stage.json").is_file():
        current = report_path(folder, stage, run_id)
        record = load_strict_json(folder / "stage.json")
        if "report_owner" not in record:
            raise ValueError("E_STAGE_LEGACY_REPORT: rebuild separately")
        owner = record["report_owner"]
        if current != destination(root, stage, run_id, owner["day"], owner["start_module"], owner["topic"]):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        return current, owner
    start = folder / "start.json"
    if start.is_file():
        saved = load_strict_json(start)
        if (saved["stage_type"], saved["stage_id"]) != (stage, run_id):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        started_at = saved.get("started_at") or started_at
    owner = attribution(root, folder, cases[0])
    timestamp = instant(started_at or cases[0].get("started_at"))
    owner["day"] = timestamp.astimezone(project_zone(root)).date().isoformat() if timestamp else "日期未知"
    target = destination(root, stage, run_id, owner["day"], owner["start_module"], owner["topic"])
    return target, owner


def owner_label(owner):
    if not owner or not owner.get("reason"):
        return ""
    return '<p id="report-classification">待归类 · ' + owner["reason"] + '</p>'


def confirm_readable(root, report, folder, record, owner):
    from urllib.parse import unquote

    stage, run_id = record["stage_type"], record["stage_id"]
    for name in ("execution-summary.json", "evidence-index.json"):
        path = folder / name
        validate_existing_path_containment(root, path)
        data = load_strict_json(path)
        if (data["stage"], data["run_id"]) != (stage, run_id):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
    # The index stores URLs relative to the HTML. Both module folders have the same depth.
    for row in data["images"]:
        if not row.get("href"):
            continue
        path = report.parent / unquote(row["href"])
        validate_existing_path_containment(root, path)
        if not path.is_file() or (row.get("sha256") and hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"].removeprefix("sha256:")):
            raise ValueError("E_STAGE_REPORT_IMAGE")
    if hashlib.sha256(report.read_bytes()).hexdigest() != owner["sha256"]:
        raise ValueError("E_STAGE_REPORT_DIGEST")


def correct_module(stage_record, start_module):
    """Retry a classification switch using the same original stage, without a browser."""
    from urllib.parse import quote
    from ui_test_core.codex_dispatch_state import publish
    from ui_test_core.file_lock import exclusive_file_lock
    from ui_test_core.run_catalog import refresh_catalog
    from .stage_report import atomic_text

    from .generate_report import scan_sensitive
    if scan_sensitive([start_module]):
        raise ValueError("E_STAGE_SENSITIVE_FIELDS")
    module = start_module.strip()
    if not module or module == PENDING:
        raise ValueError("E_STAGE_START_MODULE_REQUIRED")
    source = Path(stage_record).absolute()
    if len(source.parents) < 3 or source.name != "stage.json" or source.parent.parent.name != "运行":
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    folder, root = source.parent, source.parents[2]
    validate_existing_path_containment(root, source)
    guard = folder / ".report.lock"
    validate_existing_path_containment(root, guard)
    with exclusive_file_lock(guard):
        record = load_strict_json(source)
        stage, run_id = record["stage_type"], record["stage_id"]
        owner = record.get("report_owner")
        if not owner or folder != ProjectLayout(root).run_dir(stage, run_id):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        current = destination(root, stage, run_id, owner["day"], owner["start_module"], owner["topic"])
        if current.relative_to(root).as_posix() != record["report_ref"]:
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        confirm_readable(root, current, folder, record, owner)
        target = destination(root, stage, run_id, owner["day"], module, owner["topic"])
        pending = destination(root, stage, run_id, owner["day"], PENDING, owner["topic"])
        if owner["start_module"] == PENDING:
            document = current.read_text("utf8").replace(owner_label(owner), "", 1)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and target.read_text("utf8") != document:
                raise ValueError("E_STAGE_REPORT_COLLISION")
            if not target.exists():
                atomic_text(target, document)
            new = dict(owner, start_module=module, reason=None, previous_sha256=owner["sha256"],
                       sha256=hashlib.sha256(document.encode("utf8")).hexdigest())
            confirm_readable(root, target, folder, record, new)
            record.update(report_ref=target.relative_to(root).as_posix(), report_owner=new)
            publish(source, record)
            owner = new
        elif module != owner["start_module"] or not owner.get("previous_sha256"):
            raise ValueError("E_STAGE_REPORT_NOT_PENDING")
        refresh_catalog(root)
        # On interruption after the switch, the same command finishes the old-link update.
        relative = "../" + quote(target.relative_to(root / "report").as_posix())
        entry = ('<!doctype html><meta charset="utf-8"><title>已归类</title>'
                 f'<a href="{relative}">打开已归类的阶段报告</a>'
                 '<script>location.replace(document.links[0].href+location.hash)</script>')
        if pending.exists() and pending.read_text("utf8") != entry:
            if hashlib.sha256(pending.read_bytes()).hexdigest() != owner["previous_sha256"]:
                raise ValueError("E_STAGE_REPORT_COLLISION")
            atomic_text(pending, entry)
        return dict(report_html=str(target), report_url=target.as_uri(), stage_record=str(source))
