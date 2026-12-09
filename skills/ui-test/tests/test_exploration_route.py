from pathlib import Path
import json
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ui_test_core.routing import select_exploration
from test_selected_workflow import ROOT, SKILLS, call, prepare, sha, write


def test_the_exploration_route_is_selected_for_each_round():
    assert select_exploration() == ("explore", "explore-midscene")
    assert select_exploration("chrome") == ("explore-chrome", "explore-chrome")
    assert select_exploration() == ("explore", "explore-midscene")
    assert select_exploration(entry="explore") == ("explore", "explore-midscene")
    assert select_exploration(entry="explore-chrome") == ("explore-chrome", "explore-chrome")


def test_an_explicit_child_cannot_silently_switch_executors():
    with pytest.raises(ValueError, match="E_EXPLORATION_EXECUTOR"):
        select_exploration("chrome", entry="explore")
    with pytest.raises(ValueError, match="E_EXPLORATION_EXECUTOR"):
        select_exploration("other")


@pytest.mark.parametrize("has_readback", [False, True], ids=["missing-tool", "controlled-readback"])
def test_chrome_handoff_returns_originals_and_preserves_stop(tmp_path, has_readback):
    request, _ = prepare(tmp_path)
    chrome_steps = tmp_path / "chrome.json"
    write(chrome_steps, dict(run_id="probe72", case_id="CASE-STAGES", branch_id="main", attempt_ref="1",
                            target_url="http://127.0.0.1:8442/", approval_ref=request["scope"]["approval_ref"],
                            steps=[dict(step_id="check", action="read", intent="Read the synthetic title",
                                        expected_result="fixture title",
                                        verify={"visible": {"selector": "#title", "text": "fixture title"}})]))
    request["explore"] = dict(run_id="probe72", executor="chrome", steps=chrome_steps.name,
                              files={p.name: sha(p) for p in (chrome_steps, tmp_path / "source.json")})
    start = call(tmp_path, request)
    assert start["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", start
    handoff = start["exploration_handoff"]
    assert handoff["execution_method"] == "explore-chrome"
    interrupted = call(tmp_path, request)
    assert "E_WORKFLOW_EXPLORATION_EXIT_UNCONFIRMED" in interrupted["reason"]
    receipt = tmp_path / "receipt.json"
    payload = dict(run_id="probe72", plan_sha256=handoff["plan_sha256"], steps=[],
                   started_at="2026-12-09T10:00:00+00:00", ended_at="2026-12-09T10:00:01+00:00")
    if has_readback:
        binding = dict(pageId=1, targetId="controlled-tab-id", timeOrigin=1000, url="http://127.0.0.1:8442/")
        payload["binding"] = binding
        payload["steps"] = [dict(step_id="check", status="passed", action_tool="take_snapshot",
                                 locator=dict(pageId=1, uid="1_1", snapshot_excerpt="controlled fixture title"),
                                 readback=dict(binding=binding, verification_actor="playwright", status="passed",
                                               actual_result="fixture title",
                                               page_result=dict(selector="#title", actual="fixture title", status="passed")))]
    else:
        payload["reason"] = "Official Chrome DevTools MCP tool unavailable"
    write(receipt, payload)
    command = [sys.executable, "-B", str(SKILLS / "explore-chrome/scripts/publish.py"),
               "--project", str(tmp_path), "--suite", str(ROOT), "publish", str(receipt)]
    process = subprocess.run(command, capture_output=True, timeout=30)
    assert process.returncode == 0, process.stderr.decode(errors="replace")
    result = call(tmp_path, request)
    assert result["reason"] == ("E_WORKFLOW_FORMAL_MISSING" if has_readback else "E_WORKFLOW_EXPLORATION_REVIEW"), result
    delivery = result["deliveries"]["explore"]
    assert delivery["execution_method"] == "explore-chrome"
    record = json.loads(Path(delivery["stage"]).read_bytes())
    assert (record["stage_type"], record["status"]) == ("explore-chrome", "observed" if has_readback else "blocked")
    observations = json.loads(Path(delivery["observations"]).read_bytes())
    assert observations["cases"][0]["stopped_before"] == (None if has_readback else "check")
    steps = json.loads(Path(delivery["evidence"]).read_bytes())["steps"]
    html = Path(delivery["report"]).read_text(encoding="utf8")
    assert "Chrome DevTools MCP" in html
    if has_readback:
        assert steps[0]["step_id"] == "check"
        assert "chrome-devtools-mcp" in html and "playwright" in html
    else:
        assert steps == []
        assert "未执行" in html
    assert len(list(tmp_path.rglob("report.html"))) == 1
