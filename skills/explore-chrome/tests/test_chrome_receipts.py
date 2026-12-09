import base64
from pathlib import Path
import runpy

import pytest


build_batch = runpy.run_path(str(Path(__file__).parents[1] / "scripts/publish.py"))["build_batch"]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=")
BINDING = dict(pageId=3, targetId="bound-tab", timeOrigin=42, url="http://127.0.0.1:8442/")


@pytest.mark.parametrize("status", ["failed", "unknown"])
def test_negative_coordinate_receipt_seals_originals_and_keeps_the_suffix_unexecuted(tmp_path, monkeypatch, status):
    output = tmp_path / "chrome87"
    output.mkdir()
    (output / "choose-before.png").write_bytes(PNG)
    (output / "choose-failure.png").write_bytes(PNG)
    visible = {"selector": "#result", "before_text": "Unselected", "text": "Green"}
    plan_step = dict(step_id="choose", action="click", intent="Select green", expected_result="Green",
                     target={"strategy": "viewport"}, capture_viewport=True, verify={"visible": visible})
    plan = dict(run_id="chrome87", case_id="case", branch_id="main", attempt_ref="1",
                target_url=BINDING["url"], steps=[plan_step, dict(plan_step, step_id="next")])
    row = dict(step_id="choose", status="failed", reason="Wrong icon", action_tool="click_at",
               action_receipt_ref="mcp-tool-call-2", image="choose-failure.png",
               image_receipt_ref="mcp-tool-call-3",
               locator=dict(strategy="viewport", pageId=3, x=0.5, y=0.5, image_x=0.5, image_y=0.5,
                            device_pixel_ratio=1, viewport_image="choose-before.png", viewport_receipt_ref="mcp-tool-call-1"),
               before_readback=dict(selector="#result", actual="Unselected", verification_actor="playwright"),
               readback=dict(binding=BINDING, status="failed", actual_result="Red", verification_actor="playwright",
                             page_result={"status": "failed", "actual": "Red"}, interface_result={"status": "not-required"}))
    if status == "unknown":
        row.update(status="unknown", reason="No action result", action_receipt_ref=None)
        del row["readback"]
    receipt = dict(plan_sha256="approved", binding=BINDING, steps=[row],
                   started_at="2026-12-09T10:00:00+00:00", ended_at="2026-12-09T10:00:01+00:00")

    batch = build_batch(output, plan, "approved", receipt)
    case = batch["cases"][0]
    assert case["stopped_before"] == "next"
    published = case["steps"][0]
    assert published["action_tool"] == "click_at"
    assert [image["point"] for image in published["images"]] == ["before", "failure"]
    assert [image["source_ref"] for image in published["images"]] == ["mcp-tool-call-1", "mcp-tool-call-3"]
    assert published["before_readback"]["actual"] == "Unselected"
    if status == "failed":
        assert published["page_result"]["actual"] == "Red"
        assert published["interface_result"]["status"] == "not-required"
    else:
        assert published["write_state"] == "write_outcome_unknown"
        assert "page_result" not in published

    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    report = suite.load_package("execution-report").deliver_observations(suite, batch, output)
    html = Path(report["report_html"]).read_text(encoding="utf8")
    assert "CSS (0.5, 0.5) · 原图像素 (0.5, 0.5)" in html
    if status == "failed":
        assert "mcp-tool-call-2" in html
        assert "页面断言" in html and "failed · 失败" in html
    else:
        assert "unknown · 结果未知" in html
    assert "not_executed · 未执行" in html

    row["locator"]["x"] = 10
    with pytest.raises(ValueError, match="E_CHROME_STEP_TARGET"):
        build_batch(output, plan, "approved", receipt)
