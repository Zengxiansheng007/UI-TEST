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
        request = dict(suite=str(ROOT), project=str(project), scope=dict(approval_ref=plan["approval_ref"], writes=0),
                       plan=dict(kind="packets", file="packets.json"),
                       explore=dict(run_id=plan["run_id"], executor="chrome", steps="batch.json", files=files))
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


def test_batch_original_hint_rejects_before_claiming_approval_or_run(tmp_path):
    plan, _, start = manifest(tmp_path)
    original = dict(step_id="query", result_checks=[dict(id="row", expected="B")])
    plan["original_case"] = dict(steps=[dict(original, result_checks=[
        dict(id="row", expected="B", read_hint="First row")])])
    assert "read_hint" in start()["reason"]
    assert not (tmp_path / "运行").exists()
    assert not list(tmp_path.rglob("explore-claim.json"))
    plan["original_case"] = dict(steps=[original])
    assert start()["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED"


def request_batch(root, entry, run, approval):
    if entry == "standard":
        plan, packets, start = manifest(root)
        plan.update(run_id=run, approval_ref=approval)
        for row, item in zip(plan["cases"], packets):
            row["approval_ref"] = item["approval_ref"] = approval
            item["packet"]["run"]["run_id"] = run
        return start()

    import runpy
    fixture = runpy.run_path(str(ROOT / "tests/test_interactive.py"))
    plan, packets, scope = fixture["example"](root)
    plan.update(run_id=run, approval_ref=approval)
    scope["approval_ref"] = approval
    for packet in packets:
        packet["run"]["run_id"] = run
    return fixture["execute"](root, (plan, packets, scope))


@pytest.mark.parametrize("entry", ["standard", "interactive"])
@pytest.mark.parametrize("stage", ["playwright", "midscene"])
def test_other_stage_run_collision_preserves_unspent_approval(tmp_path, entry, stage):
    from ui_test_core.artifact_layout import ProjectLayout

    prior = ProjectLayout(tmp_path).reserve_run(stage, "prior", exclusive=True)
    refused = request_batch(tmp_path, entry, "prior", "new")
    assert refused["reason"] == "E_CATALOG_STAGE_ID_COLLISION" and "exploration_handoff" not in refused
    assert prior.is_dir() and not list((tmp_path / "临时").rglob("*.json"))
    assert "exploration_handoff" in request_batch(tmp_path, entry, "fresh", "new")
    assert "exploration_handoff" not in request_batch(tmp_path, entry, "third", "new")
    assert len(list(tmp_path.glob("运行/*/chrome-plan.json"))) == 1


@pytest.mark.parametrize("first", ["standard", "interactive"])
@pytest.mark.parametrize("second", ["standard", "interactive"])
@pytest.mark.parametrize("sealed", [False, True])
def test_lost_temporary_approval_does_not_renew_a_batch(tmp_path, first, second, sealed):
    import runpy

    run, ref = ("batch", "local-one") if first == "standard" else ("unit-run", "isolated")
    if not sealed:
        assert "exploration_handoff" in request_batch(tmp_path, first, run, ref)
    else:
        if first == "standard":
            reopen, _, _ = completed_standard(tmp_path)
        else:
            fixture = runpy.run_path(str(ROOT / "tests/test_interactive_publish.py"))
            items, _ = fixture["sample"](tmp_path)

            def reopen():
                return fixture["execute"](tmp_path, items)

        original = reopen()["deliveries"]["explore"]

    trace = tmp_path / "临时" / "workflow"
    marker, = trace.glob("*.json")
    held = marker.rename(tmp_path / "held.json")

    def snapshot():
        return {p: sha(p) for base in (trace, tmp_path / "运行") for p in base.rglob("*") if p.is_file()}

    before = snapshot()
    if sealed:
        missing = reopen()
        assert "exploration_handoff" not in missing and "explore" not in missing["deliveries"]
        assert snapshot() == before
    for retry in (run, "fresh"):
        refused = request_batch(tmp_path, second, retry, ref)
        assert "exploration_handoff" not in refused and "E_WORKFLOW_PREVIOUS_ATTEMPT" in refused["reason"]
        assert snapshot() == before
    assert "exploration_handoff" in request_batch(tmp_path, second, "fresh", "independent")
    held.rename(marker)
    if sealed:
        recovered = reopen()
        assert "exploration_handoff" not in recovered and recovered["deliveries"]["explore"] == original
    else:
        assert "exploration_handoff" not in request_batch(tmp_path, first, run, ref)


def test_batch_lookup_ignores_unrelated_files_and_standard_single_case(tmp_path):
    plan, entries, _ = manifest(tmp_path)
    single = dict(plan["cases"][0], run_id="single")
    packet = entries[0]["packet"]
    packet["run"]["run_id"] = single["run_id"]
    write(tmp_path / "single.json", single)
    write(tmp_path / "packet.json", packet)
    files = {name: sha(tmp_path / name) for name in ("single.json", "packet.json")}
    request = dict(suite=str(ROOT), project=str(tmp_path), scope=dict(approval_ref=plan["approval_ref"], writes=0),
                   plan=dict(kind="packet", file="packet.json"),
                   explore=dict(run_id="single", executor="chrome", steps="single.json", files=files))
    assert "exploration_handoff" in call(tmp_path, request)
    for folder in ("p0123456789abcdef", "x-other", "x0123456789abcdef/nested"):
        other = tmp_path / "运行" / folder
        other.mkdir(parents=True)
        (other / ".chrome-plan-approval.json").write_bytes(b"unrelated")
    assert "exploration_handoff" in request_batch(tmp_path, "standard", "fresh", plan["approval_ref"])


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


@pytest.mark.parametrize("hinted", [True, False])
def test_batch_run_conflict_does_not_spend_the_next_approval(tmp_path, hinted):
    plan, packets, start = manifest(tmp_path)
    assert "exploration_handoff" in start()
    previous = set((tmp_path / "临时").rglob("*.json"))
    plan["approval_ref"] = "next"
    for row, entry in zip(plan["cases"], packets):
        row["approval_ref"] = entry["approval_ref"] = "next"
    if hinted:
        plan["original_case"] = dict(steps=[dict(step_id="query", result_checks=[dict(read_hint="row")])])
    assert "exploration_handoff" not in start()
    assert set((tmp_path / "临时").rglob("*.json")) == previous
    plan.pop("original_case", None)
    plan["run_id"] = "fresh"
    for entry in packets:
        entry["packet"]["run"]["run_id"] = "fresh"
    assert start()["reason"] == "E_WORKFLOW_CHROME_HANDOFF_REQUIRED"


@pytest.mark.parametrize("first", ["standard", "interactive"])
def test_switching_batch_entry_does_not_extend_the_same_approval(tmp_path, first):
    import runpy

    _, _, standard = manifest(tmp_path)
    fixture = runpy.run_path(str(ROOT / "tests/test_interactive.py"))
    items = fixture["example"](tmp_path)
    items[0]["approval_ref"] = items[2]["approval_ref"] = "local-one"

    def interactive():
        return fixture["execute"](tmp_path, items)

    reserve, switch = (standard, interactive) if first == "standard" else (interactive, standard)
    assert "exploration_handoff" in reserve()
    previous = set((tmp_path / "临时").rglob("*.json"))
    refused = switch()
    assert "exploration_handoff" not in refused and "E_WORKFLOW_PREVIOUS_ATTEMPT" in refused["reason"]
    assert set((tmp_path / "临时").rglob("*.json")) == previous
    assert len(list(tmp_path.rglob("chrome-plan.json"))) == 1


@pytest.mark.parametrize("pending", [True, False])
def test_end_of_batch_routes_only_open_groups_without_overriding_unknown_writes(tmp_path, pending):
    from pathlib import Path
    _, _, start = manifest(tmp_path)
    handoff = start()["exploration_handoff"]
    cases = []
    for name in ["A", "B"]:
        unknown = name == "B"
        findings = []
        if pending and not unknown:
            findings.append(dict(status="pending", occurrence_id="signal", source="panel",
                                 impact="red message", recommendation="review"))
        state = "interrupted" if unknown else "complete"
        step = dict(step_id="query", action="查看历史", status="unknown" if unknown else "passed",
                    action_tool="take_snapshot", findings=findings,
                    write_state="write_outcome_unknown" if unknown else "not_required")
        cases.append(dict(run_id="batch", case_id=name, branch_id="main", attempt_ref="try1",
                          browser_binding=dict(pageId=1, targetId="sample"), status="blocked" if unknown else "observed",
                          dispatch_count=1, steps=[step], attempt_progress=state, progress=state, final_passed=False))
    suite = selected_suite()
    batch = dict(stage="explore-chrome", run_id="batch", cases=cases, plan_sha256=handoff["plan_sha256"])
    result = suite.load_package("execution-report").deliver_observations(suite, batch, Path(handoff["output"]))
    completed = start()
    assert completed["reason"] == "E_WORKFLOW_WRITE_OR_RESULT_UNKNOWN"
    delivery = completed["deliveries"]["explore"]
    assert delivery["summary"]["pending_groups"] == int(pending)
    if pending:
        assert delivery["review_handoff"] == dict(skill="review", report=result["report_html"], revision=0)
    else:
        assert "review_handoff" not in delivery


def completed_standard(tmp_path):
    from hashlib import sha256
    from pathlib import Path

    plan, _, start = manifest(tmp_path)
    for case in plan["cases"]:
        step = dict(step_id="query", operation="read", action="查看历史", expected_result="记录可见",
                    result_checks=[dict(id="page_result", expected="记录可见")])
        case["original_case"] = dict(case_id=case["case_id"], version="1.3", source="cases.md", steps=[step])
    handoff = start()["exploration_handoff"]
    folder = Path(handoff["output"])
    cases = []
    for item in plan["cases"]:
        name = item["case_id"]
        step = dict(step_id="query", operation="read", action="查看历史", status="passed",
                    action_tool="take_snapshot", action_receipt_ref=name, action_actor="chrome-devtools-mcp",
                    verification_actor="playwright", page_result=dict(actual="记录可见", status="passed"),
                    findings=[dict(status="pending", occurrence_id=name, source="panel",
                                   impact="red message", recommendation="review")])
        cases.append(dict(run_id="batch", case_id=name, branch_id="main", attempt_ref="try1",
                          browser_binding=dict(pageId=1, targetId="sample"), status="blocked",
                          dispatch_count=1, steps=[step], attempt_progress="complete", progress="complete",
                          final_passed=False, original_requirements=item["original_case"]))
    suite = selected_suite()
    batch = dict(stage="explore-chrome", run_id="batch", cases=cases, plan_sha256=handoff["plan_sha256"])
    (folder / ".chrome-projection.sha256").write_text(sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest())
    result = suite.load_package("execution-report").deliver_observations(suite, batch, folder)
    return start, result, folder


def test_versioned_review_does_not_block_completed_exploration(tmp_path):
    start, result, folder = completed_standard(tmp_path)
    completed = start()
    delivery = completed["deliveries"]["explore"]
    assert delivery["summary"]["passed"] == 2
    assert delivery["review_handoff"]["report"] == result["report_html"]
    assert completed["reason"] == "E_WORKFLOW_EXPLORATION_ONLY" and completed["status"] == "completed"
    assert not (folder / "anomaly-decisions.json").exists()
