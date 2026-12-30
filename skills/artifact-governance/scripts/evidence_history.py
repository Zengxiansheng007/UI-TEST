"""Dependencies retained for the same stage when the daily report is rebuilt."""
from hashlib import sha256
import json
from html import escape
from importlib import import_module
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from ui_test_core.strict_json import loads_strict
from ui_test_core.suite import selected_suite

HISTORY = re.compile(r"(?:review|prior-(stage|evidence-index|execution-summary)\.json)-([0-9a-f]{24})\.snapshot")
MARKER = re.compile(r"revisit-([0-9a-f-]{36})\.json")


def historical(name):
    return ((name.startswith(("review-", "prior-")) and name.endswith(".snapshot"))
            or (name.startswith("revisit-") and name.endswith(".json")))


def check_snapshot(stage, name, raw):
    match = HISTORY.fullmatch(name)
    if not match or match[2] != sha256(raw).hexdigest()[:24]:
        raise ValueError("E_HISTORY_DIGEST " + name)
    sid = stage["stage_id"]
    if match[1]:
        item = loads_strict(raw.decode("utf8"))
        if match[1] == "stage":
            pair = (item["stage_id"], item["stage_type"])
        else:
            pair = (item["run_id"], item["stage"])
        if pair != (sid, stage["stage_type"]):
            raise ValueError("E_HISTORY_STAGE " + name)
    else:
        title = {"playwright": "Playwright 正式执行报告", "midscene": "Midscene 探索报告",
                 "explore-chrome": "Chrome DevTools MCP 探索报告"}[stage["stage_type"]]
        # Only the renderer's stage header identifies the report. A body reference is not ownership.
        headers = re.findall(r'<body><main class="report"><header class="hero"><h1>([^<]+)</h1><p>([^<]*)</p>',
                             raw.decode("utf8"))
        counts = (r"(?:原件判定 · )?[0-9]+ 条用例(?: · [0-9]+ 次尝试)?"
                  r"(?: · 执行完整 [0-9]+ · (?:最终通过|业务通过) [0-9]+)?")
        if (len(headers) != 1 or headers[0][0] != title
                or not re.fullmatch(counts + " · " + re.escape(escape(sid)), headers[0][1])):
            raise ValueError("E_HISTORY_REPORT " + name)


def assessment_inputs(batch, run, take):
    """Resolve only this stage's sealed, project-relative JSON dependencies."""
    versioned = [c for c in batch["cases"] if (c.get("original_requirements") or {}).get("version") == "1.3"]
    if not versioned:
        return {}
    method = {"midscene": "midscene", "explore-chrome": "chrome"}[batch["stage"]]
    marker = f".{method}-projection.sha256"
    inputs = {marker: take(marker)}
    if inputs[marker] != sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest().encode():
        raise ValueError("E_HISTORY_PROJECTION")
    for case in versioned:
        for step in case["steps"]:
            for item in step.get("results", []):
                ref = item.get("evidence")
                if not isinstance(ref, dict) or "file" not in ref:
                    continue
                path = Path(ref["file"])
                if (path.anchor or ".." in path.parts or ":" in str(path)
                        or path.suffix.lower() != ".json" or not path.is_relative_to(run)):
                    raise ValueError("E_HISTORY_RESULT_SCOPE")
                name = path.relative_to(run).as_posix()
                if name not in inputs:
                    inputs[name] = take(name)
                if sha256(inputs[name]).hexdigest() != ref.get("sha256"):
                    raise ValueError("E_HISTORY_RESULT_DIGEST")
    return inputs


def check_revisits(stage, names, index, take):
    """Re-use the executor's proof reader on a strictly local, bounded copy.

    take resolves a whitelisted stage-relative name through either the inventory
    or a verified object. Never open a source drive named inside a receipt.
    """
    markers = [name for name in names if MARKER.fullmatch(name)]
    rows = [row for row in index.get("images", []) if row.get("revisit_of")]
    if not markers and not rows:
        return
    if not markers:
        raise ValueError("E_HISTORY_REVISIT_MISSING")
    engine = selected_suite().load_package("execution-report")
    reader = import_module(engine.__name__ + ".revisit_evidence")
    with TemporaryDirectory(prefix="review-") as tmp:
        local = Path(tmp)
        (local / "images").mkdir()

        def copy(name):
            data = take(name)
            with (local / name).open("xb") as dest:
                dest.write(data)
            return data

        batch = loads_strict(copy("observations.json").decode("utf8"))
        if (batch["stage"], batch["run_id"]) != (stage["stage_type"], stage["stage_id"]):
            raise ValueError("E_HISTORY_SOURCE")
        method = {"explore-chrome": "chrome", "midscene": "midscene"}[batch["stage"]]
        copy(f".{method}-projection.sha256")
        for marker in markers:
            pointer = loads_strict(copy(marker).decode("utf8"))
            key = pointer["capture_id"]
            if not re.fullmatch("[a-f0-9-]{36}", key):
                raise ValueError("E_HISTORY_REVISIT " + marker)
            copy(f"images/{key}.json")
            copy(f"images/{key}.png")
        cases = reader.project_revisits(batch, batch["cases"], local)
        captures = [pic for case in cases for step in case["steps"] for pic in step.get("images", [])
                    if isinstance(pic, reader.Revisit)]
        keys = ("case_id", "branch_id", "attempt_ref", "step_id", "revisit_of", "capture_id", "sha256")
        if (len(rows) != len(captures) or len(markers) != len(captures)
                or any(sum(all(row.get(k) == pic[k] for k in keys) for row in rows) != 1 for pic in captures)):
            raise ValueError("E_HISTORY_REVISIT_SYNC")


def check_history(stage, names, index, read):
    """Both preview and the detached archive reader check the same history."""
    for name in names:
        if name.endswith(".snapshot"):
            check_snapshot(stage, name, read(name))
        elif not MARKER.fullmatch(name):
            raise ValueError("E_HISTORY_MARKER " + name)
    check_revisits(stage, names, index, read)


def register_history(inventory, folder, stage, owner):
    names = inventory.history_files.get(folder, [])
    index = folder / "evidence-index.json"

    def take(name):
        bound = inventory.bind(folder, name, dict(**owner, review_basis="阶段补拍与版本历史"), "evidence")
        if not bound:
            raise ValueError("E_HISTORY_INPUT " + name)
        return inventory.source(bound).read_bytes()

    try:
        if stage["stage_type"] in ("midscene", "explore-chrome"):
            steps = folder / "step-evidence.json"
            original = folder / "observations.json"
            if steps in inventory.files or stage.get("anomaly_review"):
                doc = loads_strict(take("step-evidence.json").decode("utf8"))
                if (not isinstance(doc.get("steps"), list) or original not in inventory.files or
                        doc.get("source_sha256") != sha256(take("observations.json")).hexdigest()):
                    raise ValueError("E_HISTORY_STEP_EVIDENCE")
                batch = loads_strict(take("observations.json").decode("utf8"))
                assessment_inputs(batch, folder.relative_to(inventory.root), take)
        if names or index in inventory.files:
            view = loads_strict(inventory.source(index).read_bytes().decode("utf8")) if index in inventory.files else {}
            check_history(stage, names, view, take)
    except (OSError, ValueError, KeyError, AttributeError, TypeError, IndexError) as exc:
        tag = str(exc).split(" ", 1)[0]
        code = tag if re.fullmatch(r"E_[A-Z0-9_]+", tag) else "E_HISTORY_EVIDENCE"
        inventory.issues.append(dict(**owner, path=folder.relative_to(inventory.root).as_posix(),
                                     reason="阶段旧版、复核或补拍证据未核实 " + code))

def verify_history(files, run, stage, index):
    names = [p.name for p in files.keys if p.parent == run and historical(p.name)]

    def take(name):
        file = files.row(run, name)
        return files.path(file["archived_ref"]).read_bytes()

    try:
        check_history(stage, names, index, take)
    except (OSError, ValueError, KeyError, AttributeError, TypeError, IndexError) as error:
        raise ValueError("E_ARCHIVE_HISTORY " + stage["stage_id"]) from error
    return sorted(names)
