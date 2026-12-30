"""The original formal record owns the image. This file uses only local HTML."""
from pathlib import Path
from urllib.parse import unquote
import json

from playwright.sync_api import sync_playwright, expect

from scripts.ui_test_core.stage_capture import capture_step
from scripts.ui_test_core.stage_delivery import formal_step, report_engine


def test_formal_full_pages_preserve_read_and_terminal_state(tmp_path):
    ctx = dict(run_id="run", case_id="case", attempt_ref="first")
    read = dict(step_id="inspect", action="Check row A7", status="passed")
    save = dict(step_id="save", action="Save record", status="failed")
    skip = dict(step_id="next", action="Next", status="skipped", reason="predecessor_failed")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 700, "height": 440})
        page.set_content("""<h1>Local record A7</h1>
        <div style="height:110px;overflow:auto"><div style="height:350px">A1</div>
        <p>Record A7 selected</p></div>
        <button onclick="this.disabled=true;document.querySelector('output').value='Accepted once'">
        Save</button><output></output><footer style="margin-top:605px">End of record A7</footer>""")

        def shot(step, point, value, **kw):
            return capture_step(page, step, context=ctx, run_root=tmp_path, point=point,
                                object_ref="A7", observation=value, **kw)

        first = shot(read, "ordinary", "A7 in list")
        assert first["full_page"] and first["height"] == page.evaluate("document.scrollingElement.scrollHeight") > 440
        assert first["captured_at"] and first["capture_id"]
        shown = shot(read, "ordinary", "A7 visible", reveal=page.get_by_text("Record A7 selected"))
        expect(page.get_by_text("Record A7 selected")).to_be_in_viewport()
        assert first["sha256"] != shown["sha256"] and shown["revealed"]
        shot(save, "pre_submit", "A7 ready")
        page.get_by_role("button").click()
        shot(save, "receipt", page.locator("output").inner_text())
        shot(save, "timeout", "No final result")
        assert page.get_by_role("button").is_disabled()
        before = json.dumps([read, save, skip], sort_keys=True)
        steps = [formal_step(step, tmp_path) for step in [read, save, skip]]
        case = dict(ctx, steps=steps, status="failed")
        delivery = report_engine()[1].publish_stage_report("playwright", "run", [case], tmp_path)
        report = Path(delivery["report_html"])
        assert json.dumps([read, save, skip], sort_keys=True) == before
        images = json.loads(Path(delivery["evidence_index"]).read_bytes())["images"]
        assert [row["point"] for row in images] == ["ordinary", "ordinary", "pre_submit", "receipt", "timeout"]
        for row in images:
            assert row["full_page"] and row["captured_at"]
            assert (report.parent / unquote(row["href"])).is_file()
        page.goto(report.as_uri())
        expect(page.locator("[data-page-proof=present]")).to_have_count(2)
        expect(page.locator("#case-1-step-3")).to_contain_text("未执行")
        expect(page.locator("#case-1-step-3 img")).to_have_count(0)
        expect(page.locator("figure img")).to_have_count(3)
        trigger = page.locator(".ordinary-images button").first
        expect(trigger).to_be_hidden()
        page.locator(".ordinary-images summary").click()
        trigger.click()
        expect(page.locator(".ui-viewer-picture")).to_have_js_property("complete", True)
        page.locator("[data-viewer-action=actual]").click()
        expect(page.locator(".ui-viewer-zoom")).to_have_text("100%")
        page.locator("[data-viewer-action=in]").click()
        expect(page.locator(".ui-viewer-zoom")).not_to_have_text("100%")
        page.keyboard.press("Escape")
        expect(trigger).to_be_focused()
        browser.close()


def test_viewport_missing_and_foreign_evidence_cannot_prove_a_complete_page(tmp_path):
    import pytest
    engine = report_engine()[1]
    missing = dict(step_id="stop", status="blocked", images=[
        dict(full_page=True, point="blocked", missing_reason="capture unavailable")])
    read = dict(step_id="read", action="Read", status="passed",
                images=[dict(full_page=False, point="query", missing_reason="viewport only")])
    case = dict(case_id="one", attempt_ref="second", run_id="run", status="blocked", steps=[read, missing])
    report = engine.render_stage_html("playwright", "run", [case], folder=tmp_path)
    assert report.count('data-page-proof="missing"') == 2 and "capture unavailable" in report
    assert 'data-page-proof="present"' not in report
    read["images"][0]["attempt_ref"] = "first"
    with pytest.raises(ValueError, match="E_STAGE_IMAGE_IDENTITY"):
        engine.render_stage_html("playwright", "run", [case], folder=tmp_path)
