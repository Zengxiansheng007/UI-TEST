"""Controlled case contract tests. All actual browser checks are separate."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
PUBLISH = runpy.run_path(str(ROOT / "scripts/publish.py"))


@pytest.fixture
def synthetic(tmp_path):
    destination = tmp_path / "simulated.json"
    subprocess.run(["node", "--test", "--test-name-pattern=derive query", str(ROOT / "tests/step_actions.test.cjs")],
                   check=True, env={**os.environ, "TEST_QUERY_EXPORT": str(destination)})
    return json.loads(destination.read_bytes())


def test_preserve_authorized_parents_and_observations(synthetic, tmp_path):
    plan, receipt = synthetic
    raw = json.dumps(plan).encode()
    PUBLISH["validate_plan"](raw, hashlib.sha256(raw).hexdigest())
    case = PUBLISH["build_case"](tmp_path, plan, receipt, plan["run_id"], require_origin=True)
    assert case["status"] == "blocked"
    assert [item["step_id"] for item in case["steps"]] == ["find", "open"]
    query, send = case["steps"]
    assert [a["actor"] for a in query["subactions"]] == [
        "chrome-devtools-mcp", "playwright", "chrome-devtools-mcp", "playwright"]
    assert query["source"]["values"] == ["M-7", "月报", "可用"]
    assert send["action_count"] == 1
    assert send["confirmation"]["confirm_count"] == 0
    assert send["confirmation"]["identity_verified"] is True
    for index, updates in [(0, {"max_actions": 2}), (0, {"value": "other"}),
                           (1, {"from_step": "other"}), (1, {"allowed_actions": ["click", "click"]})]:
        changed = deepcopy(plan)
        changed["steps"][index].update(updates)
        with pytest.raises(ValueError, match="E_CHROME_PLAN_ACTIONS"):
            PUBLISH["validate_case"](changed)


def test_deny_reassignment_and_unverified_dispatch(synthetic, tmp_path):
    plan, receipt = synthetic
    for mutate in [
        lambda r: r[0]["subactions"][0].update(parent_step_id="other"),
        lambda r: r[0]["subactions"][1].update(dispatched=True),
        lambda r: r[0]["subactions"][2].update(action_receipt_ref="other"),
        lambda r: r[0]["subactions"][3]["readback"]["binding"].update(pageId=2),
        lambda r: r[0]["subactions"][0].update(value="other"),
        lambda r: r[1]["confirmation"].update(confirm_count=1),
        lambda r: r[1]["source"].update(values=["M-8", "月报", "可用"]),
        lambda r: r[1]["subactions"].append(r[1]["subactions"][0]),
    ]:
        changed = deepcopy(receipt)
        mutate(changed["steps"])
        with pytest.raises(ValueError, match="E_CHROME_STEP_ACTIONS"):
            PUBLISH["build_case"](tmp_path, plan, changed, plan["run_id"], require_origin=True)

@pytest.mark.parametrize("entry", ["main", "independent"])
def test_real_preparation_and_publication(entry, synthetic, tmp_path, monkeypatch):
    """Use actual plan reservation and publisher with simulated browser records."""
    import sys
    monkeypatch.syspath_prepend(str(ROOT.parent / "ui-test/tests"))
    monkeypatch.syspath_prepend(str(ROOT.parent / "ui-test/scripts"))
    from test_selected_workflow import call, prepare, sha, write

    plan, receipt = synthetic
    suite = ROOT.parent / "ui-test"
    request, _ = prepare(tmp_path)
    source_path = tmp_path / "source.json"
    chrome_path = tmp_path / "chrome.json"
    plan.update(run_id="probe72", case_id="CASE-STAGES", branch_id="main", attempt_ref="1",
                target_url="http://127.0.0.1:8442/", approval_ref=request["scope"]["approval_ref"])
    write(chrome_path, plan)
    command = [sys.executable, "-B", str(ROOT / "scripts/publish.py"),
               "--project", str(tmp_path), "--suite", str(suite)]

    def cli(*args):
        output = subprocess.run(command + list(args), capture_output=True, timeout=60)
        assert output.returncode == 0, output.stderr.decode(errors="replace")
        return json.loads(output.stdout)

    if entry == "main":
        source = json.loads(source_path.read_bytes())
        # Start from the selected suite's valid Packet shape. The fixture
        # explicitly authorizes two original clicks and no confirmation.
        packet, missing = runpy.run_path(str(ROOT.parent / "plan/scripts/build_plan.py"))["build"](source)
        assert not missing
        packet["scope"]["risk_level"] = packet["risk_level"] = "r2-ui-write-test"
        packet["objective"] = "Locate the synthetic record and inspect the confirmation"
        packet["handoff"]["constraints"] = ["Use the simulated page only. No second confirmation."]
        packet["steps"] = [dict(step_id=s["step_id"], action=s["action"], required=True,
                                risk_level=s["risk_level"], intent=s["intent"], postcondition=s["expected_result"])
                           for s in plan["steps"]]
        request["plan"]["kind"] = "packet"
        write(source_path, packet)
        request["explore"] = dict(run_id=plan["run_id"], executor="chrome", steps=chrome_path.name,
                                  files={p.name: sha(p) for p in (chrome_path, source_path)})
        result = call(tmp_path, request)
        assert result["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", result
        allocation = result["exploration_handoff"]
    else:
        allocation = cli("prepare", str(chrome_path), "--approved-sha256", sha(chrome_path))
    assert Path(allocation["plan"]).read_bytes() == chrome_path.read_bytes()
    receipt.update(run_id=plan["run_id"], plan_sha256=allocation["plan_sha256"],
                   started_at="2026-12-12T09:00:00+00:00", ended_at="2026-12-12T09:00:01+00:00")
    filename = tmp_path / "receipt.json"
    write(filename, receipt)
    delivered = cli("publish", str(filename))
    records = json.loads(Path(delivered["observations"]).read_bytes())["cases"][0]
    assert records["dispatch_count"] == 3  # Fill and query, then open. No confirmation.
    assert records["steps"][0]["subactions"] == receipt["steps"][0]["subactions"]
    assert records["steps"][1]["confirmation"]["confirm_count"] == 0
    assert Path(delivered["report_html"]).is_file()


def test_review_single_write(tmp_path):
    """Publish controlled browser observations via the real stage CLI."""
    import sys
    destination = tmp_path / "simulated.json"
    subprocess.run(["node", "--test", "--test-name-pattern=query then send", str(ROOT / "tests/step_actions.test.cjs")],
                   check=True, env={**os.environ, "TEST_FEEDBACK_EXPORT": str(destination)})
    plan, receipt = json.loads(destination.read_bytes())
    PUBLISH["validate_case"](plan)
    case = PUBLISH["build_case"](tmp_path, plan, receipt, plan["run_id"], require_origin=True)
    assert case["steps"][1]["action_count"] == 1
    assert case["dispatch_count"] == 3  # Fill, query, send. The linked final check is read-only.
    assert case["steps"][2]["prior_write"]["acceptance"] == "accepted"
    for change in [
        lambda rows: rows[1].update(claim=""),
        lambda rows: rows[2].update(prior_receipt_ref="wrong"),
        lambda rows: rows[2]["prior_write"].update(delivered="verified"),
        lambda rows: rows[1]["source"].update(values=["M-8", "月报", "可用"]),
    ]:
        bad = deepcopy(receipt)
        change(bad["steps"])
        with pytest.raises(ValueError, match="E_CHROME_STEP"):
            PUBLISH["build_case"](tmp_path, plan, bad, plan["run_id"], require_origin=True)
    for index, extras in [(1, {"from_step":"other"}), (1, {"max_actions":2}), (2, {"action":"click"})]:
        changed = deepcopy(plan)
        changed["steps"][index].update(extras)
        with pytest.raises(ValueError, match="E_CHROME_PLAN"):
            PUBLISH["validate_case"](changed)
    plan.update(start_module="月报", topic="离线受控样本")
    source = tmp_path / "plan.json"
    source.write_text(json.dumps(plan), "utf8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    cli = [sys.executable, "-B", str(ROOT / "scripts/publish.py"), "--project", str(tmp_path),
           "--suite", str(ROOT.parent / "ui-test")]
    subprocess.run(cli + ["prepare", str(source), "--approved-sha256", digest], check=True)
    receipt.update(run_id=plan["run_id"], plan_sha256=digest, started_at="2026-12-12T09:00:00Z",
                   ended_at="2026-12-12T09:00:04Z")
    path = tmp_path / "receipt.json"
    path.write_text(json.dumps(receipt), "utf8")
    delivery = json.loads(subprocess.check_output(cli + ["publish", str(path)]))
    html = Path(delivery["report_html"]).read_text("utf8")
    for label in ("创建回读", "月报", "派发 1 次", "只读反馈", "送达未知", "已受理", "step-evidence.json",
                  "find", "feedback", "send", "同页核验", "未获授权", "同对象回执", "M-7 · 已受理",
                  "行内操作", "发布", "本轮步骤证据"):
        assert label in html, label
