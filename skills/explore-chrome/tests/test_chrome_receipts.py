import base64
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest


publisher = runpy.run_path(str(Path(__file__).parents[1] / "scripts/publish.py"))
build_batch = publisher["build_batch"]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=")
BINDING = dict(pageId=3, targetId="bound-tab", timeOrigin=42, url="http://127.0.0.1:8442/")


def publication(tmp_path, monkeypatch):
    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite

    plan = dict(run_id="chrome-review", case_id="case", branch_id="main", attempt_ref="1",
                approval_ref="reviewed", target_url=BINDING["url"],
                steps=[dict(step_id="read", action="read", intent="Read value", expected_result="Ready",
                            verify={"visible": {"selector": "#result", "text": "Ready"}})])
    plan_file = tmp_path / "plan.json"
    raw = json.dumps(plan).encode()
    plan_file.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    suite = selected_suite(main)
    output = Path(publisher["prepare"](suite, tmp_path, plan_file, digest)["output"])
    (output / "failed.png").write_bytes(PNG)
    receipt = dict(run_id=plan["run_id"], plan_sha256=digest, binding=BINDING,
                   started_at="2026-12-09T10:00:00+00:00", ended_at="2026-12-09T10:00:01+00:00",
                   steps=[dict(step_id="read", status="failed", reason="Missing result",
                               image="failed.png", image_receipt_ref="original-shot")])
    return suite, output, plan, receipt


def test_rejecting_a_second_receipt_does_not_mutate_the_sealed_image(tmp_path, monkeypatch):
    suite, output, _, receipt = publication(tmp_path, monkeypatch)
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt), encoding="utf8")
    publisher["seal"](suite, tmp_path, receipt_path)
    original = next((output / "images").glob("*.json"))
    sealed_image = original.read_bytes()
    sealed_evidence = (output / "observations.json").read_bytes()
    publisher["seal"](suite, tmp_path, receipt_path)
    receipt["steps"][0]["image_receipt_ref"] = "replacement-shot"
    receipt_path.write_text(json.dumps(receipt), encoding="utf8")
    with pytest.raises(ValueError, match="E_CHROME_RECEIPT_ALREADY_SEALED"):
        publisher["seal"](suite, tmp_path, receipt_path)
    assert original.read_bytes() == sealed_image
    assert (output / "observations.json").read_bytes() == sealed_evidence


def test_receipt_cannot_authorize_replacing_the_prepared_plan(tmp_path, monkeypatch):
    suite, output, plan, receipt = publication(tmp_path, monkeypatch)
    plan["steps"][0]["intent"] = "Unapproved intent"
    replaced = json.dumps(plan).encode()
    (output / "chrome-plan.json").write_bytes(replaced)
    receipt["plan_sha256"] = hashlib.sha256(replaced).hexdigest()
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt), encoding="utf8")
    with pytest.raises(ValueError, match="E_CHROME_PLAN_APPROVAL"):
        publisher["seal"](suite, tmp_path, receipt_path)
    assert not (output / "observations.json").exists()
    assert not (output / "images").exists()


def test_legacy_seal_allows_only_exact_republication(tmp_path, monkeypatch):
    suite, output, _, receipt = publication(tmp_path, monkeypatch)
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt), encoding="utf8")
    approval = output / publisher["APPROVAL"]
    original_approval = approval.read_bytes()
    approval.unlink()
    with pytest.raises(ValueError, match="E_CHROME_PLAN_APPROVAL"):
        publisher["seal"](suite, tmp_path, receipt_path)
    approval.write_bytes(original_approval)
    delivery = publisher["seal"](suite, tmp_path, receipt_path)
    approval.unlink()
    report = Path(delivery["report_html"])
    before = report.stat().st_mtime_ns
    assert publisher["seal"](suite, tmp_path, receipt_path)["report_html"] == delivery["report_html"]
    assert not approval.exists()
    assert report.stat().st_mtime_ns == before


def test_chrome_cli_publishes_one_batch_report_with_the_two_attempts(tmp_path):
    main = Path(__file__).resolve().parents[2] / "ui-test"
    script = Path(__file__).resolve().parents[1] / "scripts/publish.py"
    command = [sys.executable, "-B", str(script), "--suite", str(main), "--project", str(tmp_path)]
    verify = {"visible": {"selector": "#result", "text": "Ready"}}
    step = dict(step_id="read", action="read", intent="Read value", expected_result="Ready", verify=verify)
    cases = [dict(case_id=f"CASE-{index}", branch_id="main", attempt_ref="1", steps=[step]) for index in (1, 2)]
    plan = dict(run_id="chrome-batch", approval_ref="reviewed", target_url=BINDING["url"], cases=cases)
    raw = json.dumps(plan).encode()
    plan_file = tmp_path / "plan.json"
    plan_file.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()

    result = subprocess.run(command + ["prepare", str(plan_file), "--approved-sha256", digest],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    rows = [dict(case_id=case["case_id"], branch_id="main", attempt_ref="1", binding=BINDING,
                 steps=[dict(step_id="read", action_tool="take_snapshot", status="passed",
                             locator=dict(pageId=3, uid="3_1", snapshot_excerpt="uid=3_1 text"),
                             readback=dict(binding=BINDING, status="passed", actual_result="Ready",
                                           verification_actor="playwright",
                                           page_result=dict(status="passed", actual="Ready", selector="#result")))])
            for case in cases]
    payload = dict(run_id="chrome-batch", plan_sha256=digest, cases=rows,
                   started_at="2026-12-09T10:00:00+00:00", ended_at="2026-12-09T10:00:01+00:00")
    receipt_file = tmp_path / "receipt.json"
    receipt_file.write_text(json.dumps({**payload, "cases": rows[::-1]}), encoding="utf8")
    rejected = subprocess.run(command + ["publish", str(receipt_file)], capture_output=True, text=True, timeout=30)
    assert rejected.returncode == 2 and "E_CHROME_RECEIPT_CASES" in rejected.stderr
    assert not list(tmp_path.rglob("observations.json"))
    receipt_file.write_text(json.dumps(payload), encoding="utf8")

    result = subprocess.run(command + ["publish", str(receipt_file)], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    delivery = json.loads(result.stdout)
    assert list(tmp_path.rglob("report.html")) == [Path(delivery["report_html"])]
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    evidence = json.loads(Path(delivery["step_evidence"]).read_bytes())
    assert {"CASE-1", "CASE-2"} == {row["case_id"] for row in evidence["steps"]}
    assert "CASE-1" in html and "CASE-2" in html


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
    publisher["publish_image_receipts"](output, batch, archived=False)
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
