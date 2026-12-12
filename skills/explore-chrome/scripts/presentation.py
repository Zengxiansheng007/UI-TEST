"""Recompute the visual result and eligibility to continue from scoped raw measurements."""
import math


def require(ok):
    if not ok:
        raise ValueError("E_CHROME_PRESENTATION")


def validate(step, guard):
    request = step["presentation"]
    require(guard and step["action"] == "read" and isinstance(request, dict)
            and request.get("readable") is True and set(request) <= {"readable", "stored", "selection"})
    for key, fields in (("stored", {"selector", "value"}), ("selection", {"selector", "label", "value"})):
        if key in request:
            item = request[key]
            require(isinstance(item, dict) and set(item) == fields
                    and all(isinstance(v, str) for v in item.values()) and item["selector"].strip())


def reconcile(step, read):
    request = step["presentation"]
    visible = step["verify"]["visible"]
    require("presentation" in read)
    data = read["presentation"]
    if data is None:
        require(read["status"] == "blocked")
        return dict(presentation=None, source_valid=False)
    counts = ("rectangles", "obscured", "transparent", "clipped")
    keys = {"selector", "text", "at_ms", *counts} | (set(request) - {"readable"})
    require(isinstance(data, dict) and keys <= set(data) <= keys | {"uncertain"}
            and type(data.get("uncertain", False)) is bool and data["selector"] == visible["selector"]
            and isinstance(data["text"], str) and type(data["at_ms"]) in (int, float)
            and math.isfinite(data["at_ms"]) and data["at_ms"] >= 0
            and all(type(data[k]) is int and data[k] >= 0 for k in counts))
    failures = sum(data[k] for k in counts[1:])
    require(failures <= data["rectangles"])
    valid = True
    incomplete = not data["rectangles"] or data.get("uncertain")
    for key in ("stored", "selection"):
        if key in request:
            item = data[key]
            require(isinstance(item, dict) and set(item) == set(request[key])
                    and item["selector"] == request[key]["selector"]
                    and all(v is None or isinstance(v, str) for v in item.values()))
            incomplete = incomplete or item["value"] is None
            valid = valid and item == request[key]
    page = read["page_result"]
    status = ("blocked" if incomplete else "failed" if failures or not valid or data["text"] != visible["text"]
              or page["status"] != "passed" else "passed")
    require(read["status"] == status and (incomplete or read.get("source_valid") is valid))
    return dict(presentation=data, source_valid=valid and not incomplete, presentation_expected=request,
                readable=None if not data["rectangles"] or data.get("uncertain") else not failures,
                displayed_as_expected=data["text"] == visible["text"])
