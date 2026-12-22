"""Check explorer evidence via the published report and original-reader interfaces."""
import base64
import hashlib
import json
from pathlib import Path

import pytest


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_failed_inner_scroll_not_hidden_by_another_picture_at_same_point(stage, tmp_path):
    from scripts.ui_test_core.stage_delivery import report_engine
    _, engine = report_engine()
    good = dict(run_id="r", case_id="c", attempt_ref="a", step_id="read", object_ref="A7", point="query",
                captured_at="2026-12-13T12:00:00Z", observation="read", full_page=True)
    # The synthetic bitmap stands in for bytes already checked at capture.
    payload = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
    original = tmp_path / "sample.gif"
    original.write_bytes(payload)
    first = dict(good, capture_id="first", moment_ref="initial", path=str(original),
                 sha256=hashlib.sha256(payload).hexdigest())
    second = dict(good, moment_ref="after-scroll", missing_reason="target is clipped")
    step = dict(step_id="read", status="passed", action="read A7", images=[first, second])
    case = dict(run_id="r", case_id="c", attempt_ref="a", status="observed", steps=[step])
    delivery = engine.publish_stage_report(stage, "r", [case], tmp_path)
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    assert 'data-page-proof="missing"' in html and 'data-page-proof="present"' not in html
    assert "target is clipped" in html


def test_rebuild_never_borrows_a_neighboring_receipt(tmp_path):
    from scripts.ui_test_core.suite import selected_suite
    owner = selected_suite().load_package("execution-report")
    root = tmp_path / "r"
    folder = root / "images"
    folder.mkdir(parents=True)
    cid = "235f7413-ccc0-4f50-8409-6cbfa2dfc059"
    original = folder / "raw.gif"
    original.write_bytes(base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="))
    image = dict(stage="midscene", run_id="r", case_id="A", step_id="read", attempt_ref="once",
                 object_ref="A7", captured_at="2026-12-13T12:00:00Z", full_page=True, capture_id=cid,
                 sha256=hashlib.sha256(original.read_bytes()).hexdigest(), path=str(original))
    image.update(document_time_origin=7, state_ref="A7-v2")
    (folder / (cid + ".json")).write_text(json.dumps(image))
    for field, value in (("step_id", "next"), ("object_ref", "A8"), ("captured_at", "2026-12-13T12:01:00Z"),
                         ("document_time_origin", 3), ("state_ref", "A7-v3")):
        step = dict(step_id="read", images=[dict(image, **{field: value})], action="read A7")
        case = dict(case_id="A", attempt_ref="once", status="observed", run_id="r", steps=[step])
        observations = root / "observations.json"
        observations.write_text(json.dumps(dict(stage="midscene", run_id="r", cases=[case])))
        with pytest.raises(ValueError, match="IMAGE_IDENTITY"):
            owner.rebuild(observations, None, tmp_path / field)


def test_only_correctly_bound_onsite_repair_closes_a_missing_original(tmp_path):
    from scripts.ui_test_core.stage_delivery import report_engine
    _, engine = report_engine()
    source = tmp_path / "page.gif"
    source.write_bytes(base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="))
    event = dict(run_id="r", case_id="c", attempt_ref="a", step_id="read", object_ref="T-07", point="query",
                 moment_ref="query", observation="read", full_page=True, document_time_origin=4)
    first = dict(event, requested_at="2026-12-13T12:00:00Z", request_id="first", missing_reason="bad file",
                 onsite=dict(decision="retake", repair="storage restored", repaired_at="2026-12-13T12:00:01Z"))
    for name, repaired in (("neighbor", "other"), ("repaired", "first")):
        second = dict(event, capture_id="second", request_id="second", path=str(source), original_origin=4,
                      repair_of=repaired, captured_at="2026-12-13T12:00:02Z", visual_review=dict(context="T-07", at="2026-12-13T12:00:03Z"),
                      sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        step = dict(step_id="read", status="passed", action="read T-07", images=[first, second])
        case = dict(run_id="r", case_id="c", attempt_ref="a", status="observed", steps=[step])
        delivery = engine.publish_stage_report("midscene", "r", [case], tmp_path / name)
        html = Path(delivery["report_html"]).read_text(encoding="utf8")
        assert "storage restored" in html and "bad file" in html
        assert ("报告质量未通过" in html) is (name == "neighbor")
        assert ('data-page-proof="present"' in html) is (name == "repaired")
