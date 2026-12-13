"""Read only row identities already present in the approved same-case observations."""
import hashlib
import json
import re

from ui_test_core.strict_json import load_strict_json


def snapshot_rows(text, binding, target, approved):
    """Require one named region. Never return snapshot text or unrelated labels."""
    region = row = None
    result = []
    regions = 0
    root = False
    for line in text.splitlines():
        node = re.fullmatch(r'(\s*)uid=(\d+_\d+) (\w+)(?: ("(?:[^"\\]|\\.)*"))?(.*)', line)
        if not node:
            continue
        indent, uid, role, raw, attrs = node.groups()
        depth = len(indent)
        name = json.loads(raw) if raw else None
        if role == "RootWebArea":
            if root or depth or 'url=' + json.dumps(binding["url"], ensure_ascii=False) not in attrs:
                return None
            root = True
        if region is not None and depth <= region:
            region = None
        if row and depth <= row[0]:
            row = None
        if role == "region" and name == target["scope"]:
            regions += 1
            region = depth
        if region is None:
            continue
        if role == "row":
            # The exact original line is eligible only if it contains no extra attributes.
            row = (depth, uid, name, line if not attrs else None)
        if row and role == "button" and name == target["name"] and row[2] in approved:
            result.append((row[1], approved[row[2]], uid, row[3]))
    if (root and regions == 1 and len(result) == len(approved)
            and len({item[0] for item in result}) == len(result)
            and len({item[1] for item in result}) == len(result)):
        return result


def review_order(case, query, action, calls):
    binding = case["browser_binding"]
    evidence = action["target_evidence"]
    rows = query["subactions"][-1]["readback"]["actual"]["rows"]
    if not rows or rows != evidence["attempts"][-1]["rows"]:
        return None
    approved = {" ".join(values): i for i, values in enumerate(rows)}
    if len(approved) != len(rows):
        return None
    refs, orders, snapshots = [], [], []
    previous = -1
    for step, operation in ((query["subactions"][0], "fill"), (query, "click"), (action, "click")):
        locator = step["locator"]
        snap_ref, call_ref = locator["snapshot_receipt_ref"], step["action_receipt_ref"]
        if not re.fullmatch(r"mcp-\d+", snap_ref):
            return None
        index, snap = calls[snap_ref]
        clicked, call = calls[call_ref]
        if (not previous < index < clicked or snap["name"] != "take_snapshot" or call["name"] != operation
                or snap["error"] is not False or call["error"] is not False
                or not snap["args"]["pageId"] == call["args"]["pageId"] == locator["pageId"] == binding["pageId"]
                or call["args"]["uid"] != locator["uid"]):
            return None
        order = snapshot_rows(snap["text"], binding, evidence["target"], approved)
        if order is None:
            return None
        previous = clicked
        refs.append(snap_ref)
        orders.append(order)
        lines = [item[3] for item in order]
        if len(lines) == 2 and all(lines):
            snapshots.append({
                "ref": snap_ref, "source_step_id": action["step_id"] if step is action else query["step_id"],
                "point": "after" if step is action else "before",
                "snapshot_sha256": hashlib.sha256(snap["text"].encode("utf8")).hexdigest(),
                "excerpt_sha256": hashlib.sha256("\n".join(lines).encode("utf8")).hexdigest(),
                "rows": lines,
            })
    if (orders[0] != orders[1] or [entry[1] for entry in orders[2]] != list(range(len(rows)))
            or not any(uid == action["locator"]["uid"] and rows[i] == action["locator"]["identity"]
                       for _, i, uid, _ in orders[2])):
        return None

    def summary(order):
        return " → ".join(uid + " · " + " ".join(rows[i]) for uid, i, _, _ in order)

    order = {"before": summary(orders[1]), "after": summary(orders[2]), "refs": refs}
    if len(snapshots) == 3:
        order["evidence"] = {"stage": "explore-chrome", "pageId": binding["pageId"], "snapshots": snapshots}
    return order


def add_order_evidence(index, cases):
    """Bind the limited two-row excerpts to the original query in this attempt only."""
    def identity(case, step):
        return (case["run_id"], case["case_id"], case.get("branch_id", case["case_id"]),
                case["attempt_ref"], step["step_id"])

    rows = {identity(row, row): row for row in index["steps"]}
    for case in cases:
        for step in case["steps"]:
            evidence = (step.get("review_order") or {}).get("evidence")
            if evidence:
                rows[identity(case, step)]["row_order"] = evidence
                step["review_order"]["indexed"] = True


def project_orders(cases, output):
    # Never trust a display projection supplied inside an original observation.
    for case in cases:
        case["steps"] = [{k: v for k, v in step.items() if k != "review_order"} for step in case["steps"]]
    pairs = [(case, i, query, action) for case in cases
             for i, (query, action) in enumerate(zip(case["steps"], case["steps"][1:]))
             if (query.get("locator") or {}).get("strategy") == "query"
             and action.get("from_step") == query["step_id"] and action.get("target_evidence")]
    if not pairs:
        return
    path = output / "mcp-calls.json"
    calls = {}
    try:
        if path.is_file() and path.resolve().parent == output.resolve() and not path.is_symlink():
            raw = load_strict_json(path)
            calls = {item["ref"]: (i, item) for i, item in enumerate(raw)}
            if len(calls) != len(raw):
                calls = {}
    except (OSError, ValueError, KeyError, TypeError):
        calls = {}
    for case, index, query, action in pairs:
        try:
            order = review_order(case, query, action, calls)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            order = None
        case["steps"][index] = {**query, "review_order": order}
