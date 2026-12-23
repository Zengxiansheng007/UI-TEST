"""Deliberate defects in fresh copies. Never replace original business evidence."""
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import unquote

from recovery import approve, archive, load, publish_preview, register_copy, save, selected_suite


def check(source, output):
    output.mkdir(parents=True, exist_ok=False)
    root, stage, record = register_copy(source, output)
    sid = record["stage_id"]
    report = root / record["report_ref"]
    image_index = stage.with_name("evidence-index.json")
    data = load(image_index)
    failure, = [row for row in data["images"] if row["point"] == "failure"]
    assert failure["step_id"] == "review"
    viewer = selected_suite().load_package("execution-report")
    missing = (report.parent / unquote(failure["href"])).resolve()
    assert missing.is_relative_to(root)
    pixels = missing.read_bytes()
    assert hashlib.sha256(pixels).hexdigest() == failure["sha256"]
    missing.rename(output / "removed.png")
    portable = viewer.export_portable(stage, output / "incomplete.html")
    html = (output / "incomplete.html").read_text("utf8")
    assert portable["missing"] and "导出时原图丢失或无法读取" in html
    assert 'href="#' + failure["anchor"] + '"' in html and "review · failure" in html
    assert "failed · 失败" in html
    missing.write_bytes(pixels)
    index_bytes = image_index.read_bytes()
    failure["step_id"] = "save"
    save(image_index, data)
    try:
        viewer.export_portable(stage, output / "wrong-step.html")
    except ValueError as exc:
        if str(exc) != "E_STAGE_PORTABLE_INDEX":
            raise
        diagnostic = str(exc)
    else:
        raise AssertionError("Accepted cross-step binding")
    assert not (output / "wrong-step.html").exists()
    image_index.write_bytes(index_bytes)
    # Validate against the sealed V5 even after the copy's local report digest is recomputed.
    bad = report.read_bytes().replace("failed · 失败".encode(), "passed · 通过".encode(), 1)
    assert bad != report.read_bytes()
    report.write_bytes(bad)
    record["report_owner"]["sha256"] = hashlib.sha256(bad).hexdigest()
    save(stage, record)
    preview = publish_preview(root)
    approval = approve(root, preview.stem, [sid])
    row = load(archive(root, approval.stem))["stages"][sid]
    assert row["status"] == "blocked" and not row["release_paths"]
    assert any("E_ARCHIVE_REPORT_RESULT CASE-STAGES" in r["reason"] for r in row["reasons"]), row
    save(output / "diagnostics.json", dict(
        missing=portable, anchor=failure["anchor"], wrong_step=diagnostic, wrong_outcome=row["reasons"]))
    print("Located missing failure image, rejected wrong step and incorrect pass.")


if __name__ == "__main__":
    source, out = [Path(arg).resolve() for arg in sys.argv[1:]]
    assert not out.is_relative_to(source)
    check(source, out)
