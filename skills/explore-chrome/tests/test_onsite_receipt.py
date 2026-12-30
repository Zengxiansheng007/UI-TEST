"""The image receipt stays immutable across the later onsite decision."""
import json
import runpy
from pathlib import Path

import pytest


def test_onsite_event_does_not_rewrite_an_original(tmp_path):
    verify = runpy.run_path(str(Path(__file__).parents[1] / "scripts/publish.py"))["publish_image_receipts"]
    (tmp_path / "images").mkdir()
    source = tmp_path / "images" / "picture.json"
    image = dict(full_page=True, capture_id="picture", request_id="request", object_ref="A")
    raw = json.dumps(image)
    source.write_text(raw)
    image["onsite"] = dict(decision="verified")
    batch = dict(cases=[dict(steps=[dict(images=[image])])])
    verify(tmp_path, batch, archived=False)
    assert source.read_text() == raw
    image["object_ref"] = "other"
    with pytest.raises(ValueError, match="IMAGE_RECEIPT_CONFLICT"):
        verify(tmp_path, batch, archived=False)
    image["capture_id"] = "not-created"
    with pytest.raises(ValueError, match="IMAGE_RECEIPT_CONFLICT"):
        verify(tmp_path, batch, archived=False)
