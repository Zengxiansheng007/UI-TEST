"""The same native assertion crosses the interactive boundary without a second browser read."""
import pytest
from ui_test_core.interactive_projection import checks
from ui_test_core.interactive_flow import authorized
from test_interactive import example


def test_immediate_result_replay_checks_both_native_tasks_and_the_source_action(tmp_path):
    import hashlib
    import json
    from copy import deepcopy
    from ui_test_core.native_results import verify_native

    case = dict(case_id="C", branch_id="b", attempt_ref="try-1", run_id="run")
    spec = dict(id="result", area="list", target="notice", expected="Removed",
                wait="receipt", source="midscene-receipt")
    frame = dict(observed_at="2026-12-01T00:00:01.000Z", image_sha256="1"*64)
    query = dict(tool="aiQuery", result_id="result", receipt_frame=frame, request_id="q",
                 execution_ref="q1", task_ref="q2", started_at="2026-12-01T00:00:02.000Z",
                 ended_at="2026-12-01T00:00:03.000Z")
    assertion = dict(tool="aiAssert", result_id="result", receipt_frame=dict(frame), request_id="a",
                     execution_ref="a1", task_ref="a2", started_at="2026-12-01T00:00:04.000Z",
                     ended_at="2026-12-01T00:00:05.000Z", passed=True)
    fact = dict(step_id="C3", case_id="C", branch_id="b", attempt_id="try-1", run_id="run",
                id="result", area="list", label="notice", ready=True, controls=1, object_id="A",
                verification_actor="midscene", action_receipt_ref="write-A", strategy="explore",
                value="Removed", query=query, assertion=assertion)
    original = tmp_path / "fact.json"

    def verify(f, receipt="write-A", trace=None, action=None):
        raw = json.dumps([f]).encode()
        original.write_bytes(raw)
        evidence = dict(pointer="/0/value", file=original.name, sha256=hashlib.sha256(raw).hexdigest())
        row = dict(status="passed", verification_actor="midscene", assertion=f["assertion"], actual="Removed",
                   expected="Removed", ownership="label", result_id="result", evidence=evidence,
                   source="midscene-receipt", wait="receipt")
        step = dict(step_id="C3", object_id="A", action_receipt_ref=receipt, verification_actor="midscene",
                    native_trace=trace if trace is not None else [f["query"], f["assertion"]])
        if action:
            step["subactions"] = [action]
        verify_native("midscene", case, step, {}, spec, row, tmp_path)

    action = dict(dispatched=True, action_receipt_ref="write-A",
                  evidence=dict(started_at="2026-12-01T00:00:00.000Z", ended_at="2026-12-01T00:00:00.900Z",
                                receipt=dict(ref="write-A", execution=dict(start_ms=1796083200800))))
    with pytest.raises(ValueError, match="native receipt frame"):
        verify(fact)
    for change in (dict(receipt_frame=None), dict(receipt_frame=dict(frame, image_sha256="0"*64)),
                   dict(request_id="a"), dict(started_at="2026-12-01T00:00:00.500Z"), dict(result_id="old")):
        damaged = deepcopy(fact)
        damaged["query"].update(change)
        with pytest.raises(ValueError):
            verify(damaged, action=action)
    with pytest.raises(ValueError):
        verify(fact, receipt="write-B", action=action)
    with pytest.raises(ValueError):
        verify(fact, trace=[query], action=action)
    verify(fact, action=action)
    for old in ("00.700", "00.800", "00.899"):
        damaged = deepcopy(fact)
        for task in ("query", "assertion"):
            damaged[task]["receipt_frame"]["observed_at"] = f"2026-12-01T00:00:{old}Z"
        with pytest.raises(ValueError, match="native receipt frame"):
            verify(damaged, action=action)


def receipt_trace(at):
    frame = dict(observed_at=at, image_sha256="1"*64)
    return [dict(tool=tool, result_id="seen", receipt_frame=dict(frame),
                 started_at="2026-12-01T00:00:13.000Z", ended_at="2026-12-01T00:00:13.000Z")
            for tool in ("aiQuery", "aiAssert")]


@pytest.mark.parametrize("at,valid", [
    ("00.100", False), ("00.500", False), ("00.699", False), ("00.700", True),
    ("12.500", True), ("12.501", False), ("13.001", False)])
def test_interactive_frame_uses_real_action_space_and_capture_window(at, valid):
    row, step = sampled_write(at)
    if valid:
        assert checks(row, step)[0] is False
    else:
        with pytest.raises(ValueError, match="NATIVE_RECEIPT"):
            checks(row, step)


def sampled_write(at="01.000"):
    row, step = issued("midscene")
    step["result_checks"][0].update(source="midscene-receipt", wait="receipt", expected="Saved")
    proof = dict(started_at="2026-12-01T00:00:00.000Z", ended_at="2026-12-01T00:00:00.700Z",
                 receipt=dict(ref="write-A", execution=dict(start_ms=1796083200500)))
    row["actions"] = [dict(dispatched=True, write="save", evidence=proof)]
    trace = receipt_trace(f"2026-12-01T00:00:{at}Z")
    row["native_readback"].update(action_receipt_ref="write-A", native_trace=trace)
    row["native_readback"]["results"][0].update(assertion=trace[1], expected="Saved", actual="Saved")
    row["checks"][0].update(at="2026-12-01T00:00:14.000Z", expected="Saved", actual="Saved")
    row["signals"].update(ended_at="2026-12-01T00:00:15.000Z", feedback=[])
    return row, step


def test_sampled_deletion_requires_one_distinct_signal_even_if_only_one_clock_matches():
    from ui_test_core.interactive_projection import current_deletion_notice

    event = dict(visible=True, text="删除成功", at_ms=16, wall_ms=1796083200900, channel=0, node=1,
                 receipt_origin="action", in_dialog=False)
    frame = dict(frame=None, binding={"doc": "A"}, document={"timeOrigin": 111},
                 step_id="C3", channels=[{"kind": "message"}], actions=[{"at_ms": 10}], events=[event])
    source = dict(step_id="C3", object_ref="A", object_id="A", signals={"feedback": [frame]},
                  native_trace=receipt_trace("2026-12-01T00:00:01.000Z"))
    pending = dict(source=source, feedback_document=dict(frame_index=0, timeOrigin=111))
    deletion = dict(message="删除成功", submit_ms=1796083200500, notice_ms=1796083200900)
    assert current_deletion_notice(pending, deletion, frame["binding"]) == (True, (0, 0))
    frame["events"].append(dict(event, wall_ms=1796083200950, at_ms=20, node=2))
    assert current_deletion_notice(pending, deletion, frame["binding"]) == (False, None)
    frame["events"].clear()
    assert current_deletion_notice(pending, deletion, frame["binding"]) == (True, None)


@pytest.mark.parametrize("fault,valid", [
    ("earlier", True), ("equal", True), ("later", False), ("other-clock", False),
    ("hidden", False), ("replaced", False), ("same-ms", False), ("after", True),
    ("no-signal", True), ("duplicate", False), ("old-only", False), ("old-unrelated", False),
    ("reused", False), ("ambiguous", False), ("new-after-hidden", True)])
def test_interactive_receipt_rechecks_visible_signal_at_capture(fault, valid):
    row, step = sampled_write()
    observed = 1796083201000
    event = dict(node=1, visible=True, text="Saved", at_ms=50, wall_ms=observed-10,
                 receipt_origin="action", in_dialog=False, channel=0)
    events = [event]
    row["signals"]["feedback"] = [dict(frame=None, channels=[dict(kind="success")],
                                        actions=[dict(at_ms=5)], events=events)]
    if fault in ("old-only", "old-unrelated", "reused", "ambiguous", "new-after-hidden"):
        row["signals"]["feedback"][0]["baseline"] = [dict(node=1, text="Saved", visible=True)]
        if fault == "old-only":
            events.clear()
        elif fault != "reused":
            event["node"] = 2
            if fault == "old-unrelated":
                event["text"] = "Processing"
            if fault == "new-after-hidden":
                events.insert(0, dict(event, node=1, text="", visible=False, at_ms=6, wall_ms=observed-20))
    if fault == "no-signal":
        events.clear()
    if fault in ("equal", "later", "other-clock"):
        event["wall_ms"] = observed + {"equal": 0, "later": 1, "other-clock": -550}[fault]
    if fault == "duplicate":
        events.append(dict(event, node=2))
    if fault in ("hidden", "replaced", "same-ms", "after"):
        events.append(dict(event, visible=fault == "replaced", text="Other", at_ms=55,
                           wall_ms=observed + {"same-ms": 0, "after": 1}.get(fault, -1)))
    if valid:
        assert checks(row, step)[0] is False
    else:
        with pytest.raises(ValueError, match="NATIVE_RECEIPT"):
            checks(row, step)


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


@pytest.mark.parametrize("executor,idx,wait,valid", [
    ("midscene", 1, "receipt", True),
    ("midscene", 0, "receipt", False),
    ("midscene", 1, "direct", False),
    ("chrome", 1, "receipt", False),
])
def test_validate_immediate_capture_before_any_dispatch(tmp_path, executor, idx, wait, valid):
    plan, packets, scope = plan_data(tmp_path, executor)
    case = plan["cases"][0]
    for owner in (case, case["original_case"]):
        owner["steps"][idx]["result_checks"][0].update(source="midscene-receipt", wait=wait)
    if valid:
        authorized(plan, packets, scope, executor, plan["run_id"])
    else:
        with pytest.raises(ValueError):
            authorized(plan, packets, scope, executor, plan["run_id"])


@pytest.mark.parametrize("effect,notice,valid", [
    ("edit", "删除成功", False), ("edit", "Created", False), ("edit", "编辑成功", True),
    ("create", "修改已成功！", False), ("create", "Removed", False), ("create", "新建成功", True),
    ("delete", "删除成功", True), ("delete", "Edited", False), ("delete", "新增成功", False),
])
def test_misconfigured_success_is_rejected_before_dispatch(tmp_path, effect, notice, valid):
    from ui_test_core.interactive_native import check_plan

    plan, _, _ = plan_data(tmp_path, "midscene")
    case = plan["cases"][0]
    case["steps"][1]["permission"] = dict(effect=effect)
    for owner in (case, case["original_case"]):
        owner["steps"][1]["result_checks"][0].update(source="midscene-receipt", wait="receipt", expected=notice)
    if valid:
        check_plan(case, "midscene")
    else:
        with pytest.raises(ValueError, match="NATIVE_RECEIPT"):
            check_plan(case, "midscene")


@pytest.mark.parametrize("executor", ["chrome","midscene"])
def test_interactive_native_cannot_drop_bindings(tmp_path, executor):
    plan, packets, scope = plan_data(tmp_path, executor)
    authorized(plan,packets,scope,executor,plan["run_id"])
    plan["cases"][0]["steps"][0]["result_checks"][0]["expected"]=1
    with pytest.raises(ValueError):
        authorized(plan,packets,scope,executor,plan["run_id"])


@pytest.mark.parametrize("fault", ["ok", "swapped", "repeated", "unfrozen", "source", "extra", "change"])
def test_write_receipt_then_live_result(tmp_path, fault):
    plan, packets, scope = plan_data(tmp_path, "midscene")
    case = plan["cases"][0]
    step = case["steps"][1]
    checks = [dict(id="notice", area="Page", target="Notice", expected="Saved", wait="receipt", source="midscene-receipt"),
              dict(id="actual", area="List", target="Title", expected="Current", wait="direct")]
    if fault == "swapped":
        checks.reverse()
    if fault == "repeated":
        checks[1].update(wait="receipt", source="midscene-receipt")
    if fault == "unfrozen":
        checks[0]["wait"] = "direct"
    if fault == "source":
        checks[1]["source"] = "midscene-receipt"
    if fault == "extra":
        checks.append(dict(checks[-1], id="extra"))
    if fault == "change":
        checks[1]["require_change"] = True
    step.update(result_checks=checks, checks=[c["id"] for c in checks], required_for_next=["actual"])
    case["original_case"]["steps"][1].update(result_checks=checks)
    if fault == "ok":
        authorized(plan, packets, scope, "midscene", plan["run_id"])
    else:
        with pytest.raises(ValueError):
            authorized(plan, packets, scope, "midscene", plan["run_id"])


def paired_write():
    row, step = sampled_write()
    step["checks"].append("title")
    step["result_checks"].append(dict(id="title", expected="A", wait="direct", area="List", target="Heading"))
    row["checks"].append(dict(row["checks"][0], id="title", label="Heading", expected="A", actual="A"))
    native = row["native_readback"]
    native["object_id"] = row["object_ref"] = "A"
    tasks = native["native_trace"]
    tasks.extend([dict(tool=tool, result_id="title", started_at="2026-12-01T00:00:13.500Z",
                       ended_at="2026-12-01T00:00:13.900Z") for tool in ("aiQuery", "aiAssert")])
    tasks[3]["started_at"] = tasks[2]["ended_at"]
    for index, task in enumerate(tasks):
        task.update(request_id=f"req-{index}", task_ref=f"t-{index}", execution_ref=f"e-{index}")
    native["results"].append(dict(native["results"][0], result_id="title", expected="A", actual="A",
                                  assertion=tasks[3], wait="direct"))
    return row, step


@pytest.mark.parametrize("fault", ["ok", "live-frozen", "mix", "swapped", "reuse", "early", "gap"])
def test_two_result_trace_is_separate_ordered_and_bound(fault):
    row, step = paired_write()
    native = row["native_readback"]
    tasks = native["native_trace"]
    if fault == "live-frozen":
        tasks[-1]["receipt_frame"] = tasks[0]["receipt_frame"]
    if fault == "mix":
        tasks[1]["result_id"] = "title"
    if fault == "swapped":
        tasks[:] = tasks[2:] + tasks[:2]
    if fault == "reuse":
        tasks[-1]["request_id"] = tasks[1]["request_id"]
    if fault == "early":
        tasks[2]["started_at"] = "2026-12-01T00:00:12.000Z"
    if fault == "gap":
        del tasks[:2]
        native["results"][0].update(status="not-run", actual=None, assertion=None)
        row["checks"][0].update(actual=None, passed=False)
    if fault in ("ok", "gap"):
        assert checks(row, step)[0] is False
    else:
        with pytest.raises(ValueError, match="NATIVE_RECEIPT"):
            checks(row, step)



def receipt_cases(effect="edit"):
    for actual in ("本次保存已被拒绝", "保存已回滚", "Rejected", "保存成功，但本次提交已撤销",
                   "Saved, rolled back", "Not Saved", "Saved, but transaction was reverted"):
        yield "Saved", actual, False
    for actual in ("未保存成功", "保存成功后系统已撤回本次写入，数据未写入", "保存成功，但本次提交被驳回，未写入",
                   "保存成功，但本次提交已取消，数据已还原", "保存成功，状态待核实", "自动草稿保存成功", "发布成功"):
        yield "保存成功", actual, False
    for actual in (None, "Saved", "保存成功！"):
        yield "Saved", actual, True
    examples = {
        "common": ("保存成功", "提交成功", "操作成功"),
        "create": ("创建成功", "新建成功", "新增已成功", "Created"),
        "edit": ("修改成功", "编辑成功", "更新已成功", "Updated"),
        "delete": ("删除成功", "删除已成功", "Deleted", "Removed"),
    }
    for actual in sum(examples.values(), ()):
        valid = actual in examples["common"] + examples[effect]
        yield actual, actual, valid
        yield actual, actual + "！", valid
        yield actual, "  " + actual + "!　", valid
        if not valid:
            yield actual, None, False
        yield actual, actual + "，状态未确认", False


def test_pending_notice_replays_the_same_read_only_boundary():
    import json
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_projection import reconcile_readback

    cases, decisions = [], []
    for expected, value, accepted in receipt_cases():
        row, step = paired_write()
        entry = row["actions"][0]
        entry.update(id="tap", disposition="dispatched")
        step.update(actions=[entry], required_for_next=["title"], readonly_steps=["F"], effect_guard=dict(state="open"),
                    permission=dict(effect="edit", object="item", account="user"))
        step["result_checks"][0].update(compare="contains", expected=expected)
        passed = bool(value and expected in value)
        row["checks"][0].update(expected=expected, actual=value, passed=passed)
        start = row["signals"]["started_at"]
        fields = {key: dict(id=key, actual=val, expected=val, phase="before", actor="playwright", kind="text",
                            passed=True, private=False, count=1, at=start, ref=step["permission"].get(key))
                  for key, val in dict(object="A", account="local", state="open").items()}
        row.update(sequence=1, effect_checks=[dict(verified=True, phase="before", step_id="S", action="tap",
                                                  write="save", remaining=["save"], fields=fields, at=start)])
        row["signals"]["traffic"] = [dict(write="save", transport="finished", accepted=True, http_status=200,
                                          started_at="2026-12-01T00:00:00.510Z")]
        details = dict(source="Local", type="Post", published="10", body_sha256="a"*64, query_steps=["F"], form_step="F")
        row["write"] = dict(id="save", action_id="tap", subject="A", outcome="unknown",
                            pending_readback=dict(steps=["F"], title="A", expected=details))
        scope = dict(writes=["save"], write_targets={"save": step["permission"]})
        cases.append([row, step, scope])
        state = dict(writes=1)
        try:
            reconcile_readback(row, step, dict(source_record="source"), scope, state, None)
        except ValueError as error:
            assert "READBACK" in str(error) and "readback" not in state
        assert state["writes"] == 1 and row["write"]["outcome"] == "unknown"
        decisions.append((accepted and (value is None or passed), "readback" in state))
    source = Path(__file__).resolve().parents[1] / "scripts/durable_readback.cjs"
    script = """
const {durableReadback}=require(process.argv[1]);
const samples=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(samples.map(([row,step,scope])=>{
  const gate=durableReadback({serial_batch:true,order:['S','F']},scope,{subject:()=>'A',readbackProof(){}});
  try {
    gate.begin(row,step,{actual:'A',readonly_steps:['F'],expected:row.write.pending_readback.expected},
      row.actions[0],row.signals.traffic);
  } catch(e) {
    if(e.message!=='E_INTERACTIVE_READBACK') throw e;
    return false;
  }
  gate.seal(row,{file:'source',sha256:'1'.repeat(64)});
  gate.before({step_id:'F',actions:[]});
  return true;
})));
"""
    live = json.loads(subprocess.check_output(["node", "-e", script, str(source)], input=json.dumps(cases).encode()))
    for (expected, actual, _), js, (allowed, replay) in zip(receipt_cases(), live, decisions, strict=True):
        assert (js, replay) == (allowed, allowed), (expected, actual)


@pytest.mark.parametrize("compare", ["equal", "contains"])
@pytest.mark.parametrize("single", [False, True])
@pytest.mark.parametrize("effect", ["create", "edit"])
def test_paired_direct_settlement_and_replay_agree_even_with_a_transition(effect, single, compare):
    import json
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_projection import verify_write

    cases, decisions = [], []
    for expected, value, accepted in receipt_cases(effect):
        for transition in (None, "title"):
            row, step = paired_write()
            row["actions"][0].update(id="tap", disposition="dispatched")
            step.update(required_for_next=["title"], permission=dict(effect=effect, object="item"))
            step["result_checks"][0].update(compare=compare, expected=expected)
            passed = bool(value and expected in value) if compare == "contains" else value == expected
            row["checks"][0].update(expected=expected, actual=value, passed=passed)
            traffic = [dict(write="save", transport="finished", accepted=True, http_status=200,
                            started_at="2026-12-01T00:00:00.510Z", ended_at="2026-12-01T00:00:00.600Z")]
            row["signals"]["traffic"] = traffic
            identity = dict(id="save", action_id="tap", subject="A")
            proof = dict(identity, outcome="accepted", actual="reported", traffic=traffic)
            if transition:
                proof["transition"] = transition
            row.update(run_id="run", write=proof, ended_at="2026-12-01T00:00:16.000Z")
            records = {"interactive-write-01.json": dict(identity, run_id="run", at="2026-12-01T00:00:00.000Z"),
                       "interactive-result-01.json": dict(identity, run_id="run", at=row["ended_at"], outcome="accepted")}
            state = dict(writes=0, subjects={} if effect == "create" else {"item": "A"})
            scope = dict(writes=["save"], write_targets={"save": step["permission"]})
            if single:
                step["result_checks"].pop()
                step["checks"].pop()
                row["checks"].pop()
                step["required_for_next"] = ["seen"]
                if transition:
                    proof["transition"] = "seen"
            cases.append([traffic, row["checks"], proof, step])
            try:
                verify_write(row, step, state, scope, records.__getitem__, 1796083200500)
            except ValueError as error:
                assert "RESULT" in str(error)
                replay = False
            else:
                replay = True
            decisions.append((accepted and (not single or passed), replay))
    source = Path(__file__).resolve().parents[1] / "scripts/interactive.cjs"
    script = """
const {settleWrite}=require(process.argv[1]);
const samples=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const {compareResult}=require(require('node:path').join(require('node:path').dirname(process.argv[1]),'observer/result_comparison.cjs'));
process.stdout.write(JSON.stringify(samples.map(args=>{
  const [notice]=args[1];
  if (notice.actual!==null && notice.passed!==compareResult(notice.actual,notice.expected,args[3].result_checks[0].compare))
    throw Error('assertion mismatch');
  return settleWrite(...args)==='accepted';
})));
"""
    live = json.loads(subprocess.check_output(["node", "-e", script, str(source)], input=json.dumps(cases).encode()))
    assert [(a, r) for a, (_, r) in zip(live, decisions, strict=True)] == [(v, v) for v, _ in decisions]


def test_dual_native_clock_requires_both_results_and_real_first_return():
    from ui_test_core.interactive_projection import first_return

    row, step = paired_write()
    submit = 1796083200500
    row.update(first_return_ms=submit+200, monitoring={}, findings=[], stop=None,
               effect_checks=[dict(phase="after", verified=True, at="2026-12-01T00:00:15.000Z",
                                   fields=dict(identity=dict(actual="10:21")))])
    expected = dict(submit_ms=submit, return_ms=submit+200, identity="10:21")
    assert first_return(row, submit, step) == expected
    assert first_return(dict(row, first_return_ms=submit-2), submit, step) is None
    assert first_return(dict(row, stop="stopped"), submit, step) is None
    assert first_return(dict(row, findings=[dict(status="failed")]), submit, step) is None
    for index in (0, 1):
        row["checks"][index]["passed"] = False
        assert first_return(row, submit, step) is None
        row["checks"][index]["passed"] = True
    del row["native_readback"]["native_trace"][0]["receipt_frame"]
    assert first_return(row, submit, step) is None


def window_interruption(row, step, mode, event):
    """Use the collector's serialized prefix in the replay fixture on the same synthetic clock."""
    import json
    from pathlib import Path
    import subprocess

    script = """
const {join}=require('node:path');
const {EventEmitter}=require('node:events');
const {mock}=require('node:test');
const base=process.argv[1];
const {beginWindow,observeTraffic}=require(join(base,'interactive_monitor.cjs'));
const {pairedRead,readNative}=require(join(base,'interactive_native.cjs'));
const [row,step,mode,event]=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
(async()=>{
  mock.timers.enable({apis:['Date'],now:Date.parse(row.ended_at)});
  const page=Object.assign(new EventEmitter(),{frames:()=>[],isClosed:()=>false});
  const traffic=observeTraffic(page);
  const h={observer:join(base,'../../explore-chrome/scripts'),required_steps:{}};
  const window=await beginWindow(h,page,{},step,{},traffic);
  const interrupt=()=>{
    page.emit(event,{type:()=>'alert'});
    return new Promise(()=>{});
  };
  const missing=mode.startsWith('missing');
  let guards=0;
  const pair=pairedRead(step,()=>{},async()=>{
    guards++;
    if(guards===({before:2,'missing-before':2,'missing-complete':3})[mode])await interrupt();
  });
  const {results,native_trace}=row.native_readback;
  delete row.native_readback;
  row.checks=row.checks.filter(c=>c.phase==='before');
  const actor={async captureReceipt(){},async verify(spec){
    const id=spec.result_checks[0].id;
    if(mode===id || mode==='missing-title' && id==='title') return interrupt();
    return {verification_actor:'midscene',object_id:'A',results:results.filter(r=>r.result_id===id),
      native_trace:native_trace.filter(t=>t.result_id===id)};
  }};
  const input={pair,signal:window.signal,actor,row,step,subject:()=>'A',checkPermission(){}};
  if(!missing)await pair.capture(input);
  await require('node:assert/strict').rejects(window.guard(()=>readNative(input)),/E_INTERACTIVE_PAGE_BLOCKED/);
  await window.finish(true,null,row.actions,false);
  traffic.stop();
  process.stdout.write(JSON.stringify(row));
})();
"""
    return json.loads(subprocess.check_output(["node", "-e", script, str(Path(__file__).resolve().parents[1] / "scripts")],
                                              input=json.dumps([row, step, mode, event]).encode()))


@pytest.mark.parametrize("stop,both,mode,event", [
    ("E_CONSENT_REVOKED", False, None, None), ("E_INTERACTIVE_RECEIPT_DOCUMENT", False, None, None),
    ("E_MIDSCENE_AUTHORITY", False, None, None), ("E_INTERACTIVE_RECEIPT_DOCUMENT", True, None, None),
    *(("E_INTERACTIVE_PAGE_BLOCKED", False, mode, event) for event in ("close", "dialog")
      for mode in ("before", "seen", "title", "missing-before", "missing-title", "missing-complete"))])
def test_interrupted_receipt_projects_one_unknown_write_and_reopens_originals(tmp_path, stop, both, mode, event):
    """Local originals, action, ledger and projection. No page, model or new write."""
    from ui_test_core.case_results import validate_results
    import hashlib
    import json
    from ui_test_core.interactive_projection import project
    from ui_test_core.native_results import verify_native

    row, step = paired_write()
    case = dict(case_id="C", branch_id="b", attempt_ref="try", run_id="run", case_version="v1",
                original_case=dict(version="1.3", steps=[]))
    action = dict(kind="click", intent="Save", id="tap", write="save")
    step.update(intent="Save", expected_result="Saved", actions=[action], before_checks=["ready"],
                required_for_next=["title"])
    start, end = row["signals"]["started_at"], row["signals"]["ended_at"]
    row.update(started_at=start, ended_at=end, stop=stop, sequence=1, actual_result="Interrupted", findings=[],
               monitoring=dict(source="standard", kind="action", required=False, verdict="note",
                               feedback=dict(events=None, status="missing", reason="stopped"),
                               technical=dict(events=0, status="clear", reason="passive")))
    row.update({key: case[key] for key in ("run_id", "case_id", "branch_id", "attempt_ref")})
    row["signals"].update(termination="cancelled", traffic=[], technical=dict(
        signals=[], coverage=dict(script="page", network="status-only")))
    row["checks"].insert(0, dict(actor="playwright", kind="text", phase="before", label="Ready", id="ready",
                                  private=False, actual="A", expected="A", passed=True, at=start))
    # The pre-submit image gap is independent of the saved native observation.
    image = {key: row[key] for key in ("run_id", "case_id", "branch_id", "attempt_ref", "stage", "step_id")}
    row["images"] = [dict(image, full_page=True, point="pre_submit", object_ref="A", requested_at=start,
                          captured_at=start, document_time_origin=1, missing_reason="timeout", request_id="image",
                          moment_ref="pre_submit", onsite=dict(at=start, auxiliary=True, decision="missing",
                                                             checked_origin=1, reason="timeout"))]
    identity = dict(run_id="run", id="save", action_id="tap", subject="A")
    records = {"interactive-write-01.json": dict(identity, at=start),
               "interactive-result-01.json": dict(identity, at=end, outcome="unknown")}
    row["write"] = dict(identity, actual="Unconfirmed", outcome="unknown", traffic=[])
    entry = row["actions"][0]
    entry.update(action, step_id="S", disposition="dispatched")
    proof = entry["evidence"]
    proof.update(actor="midscene", tool="aiTap", basis="Locate")
    records["write-A"] = dict(actor="midscene", tool="aiTap", run_id="run", step_id="S", action_id="tap",
                              sdk_version="1.17.7", sequence=1, started_at=start, ended_at=proof["ended_at"],
                              verified=True, returned=True, execution_ref="1"*64, hit=dict(approved=True, x=1, y=2),
                              locate=dict(task_ref="2"*64, start_ms=1796083200000, end_ms=1796083200100, status="finished"),
                              execution=dict(task_ref="3"*64, start_ms=1796083200500, end_ms=1796083200600,
                                             status="finished", operation="Tap"))
    proof["receipt"] = dict(records["write-A"], ref="write-A", sha256="4"*64)
    native = row["native_readback"]
    if not both and stop != "E_INTERACTIVE_PAGE_BLOCKED":
        del native["native_trace"][2:]
        native["results"][1] = dict(result_id="title", expected="A", status="not-run", wait="direct", reason="Interrupted")
        row["checks"][-1].update(passed=False, actual=None)
    statuses = {
        "before": ("not-run", "not-run"), "seen": ("unreadable", "not-run"),
        "title": ("passed", "unreadable"), "missing-before": ("not-run", "not-run"),
        "missing-title": ("not-run", "unreadable"), "missing-complete": ("not-run", "passed"),
        None: ("passed", "passed" if both else "not-run"),
    }[mode]
    for i, spec in enumerate(step["result_checks"]):
        if statuses[i] != "passed":
            continue
        query, assertion = native["native_trace"][2*i:2*i+2]
        assertion["passed"] = True
        fact = dict(step_id="S", case_id="C", branch_id="b", attempt_id="try", run_id="run", id=spec["id"],
                    object_id="A", controls=1, ready=True, label=spec["target"], area=spec["area"], value=spec["expected"],
                    action_receipt_ref="write-A", verification_actor="midscene", strategy="explore",
                    query=query, assertion=assertion)
        raw = json.dumps([fact]).encode()
        file = tmp_path / (spec["id"] + ".json")
        file.write_bytes(raw)
        native["results"][i].update(assertion=assertion, ownership="label", wait=spec["wait"], source=spec.get("source"),
                                    evidence=dict(pointer="/0/value", file=file.name, sha256=hashlib.sha256(raw).hexdigest()))
    if stop == "E_INTERACTIVE_PAGE_BLOCKED":
        row = window_interruption(row, step, mode, event)
    sealed = tmp_path / "interactive-01.json"
    sealed.write_text(json.dumps(row), encoding="utf8")
    state = dict(writes=0, sdk=0, tasks=set(), files={"write-a": "4"*64})
    result = project(tmp_path, json.loads(sealed.read_text(encoding="utf8")), case, step, dict(writes=["save"]),
                     None, state, records.__getitem__)
    validate_results(step, result, tmp_path, case, versioned=True)
    assert state["writes"] == result["dispatch_count"] == 1
    assert result["reason"] == stop and result["status"] == result["write_state"] == "unknown"
    assert result["object_id"] == "A" and result["action_receipt_ref"] == "write-A"
    assert len(result["native_trace"]) == 2 * statuses.count("passed")
    if mode and mode.startswith("missing"):
        assert "即时帧" in result["results"][0]["reason"]
    for i, spec in enumerate(step["result_checks"]):
        item = result["results"][i]
        assert item["status"] == statuses[i]
        if statuses[i] != "passed":
            assert item["reason"] and "evidence" not in item and "assertion" not in item
            assert not any(t["result_id"] == spec["id"] for t in result["native_trace"])
            continue
        verify_native("midscene", case, result, step, spec, item, tmp_path)
        (tmp_path / item["evidence"]["file"]).write_text("[]")
        with pytest.raises(ValueError):
            verify_native("midscene", case, result, step, spec, item, tmp_path)


def test_paired_originals_are_checked_independently_on_reopen(tmp_path):
    import json
    import hashlib
    from ui_test_core.native_results import verify_native

    row, plan = paired_write()
    native = row["native_readback"]
    trace = native["native_trace"]
    case = dict(case_id="C", branch_id="b", attempt_ref="try", run_id="run")
    step = dict(step_id="S", object_id="A", verification_actor="midscene", action_receipt_ref="write-A",
                native_trace=trace, subactions=[dict(row["actions"][0], action_receipt_ref="write-A")])
    for index, check in enumerate(plan["result_checks"]):
        name = check["id"]
        query, assertion = trace[2*index:2*index+2]
        assertion["passed"] = True
        fact = dict(step_id="S", case_id="C", branch_id="b", attempt_id="try", run_id="run",
                    id=name, object_id="A", controls=1, ready=True, label=check["target"], area=check["area"],
                    value=check["expected"], action_receipt_ref="write-A", verification_actor="midscene",
                    strategy="explore", query=query, assertion=assertion)
        def verify():
            raw = json.dumps([fact]).encode()
            (tmp_path / "fact.json").write_bytes(raw)
            result = dict(status="passed", verification_actor="midscene", assertion=assertion, actual=fact["value"],
                          expected=check["expected"], ownership="label", result_id=name, wait=check["wait"],
                          source=check.get("source"), evidence=dict(pointer="/0/value", file="fact.json",
                                                                   sha256=hashlib.sha256(raw).hexdigest()))
            verify_native("midscene", case, step, plan, check, result, tmp_path)
        verify()
        fact["action_receipt_ref"] = "other"
        with pytest.raises(ValueError):
            verify()
        fact["action_receipt_ref"] = "write-A"
        fact["query"] = dict(query, task_ref="another-task")
        with pytest.raises(ValueError):
            verify()
    trace[-1]["receipt_frame"] = trace[0]["receipt_frame"]
    fact["query"] = query
    with pytest.raises(ValueError):
        verify()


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


def test_busy_actor_reopens_the_same_stopped_write_and_displays_the_gap(tmp_path):
    import json
    import os
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_publish import reconcile, finish, verify_sealed
    from ui_test_core.suite import selected_suite

    path = Path(__file__).with_name("native_stop.test.cjs")
    subprocess.run(["node", "--test", "--test-name-pattern=close/(title|notice|single|ordinary|capture|before-capture|discard|close-hang|cleanup-error|local-single|local-ordinary|local-group)$", str(path)],
                   check=True, env=dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path)))
    folders = list(tmp_path.glob("native-stop-*/运行/*"))
    assert len(folders) == 12
    observed = []
    for folder in folders:
        def load(file):
            return json.loads((folder / file).read_bytes())
        handoff, plan = load("interactive-reservation.json"), load("plan.json")
        case, = plan["cases"]
        spec, = case["steps"]
        claim = {k: handoff[k] for k in ("plan_sha256", "request_sha256")}
        args = (folder, plan, {"S": (case, spec)}, "midscene", claim, handoff["scope"])
        batch = reconcile(*args)
        step, = batch["cases"][0]["steps"]
        assert step["dispatch_count"] == 1 and step["write_state"] == "unknown"
        assert step["stop"] == "E_INTERACTIVE_PAGE_BLOCKED"
        end = load("interactive-end.json")
        cleanup = end["actor_cleanup"]
        assert cleanup in ("E_MIDSCENE_BUSY", "E_MIDSCENE_CLOSE", "E_MIDSCENE_CLOSE_TIMEOUT")
        assert cleanup in step["decision_reason"]
        observed.append(cleanup)
        progress = load(end["records"][0]["file"]).get("native_readback")
        if progress:
            grouped = len(spec["checks"]) == 2 and spec["result_checks"][0]["wait"] == "direct"
            reason = "已调用本组原生核验，单项进度未核实" if grouped else "已调用原生核验，未取得可核实的结果"
            assert reason in step["decision_reason"]
            assert step["results"] == progress["results"]
        else:
            assert "已调用原生核验" not in step["decision_reason"]
        delivery = finish(selected_suite(), Path(handoff["project"]), *args)
        verify_sealed(*args)
        report = Path(delivery["report_html"])
        html = report.read_text(encoding="utf8")
        assert cleanup in html and "E_INTERACTIVE_PAGE_BLOCKED" in html
        if progress:
            assert reason in html
    assert observed.count("E_MIDSCENE_BUSY") == 9
    assert observed.count("E_MIDSCENE_CLOSE") == 2
    assert observed.count("E_MIDSCENE_CLOSE_TIMEOUT") == 1

def test_chrome_host_checks_do_not_publish_a_partial_read(tmp_path):
    import json
    import os
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_publish import reconcile, finish, verify_sealed
    from ui_test_core.suite import selected_suite

    path = Path(__file__).with_name("native_stop.test.cjs")
    subprocess.run(["node", "--test", "--test-name-pattern=Chrome publication: .*/(close|dialog)$", str(path)],
                   check=True, env=dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path)))
    folders = list(tmp_path.glob("native-stop-*/运行/*"))
    assert len(folders) == 8
    dispatched = []
    for folder in folders:
        def load(file):
            return json.loads((folder / file).read_bytes())
        handoff, plan = load("interactive-reservation.json"), load("plan.json")
        case, = plan["cases"]
        spec, = case["steps"]
        claim = {k: handoff[k] for k in ("plan_sha256", "request_sha256")}
        args = (folder, plan, {"S": (case, spec)}, handoff["stage"], claim, handoff["scope"])
        batch = reconcile(*args)
        step, = batch["cases"][0]["steps"]
        assert step["stop"] == "E_INTERACTIVE_PAGE_BLOCKED" and step["status"] != "passed"
        if spec["actions"]:
            assert not step.get("results")
        else:
            assert [r["status"] for r in step["results"]] == ["unreadable"]
        assert step["dispatch_count"] == len(spec["actions"])
        dispatched.append(step["dispatch_count"])
        if spec["actions"]:
            assert step["write_state"] == "unknown"
        delivery = finish(selected_suite(), Path(handoff["project"]), *args)
        verify_sealed(*args)
        assert "E_INTERACTIVE_PAGE_BLOCKED" in Path(delivery["report_html"]).read_text(encoding="utf8")
    assert sorted(dispatched) == [0] * 4 + [1] * 4


def test_repeated_write_notice_keeps_one_unknown_action_and_reopens(tmp_path):
    import json
    import os
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_publish import reconcile, finish, verify_sealed
    from ui_test_core.suite import selected_suite

    path = Path(__file__).with_name("native_stop.test.cjs")
    from test_interactive import pack
    packet = pack("local", "C", [dict(step_id="S", intent="Create", expected_result="Saved", actions=["save"])])
    packet["steps"][0]["action"] = "submit"
    subprocess.run(["node", "--test", "--test-name-pattern=uninterrupted/repeat$", str(path)],
                   check=True, env=dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path),
                                        UI_TEST_SYNTHETIC_PACKET=json.dumps(packet)))
    folder, = tmp_path.glob("native-stop-*/运行/*")

    def load(file):
        return json.loads((folder / file).read_bytes())

    handoff, plan = load("interactive-reservation.json"), load("plan.json")
    case, = plan["cases"]
    spec, = case["steps"]
    claim = {k: handoff[k] for k in ("plan_sha256", "request_sha256")}
    packets = json.loads((Path(handoff["project"]) / "packet.json").read_bytes())
    approved = authorized(plan, packets, handoff["scope"], "midscene", plan["run_id"])
    assert approved == {"S": (case, spec)}
    args = (folder, plan, approved, handoff["stage"], claim, handoff["scope"])
    batch = reconcile(*args)
    step, = batch["cases"][0]["steps"]
    assert step["stop"] == "E_INTERACTIVE_RECEIPT_WINDOW" and step["status"] != "passed"
    assert step["dispatch_count"] == 1 and step["write_state"] == "unknown"
    assert not step.get("results")
    delivery = finish(selected_suite(), Path(handoff["project"]), *args)
    verify_sealed(*args)
    raw = load(step["source_record"]["file"])
    events = raw["signals"]["feedback"][0]["events"]
    assert [e["visible"] for e in events] == [True, False, True]
    assert [e["text"] for e in events if e["visible"]] == ["Saved", "Saved"]
    assert "E_INTERACTIVE_RECEIPT_WINDOW" in Path(delivery["report_html"]).read_text(encoding="utf8")


@pytest.mark.parametrize("filter_name", ["plain", "absent", "alias", "replace"])
def test_closed_receipt_history_preserves_originals_and_reopens(tmp_path, filter_name):
    from copy import deepcopy
    from datetime import datetime
    import json
    import os
    import subprocess
    from pathlib import Path
    from test_interactive import pack
    from ui_test_core.interactive_publish import reconcile, finish, verify_sealed
    from ui_test_core.suite import selected_suite

    packet = pack("local", "C", [dict(step_id="S", intent="Create", expected_result="Saved", actions=["save"])])
    packet["steps"][0]["action"] = "submit"
    edit = deepcopy(packet)
    edit["steps"][0]["intent"] = "Edit"
    path = Path(__file__).with_name("native_stop.test.cjs")
    subprocess.run(["node", "--test", "--test-name-pattern=uninterrupted/late-", str(path)],
                   check=True, env=dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path),
                                        UI_TEST_SYNTHETIC_PACKET=json.dumps(packet),
                                        UI_TEST_SAMPLE_FILTER=filter_name, UI_TEST_SYNTHETIC_EDIT_PACKET=json.dumps(edit)))
    folders = list(tmp_path.glob("native-stop-*/运行/*"))
    assert len(folders) == 8
    stops = []
    for folder in folders:
        def load(file):
            return json.loads((folder / file).read_bytes())

        h, plan = load("interactive-reservation.json"), load("plan.json")
        case, = plan["cases"]
        spec, = case["steps"]
        claim = {k: h[k] for k in ("plan_sha256", "request_sha256")}
        packets = json.loads((Path(h["project"]) / "packet.json").read_bytes())
        approved = authorized(plan, packets, h["scope"], "midscene", plan["run_id"])
        args = (folder, plan, approved, h["stage"], claim, h["scope"])
        batch = reconcile(*args)
        step, = batch["cases"][0]["steps"]
        assert step["dispatch_count"] == 1
        stops.append(step["stop"])
        raw = load(step["source_record"]["file"])
        events = raw["signals"]["feedback"][0]["events"]
        scenario = json.loads((Path(h["project"]) / "scenario.json").read_bytes())
        unrelated = scenario == "late-unrelated"
        assert step["write_state"] == ("accepted" if unrelated else "unknown")
        native = raw["native_readback"]
        observed = round(datetime.fromisoformat(native["native_trace"][0]["receipt_frame"]["observed_at"]).timestamp()*1000)
        conflict = scenario not in ("late-unrelated", "late-hidden")
        if scenario == "late-same-ms":
            assert events[1]["wall_ms"] == observed
        if filter_name in ("absent", "replace"):
            assert all(e["text"] == "（受控内容）" for e in events if e["visible"])
        assert step["results"][0]["status"] == ("unreadable" if conflict else "passed")
        if len(step["results"]) == 2:
            assert step["results"][1]["status"] == ("mismatch" if load("title.json")[0]["value"] == "Foreign" else "passed")
        delivery = finish(selected_suite(), Path(h["project"]), *args)
        verify_sealed(*args)
        if step["stop"]:
            assert step["stop"] in Path(delivery["report_html"]).read_text(encoding="utf8")
        if filter_name != "plain" and (filter_name != "alias" or unrelated):
            for fault in ("missing", "wrong", "map", "both", "plain", "count"):
                damaged = deepcopy(raw)
                sig = damaged["signals"]
                event = sig["feedback"][0]["events"][-1 if unrelated else 0]
                if fault == "missing":
                    del event["receipt_match"]
                elif fault == "wrong":
                    event["receipt_match"] = not event["receipt_match"]
                elif fault == "map":
                    del sig["filtered"]
                elif fault == "both":
                    del sig["filtered"]
                    for item in sig["feedback"][0]["events"]:
                        item.pop("receipt_match", None)
                elif fault == "plain":
                    event["text"] = "Other"
                else:
                    del damaged["native_readback"]["filtered_count"]
                with pytest.raises(ValueError, match="NATIVE_RECEIPT"):
                    checks(damaged, spec)
        if conflict:
            assert native["receipt_conflict"]["actual"] == load("notice.json")[0]["value"] == "Saved"
            assert native["native_trace"][1] == native["receipt_conflict"]["assertion"]
            from ui_test_core.native_results import verify_receipt_conflict
            damaged = deepcopy(native["receipt_conflict"])
            damaged["evidence"]["sha256"] = "0" * 64
            with pytest.raises(ValueError, match="digest"):
                verify_receipt_conflict(batch["cases"][0], step, spec, damaged, Path(h["project"]))
            for fault in ("history", "owner", "frame", "value", "promotion", "settled", "origin"):
                damaged = deepcopy(raw)
                snapshot = damaged["native_readback"]
                if fault == "history":
                    damaged["signals"]["feedback"][0]["events"].pop()
                elif fault == "owner":
                    snapshot["object_id"] = "foreign"
                elif fault == "frame":
                    snapshot["native_trace"][0]["receipt_frame"]["observed_at"] = raw["started_at"]
                elif fault == "settled":
                    damaged["write"]["outcome"] = "accepted"
                elif fault == "origin":
                    snapshot["action_receipt_ref"] = "other"
                elif fault == "value":
                    snapshot["receipt_conflict"]["actual"] = "Other"
                else:
                    snapshot["results"][0] = snapshot.pop("receipt_conflict")
                    damaged["checks"][1].update(actual="Saved", passed=True)
                with pytest.raises(ValueError, match="NATIVE_RECEIPT|NATIVE_ORIGIN"):
                    checks(damaged, spec)
    assert stops.count(None) == stops.count("E_INTERACTIVE_RECEIPT_WINDOW") == stops.count("E_INTERACTIVE_PAGE_BLOCKED") == 1
    assert stops.count("E_INTERACTIVE_WRITE_UNKNOWN") == 5


def synthetic_cancelled_history(monkeypatch, handoff, plan, args, *, check_refusal):
    """Mirror native_stop's synthetic predecessor and ledger, keeping _fulfillment real."""
    import json
    from subprocess import TimeoutExpired
    from types import SimpleNamespace
    from ui_test_core import task_progress
    from ui_test_core.interactive_publish import reconcile
    from ui_test_core.suite import selected_suite

    # Import before installing the temporary source reader so subsequent
    # report loads cannot cache a fixture as their production verifier.
    suite = selected_suite()
    suite.load_package("execution-report")
    created = handoff["scope"]["resume_create"]
    cancelled = handoff["scope"]["resume_cancelled"]
    attempt = handoff["attempt"]
    assert attempt["previous_ref"] == cancelled["dispatch_ref"]
    assert attempt["task_id"] == handoff["task_binding"]["task_id"]
    assert (created["run_id"], created["object"], created["write"]) == ("previous", "first", "prior")
    assert (cancelled["run_id"], cancelled["subject"], cancelled["step_id"], cancelled["write"]) == (
        "interrupted", "A", "S", "save")
    assert cancelled["check"] == "read-check/sample/B.json" and "snapshot" in attempt
    owner = dict(case_id="C", branch_id="main", case_version="v1")
    required = {sid: owner for sid in ["Old", *plan["order"]]}

    def segment(ref, obj, state, stop):
        event = dict(id=ref["write"], run_id=ref["run_id"], step_id=ref["step_id"], actor="midscene",
                     object=obj, effect="create", state=state, initial=state)
        return dict(run_id=ref["run_id"], stage="midscene", candidate=None, historical=True,
                    steps=[], writes=[event], stop=stop)

    original = segment(created, "first", "accepted", "E_TEST_STOP")
    interrupted = segment(cancelled, "second", "unknown", "E_MIDSCENE_UNCONFIRMED")
    prior = task_progress.summarize(handoff["task_binding"], "midscene", required,
                                    [original, interrupted], [])

    def read_previous(header, **kwargs):
        assert header == handoff
        return prior

    monkeypatch.setattr(task_progress, "prior_segment", read_previous)
    # With a matching segment, the real Node verifier still rejects a missing journal.
    if check_refusal:
        with pytest.raises(ValueError, match="E_INTERACTIVE_TASK_SOURCE"):
            reconcile(*args)

    # The Node ledger and single fulfillment are independently exercised by
    # explore/tests/serial_attempt.test.cjs. Only this exact read is simulated.
    def ledger(command, *, input, capture_output, timeout):
        assert command[:2] == ["node", "-e"] and "verifyCancelledProjection" in command[2]
        assert command[3:] == [str(suite.skill_path("explore") / "scripts/attempt_binding.cjs"), handoff["project"]]
        assert capture_output and timeout == 90
        bound = json.loads(input) == attempt
        return SimpleNamespace(returncode=0, stdout=json.dumps(bound).encode())

    monkeypatch.setattr(task_progress, "subprocess", SimpleNamespace(run=ledger, TimeoutExpired=TimeoutExpired))
    return interrupted


@pytest.mark.parametrize("extra", ["", "match/close/repeat", "candidate/close/single",
                                    "match/await/single", "candidate/await/repeat",
                                    "match/early/repeat", "candidate/early/single", "match/verify/repeat",
                                    "candidate/await/pending", "match/close/pending"])
def test_resumed_create_preserves_after_proof_on_late_conflict(tmp_path, extra, monkeypatch):
    import json
    import os
    import subprocess
    from copy import deepcopy
    from pathlib import Path
    from test_interactive import pack
    from ui_test_core.interactive_publish import reconcile, finish, verify_sealed
    from ui_test_core.interactive_projection import resume_effect
    from ui_test_core.suite import selected_suite

    packet = pack("local", "C", [dict(step_id=k, intent=i, expected_result="Saved", actions=[a])
                                  for k, i, a in [("S", "Create", "save"), ("E", "Edit prior", "revise")]])
    packet["steps"][0]["action"] = "submit"
    packet["steps"][1]["action"] = "update"
    if extra.endswith("/pending"):
        lookup = dict(step_id="Lookup", intent="Lookup", expected_result="Saved", actions=[])
        packet["steps"].insert(1, pack("local", "C", [lookup])["steps"][0])
    poc = {k: packet["scope"][k] for k in ("project_group", "product", "system", "environment")}
    poc["source"] = "confirmed-test-data"
    packet["scope"]["poc"] = poc
    packet["evidence_policy"] = dict(business_values="poc-original", credential_isolation=True,
                                     screenshot_on_ui_change=True)
    path = Path(__file__).with_name("native_stop.test.cjs")
    from ui_test_core.task_progress import candidate
    fingerprint = candidate(selected_suite(), selected_suite().skill_path("explore"))
    subprocess.run(["node", "--test", "--test-name-pattern=uninterrupted/late-accepted", str(path)],
                   check=True, env=dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path),
                                        UI_TEST_SAMPLE_POC=json.dumps(poc), UI_TEST_SAMPLE_RESUME="yes",
                                        UI_TEST_SAMPLE_CANDIDATE=fingerprint,
                                        UI_TEST_SAMPLE_EXTRA=extra,
                                        UI_TEST_SYNTHETIC_PACKET=json.dumps(packet)))
    folder, = tmp_path.glob("native-stop-*/运行/*")

    def load(file):
        return json.loads((folder / file).read_bytes())

    h, plan = load("interactive-reservation.json"), load("plan.json")
    scope = h["scope"]
    approved = authorized(plan, [packet], scope, "midscene", "local")
    claim = {k: h[k] for k in ("plan_sha256", "request_sha256")}
    args = (folder, plan, approved, h["stage"], claim, scope)
    # The empty parameter also exercises missing, unmatched and reused predecessors.
    if not extra:
        with pytest.raises(ValueError, match="E_INTERACTIVE_TASK_SOURCE"):
            reconcile(*args)
    interrupted = synthetic_cancelled_history(monkeypatch, h, plan, args, check_refusal=not extra)
    if not extra:
        with monkeypatch.context() as wrong:
            wrong.setitem(interrupted["writes"][0], "object", "other")
            with pytest.raises(ValueError, match="E_INTERACTIVE_TASK_SOURCE"):
                reconcile(*args)
    batch = reconcile(*args)
    step, = batch["cases"][0]["steps"]
    view = batch["task_progress"]
    assert not view["independent"] and view["limitations"]
    assert view["segments"][-2] == interrupted
    assert view["segments"][-1]["fulfilled_cancelled"] == interrupted["writes"][0]
    assert [(w["run_id"], w["id"], w["state"]) for w in view["writes"]] == [
        ("previous", "prior", "accepted"), ("local", "save", "unknown")]
    if not extra:
        from ui_test_core.task_progress import summarize
        duplicate = deepcopy(view["segments"])
        del duplicate[-1]["fulfilled_cancelled"]
        with pytest.raises(ValueError, match="E_INTERACTIVE_TASK_DUPLICATE"):
            summarize(h["task_binding"], "midscene", view["required"], duplicate, [])
    assert step["dispatch_count"] == 1 and step["write_state"] == "unknown"
    assert step["stop"] == ("E_INTERACTIVE_EXTRA_WRITE_REQUEST" if extra else "E_INTERACTIVE_RECEIPT_WINDOW")
    assert not (folder / "interactive-write-02.json").exists()
    assert load("interactive-result-01.json")["outcome"] == "unknown"
    delivery = finish(selected_suite(), Path(h["project"]), *args)
    verify_sealed(*args)
    assert step["stop"] in Path(delivery["report_html"]).read_text(encoding="utf8")
    raw = load("interactive-01.json")
    spec = approved["S"][1]

    def verify(row, final=None):
        state = {"writes": 1}
        resume_effect(row, spec, scope, scope["write_targets"]["save"], state,
                      load("interactive-write-01.json")["at"], final or load("interactive-result-01.json")["at"])
        assert "current_identity" not in state

    verify(raw)
    if "/early/" in extra:
        assert len(raw["effect_checks"]) == 2 and "provisional_create_at" not in raw["write"]
        return
    if extra.endswith("/pending"):
        assert raw["write"]["pending_readback"]["steps"] == ["Lookup"]
        assert "provisional_create_at" not in raw["write"]
        return
    from datetime import datetime, timedelta
    end = raw["signals"]["ended_at"]

    def later(ms):
        at = datetime.fromisoformat(end) + timedelta(milliseconds=ms)
        return at.isoformat(timespec="milliseconds").replace("+00:00", "Z")

    edge = deepcopy(raw)
    edge["effect_checks"][-1]["fields"]["identity"]["at"] = end
    verify(edge)
    edge["effect_checks"][-1]["fields"]["identity"]["at"] = later(1)
    with pytest.raises(ValueError, match="TIME|RESUME_EFFECT"):
        verify(edge, later(2))
    legacy = deepcopy(raw)
    del legacy["effect_checks"][-1]["accepted_basis"]
    if extra:
        assert len(raw["signals"]["traffic"]) == 2
        with pytest.raises(ValueError, match="RESUME_EFFECT"):
            verify(legacy)
        assert raw["signals"]["traffic"][1]["transport"] == ("finished" if "/verify/" in extra else "pending")
        for fault in ("index", "initial", "stamp", "write", "late", "early", "stop", "moved", "state"):
            damaged = deepcopy(raw)
            after = damaged["effect_checks"][-1]
            basis = after["accepted_basis"]
            request = basis["request"]
            if fault == "index":
                request["index"] = 2
            elif fault == "initial":
                request["accepted"] = False
            elif fault == "stamp":
                request["ended_at"] = damaged["started_at"]
            elif fault == "write":
                request["write"] = "revise"
            elif fault == "late":
                basis["at"] = later(1)
            elif fault == "early":
                damaged["signals"]["traffic"][1]["started_at"] = damaged["started_at"]
            elif fault == "stop":
                damaged["stop"] = "E_INTERACTIVE_RECEIPT_WINDOW"
            elif fault == "moved":
                basis["through"] = 2
            else:
                damaged["write"]["traffic"][0]["accepted"] = extra.startswith("candidate")
            error = "E_INTERACTIVE_TIME" if fault == "late" else "E_INTERACTIVE_RESUME_EFFECT"
            with pytest.raises(ValueError, match=error):
                verify(damaged)
        return
    verify(legacy)
    pending = deepcopy(legacy)
    del pending["write"]["provisional_create_at"]
    pending["write"]["pending_readback"] = {"steps": ["lookup"], "title": "A"}
    with pytest.raises(ValueError, match="RESUME_EFFECT"):
        verify(pending)
    pending_step = dict(spec, readonly_steps=["lookup"])
    pending_state = {"writes": 1}
    resume_effect(pending, pending_step, scope, scope["write_targets"]["save"], pending_state,
                  load("interactive-write-01.json")["at"], load("interactive-result-01.json")["at"])
    assert "current_identity" not in pending_state
    ordinary = deepcopy(raw)
    del ordinary["write"]["provisional_create_at"]
    ordinary["effect_checks"].pop()
    verify(ordinary)
    for fault in ("extra", "removed", "wrong", "early", "remaining", "no receipt", "not accepted", "no conflict",
                  "no marker", "identity", "action", "moved"):
        row = deepcopy(raw)
        proofs = row["effect_checks"]
        if fault == "extra":
            proofs.append(proofs[-1])
        elif fault == "removed":
            proofs.pop()
        elif fault == "wrong":
            proofs[-1]["fields"]["object"]["actual"] = "Other"
        elif fault == "early":
            proofs[-1]["at"] = row["started_at"]
        elif fault == "remaining":
            proofs[-1]["remaining"] = []
        elif fault == "identity":
            proofs[-1]["fields"]["identity"]["expected"] = "Other"
        elif fault == "action":
            proofs[-1]["action"] = "edit"
        elif fault == "no marker":
            del row["write"]["provisional_create_at"]
        elif fault == "moved":
            row["write"]["provisional_create_at"] = row["started_at"]
        elif fault == "no receipt":
            row["write"]["traffic"] = []
        elif fault == "not accepted":
            row["write"]["traffic"][0]["accepted"] = False
        else:
            del row["native_readback"]["receipt_conflict"]
        with pytest.raises(ValueError, match="RESUME_EFFECT"):
            verify(row)


def test_structured_native_assertion_reopens_only_with_the_matching_task_and_action(tmp_path):
    import hashlib
    import json
    from ui_test_core.native_results import verify_native
    case = dict(case_id="C", branch_id="b", attempt_ref="try", run_id="r")
    spec = dict(id="title", area="form", target="title", expected="Sample", source="midscene-assert")
    stamp = dict(tool="aiAssert", result_id="title", request_id="q", execution_ref="sdk", task_ref="task",
                 started_at="2026-12-01T00:00:02.000Z", ended_at="2026-12-01T00:00:03.000Z",
                 demand_sha256="1"*64, passed=True)
    step = dict(step_id="S", verification_actor="midscene", action_receipt_ref="op", native_trace=[stamp])
    fact = dict(step_id="S", case_id="C", branch_id="b", attempt_id="try", run_id="r", id="title",
                area="form", label="title", ready=True, controls=1, verification_actor="midscene",
                strategy="explore", value="Sample", action_receipt_ref="op", assertion=stamp)
    raw = json.dumps([fact]).encode()
    (tmp_path / "fact.json").write_bytes(raw)
    row = dict(status="passed", result_id="title", expected="Sample", actual="Sample", ownership="label",
               source="midscene-assert", assertion=stamp, verification_actor="midscene",
               evidence=dict(pointer="/0/value", file="fact.json", sha256=hashlib.sha256(raw).hexdigest()))
    verify_native("midscene", case, step, {}, spec, row, tmp_path)
    for patch in (dict(action_receipt_ref="other"), dict(native_trace=[]),
                  dict(native_trace=[dict(stamp, result_id="other")]),
                  dict(native_trace=[stamp, dict(stamp, result_id="other")])):
        with pytest.raises(ValueError):
            verify_native("midscene", case, dict(step, **patch), {}, spec, row, tmp_path)


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("fault", ["ok", "object", "time", "tool", "view", "budget", "wrong_ref"])
def test_limited_read_belongs_to_the_original_step(tmp_path, executor, fault):
    from ui_test_core.limited_read import project_reads
    plan, _, scope = plan_data(tmp_path, executor)
    chrome = executor == "chrome"
    scope.update(limited_read=dict(account="operator", recipient="same", phase="p0", limit=1))
    step = plan["cases"][0]["steps"][0]
    step["result_checks"][0]["wait"] = "direct"
    geometry = dict(timeOrigin=77, top=900, left=50, height=30, width=150, visible=False)
    ref = dict(file="facts.json", pointer="/0/value", sha256="a"*64)
    event = dict(result_id="seen", object_ref="A", approval_ref=scope["approval_ref"], reason="outside",
                 outcome="restored", actor="chrome-devtools-mcp" if chrome else "midscene", ordinal=1,
                 observation_ref="original", before=geometry, after=dict(geometry, top=50, visible=True),
                 at="2026-01-01T00:00:01.000Z", ended_at="2026-01-01T00:00:02.000Z")
    if chrome:
        event["tool_ref"] = "mcp-call.json"
    row = dict(step_id="read", stage="explore-chrome" if chrome else executor,
               started_at="2026-01-01T00:00:00.000Z", ended_at="2026-01-01T00:00:05.000Z",
               object_ref="A", limited_reads=[event], checks=[dict(id="seen", phase="after",
                 at="2026-01-01T00:00:03.000Z", actual=0, passed=True)],
               native_readback=dict(object_id="A", results=[dict(result_id="seen", actual=0,
                                                                evidence=ref, status="passed")]))
    if fault=="object":
        event["object_ref"]="B"
    elif fault=="time":
        event["ended_at"]="2026-01-01T00:00:04.000Z"
    elif fault=="tool":
        event["actor"]="playwright"
    elif fault=="view":
        event["after"]["timeOrigin"]=1
    elif fault=="budget":
        scope["limited_read"]["limit"]=0
    elif fault=="wrong_ref":
        event["approval_ref"]="old"
    if fault!="ok":
        with pytest.raises(ValueError):
            project_reads(row, step, scope, {}, {})
        return
    result={}
    detail=project_reads(row, step, scope, {}, result)
    assert "Qty" in detail and "原观察" in detail and "facts.json" in detail and "符合" in detail
    assert result["limited_reads"][0]["actual"] == 0


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("names, count, valid", [
    (["title", "source"], 2, True), (["combined"], 1, True), (["combined", "extra"], 1, False),
    (["title", "title"], 2, False), ([], 1, False)])
def test_only_the_required_query_triggers_may_be_dispatched(tmp_path, executor, names, count, valid):
    from ui_test_core.interactive_flow import authorized
    plan, packets, scope = plan_data(tmp_path, executor)
    source = packets[0]["steps"][0]
    step = plan["cases"][0]["steps"][0]
    original = plan["cases"][0]["original_case"]["steps"][0]
    source.update(action="query", risk_level="r2-ui-write-test")
    step.update(operation="query", actions=[dict(id=name, kind="click", intent=name) for name in names],
                query_ids=names)
    original.update(operation="query", query_ids=names[:count])
    if valid:
        authorized(plan, packets, scope, executor, plan["run_id"])
    else:
        with pytest.raises(ValueError):
            authorized(plan, packets, scope, executor, plan["run_id"])

def test_denied_limited_read_registers_a_gap_without_dispatch(tmp_path):
    import json
    import os
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_publish import reconcile, finish, verify_sealed
    from ui_test_core.suite import selected_suite

    path = Path(__file__).with_name("native_stop.test.cjs")
    subprocess.run(["node", "--test", "--test-name-pattern=limited read in normal workflow: .*/(autosave|stale)$", str(path)],
                   check=True, env=dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path)))
    folders = list(tmp_path.glob("native-stop-*/运行/*"))
    assert len(folders) == 4
    for folder in folders:
        def load(file):
            return json.loads((folder / file).read_bytes())
        handoff, plan = load("interactive-reservation.json"), load("plan.json")
        case, = plan["cases"]
        spec, = case["steps"]
        claim = {k: handoff[k] for k in ("plan_sha256", "request_sha256")}
        args = (folder, plan, {"S": (case, spec)}, handoff["stage"], claim, handoff["scope"])
        batch = reconcile(*args)
        step, = batch["cases"][0]["steps"]
        assert step["dispatch_count"] == 0 and step["action_actor"] == "none"
        outcome = step["limited_reads"][0]["outcome"]
        assert outcome in ("denied", "attempted")
        assert step["guard_before"]["authorized"] is (outcome == "attempted")
        assert all(not image.get("capture_id") for image in step["images"])
        delivery = finish(selected_suite(), Path(handoff["project"]), *args)
        verify_sealed(*args)
        html = Path(delivery["report_html"]).read_text(encoding="utf8")
        assert "临场只读" in html and "保留缺项" in html

@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("defect", ["missing", "extra-arrival", "legacy", "menu"])
def test_query_needs_approved_triggers_and_arrival_actions(tmp_path, executor, defect):
    from copy import deepcopy
    plan, packets, scope = plan_data(tmp_path, executor)
    step = plan["cases"][0]["steps"][0]
    req = plan["cases"][0]["original_case"]["steps"][0]
    packets[0]["steps"][0].update(action="query", risk_level="r2-ui-write-test")
    step.update(operation="query", actions=[dict(id="menu", kind="click", intent="Open options"),
                                            dict(id="submit", kind="click", intent="Find")])
    req.update(operation="query")
    if defect in ("extra-arrival", "menu"):
        req["query_ids"] = step["query_ids"] = ["submit"]
        req["arrival_ids"] = ["menu"]
        if defect == "menu":
            req["actions"] = deepcopy(step["actions"])
    if defect in ("legacy", "menu"):
        authorized(plan, packets, scope, executor, plan["run_id"], historical=defect == "legacy")
    else:
        with pytest.raises(ValueError, match="QUERY_SCOPE"):
            authorized(plan, packets, scope, executor, plan["run_id"])


@pytest.mark.parametrize("mode", ["query-sent", "outside"])
def test_prior_query_or_restored_read_registered_without_new_action(tmp_path, mode):
    import json
    import os
    import subprocess
    from pathlib import Path
    from ui_test_core.interactive_publish import reconcile, finish, verify_sealed
    from ui_test_core.suite import selected_suite

    subprocess.run(["node", "--test", f"--test-name-pattern=limited read in normal workflow: .*/{mode}$", str(Path(__file__).with_name("native_stop.test.cjs"))],
                   check=True, env=dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path)))
    folders = list(tmp_path.glob("native-stop-*/运行/*"))
    assert len(folders) == 2
    for folder in folders:
        handoff = json.loads((folder / "interactive-reservation.json").read_bytes())
        plan = json.loads((folder / "plan.json").read_bytes())
        case, = plan["cases"]
        spec, = case["steps"]
        claim = {k: handoff[k] for k in ("plan_sha256", "request_sha256")}
        args = (folder, plan, {"S": (case, spec)}, handoff["stage"], claim, handoff["scope"])
        step, = reconcile(*args)["cases"][0]["steps"]
        assert step["dispatch_count"] == 0 and not step["subactions"]
        if mode == "query-sent":
            assert step["query_dispatches"] == {"combined": "previously-dispatched"}
            assert step["prior_queries"] == [dict(id="combined", ref="original-combined", object_ref="A")]
        else:
            record, = step["limited_reads"]
            assert record["actual"] == "A" and record["evidence"]["file"] == "fact.json"
        assert step["action_actor"] == "none" and step["observation_actor"] in ("chrome-devtools-mcp", "midscene")
        delivery = finish(selected_suite(), Path(handoff["project"]), *args)
        verify_sealed(*args)
        html = Path(delivery["report_html"]).read_text(encoding="utf8")
        if mode == "query-sent":
            assert "original-combined" in html and "本次新增 0" in html
        else:
            assert "临场只读" in html and "所见 A" in html and "fact.json" in html


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
@pytest.mark.parametrize("phase", ["p1-before", "p1-after"])
def test_p1_approval_bound_to_frozen_plan_before_reservation(tmp_path, executor, phase):
    from copy import deepcopy
    plan, packets, scope = plan_data(tmp_path, executor)
    rule = dict(account="operator", recipient="existing", phase=phase, limit=1, authority_file="approval.json")
    if phase == "p1-before":
        rule.update(plan_ref="plan")
    else:
        rule.update(project_ref="project", selection_ref="approval", decisions={k: "approve" for k in plan["order"]})
    scope.update(limited_read=rule)
    receipt = dict(run_id=plan["run_id"], executor=executor, plan_sha256="a"*64, order=plan["order"],
                   approval_ref=scope["approval_ref"], target_ref=scope["target_ref"],
                   disclosure=scope["disclosure"], limited_read=deepcopy(rule))
    args = plan, packets, scope, executor, plan["run_id"]
    authorized(*args, approval=(receipt, "a"*64))
    for field in ("account", "recipient", "plan_ref", "project_ref", "selection_ref", "decisions"):
        stale = deepcopy(receipt)
        stale["limited_read"][field] = "old"
        with pytest.raises(ValueError, match="LIMITED_SCOPE"):
            authorized(*args, approval=(stale, "a"*64))
    for proof in (None, (receipt, "b"*64), (dict(receipt, run_id="other"), "a"*64)):
        with pytest.raises(ValueError, match="LIMITED_SCOPE"):
            authorized(*args, approval=proof)
