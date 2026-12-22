import json
import os
from pathlib import Path
import subprocess
import sys
import hashlib
import importlib

import pytest

ROOT = Path(__file__).resolve().parents[3]


def invoke(skill, *args):
    env = dict(os.environ, UI_TEST_SUITE=str(ROOT / "skills/ui-test"),
               PYTHONPATH=str(ROOT / "skills/ui-test/scripts") + os.pathsep + os.environ.get("PYTHONPATH", ""))
    return subprocess.run([sys.executable, str(ROOT / "skills" / skill / "scripts" / "inspect_steps.py"),
                           *map(str, args)], capture_output=True, text=True, env=env)


def sample(path):
    step = {"step_id": "S1", "status": "failed", "reason": "locator_drift",
            "network_evidence": {"source": "page-response", "request_matched": True,
                                 "response_matched": True, "run_id": "R", "session_id": "SS",
                                 "status": 200, "evidence_ref": "response-abc", "headers": {"Cookie": "private-marker"}}}
    path.write_text(json.dumps({"stage": "midscene", "run_id": "R", "session_id": "SS",
                                "cases": [{"case_id": "C", "branch_id": "B", "attempt_ref": "A",
                                           "run_id": "R", "steps": [step]}]}), encoding="utf8")


def test_step_identity_and_safe_network_projection(tmp_path):
    source = tmp_path / "observations.json"
    sample(source)
    result = invoke("evidence", source)
    assert result.returncode == 0, result.stderr
    row, = json.loads(result.stdout)["steps"]
    assert [row[k] for k in ("run_id", "case_id", "branch_id", "attempt_ref", "step_id")] == list("RCBA") + ["S1"]
    assert row["network"]["status"] == 200 and row["screenshot_missing"] == "not-produced"
    assert "private-marker" not in result.stdout


def test_stale_response_and_foreign_image(tmp_path):
    source = tmp_path / "observations.json"
    sample(source)
    batch = json.loads(source.read_text("utf8"))
    step = batch["cases"][0]["steps"][0]
    step["network_evidence"]["run_id"] = "OTHER"
    source.write_text(json.dumps(batch), "utf8")
    current = invoke("evidence", source)
    row, = json.loads(current.stdout)["steps"]
    assert row["network"] is None and row["network_missing"] == "no-matched-page-response"
    step["images"] = [{"attempt_ref": "OTHER", "path": "a.png"}]
    source.write_text(json.dumps(batch), "utf8")
    conflict = invoke("evidence", source)
    assert conflict.returncode == 2 and conflict.stderr.strip() == "E_IMAGE_OWNER"


def test_formal_images_require_this_steps_binding(tmp_path, monkeypatch):
    scripts = ROOT / "skills/ui-test/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    monkeypatch.setenv("UI_TEST_SUITE", str(scripts.parent))
    owner = importlib.import_module("ui_test_core.suite").selected_suite().load_package("evidence")
    picture = tmp_path / "other-step.png"
    picture.write_bytes(b"controlled bytes")
    digest = hashlib.sha256(picture.read_bytes()).hexdigest()
    step = {"images": [{"path": picture.name, "sha256": digest}], "evidence_refs": []}
    with pytest.raises(ValueError, match="E_STAGE_IMAGE_REF"):
        owner.pictures(step, {}, tmp_path, [picture.name])
    step["evidence_refs"] = [picture.name]
    assert owner.pictures(step, {}, tmp_path, [picture.name]) == [{"path": picture.name, "sha256": digest}]
    del step["images"]
    assert owner.pictures(step, {}, tmp_path, [picture.name]) == [{"missing_reason": "see-original"}]


def test_chrome_receipt_projects_only_attributed_response_status_and_pointer(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "skills/ui-test/scripts"))
    monkeypatch.setenv("UI_TEST_SUITE", str(ROOT / "skills/ui-test"))
    package = importlib.import_module("ui_test_core.suite").selected_suite().load_package("evidence")
    source = tmp_path / "observations.json"
    doc = dict(url="http://localhost/query", timeOrigin=22)
    response = dict(status="passed", matches=1, http_status=200, response_object="private-id",
                    object={"value": "private-id"}, field="accepted", actual=True)
    step = dict(step_id="submit", status="passed", dispatch_count=1, action_actor="chrome-devtools-mcp",
                action_tool="click", verification_actor="playwright", locator=dict(pageId=3),
                document=dict(before=doc, after=doc), timing=dict(request_ms=5, response_ms=33),
                write_result=dict(object_id="private-id"), interface_result=response)
    case = dict(run_id="R", case_id="C", branch_id="B", attempt_ref="A", steps=[step],
                browser_binding=dict(pageId=3, targetId="document", **doc))
    batch = dict(stage="explore-chrome", run_id="R", cases=[case])

    def index():
        source.write_text(json.dumps(batch), "utf8")
        return package.build_index(source)["steps"][0]

    row = index()
    assert row["network"] == {"source": "page-response", "status": 200,
                              "evidence_ref": "cases/0/steps/0/interface_result"}
    assert row["network_missing"] is None and "private-id" not in json.dumps(row)
    for obj, key, value in [(response, "matches", 2), (response, "response_object", "foreign"),
                            (step, "dispatch_count", 0), (step["timing"], "response_ms", 2),
                            (step["locator"], "pageId", 8), (step["document"], "before", {}),
                            (batch, "stage", "midscene")]:
        original = obj[key]
        obj[key] = value
        assert index()["network"] is None
        obj[key] = original



def test_chrome_native_read_is_attempted_without_dispatch(monkeypatch):
    main = ROOT / "skills/ui-test"
    monkeypatch.syspath_prepend(str(main / "scripts"))
    from ui_test_core.suite import selected_suite
    attempted = selected_suite(main).load_package("evidence").chrome_case_attempted

    def read(step_id, ref):
        trace = dict(tool="take_snapshot", pageId=2, execution_ref=ref, action_receipt_ref=ref,
                     host=dict(source="chrome-devtools-mcp", version="1"))
        return dict(step_id=step_id, operation="read", status="passed", action_tool="take_snapshot",
                    dispatch_count=0, action_receipt_ref=ref, verification_actor="codex",
                    locator=dict(strategy="semantic", pageId=2), native_trace=trace, actual_result="Ready",
                    results=[dict(result_id="value", actual="Ready", expected="Ready", status="passed",
                                  assertion=dict(trace, passed=True, excerpt=["Ready"]))])

    first, last = read("before", "mcp-1"), read("after", "mcp-4")
    click = dict(step_id="open", operation="click", action_tool="click", status="passed",
                 dispatch_count=1, action_receipt_ref="mcp-2")
    prefix = "/cases/0/steps"
    case = dict(browser_binding=dict(targetId="test-tab", pageId=2), dispatch_count=1,
                steps=[first, click, last], planned_steps=[dict(step_id=s) for s in ("before", "open", "after")])
    assert attempted(case, prefix)
    single = dict(case, dispatch_count=0, steps=[first], planned_steps=case["planned_steps"][:1])
    assert attempted(single, prefix)
    # 新版计划只读调用计为一次快照，不能算作点击或写入。旧记录保留零派发。
    current = dict(first, dispatch_count=1, native_trace=dict(first["native_trace"], native_version=2))
    assert attempted(dict(single, dispatch_count=1, steps=[current]), prefix)
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
        attempted(dict(single, steps=[dict(current, dispatch_count=0)]), prefix)
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
        attempted(dict(single, dispatch_count=1, steps=[dict(first, dispatch_count=1)]), prefix)
    with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
        attempted(dict(case, dispatch_count=3), prefix)
    for bad in (dict(first, operation="click"), dict(first, action_tool="click"),
                dict(first, dispatch_count=False), dict(first, action_receipt_ref="foreign"),
                dict(first, native_trace=dict(first["native_trace"], pageId=3)), dict(first, native_trace=None)):
        with pytest.raises(ValueError, match="E_STEP_MATERIAL_REQUIRED"):
            attempted(dict(single, steps=[bad]), prefix)

    # A lost response retains the stopped attempt, without inventing a result.
    stopped = dict(step_id="before", operation="read", action_tool="take_snapshot",
                   dispatch_count=0, status="blocked", locator=first["locator"])
    assert attempted(dict(single, steps=[stopped]), prefix)

    # Legacy observations did not distinguish snapshot calls from dispatches.
    legacy = dict(step_id="before", operation="read", action_tool="take_snapshot", actual_result="Ready")
    assert attempted(dict(single, steps=[legacy], dispatch_count=1), prefix)
