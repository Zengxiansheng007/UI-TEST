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


def identity(case):
    key = case.get("case_id") or case["node_id"]
    return key, case.get("branch_id") or case.get("node_id") or key


def attribution(root, folder, cases, approved):
    from .generate_report import scan_sensitive

    defaults, rules = [], []
    for base in (folder, root):
        file = base / "report-owner.json"
        validate_existing_path_containment(root, file)
        if file.is_file():
            item = load_strict_json(file)
            if scan_sensitive(item):
                raise ValueError("E_STAGE_SENSITIVE_FIELDS")
            defaults.append(item)
            rules.extend(item.get("cases", []))

    # Start records retain approved order even when attempts arrive out of order.
    groups = {identity(case): [] for case in approved}
    for case in cases:
        groups.setdefault(identity(case), []).append(case)
    owner, others = None, {}
    for (case_id, branch), attempts in groups.items():
        candidates = attempts + defaults + [
            row for row in rules if row.get("case_id") == case_id and row.get("branch_id", branch) == branch]
        modules = {row["start_module"].strip() for row in candidates
                   if isinstance(row.get("start_module"), str) and row["start_module"].strip()}
        module = next(iter(modules)) if len(modules) == 1 else PENDING
        if owner is None:
            reason = None
            if module == PENDING:
                reason = "业务起步模块冲突" if len(modules) > 1 else "缺少业务起步模块"
            topic = next((row["topic"].strip() for row in candidates
                          if isinstance(row.get("topic"), str) and row["topic"].strip()), case_id)
            owner = dict(start_module=module, reason=reason, topic=topic)
        elif module not in (PENDING, owner["start_module"]):
            others[module] = None
    return dict(owner, modules=list(others))


def redirect(root, target, *, corrected=False):
    from urllib.parse import quote

    relative = "../" + quote(target.relative_to(root / "report").as_posix())
    label = "已归类" if corrected else "共享"
    return (f'<!doctype html><meta charset="utf-8"><title>{label}</title>'
            f'<a href="{relative}">打开{label}的阶段报告</a>'
            '<script>location.replace(document.links[0].href+location.hash)</script>')


def module_entries(root, stage, run_id, owner, target):
    """Compute links from sealed module names, never from a caller-supplied write path."""
    paths = {}
    for module in owner.get("modules", []):
        path = destination(root, stage, run_id, owner["day"], module, owner["topic"])
        if path != target:
            paths[path] = redirect(root, target)
    pending = None
    if owner.get("previous_sha256"):
        pending = destination(root, stage, run_id, owner["day"], PENDING, owner["topic"])
        paths[pending] = redirect(root, target, corrected=True)
    owner["entry_refs"] = [path.relative_to(root).as_posix() for path in paths]
    for path, content in paths.items():
        if not path.exists():
            continue
        original = path.read_bytes()
        if original == content.encode():
            continue
        # A retry can see either side of a completed classification switch.
        if path == pending and hashlib.sha256(original).hexdigest() == owner["previous_sha256"]:
            continue
        if pending and path != pending and original == redirect(root, pending).encode():
            continue
        raise ValueError("E_STAGE_REPORT_COLLISION")
    return paths


def publish_entries(entries):
    from .stage_report import atomic_text

    for path, content in entries.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_text(path, content)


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
    approved = []
    if start.is_file():
        validate_existing_path_containment(root, start)
        saved = load_strict_json(start)
        if (saved["stage_type"], saved["stage_id"]) != (stage, run_id):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
        started_at = saved.get("started_at") or started_at
        approved = saved.get("cases", [])
    owner = attribution(root, folder, cases, approved)
    timestamp = instant(started_at or cases[0].get("started_at"))
    owner["day"] = timestamp.astimezone(project_zone(root)).date().isoformat() if timestamp else "日期未知"
    target = destination(root, stage, run_id, owner["day"], owner["start_module"], owner["topic"])
    return target, owner


def owner_label(owner):
    if not owner or not owner.get("reason"):
        return ""
    return '<p id="report-classification">待归类 · ' + owner["reason"] + '</p>'


def stage_location(source):
    if len(source.parents) < 3 or source.name != "stage.json" or source.parent.parent.name != "运行":
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    folder, root = source.parent, source.parents[2]
    validate_existing_path_containment(root, source)
    return folder, root


def registered_report(source, folder, root):
    record = load_strict_json(source)
    stage, run_id = record["stage_type"], record["stage_id"]
    owner = record.get("report_owner")
    if not owner or folder != ProjectLayout(root).run_dir(stage, run_id):
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    current = destination(root, stage, run_id, owner["day"], owner["start_module"], owner["topic"])
    if current.relative_to(root).as_posix() != record["report_ref"]:
        raise ValueError("E_STAGE_REPORT_IDENTITY")
    return current, record, owner


def report_data(root, report, folder, record, owner):
    document = report.read_bytes()
    if hashlib.sha256(document).hexdigest() != owner["sha256"]:
        raise ValueError("E_STAGE_REPORT_DIGEST")
    stage, run_id = record["stage_type"], record["stage_id"]
    for name in ("execution-summary.json", "evidence-index.json"):
        path = folder / name
        validate_existing_path_containment(root, path)
        data = load_strict_json(path)
        if (data["stage"], data["run_id"]) != (stage, run_id):
            raise ValueError("E_STAGE_REPORT_IDENTITY")
    return document.decode("utf8"), data


def confirm_readable(root, report, folder, record, owner):
    from urllib.parse import unquote

    _, data = report_data(root, report, folder, record, owner)
    # The index stores URLs relative to the HTML. Both module folders have the same depth.
    for row in data["images"]:
        if not row.get("href"):
            continue
        path = report.parent / unquote(row["href"])
        validate_existing_path_containment(root, path)
        if not path.is_file() or (row.get("sha256") and hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"].removeprefix("sha256:")):
            raise ValueError("E_STAGE_REPORT_IMAGE")


def correct_module(stage_record, start_module):
    """Retry a classification switch using the same original stage, without a browser."""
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
    folder, root = stage_location(source)
    guard = folder / ".report.lock"
    validate_existing_path_containment(root, guard)
    with exclusive_file_lock(guard):
        current, record, owner = registered_report(source, folder, root)
        stage, run_id = record["stage_type"], record["stage_id"]
        confirm_readable(root, current, folder, record, owner)
        target = destination(root, stage, run_id, owner["day"], module, owner["topic"])
        pending = destination(root, stage, run_id, owner["day"], PENDING, owner["topic"])
        if owner["start_module"] == PENDING:
            from .dual_review import preserve_report
            from .review_panel import journal, show
            prior = current.read_bytes().decode()
            document = prior.replace(owner_label(owner), "", 1)
            index = load_strict_json(folder / "evidence-index.json")
            if "review_material" in index:
                summary = load_strict_json(folder / "execution-summary.json")
                document, _ = show(document, index, summary, journal(prior))
            preserve_report(current, folder, prior)
            new = dict(owner, start_module=module, reason=None, previous_sha256=owner["sha256"],
                       sha256=hashlib.sha256(document.encode("utf8")).hexdigest())
            entries = module_entries(root, stage, run_id, new, target)
            # The confirmed module may itself have been a secondary entry.
            if target.exists() and target.read_bytes() != document.encode():
                if (target.relative_to(root).as_posix() not in owner.get("entry_refs", [])
                        or target.read_bytes() != redirect(root, pending).encode()):
                    raise ValueError("E_STAGE_REPORT_COLLISION")
            target.parent.mkdir(parents=True, exist_ok=True)
            atomic_text(target, document)
            confirm_readable(root, target, folder, record, new)
            record.update(report_ref=target.relative_to(root).as_posix(), report_owner=new)
            publish(source, record)
        elif module == owner["start_module"] and owner.get("previous_sha256"):
            entries = module_entries(root, stage, run_id, owner, target)
        else:
            raise ValueError("E_STAGE_REPORT_NOT_PENDING")
        refresh_catalog(root)
        publish_entries(entries)
        return dict(report_html=str(target), report_url=target.as_uri(), stage_record=str(source))
