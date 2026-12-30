"""Synthetic formal capture. A browser pixel comparison remains a separate check."""
import hashlib
import struct
import zlib

import pytest

from scripts.ui_test_core.stage_capture import capture_step
from scripts.ui_test_core.stage_delivery import formal_step


def png():
    def block(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 80, 240, 8, 0, 0, 0, 0)
    pixels = zlib.compress((b"\0" + b"\x80" * 80) * 240)
    return b"\x89PNG\r\n\x1a\n" + block(b"IHDR", header) + block(b"IDAT", pixels) + block(b"IEND", b"")


class Page:
    def __init__(self):
        self.frames = [self]
        self.calls = []

    def locator(self, selector):
        return selector

    def screenshot(self, **options):
        self.calls.append(options)
        return png()


@pytest.mark.parametrize("mode", ["approved", "foreign", "unknown", "secret"])
def test_formal_capture_projects_only_approved_business_evidence(tmp_path, mode):
    page = Page()
    scope = dict(project_group="example", product="fixture", system="test-ui", environment="test")
    poc = dict(scope, source="confirmed-test-data")
    if mode == "foreign":
        poc["product"] = "other"
    context = dict(run_id="formal", case_id="lookup", attempt_ref="first", environment="test",
                   scope=dict(scope, poc=poc), credential_isolated=mode != "unknown",
                   evidence_policy=dict(screenshot_on_ui_change=True, business_values="poc-original",
                                        credential_isolation=True))
    step = dict(step_id="check")
    text = "authorization: synthetic-test-only" if mode == "secret" else "Reviewer Li · Recipient Du**"

    def capture():
        return capture_step(page, step, context=context, run_root=tmp_path, point="final",
                            object_ref="item-7", observation=text, mask_selectors=["#reviewer"])

    if mode == "foreign":
        with pytest.raises(ValueError, match="E_FORMAL_POC_SCOPE"):
            capture()
        assert not page.calls and not list(tmp_path.iterdir()) and step == {"step_id": "check"}
        return
    image = capture()
    if mode != "approved":
        assert image["missing_reason"] == "Credential isolation unverified"
        assert text not in repr(step) and not page.calls and not list(tmp_path.iterdir())
        return
    call, = page.calls
    selector, = call["mask"]
    assert call["full_page"] and "password" in selector and "one-time-code" in selector
    assert "#reviewer" not in selector and "data-ui-sensitive" not in selector
    projected, = formal_step(step, tmp_path)["images"]
    assert projected["source_ref"] == image["path"] and projected["observation"] == text
    assert projected["sha256"] == hashlib.sha256(png()).hexdigest()
    assert (tmp_path / image["path"]).read_bytes() == png()
