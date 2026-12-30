"""Observable pixels of a local business page, with no backend or model."""
from hashlib import sha256

import pytest
from playwright.sync_api import sync_playwright

from scripts.ui_test_core.stage_capture import capture_step


SCOPE = dict(project_group="local-fixture", product="controlled-ui", system="fixture", environment="test")
POLICY = dict(screenshot_on_ui_change=True, business_values="poc-original", credential_isolation=True)


def context():
    return dict(run_id="local", case_id="inspect", attempt_ref="first", environment="test", credential_isolated=True,
                scope={**SCOPE, "poc": dict(SCOPE, source="confirmed-test-data")}, evidence_policy=POLICY)


def test_confirmed_formal_business_pixels_are_original(tmp_path):
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(viewport={"width": 710, "height": 300})
            page.set_content("""<div data-ui-sensitive>Reviewer Li</div><div id="receiver">Recipient Du**</div>
                <p style="margin-top:550px">End of task 061</p><input type=password>""")
            page.locator("input").fill("synthetic-only")
            expected = page.screenshot(full_page=True, mask=[page.locator("input")], mask_color="#000000")
            image = capture_step(page, dict(step_id="inspect"), context=context(), run_root=tmp_path,
                                 point="ordinary", object_ref="061", observation="Reviewer Li · Recipient Du**",
                                 mask_selectors=["#receiver"])
            assert image["height"] > 550
            assert sha256(expected).hexdigest() == image["sha256"]
            assert (tmp_path / image["path"]).read_bytes() == expected
            legacy = capture_step(page, dict(step_id="legacy"), context=dict(run_id="old", case_id="case", attempt_ref="a"),
                                  run_root=tmp_path, point="ordinary", object_ref="061",
                                  observation="legacy", mask_selectors=["#receiver"])
            assert legacy["sha256"] != image["sha256"]
            assert (tmp_path / image["path"]).read_bytes() == expected
        finally:
            browser.close()


@pytest.mark.parametrize("change", [
    {"environment": "production"}, {"scope": {**context()["scope"], "system": "another"}},
    {"scope": SCOPE}, {"evidence_policy": dict(POLICY, credential_isolation=False)},
])
def test_unknown_or_foreign_source_stops_before_capture(tmp_path, change):
    step = dict(step_id="check")
    with pytest.raises(ValueError, match="E_FORMAL_POC_SCOPE"):
        capture_step(None, step, context={**context(), **change}, run_root=tmp_path,
                     point="ordinary", object_ref="061", observation="unverified")
    assert step == {"step_id": "check"} and not list(tmp_path.iterdir())


@pytest.mark.parametrize("isolated, value", [
    (False, "unsafe test value"), (None, "unsafe test value"), (True, "authorization: synthetic-test-only")
])
def test_unisolated_credentials_produce_a_gap_without_business_text(tmp_path, isolated, value):
    step = dict(step_id="check")
    image = capture_step(None, step, context=dict(context(), credential_isolated=isolated), run_root=tmp_path,
                         point="blocked", object_ref="061", observation=value)
    assert image["missing_reason"] == "Credential isolation unverified"
    assert value not in repr(step) and not list(tmp_path.iterdir())
