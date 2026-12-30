"""Review applicability follows the material actually checked at each anchor."""
from collections import defaultdict

from .business_review import digest, encoded


def fingerprints(summary, index, log, role):
    material = index["review_material"]
    original = {r["anchor"]: r for r in material["original"]}
    from .review_panel import material_decisions
    answers = material_decisions(log)
    impacts = defaultdict(list)
    for event in log["events"]:
        for row in event.get("disputes", []):
            for answer in answers:
                if row["occurrence_id"] in answer["selected"]:
                    impacts[row["ref"]].append(answer["reply_id"])
    pictures = defaultdict(list)
    for row in index["images"]:
        pictures[row["anchor"].rsplit("-image-", 1)[0]].append(
            {k: v for k, v in row.items() if k not in ("source_ref",) and (role == "appearance" or k != "href")})
    for item in index.get("expectation_history", []):
        impacts[item["anchor"]].append(item)
    result = {}
    for case, record in zip(material["cases"], summary["cases"], strict=True):
        owner = case["anchor"]
        assessment = record.get("assessment", {})
        checks = {r["step_id"]: r for r in assessment.get("steps", [])}
        decisions = assessment.get("review", {}).get("decisions", {})
        for finding in original[owner].get("pending_findings", []):
            key = finding.get("occurrence_id")
            if key in decisions:
                impacts[finding["anchor"]].append([key, decisions[key]])
        children = {}
        for step in material["steps"]:
            if step["owner"] != owner:
                continue
            ref = step["anchor"]
            children[ref] = digest(encoded([summary["stage"], summary["run_id"], case, step, original[ref],
                                            checks.get(step.get("step_id")), pictures[ref], impacts[ref]]))
        result[owner] = digest(encoded([case, original[owner], record.get("final_passed"), record.get("status"),
                                        assessment.get("business"), impacts[owner], children]))
        result.update(children)
    return result


def applicable(version, summary, index, log, role):
    """Only previously checked anchors may survive across exploration editions."""
    events = [e for e in log["events"] if e["role"] == role]
    scope = fingerprints(summary, index, log, role)
    latest = events[-1] if events else None
    result = latest["result"] if latest else {}
    current = result.get("version") == version
    if not events or summary["stage"] == "playwright" or "scope" not in latest:
        return (result if current else None), [], [], list(scope), {}
    owners = {}
    for event in events:
        receipt = event["result"]
        if "coverage" not in receipt:
            continue
        for ref in event.get("scope", {}):
            owners[ref] = event
    valid = {}
    for ref, key in scope.items():
        event = owners.get(ref)
        if not event or event["scope"][ref] != key:
            continue
        receipt = event["result"]
        gaps = receipt.get("issues", []) + receipt.get("gaps", [])
        if receipt["version"] != version and any(item.split("-image-")[0] == ref for item in gaps):
            continue
        valid[ref] = event
    retained = [ref for ref in valid if valid[ref]["result"]["version"] != version]
    # A changed child also requires its aggregate judgment, never a step without its owner.
    for ref in scope:
        if ref not in valid and "-step-" in ref:
            valid.pop(ref.split("-step-")[0], None)
    retained = [ref for ref in retained if ref in valid]
    changed = [ref for ref in scope if ref not in valid]
    # An edition-wide layout change must still be opened in the actual daily HTML.
    if not current and not changed and role == "appearance":
        changed = list(scope)
        retained = []
        valid = {}
    needed = list(latest["scope"]) if current and "coverage" in result else changed
    stale = changed if owners else []
    if not retained:
        return (result if current else None), [], stale, needed, valid
    steps = {ref for ref in retained if "-step-" in ref}
    coverage = dict(result.get("coverage", {})) if current else {}
    coverage["cases"] = coverage.get("cases", 0) + len(retained) - len(steps)
    coverage["steps"] = coverage.get("steps", 0) + len(steps)
    if role == "appearance":
        coverage["images"] = coverage.get("images", 0) + sum(
            bool(row.get("href")) and row["anchor"].rsplit("-image-", 1)[0] in steps for row in index["images"])
    if not current:
        result = dict(version=version, state="incomplete" if changed else "checked")
    sources = {ref: dict(version=e["result"]["version"], reviewer=e["result"]["reviewer"], dispatch=e["dispatch"])
               for ref, e in valid.items()}
    return dict(result, coverage=coverage, sources=sources), retained, stale, needed, valid


def restrict(delivery, role, blind, originals, images, original):
    """Use the current request on receipt too. Never accept the submitter's own coverage list."""
    needed = delivery.get("review_scope", {}).get(role)
    if needed is None:
        return blind, originals, images, original
    anchors = set(needed)
    subset = {kind: [row for row in blind[kind] if row["anchor"] in anchors] for kind in ("cases", "steps")}
    files = {p.get(k) for step in subset["steps"] for p in step["images"] for k in ("file", "rejected_file")}
    return (dict(blind, **subset), {k: val for k, val in originals.items() if k in files},
            [i for i in images if i["anchor"].rsplit("-image-", 1)[0] in anchors],
            [r for r in original if r["anchor"] in anchors])
