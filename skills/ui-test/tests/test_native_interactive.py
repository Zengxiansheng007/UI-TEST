"""The same native assertion crosses the interactive boundary without a second browser read."""
import pytest
from ui_test_core.interactive_projection import checks
from ui_test_core.interactive_flow import authorized
from test_interactive import example


def plan_data(tmp_path, executor):
    plan, packets, scope = example(tmp_path, executor)
    case = plan["cases"][0]
    originals = []
    for s in case["steps"]:
        s["operation"] = ("aiTap" if executor=="midscene" else "click") if s["actions"] else "read"
        s["result_checks"] = [dict(id="seen", area="Result", target="Qty", expected=0)]
        originals.append(dict(step_id=s["step_id"], action=s["intent"], operation=s["operation"],
                              expected_result=s["expected_result"], result_checks=[s["result_checks"][0].copy()]))
    case["original_case"] = dict(version="1.3", source="approved.md", case_id=case["case_id"], steps=originals)
    return plan, packets, scope


@pytest.mark.parametrize("executor", ["chrome","midscene"])
def test_interactive_native_cannot_drop_bindings(tmp_path, executor):
    plan, packets, scope = plan_data(tmp_path, executor)
    authorized(plan,packets,scope,executor,plan["run_id"])
    plan["cases"][0]["steps"][0]["result_checks"][0]["expected"]=1
    with pytest.raises(ValueError):
        authorized(plan,packets,scope,executor,plan["run_id"])


def issued(actor):
    step = dict(actions=[],checks=["seen"],step_id="S",operation="read",
                result_checks=[dict(id="seen", target="Qty", area="Result", expected=0)])
    check = dict(actor=actor,phase="after",at="2026-12-01T00:00:01.000Z",id="seen",
                 kind="native",label="Qty",expected=0,actual=0,passed=True,private=False)
    result = dict(verification_actor=actor,result_id="seen",expected=0,actual=0,status="passed")
    row = dict(actions=[],write=None,checks=[check],stop=None,step_id="S",
               stage="explore-chrome" if actor=="codex" else "midscene",
               signals=dict(started_at="2026-12-01T00:00:00.000Z",ended_at="2026-12-01T00:00:03.000Z"),
               native_readback=dict(verification_actor=actor, results=[result],action_receipt_ref=None))
    return row,step


@pytest.mark.parametrize("actor",["midscene","codex"])
def test_check_origin_timing_and_result_link(actor):
    row, step = issued(actor)
    assert checks(row,step)[0] is False
    for change in [dict(actual=False),dict(actor="script"),dict(at="2026-11-01T00:00:00.000Z"),
                   dict(id="other"),dict(passed=False),dict(expected=1)]:
        sample, step = issued(actor)
        sample["checks"][0].update(change)
        with pytest.raises(ValueError):
            checks(sample,step)
    row["native_readback"]["results"][0]["actual"] = 1
    with pytest.raises(ValueError):
        checks(row,step)


@pytest.mark.parametrize("actor", ["midscene", "codex"])
@pytest.mark.parametrize("strict", [False, True])
def test_native_generic_feedback_is_replayable_without_styling(actor, strict):
    """Controlled receipt. One new notice matches the checked value, the other is a short lived error."""
    from pathlib import Path
    import json
    import subprocess
    from ui_test_core.interactive_projection import verify_feedback

    path = Path(__file__).resolve().parents[1] / "scripts/interactive_monitor.cjs"
    wrapper = """
const {feedbackFindings,reviewSuccess}=require(process.argv[1]);
const rows=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
for(const row of rows) {
  row.findings=feedbackFindings(row.signals.feedback[0],row.monitoring.required);
  reviewSuccess(row);
}
process.stdout.write(JSON.stringify(rows));
"""
    rows, expected = [], []
    errors = ("保存失败：无权限", "无权限，附件上传失败", "网络无法连接，提交失败",
              "操作没有权限，保存失败", "权限不足，保存失败，请重试", "无法连接导致同步失败",
              "未发现错误，但后续校验失败", "没有权限导致上传失败", "保存失败。预览未发现错误")
    unclear = ("无错误", "无任何异常", "无网络错误", "无任何系统错误", "没有发生请求错误",
               "未发现任何错误", "并非保存失败", "没有发生错误",
               "从未出错", "未失败", "不存在错误", "未检测到异常", "错误已解决", "保存没有失败",
               "不是错误", "未发现保存失败", "没有异常，未发现错误", "No error", "Not failed")
    for fault in ("normal", "neutral", "negated", "old", "foreign", "wrong-doc", "iframe", "duplicate",
                  "unverified", "pre-action", "historical", "success-only", *errors, *unclear):
        row, step = issued(actor)
        row.update(step_id="S", object_ref="case-B", monitoring=dict(required=strict, feedback=dict(status="detected")))
        row["native_readback"].update(action_receipt_ref="act", notice_document=dict(frame_index=0, timeOrigin=42))
        row["actions"] = [dict(id="act", dispatched=True,
                               evidence=dict(ended_at="2026-12-01T00:00:00.100Z", receipt=dict(ref="act")))]
        success, error = "资料提交成功", "附件上传失败"
        if fault in errors or fault in unclear:
            error = fault
        if fault == "neutral":
            success, error = "正在同步", "请检查消息"
        if fault == "negated":
            error = "未发现错误"
        row["checks"][0].update(actual=success, expected=success)
        row["native_readback"]["results"][0].update(actual=success, expected=success)
        frame = dict(frame=None, document=dict(timeOrigin=42), coverage=dict(started_ms=1, ended_ms=900),
                     channels=[dict(kind="notification", severity="unknown"), dict(kind="message", severity="unknown")],
                     baseline=[], actions=[dict(at_ms=1), dict(at_ms=4)],
                     events=[dict(node=1, channel=1, visible=True, text=error, at_ms=8, change="added"),
                             dict(node=2, channel=0, visible=True, text=success, at_ms=8, change="added"),
                             dict(node=1, channel=1, visible=False, text="", at_ms=308, change="removed")])
        row["signals"]["feedback"] = [frame]
        if fault == "old":
            frame["baseline"] = frame["events"][:2]
        if fault == "foreign":
            for event in frame["events"]:
                event.update(receipt_origin="other")
        if fault == "wrong-doc":
            frame["document"]["timeOrigin"] = 40
        if fault == "iframe":
            frame["frame"] = dict(title="embedded")
        if fault == "duplicate":
            frame["events"].insert(2, dict(frame["events"][1], node=3))
        if fault == "unverified":
            row["checks"][0]["passed"] = False
        if fault == "pre-action":
            frame["actions"][1]["at_ms"] = 9
        if fault == "historical":
            del row["native_readback"]["notice_document"]
        if fault == "success-only":
            frame["events"] = [frame["events"][1]]
        rows.append(row)
        statuses = ["pending", "pending"]
        if fault in ("normal", "negated", *errors, *unclear):
            statuses[1] = "note"
        if fault in ("normal", "duplicate", "unverified", *errors) and strict:
            statuses[0] = "failed"
        if fault == "duplicate":
            statuses.append("pending")
        if fault == "success-only":
            statuses = ["note"]
        expected.append((fault, statuses))
    encoded = subprocess.check_output(["node", "-e", wrapper, str(path)], input=json.dumps(rows).encode(), timeout=30)
    for row, (fault, statuses) in zip(json.loads(encoded), expected, strict=True):
        assert [f["status"] for f in row["findings"]] == statuses, fault
        assert verify_feedback(row, strict, None, None) == (fault == "success-only")
        if fault == "normal":
            row["findings"][1]["status"] = "pending"
            with pytest.raises(ValueError, match="FEEDBACK"):
                verify_feedback(row, strict, None, None)


def test_failed_write_risk_links_exact_resource_only():
    import json
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_projection import monitor

    at = "2026-12-01T00:00:01.000Z"
    invoked = 1796083201000
    rows = []
    for fault in ("linked", "other", "duplicate", "missing", "ambiguous", "unbound", "before"):
        request = dict(index=1, write="send", transport="failed", method="POST", http_status=None,
                       started_at=at, ended_at=at, matches=["id"])
        if fault == "unbound":
            request.pop("matches")
        if fault == "before":
            request["started_at"] = "2026-12-01T00:00:00.000Z"
        if fault == "ambiguous":
            request["receipt_state"] = "ambiguous"
        signals = [dict(channels=["failed"], resource_request_index=1),
                   dict(channels=["error"], resource_request_index=1),
                   dict(channels=["error"]), dict(channels=["pageerror"])]
        if fault == "other":
            signals[1]["resource_request_index"] = 2
        if fault == "duplicate":
            signals.append(dict(signals[0]))
        if fault == "missing":
            del signals[0]["resource_request_index"]
        start = "2026-12-01T00:00:00.000Z"
        row = dict(step_id="write", started_at=start, ended_at=at, object_ref="B", stop="E_INTERACTIVE_WRITE_UNKNOWN", checks=[],
                   actions=[dict(id="submit", kind="click", disposition="dispatched", dispatched=True,
                                 write="send", evidence=dict(receipt=dict(ref="sent")))],
                   write=dict(outcome="unknown", id="send", action_id="submit", subject="B", traffic=[request]),
                   monitoring=dict(source="standard", kind="action", required=False, verdict="note",
                                   feedback=dict(events=None, status="missing", reason="closed"),
                                   technical=dict(status="detected", events=len(signals)+1, reason="")),
                   signals=dict(started_at=start, ended_at=at, termination="cancelled", traffic=[request], feedback=[],
                                technical=dict(signals=signals, coverage=dict(script="page", network="status-only"))),
                   findings=[dict(source="技术异常", occurrence_id=str(i), status="pending", impact="signal",
                                  recommendation="review") for i in range(3)] +
                            [dict(source="自然流量", occurrence_id="N", status="pending", impact="failure",
                                  request_index=1, recommendation="review")])
        rows.append(row)
    path = Path(__file__).resolve().parents[1] / "scripts/interactive_monitor.cjs"
    script = """
const rows=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
for(const row of rows) require(process.argv[1]).reviewSuccess(row,Number(process.argv[2]));
process.stdout.write(JSON.stringify(rows));
"""
    encoded = subprocess.check_output(["node", "-e", script, str(path), str(invoked)], input=json.dumps(rows).encode())
    for index, row in enumerate(json.loads(encoded)):
        expected = ["note" if index == 0 else "pending", "pending", "pending", "note" if index < 4 else "pending"]
        assert [f["status"] for f in row["findings"]] == expected
        monitor(row, None, dict(actions=["click"]), invoked)
        if index == 0:
            row["signals"]["technical"]["signals"][1].pop("resource_request_index")
            with pytest.raises(ValueError, match="FINDING"):
                monitor(row, None, dict(actions=["click"]), invoked)


@pytest.mark.parametrize("actor", ["midscene", "codex"])
def test_technical_mismatch_remains_separate(actor):
    row, step = issued(actor)
    step["checks"].append("field")
    step["result_checks"].append(dict(step["result_checks"][0], id="field", kind="technical"))
    row["checks"].append(dict(row["checks"][0], id="field", actual=7, passed=False))
    results = row["native_readback"]["results"]
    results.append(dict(results[0], result_id="field", actual=7, status="mismatch"))
    assert checks(row, step)[0] is False
    step["result_checks"][-1]["kind"] = "business"
    assert checks(row, step)[0] is True
