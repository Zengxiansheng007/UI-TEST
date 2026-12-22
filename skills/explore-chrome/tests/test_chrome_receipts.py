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


def test_republish_copied_stage_preserves_seal_without_original_drive(tmp_path, monkeypatch):
    import shutil

    root = tmp_path / "source"
    root.mkdir()
    suite, output, _, receipt = publication(root, monkeypatch)
    receipt_path = root / "receipt.json"
    receipt_path.write_text(json.dumps(receipt), encoding="utf8")
    original = publisher["seal"](suite, root, receipt_path)
    copy = tmp_path / "copy"
    shutil.copytree(root, copy)
    root.rename(tmp_path / "unavailable")
    stage = copy / output.relative_to(root)
    files = [stage / "observations.json", stage / "step-evidence.json", stage / "failed.png",
             *stage.glob("images/*.json"), stage / publisher["APPROVAL"], stage / "stage.json"]
    before = [file.read_bytes() for file in files]
    published = publisher["seal"](suite, copy, copy / "receipt.json")
    assert Path(published["report_html"]) == copy / Path(original["report_html"]).relative_to(root)
    assert Path(published["observations"]) == stage / "observations.json"
    assert before == [file.read_bytes() for file in files]


def test_relocated_stage_rejects_changed_evidence_and_receipt(tmp_path, monkeypatch):
    import shutil

    root = tmp_path / "source"
    root.mkdir()
    suite, output, _, receipt = publication(root, monkeypatch)
    receipt_path = root / "receipt.json"
    receipt_path.write_text(json.dumps(receipt), encoding="utf8")
    publisher["seal"](suite, root, receipt_path)
    copy = tmp_path / "copy"
    shutil.copytree(root, copy)
    stage = copy / output.relative_to(root)
    proof = next((stage / "images").glob("*.json"))
    index = stage / "step-evidence.json"
    original = stage / "observations.json"

    def reject(changes, code="E_CHROME_RECEIPT_ALREADY_SEALED"):
        before = {file: file.read_bytes() for file in changes}
        for file, data in changes.items():
            file.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        with pytest.raises(ValueError, match=code):
            publisher["seal"](suite, copy, copy / "receipt.json")
        for file, data in before.items():
            file.write_bytes(data)

    reject({stage / "failed.png": PNG + b"changed"})
    reject({copy / "receipt.json": dict(receipt, ended_at="2026-12-09T10:00:02+00:00")})
    reject({index: dict(json.loads(index.read_bytes()), source_sha256="0" * 64)})
    altered = json.loads(index.read_bytes())
    altered["steps"][0]["branch_id"] = "other"
    reject({index: altered})
    altered = json.loads(index.read_bytes())
    altered["steps"][0]["screenshots"][0]["path"] = "elsewhere/failed.png"
    reject({index: altered})
    picture = json.loads(proof.read_bytes())
    reject({proof: dict(picture, step_id="another")}, "E_CHROME_IMAGE_RECEIPT_CONFLICT")
    forged = json.loads(original.read_bytes())
    path = str(tmp_path / "elsewhere" / output.relative_to(root) / "failed.png")
    forged["cases"][0]["steps"][0]["images"][0]["path"] = path
    reject({original: forged, proof: dict(picture, path=path)})
    # Even a replacement index cannot turn a different relative image into the sealed capture.
    path = str(output / "another" / "failed.png")
    forged["cases"][0]["steps"][0]["images"][0]["path"] = path
    digest = hashlib.sha256(json.dumps(forged).encode()).hexdigest()
    reject({original: forged, proof: dict(picture, path=path),
            index: dict(json.loads(index.read_bytes()), source_sha256=digest)})
    (stage / publisher["APPROVAL"]).rename(stage / "unrelated.json")
    with pytest.raises(ValueError, match="E_CHROME_RECEIPT_ALREADY_SEALED"):
        publisher["seal"](suite, copy, copy / "receipt.json")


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
    assert list(tmp_path.glob("report/*/*.html")) == [Path(delivery["report_html"])]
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
    report = suite.load_package("execution-report").deliver_observations(suite, batch, output, require_product=False)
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


def mixed_batch(tmp_path, monkeypatch):
    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    monkeypatch.setenv("UI_TEST_SUITE", str(main))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    step = dict(step_id="read", action="read", intent="Read value", expected_result="Ready",
                verify={"visible": {"selector": "#result", "text": "Ready"}})
    owners = [dict(case_id=name, branch_id="main", attempt_ref="1") for name in ("FAIL", "SKIP", "CHECK")]
    plan = dict(run_id="mixed", approval_ref="synthetic", target_url=BINDING["url"],
                cases=[dict(owner, steps=[step, dict(step, step_id="next")]) for owner in owners])
    plan_path = tmp_path / "plan.json"
    plan_path.write_bytes(json.dumps(plan).encode())
    digest = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    output = Path(publisher["prepare"](suite, tmp_path, plan_path, digest)["output"])
    (output / "failed.png").write_bytes(PNG)
    failed = dict(step_id="read", action_tool="take_snapshot", status="failed", reason="Missing result",
                  action_receipt_ref="call-1", image="failed.png", image_receipt_ref="image-1",
                  locator=dict(pageId=3, uid="3_1", snapshot_excerpt="uid=3_1 text"),
                  readback=dict(binding=BINDING, status="failed", actual_result="Missing", verification_actor="playwright",
                                page_result=dict(status="failed", actual="Missing", selector="#result")))
    checked = dict(step_id="read", status="blocked", reason="Ambiguous target", candidates=["item-1", "item-2"],
                   image_missing_reason="No image authorized")
    receipt = dict(run_id="mixed", plan_sha256=digest, started_at="2026-12-09T10:00:00+00:00",
                   ended_at="2026-12-09T10:00:01+00:00", cases=[
                       dict(owners[0], binding=BINDING, steps=[failed]),
                       dict(owners[1], steps=[], reason="Shared prerequisite unavailable"),
                       dict(owners[2], binding=BINDING, steps=[checked])])
    return suite, output, plan, receipt


def test_mixed_batch_review_and_registration_count_only_real_attempts(tmp_path, monkeypatch):
    suite, output, _, receipt = mixed_batch(tmp_path, monkeypatch)
    path = tmp_path / "receipt.json"
    path.write_text(json.dumps(receipt), encoding="utf8")
    delivery = publisher["seal"](suite, tmp_path, path)
    original = Path(delivery["observations"])
    cases = json.loads(original.read_bytes())["cases"]
    assert [case["status"] for case in cases] == ["blocked", "not_executed", "blocked"]
    assert [case["dispatch_count"] for case in cases] == [1, 0, 0]
    assert cases[1]["steps"] == [] and cases[1]["reason"] == "Shared prerequisite unavailable"
    assert cases[2]["steps"][0]["candidates"] == ["item-1", "item-2"]
    index = suite.load_package("evidence").build_index(original)
    assert [s["pointer"] for s in index["steps"]] == ["/cases/0/steps/0", "/cases/2/steps/0"]
    assert index["steps"][0]["screenshots"][0]["path"] == "failed.png"
    assert [c["attempted"] for c in index["cases"]] == [True, False, True]
    assert "attempt_ref" not in index["cases"][1] and index["cases"][1]["planned_attempt_ref"] == "1"
    for source in (original, delivery["step_evidence"]):
        review = suite.load_package("review").review_file(source)
        assert review["cases"] == index["cases"]
        assert [f["basis"]["source_pointer"] for f in review["findings"]] == [
            "/cases/0/steps/0", "/cases/2/steps/0"]
    cli = suite.skill_path("run-catalog") / "scripts/project_catalog.py"
    monkeypatch.setenv("PYTHONPATH", str(suite.root / "scripts"))
    cmd = [sys.executable, "-B", str(cli), str(tmp_path), "--stage", "mixed"]
    lookup = json.loads(subprocess.check_output(cmd))
    assert lookup["status"] == "found", lookup["missing"]
    stage, = lookup["matches"]
    assert sorted(a["case_id"] for a in stage["attempts"]) == ["CHECK", "FAIL"]
    assert {c["case_id"]: c["case_status"] for c in stage["cases"]} == {
        "FAIL": "blocked", "SKIP": "not_executed", "CHECK": "blocked"}
    assert publisher["seal"](suite, tmp_path, path)["observations"] == str(original)
    assert json.loads(subprocess.check_output(cmd)) == lookup
    assert {a["case_id"]: a["dispatch_count"] for a in stage["attempts"]} == {"FAIL": 1, "CHECK": 0}

    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.stage_origin import capture_origin
    monkeypatch.setenv("UI_TEST_EXPLORATION_RUN_ID", "mixed")
    origin = capture_origin(ProjectLayout(tmp_path))
    assert [a["report_anchor"] for a in origin["attempts"]] == ["case-1", "case-3"]

    damaged = json.loads(original.read_bytes())
    damaged["cases"][0]["steps"] = []
    original.write_text(json.dumps(damaged), encoding="utf8")
    missing = json.loads(subprocess.check_output(cmd))
    assert missing["status"] == "missing"
    assert any("E_STEP_MATERIAL_REQUIRED: /cases/0/steps" in item for item in missing["missing"])
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
        capture_origin(ProjectLayout(tmp_path))


@pytest.mark.parametrize("trace", [
    {"binding": BINDING}, {"action_tool": "click"}, {"action_receipt_ref": "call-2"},
    {"dispatch_count": 1}, {"attempted": True}, {"candidates": ["a"]}, {"status": "blocked"},
    {"evidence_refs": ["result.json"]}, {"images": ["failed.png"]}, {"steps": None},
])
def test_attempt_material_cannot_be_hidden_by_an_empty_receipt(tmp_path, monkeypatch, trace):
    _, output, plan, receipt = mixed_batch(tmp_path, monkeypatch)
    receipt["cases"][1].update(trace)
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
        build_batch(output, plan, receipt["plan_sha256"], receipt)
    assert not (output / "observations.json").exists()


def test_missing_attempt_material_is_rejected_by_fresh_and_delivery_readers(tmp_path, monkeypatch):
    suite, output, plan, receipt = mixed_batch(tmp_path, monkeypatch)
    batch = build_batch(output, plan, receipt["plan_sha256"], receipt)
    source = output / "observations.json"
    for damage in ({"steps": []}, {"steps": None}, {"steps": [], "status": "not_executed"},
                   {"steps": [], "status": "blocked", "browser_binding": None, "dispatch_count": 0},
                   {"steps": [{"step_id": "read", "status": "not_executed", "recorded": False}], "dispatch_count": 0},
                   {"stopped_before": None}, {"dispatch_count": 3}):
        broken = json.loads(json.dumps(batch))
        broken["cases"][0].update(damage)
        source.write_text(json.dumps(broken), encoding="utf8")
        for allow in (True, False):
            with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED: /cases/0/steps"):
                suite.load_package("evidence").build_index(source, allow_empty_attempts=allow)
        with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED: /cases/0/steps"):
            suite.load_package("review").review_file(source)
        with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED: /cases/0/steps"):
            suite.load_package("execution-report").observation_cases(broken, output)


def test_legacy_unstarted_case_keeps_original_and_old_step_index_reviewable(tmp_path, monkeypatch):
    suite, output, plan, receipt = mixed_batch(tmp_path, monkeypatch)
    batch = build_batch(output, plan, receipt["plan_sha256"], receipt)
    for case in batch["cases"]:
        case.pop("dispatch_count", None)
    source = output / "observations.json"
    index_file = output / "step-evidence.json"
    for status in ("blocked", "not-executed", "not_executed"):
        batch["cases"][1]["status"] = status
        source.write_text(json.dumps(batch), encoding="utf8")
        index = suite.load_package("evidence").build_index(source)
        assert index["cases"][1]["attempted"] is False
        index.pop("cases")
        index_file.write_text(json.dumps(index), encoding="utf8")
        review = suite.load_package("review").review_file(index_file)
        assert [row["case_id"] for row in review["findings"]] == ["FAIL", "CHECK"]
        index["steps"][0]["status"] = "passed"
        index_file.write_text(json.dumps(index), encoding="utf8")
        with pytest.raises(ValueError, match="E_REVIEW_ORIGINAL_MISMATCH"):
            suite.load_package("review").review_file(index_file)


@pytest.mark.parametrize("bound,null_list", [(False, False), (True, False), (True, True)])
def test_placeholder_is_not_an_attempt_in_receipt_or_original(tmp_path, monkeypatch, bound, null_list):
    suite, output, plan, receipt = mixed_batch(tmp_path, monkeypatch)
    batch = build_batch(output, plan, receipt["plan_sha256"], receipt)
    check = receipt["cases"][2]
    original = batch["cases"][2]
    if not bound:
        check.pop("binding")
        original["browser_binding"] = None
    for row in (check, original):
        row["steps"][0].pop("candidates")
        if null_list:
            row["steps"][0]["candidates"] = None
    source = output / "observations.json"
    source.write_text(json.dumps(batch), encoding="utf8")
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
        build_batch(output, plan, receipt["plan_sha256"], receipt)
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED: /cases/2/steps"):
        suite.load_package("evidence").build_index(source)


@pytest.mark.parametrize("proof", [{"candidates": []}, {"missing_capability": "take_snapshot"}])
def test_documented_zero_dispatch_remains_reviewable(tmp_path, monkeypatch, proof):
    suite, output, plan, receipt = mixed_batch(tmp_path, monkeypatch)
    step = receipt["cases"][2]["steps"][0]
    step.pop("candidates")
    step.update(proof, reason="Target or required capability unavailable")
    batch = build_batch(output, plan, receipt["plan_sha256"], receipt)
    assert batch["cases"][2]["dispatch_count"] == 0
    assert batch["cases"][2]["steps"][0].items() >= proof.items()
    source = output / "observations.json"
    source.write_text(json.dumps(batch), encoding="utf8")
    assert suite.load_package("evidence").build_index(source)["cases"][2]["attempted"]


@pytest.mark.parametrize("legacy_status", ["blocked", "not-executed", "not_executed"])
@pytest.mark.parametrize("overlap", [False, True])
def test_rebuild_counts_legacy_checks_and_labels_reservations(tmp_path, monkeypatch, legacy_status, overlap):
    suite, output, plan, receipt = mixed_batch(tmp_path, monkeypatch)
    receipt["cases"][2]["steps"][0]["candidate_receipt_ref"] = "snapshot-check"
    batch = build_batch(output, plan, receipt["plan_sha256"], receipt)
    actual, planned = batch["cases"] = batch["cases"][1:][::-1]
    if overlap:
        planned["case_id"] = actual["case_id"]
    planned.update(status=legacy_status, attempt_ref="reserved")
    batch.pop("summary")
    for row in batch["cases"]:
        for field in ("dispatch_count", "attempt_progress", "progress", "final_passed"):
            row.pop(field)
    source = output / "observations.json"
    raw = json.dumps(batch).encode()
    source.write_bytes(raw)
    delivery = suite.load_package("execution-report").rebuild(source, None, tmp_path / "rebuild")
    html = Path(delivery["report_html"]).read_text(encoding="utf8")
    assert ("1 条用例" if overlap else "2 条用例") + " · 1 次尝试" in html
    assert "未启动" in html and "计划引用 reserved" in html
    assert "尝试 reserved" not in html and " / main / reserved" not in html
    assert "候选快照回执" in html and "snapshot-check" in html
    assert "最后记录的动作 · Read value" not in html
    assert "本次无已派发动作" in html
    index = json.loads(Path(delivery["evidence_index"]).read_bytes())["cases"]
    assert index[1]["planned_attempt_ref"] == "reserved" and "attempt_ref" not in index[1]
    assert source.read_bytes() == raw


@pytest.mark.parametrize("mode", ["value", "required", "ambiguous"])
def test_business_selection_delivery_retains_separate_facts_and_rejects_forged_results(tmp_path, monkeypatch, mode):
    main = Path(__file__).resolve().parents[2] / "ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    suite = selected_suite(main)
    required = mode == "required"
    expected = {"value": "2", **({"label": "Dropdown"} if required else {})}
    step = dict(step_id="choose", action="select", risk_level="r0-read-only", target={"heading": "Dropdown"},
                value="Option 2", intent="Choose under Dropdown", expected_result="Option 2 with value 2",
                verify={"control": expected})
    plan = dict(run_id="choose-run", case_id="choose", branch_id="main", attempt_ref="1", approval_ref="reviewed",
                target_url=BINDING["url"], steps=[step])
    plan_file = tmp_path / "plan.json"
    raw = json.dumps(plan).encode()
    plan_file.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    handoff = publisher["prepare"](suite, tmp_path, plan_file, digest)
    with pytest.raises(FileExistsError):
        publisher["prepare"](suite, tmp_path, plan_file, digest)
    status = {"value": "passed", "required": "failed", "ambiguous": "blocked"}[mode]
    row = dict(step_id="choose", status=status, image_missing_reason="Synthetic sample")
    selector = "section > select"
    evidence = dict(heading="Dropdown", heading_count=1, candidates=["1_2"], snapshot_receipt_ref="snapshot-call",
                    controls=[dict(selector=selector, enabled=True, options=1)])
    if mode == "ambiguous":
        evidence["candidates"].append("1_6")
        row.update(selection_evidence=evidence, reason="Two candidates")
    else:
        selected = dict(selected=["Option 2"], value="2")
        row.update(action_tool="fill", action_receipt_ref="fill-call",
                   locator=dict(**evidence, pageId=3, uid="1_2", selector=selector, option="Option 2", option_uid="1_5",
                                strategy="snapshot", snapshot_excerpt='uid=1_1 heading "Dropdown"\nuid=1_2 combobox\nuid=1_5 option "Option 2"'),
                   readback=dict(binding=BINDING, verification_actor="playwright", status=status,
                                 control=dict(role="combobox", selector=selector, label=None, state=dict(selected=["Option 2"])),
                                 control_result=dict(status=status, actual=dict(selector=selector, value="2", label=None)),
                                 selection_result=dict(status="passed", expected=selected, actual=selected.copy()),
                                 label_result=dict(status="failed" if required else "missing", required=required,
                                                   actual=None, **({"expected": "Dropdown"} if required else {})),
                                 actual_result="Option 2 value 2, label missing"))
        if required:
            row["reason"] = "Required label missing"
    payload = dict(run_id=plan["run_id"], plan_sha256=digest, binding=BINDING, steps=[row],
                   started_at="2026-12-12T10:00:00+00:00", ended_at="2026-12-12T10:00:01+00:00")
    receipt = tmp_path / "receipt.json"
    receipt.write_text(json.dumps(payload), encoding="utf8")
    delivery = publisher["seal"](suite, tmp_path, receipt)
    assert Path(delivery["observations"]).parent == Path(handoff["output"])
    observed = json.loads(Path(delivery["observations"]).read_bytes())["cases"][0]["steps"][0]
    assert observed["status"] == status
    assert observed["operation"] == "select"
    if mode == "ambiguous":
        assert observed["selection_evidence"]["candidates"] == ["1_2", "1_6"]
        assert observed["action_actor"] is None
    else:
        assert observed["selection_result"]["status"] == "passed"
        assert observed["label_result"]["status"] == ("failed" if required else "missing")
        assert "label missing" in Path(delivery["report_html"]).read_text(encoding="utf8")
        row["readback"]["selection_result"]["actual"]["value"] = "1"
        with pytest.raises(ValueError, match="E_CHROME_STEP_VERIFICATION"):
            build_batch(Path(handoff["output"]), plan, digest, payload)
