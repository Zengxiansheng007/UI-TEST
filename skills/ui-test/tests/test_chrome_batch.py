"""整批交接的公开入口。仅用离线合成数据。"""
import json
from copy import deepcopy

import pytest

from test_selected_workflow import ROOT, sha, write
import sys

sys.path.insert(0, str(ROOT / "scripts"))
from ui_test_core.suite import selected_suite
from ui_test_core.workflow import workflow


def call(project, request):
    path = project / "workflow-request.json"
    write(path, request)
    return workflow(selected_suite(), path, sha(path))


def manifest(project):
    target = "http://127.0.0.1:19811/history"
    packets, cases = [], []
    for name in ["A", "B"]:
        packet = json.loads((ROOT / "assets/fixtures/packet_valid.json").read_bytes())
        packet.update(packet_id="P-" + name, next_action="explore", case={"case_id": name})
        packet["run"]["run_id"] = "batch"
        packet["steps"] = [dict(step_id="query", action="assert", intent="查看历史",
                                postcondition="记录可见", required=True, risk_level="r0-read-only")]
        meta = dict(attempt_ref="try1", case_version="v2", target_url=target, approval_ref="local-one",
                    depends_on=[], session_guard=dict(selector="#signed", text="合成访客"))
        packets.append(dict(packet=packet, **meta))
        cases.append(dict(**deepcopy(meta), packet_id=packet["packet_id"], case_id=name, branch_id="main",
                          steps=[dict(step_id="query", action="read", intent="查看历史",
                                      expected_result="记录可见", risk_level="r0-read-only",
                                      target=dict(strategy="snapshot", selector="h1", role="heading", name="历史"),
                                      verify={"visible": {"selector": "#history", "text": "记录可见"}})]))
    plan = dict(run_id="batch", approval_ref="local-one", cases=cases)

    def start():
        write(project / "packets.json", packets)
        write(project / "batch.json", plan)
        files = {key: sha(project / key) for key in ("packets.json", "batch.json")}
        request = dict(suite=str(ROOT), project=str(project), scope=dict(approval_ref="local-one", writes=0),
                       plan=dict(kind="packets", file="packets.json"),
                       explore=dict(run_id="batch", executor="chrome", steps="batch.json", files=files))
        return call(project, request)

    return plan, packets, start


def test_handoff_preserves_ordered_packets_and_reserves_once(tmp_path):
    plan, packets, start = manifest(tmp_path)
    first = start()
    assert first["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED", first
    handoff = first["exploration_handoff"]
    assert json.loads(open(handoff["packet"], "rb").read()) == packets
    assert json.loads(open(handoff["plan"], "rb").read()) == plan
    assert handoff["batch_entry"].endswith("chrome_batch.cjs")
    assert "E_WORKFLOW_EXPLORATION_EXIT_UNCONFIRMED" in start()["reason"]

@pytest.mark.parametrize("change", ["order", "attempt", "version", "login", "action", "approval", "future", "write"])
def test_invalid_later_case_does_not_reserve_even_the_first(tmp_path, change):
    plan, packets, start = manifest(tmp_path)
    case = plan["cases"][1]
    if change == "order":
        packets.reverse()
    if change == "attempt":
        case["attempt_ref"] = "new"
    if change == "version":
        case["case_version"] = "v3"
    if change == "login":
        case["session_guard"]["text"] = "other"
    if change == "action":
        case["steps"][0]["action"] = "click"
    if change == "approval":
        case["approval_ref"] = "extra"
    if change == "future":
        case["depends_on"] = packets[1]["depends_on"] = ["P-B"]
    if change == "write":
        packets[1]["packet"]["steps"][0]["action"] = "submit"
    assert start()["reason"].startswith("E_WORKFLOW_")
    assert not list(tmp_path.rglob("chrome-plan.json"))
    assert not list(tmp_path.rglob("explore-claim.json"))


def test_another_run_cannot_extend_a_reserved_approval(tmp_path):
    plan, packets, start = manifest(tmp_path)
    assert "exploration_handoff" in start()
    plan["run_id"] = "split"
    for p in packets:
        p["packet"]["run"]["run_id"] = "split"
    write(tmp_path / "packets.json", packets)
    write(tmp_path / "batch.json", plan)
    files = {key: sha(tmp_path / key) for key in ("packets.json", "batch.json")}
    request = dict(suite=str(ROOT), project=str(tmp_path), scope=dict(approval_ref="local-one", writes=0),
                   plan=dict(kind="packets", file="packets.json"),
                   explore=dict(run_id="split", executor="chrome", steps="batch.json", files=files))
    result = call(tmp_path, request)
    assert "E_WORKFLOW_PREVIOUS_ATTEMPT" in result["reason"]
    assert len(list(tmp_path.rglob("chrome-plan.json"))) == 1
