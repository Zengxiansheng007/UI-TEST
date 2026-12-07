"""Actual read-only pytest node copied into the temporary formal project."""
import os
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright
from test_stage_write_budget import session

pytestmark = [pytest.mark.ui_test, pytest.mark.r0(formal_result=True), pytest.mark.case_id('CASE-STAGES'), pytest.mark.branch_id('main')]


def test_load_menu(ui_test_execution_context):
    run_id = ui_test_execution_context.run_id
    session(Path('runs') / run_id, None, run_id)  # Supply the regular test-data snapshot to V5.
    with sync_playwright() as engine:
        browser = engine.chromium.launch(headless=True, channel='msedge')
        try:
            page = browser.new_page()
            page.goto(os.environ['MENU_FIXTURE_URL'])
            with page.expect_response(lambda r: r.request.is_navigation_request() and r.request.method == 'POST') as observed:
                page.get_by_role('button', name='Open menu').click()
            if observed.value.status == 403:
                page.get_by_text('Menu unavailable', exact=True).wait_for()
                Path('observed-menu.txt').write_text(f"{observed.value.status}\n{page.locator('body').inner_text()}", encoding='utf8')
                pytest.fail('Menu unavailable (403)')
            page.get_by_text('Menu from server', exact=True).wait_for()
            page.get_by_text('Push arrived', exact=True).wait_for()
            Path('observed-menu.txt').write_text('\n'.join([str(observed.value.status), page.locator('h1').inner_text(),
                page.locator('#push').inner_text()]), encoding='utf8')  # Independent verifier reads the actual browser texts.
        finally:
            browser.close()
