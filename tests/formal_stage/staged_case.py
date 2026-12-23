"""Authorized, disposable local UI. The single click only changes this document."""
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright
from scripts.ui_test_core.case_contracts import canonical_hash
from scripts.ui_test_core.stage_capture import capture_step
from test_stage_write_budget import session


@pytest.mark.ui_test
@pytest.mark.case_id("CASE-STAGES")
@pytest.mark.branch_id("main")
@pytest.mark.r2
def test_original(ui_test_execution_context):
    ctx = ui_test_execution_context
    assert ctx.approved and ctx.environment == "test"
    Path("entered.txt").write_text(ctx.node_id)
    root = Path(__file__).parent / "evidence" / "runs" / ctx.run_id
    state = session(root, ctx.config_summary["stage_write_budget"], ctx.run_id)
    boundary = dict(run_id=ctx.run_id, case_id=ctx.case_id, environment=ctx.environment,
                    allowed_action=ctx.branch_id, channel="visible-ui", max_submit_count=1)
    approval = dict(boundary, schema_version="ui-test.r2-approval-record.v3", approval_id=ctx.run_id+"-approval",
                    approval_source=ctx.approval_source, node_id=ctx.node_id, branch_id=ctx.branch_id,
                    decision="approved", boundary_hash=canonical_hash(boundary), credential_values_persisted=False,
                    reusable_across_runs=False, risk_level=ctx.risk_level, runner_digest=ctx.runner_digest)
    approval["stage_write_budget"]=ctx.config_summary["stage_write_budget"]
    (root/"approval.json").write_text(json.dumps(approval))
    source = json.loads(Path("project.json").read_bytes())
    scope = {k: source["scope"][k] for k in ("project_group","product","environment")}
    scope.update(system=source["systems"][0]["system_id"])
    scope["poc"] = dict(project_group="local-fixture", product="controlled-ui", system="fixture",
                        environment="test", source="confirmed-test-data")
    validated = {**asdict(ctx), "scope":scope, "evidence_policy":dict(screenshot_on_ui_change=True,
                 business_values="poc-original",credential_isolation=True)}
    steps = []
    truth = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(offline=True, viewport=dict(width=740,height=420))
            page.set_content("""<meta charset=utf-8><style>body{font:22px sans-serif;margin:32px}
            footer{margin-top:430px} aside{height:48px;overflow:auto}</style><h1>消息 168 · 本地任务</h1>
            <p data-ui-sensitive>发起人 林青</p><p id="recipient">接收人 沈星 · 13****02</p>
            <input autocomplete="one-time-code"><button onclick="this.disabled=true;window.clicks++;
              document.querySelector('output').textContent='已受理 沈星 168'">保存</button>
            <output></output><aside>复核列表<div style="height:90px"></div><span>批号 168</span></aside><footer>审核人 顾月 · 测试行尾 168</footer><script>window.clicks=0</script>""")
            page.locator("input").fill(os.environ["LOCAL_PROBE_ONLY"])
            page.locator("input").blur()
            def step(label, action, expectation):
                steps.append(dict(step_id=label, action=action, status="passed", expected_result=expectation))
            def shot(point, isolated=True, **extras):
                text = page.locator("body").inner_text()
                row = capture_step(page, steps[-1], context=dict(validated, credential_isolated=isolated),
                        run_root=root, point=point, observation=text, object_ref="消息 168 · 本地任务",
                        mask_selectors=["#recipient","footer","output"], **extras)
                if not isolated:
                    assert row.get("missing_reason") and not row.get("path")
                    return
                actual = page.screenshot(full_page=True, mask=[page.locator("input")],mask_color="#000000")
                # Check each actual file against an independent full-page capture before leaving.
                assert (root / row["path"]).read_bytes() == actual
                assert row["height"] == page.evaluate("document.scrollingElement.scrollHeight") > 420
                assert row["full_page"] and row["observation"] == text
                truth.append(dict(point=point, text=text, sha256=sha256(actual).hexdigest(),
                                  expectedHeight=page.evaluate("document.scrollingElement.scrollHeight")))
            step("read", "读取本地任务", "消息 168 · 本地任务，发起人 林青，接收人 沈星 · 13****02")
            shot("ordinary")
            assert "消息 168 · 本地任务" in page.locator("h1").inner_text()
            assert "发起人 林青" in page.locator("[data-ui-sensitive]").inner_text()
            assert "接收人 沈星 · 13****02" in page.locator("#recipient").inner_text()
            step("save", "保存本地任务一次", "显示已受理 沈星 168，保存按钮不可再次点击")
            shot("pre_submit")
            state.authorize_business_write("save").consume()
            page.locator("button").click()
            assert page.locator("output").inner_text() == "已受理 沈星 168"
            shot("receipt")
            assert page.locator("button").is_disabled()
            assert page.evaluate("clicks") == 1
            state.record_business_write_result("save", "write_succeeded_verified")
            shot("final")
            step("check", "只读核对同一任务", "仍显示已受理 沈星 168，内层批号 168，行尾审核人 顾月")
            assert "顾月" in page.locator("footer").inner_text()
            assert page.locator("output").inner_text() == "已受理 沈星 168"
            shot("author", reason="只读补拍 · 同一条已受理记录露出内层批号及行尾", reveal=page.locator("aside span"))
            assert page.locator("aside span").inner_text() == "批号 168"
            assert steps[-1]["images"][-1]["revealed"]
            assert page.locator("output").inner_text() == "已受理 沈星 168"
            assert page.evaluate("clicks") == 1
            step("review", "核对送达状态", "已送达")
            steps[-1]["status"]="failed"
            shot("failure")
            (root/"observed.json").write_text(json.dumps(dict(write_state="write_succeeded_verified",
                    submit_count=page.evaluate("clicks"),steps=steps,phase_results=state.phase_results)))
            Path("receipt.txt").write_text(page.locator("output").inner_text(), encoding="utf8")
            Path("truth.json").write_text(json.dumps(truth))
            assert page.locator("output").inner_text() == "已送达", "受理不等于送达"
        finally:
            browser.close()

@pytest.mark.ui_test
@pytest.mark.case_id("CASE-UNLISTED")
@pytest.mark.branch_id("main")
@pytest.mark.r2
def test_unlisted(ui_test_execution_context):
    Path("unlisted.entered").touch()
    pytest.fail("A node without a write budget must not enter the test body")
