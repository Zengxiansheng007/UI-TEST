"""Controlled readback originals. No page actions, requests, or model calls."""
import copy
from hashlib import sha256
import json

import pytest

from ui_test_core.artifact_layout import ProjectLayout

from ui_test_core.task_progress import UNKNOWN_EFFECT, summarize, progress
from ui_test_core.suite import selected_suite
from ui_test_core import task_progress


@pytest.mark.parametrize("executor,stage,actor", [("chrome", "explore-chrome", "chrome-devtools-mcp"),
                                                 ("midscene", "midscene", "midscene")])
def test_effect_only_after_verified_cross_segment_readback(tmp_path, monkeypatch, executor, stage, actor):
    binding = dict(task_id="one", candidate="build")
    owner = dict(case_id="case", branch_id="main", attempt_ref="second", case_version="v1")
    old = ProjectLayout(tmp_path).run_dir(stage, "first")
    new = ProjectLayout(tmp_path).run_dir(stage, "second")
    old.mkdir(parents=True)
    new.mkdir(parents=True)

    def emit(folder, name, value):
        data = json.dumps(value).encode()
        (folder / name).write_bytes(data)
        return dict(file=name, sha256=sha256(data).hexdigest())

    checks = ["D05", "D06", "D07", "D08"]
    pending = dict(steps=checks, object_id="item-42")
    write = dict(id="edit", outcome="unknown", pending_readback=pending, action_id="save")
    action = dict(id="save", actor=actor, write="edit", disposition="dispatched", dispatched=True,
                  evidence=dict(receipt=dict(ref="original")))
    raw = dict(run_id="first", step_id="D04", write=write, actions=[action])
    source = emit(old, "interactive-01.json", raw)
    event = dict(run_id="first", step_id="D04", id="edit", object="A", effect="edit", actor=actor,
                 state="unknown", initial="unknown")
    original = dict(owner, attempt_ref="first", step_id="D04", covered=False,
                    business="undetermined", source_record=source)
    identity = dict(run_id="first", request_sha256="a" * 64, plan_sha256="b" * 64)
    segment = dict(identity, stage=stage, candidate="build", steps=[original], writes=[event], stop="E_STOP")
    required = {key: {k: owner[k] for k in ("case_id", "branch_id", "case_version")}
                for key in ["D04", *checks]}
    previous = summarize(binding, executor, required, [segment], [])
    baseline = copy.deepcopy(previous)
    monkeypatch.setattr(task_progress, "prior_segment", lambda *a, **k: previous)
    claim = dict(run_id="first", step_id="D04", id="edit", object_id="item-42")
    evidence = dict(observed_at="2026-12-29T01:02:03.000Z", run_id="second", request_sha256="r", plan_sha256="p", object_id="item-42", id="edit", operation_ref="original", readonly_steps=checks,
                    source_step_id="D04", action_id="save", prior_records=[dict(identity, records=[source])])
    h = dict(project=str(tmp_path), task_binding=binding, stage=stage, scope={}, run_id="second",
             plan="plan.json", plan_sha256="p", request_sha256="r")
    step = dict(step_id="D08", phase="test", sequence=1, action_actor=actor, source_record={})
    case = dict(owner, steps=[step])
    plan = dict(executor=executor, cases=[case])
    def run(proof=evidence, *, supplied=True):
        ref = emit(new, "interactive-readback-00.json", proof)
        if supplied:
            step["prior_reconciliation"] = dict(claim, evidence_ref=ref)
            final = dict(run_id="second", step_id="D08", reconciliation=dict(
                basis="durable_readback", id="edit", object_id="item-42", evidence_ref=ref))
            step["source_record"] = emit(new, "interactive-03.json", final)
        batch = dict(cases=[case], source_files={ref["file"]: ref["sha256"]}, stop=None)
        return progress(selected_suite(), new, h, plan, batch)

    assert run(supplied=False)["writes"] == [event]
    view = run()
    assert len(view["writes"]) == 1 and view["writes"][0]["state"] == "accepted"
    assert UNKNOWN_EFFECT not in view["limitations"] and view["business"] == "undetermined"
    assert view["segments"][0]["writes"][0]["state"] == "unknown"
    assert previous == baseline and "D05" in view["remaining"] and not view["complete"]
    for bad in (dict(object_id="alien"), dict(operation_ref="other"), dict(action_id="other"),
                dict(id="other"), dict(source_step_id="D06"), dict(prior_records=[])):
        with pytest.raises(ValueError):
            run(dict(evidence, **bad))
    for obj, key in ((event, "actor"), (event, "effect"), (previous, "task_id")):
        saved, obj[key] = obj[key], "other"
        with pytest.raises(ValueError):
            run()
        obj[key] = saved
    segment["candidate"] = "old"
    changed = run()
    assert not changed["independent"] and not changed["continuous"]
    assert changed["writes"][0]["state"] == "accepted" and changed["writes"][0]["readback_candidate"] == "build"
    assert changed["writes"][0]["observed_at"] == evidence["observed_at"]
    from ui_test_core.workflow import owned
    report = owned(selected_suite(), "execution-report", "task_view")
    summary, _ = report.task_html(changed, "second", [], {}, tmp_path, new)
    assert "原段未知" in summary and evidence["observed_at"] in summary and "interactive-readback-00.json" in summary
    segment["candidate"] = "build"
    # Each controlled observation is created in its own folder. No earlier projection is changed.
    # Independently assess the original edit against original, versioned evidence.
    tool, verifier, strategy, proof_tool = (
        ("click", "codex", "explore-chrome", "take_snapshot") if executor == "chrome"
        else ("aiTap", "midscene", "explore", "aiAssert"))
    action.update(kind="click", step_id="D04")
    action["evidence"].update(actor=actor, tool=tool)
    raw.update(identity, stage=stage, binding={}, case_id="case", branch_id="main", attempt_ref="first",
               sequence=1, object_ref="subject")
    subaction = dict(sequence=1, parent_step_id="D04", operation="click", dispatch_outcome="dispatched",
                     dispatched=True, evidence=action["evidence"], actor=actor, action_actor=actor,
                     tool=tool, action_tool=tool, action_receipt_ref="original")
    req = dict(step_id="D04", operation="update", action="Save", expected_result="Saved")
    for scenario in ("complete", "missing notice", "mismatch", "conflict", "no original", "first return"):
        root = tmp_path / scenario
        root.mkdir()
        old = ProjectLayout(root).run_dir(stage, "first")
        new = ProjectLayout(root).run_dir(stage, "second")
        old.mkdir(parents=True)
        new.mkdir(parents=True)
        source.update(emit(old, source["file"], raw))
        context = dict(identity, stage=stage, binding={}, stop="E_STOP", source_files={source["file"]: source["sha256"]})
        expected = "Other" if scenario == "mismatch" else "Saved"
        check = dict(id="notice", expected=expected, area="Form", target="Status")
        spec = dict(req, result_checks=[check])
        assertion = dict(tool=proof_tool, execution_ref="proof", passed=scenario != "mismatch")
        fact = dict(step_id="D04", case_id="case", branch_id="main", attempt_id="first", run_id="first",
                    id="notice", area="Form", label="Status", ready=True, controls=1, verification_actor=verifier,
                    strategy=strategy, value="Saved", assertion=assertion, action_receipt_ref="original")
        pointer = emit(old, "notice.json", [fact])
        pointer.update(file=(old / "notice.json").relative_to(root).as_posix(), pointer="/0/value")
        result = dict(result_id="notice", expected=expected, actual="Saved", ownership="label",
                      verification_actor=verifier, status="passed" if assertion["passed"] else "mismatch",
                      assertion=assertion, evidence=pointer)
        row = dict(req, phase="test", status="unknown", sequence=1, source_record=source,
                   monitoring=dict(source="standard"), action_actor=actor, target_actor=verifier, action_tool=tool,
                   verification_actor=verifier, subactions=[subaction], action_receipt_ref="original", dispatch_count=1,
                   object_ref="subject", write_state="unknown", write=write, images=[],
                   write_result=dict(object_id="subject", acceptance="conflict" if scenario == "conflict" else "unknown"),
                   results=[] if scenario == "missing notice" else [result])
        row["operation"] = tool
        if scenario == "no original":
            row["evidence_required"] = "original-page"
        prior_case = dict(owner, run_id="first", planned_steps=[spec], steps=[row],
                          original_requirements=dict(version="1.3", source="approved", steps=[spec]))
        prior_case["attempt_ref"] = "first"
        original.update(business="failed" if scenario == "mismatch" else "undetermined")
        source_batch = dict(context, cases=[prior_case], task_progress=previous)
        emit(old, "observations.json", source_batch)
        # These controlled variants are separate observations for independent comparisons.
        (old / (".chrome-projection.sha256" if executor == "chrome" else ".midscene-projection.sha256")).write_text(
            sha256(json.dumps(source_batch, sort_keys=True).encode()).hexdigest(), encoding="ascii")
        source_bytes = (old / "observations.json").read_bytes()
        view = run()
        assert (old / "observations.json").read_bytes() == source_bytes
        assert view["segments"][0]["steps"][0]["covered"] is False and len(view["writes"]) == 1
        # Keep all other verdicts controlled. The edit comes from the verified readback above.
        stages = copy.deepcopy(view["segments"])
        stages[-1]["steps"] = [dict(owner, step_id=sid, covered=sid != "D05" or scenario != "first return",
                                    business="passed") for sid in checks]
        result = summarize(binding, executor, required, stages, [])
        if scenario in ("complete", "mismatch"):
            assert result["complete"] and result["independent"] and not result["continuous"], result
            assert result["business"] == ("passed" if scenario == "complete" else "failed")
        else:
            assert result["remaining"] == (["D05"] if scenario == "first return" else ["D04"])
            assert result["business"] == "undetermined"
    (old / source["file"]).rename(old / "missing-original.json")
    with pytest.raises((ValueError, OSError)):
        run()


def test_legacy_midscene_creation_counts_only_with_verified_originals(tmp_path, monkeypatch):
    """Use the real publisher on pre-binding synthetic records, without a model."""
    import runpy
    from pathlib import Path
    from ui_test_core import workflow
    from ui_test_core.interactive_flow import authorized
    from ui_test_core.interactive_publish import finish

    pub = runpy.run_path(str(Path(__file__).with_name("test_interactive_publish.py")))
    load, emit = pub["load"], pub["emit"]
    plan, packets, scope = pub["fixtures"]["serial_items"](tmp_path)
    plan.update(executor="midscene")
    for group in (plan["cases"], packets, plan["order"]):
        group.insert(1, group.pop(4))
    scope.update(model_calls=20, account_ref="operator")
    for case in plan["cases"]:
        for item in case["steps"]:
            item.setdefault("permission", dict(effect="read"))
    def consent(suite, project, data, result):
        result["consent"] = dict(task_id="job", run_id=data["runId"], decisions=[], journal="local",
                                 allowed=True, stopped_before=[])
    monkeypatch.setattr(workflow, "evaluate_consent", consent)
    monkeypatch.setitem(pub["fixtures"], "serial_items", lambda root: (plan, packets, scope))
    _, folder = pub["complete"](tmp_path, "midscene", serial=True)
    # Restrict this controlled fixture to one accepted creation and its stopped read.
    end = load(folder / "interactive-end.json")
    end.update(stop="E_TEST_STOP", records=end["records"][:2])
    stop = load(folder / "interactive-02.json")
    stop["stop"] = end["stop"]
    stop["signals"]["termination"] = "cancelled"
    end["records"][1] = emit(folder, "interactive-02.json", stop)
    emit(folder, "interactive-end.json", end)
    for path in folder.glob("interactive-*0[3-9].json"):
        path.rename(tmp_path / path.name)
    for name in ("interactive-write-02.json", "interactive-result-02.json"):
        (folder / name).rename(tmp_path / name)
    cmd = load(folder / "interactive-reservation.json")
    trace = tmp_path / "临时/workflow" / cmd["run_id"]
    (trace / "task-binding.json").rename(tmp_path / "unused-marker.json")
    del cmd["task_binding"]
    dispatch = "f2284ac2-bd38-4622-876c-51861414af87"
    cmd.update(attempt=dict(task_id="job", dispatch_ref=dispatch), dispatch_ref=dispatch)
    emit(folder, "interactive-reservation.json", cmd)
    steps = authorized(plan, packets, scope, "midscene", cmd["run_id"], historical=True)
    finish(selected_suite(), tmp_path, folder, plan, steps, "midscene",
           {k: cmd[k] for k in ("request_sha256", "plan_sha256")}, scope)
    sealed = (folder / "observations.json").read_bytes()
    ref = dict(run_id=cmd["run_id"], dispatch_ref=dispatch, step_id="A03", write="create-A",
               object="generated.A", subject="First", account="Test operator", identity="First timestamp")
    link = dict(project=str(tmp_path), stage="midscene", scope=dict(scope, resume_create=ref),
                task_binding=dict(task_id="job", candidate="new"))
    prior = task_progress.prior_segment(link, preflight=True)
    assert prior and prior["segments"][0]["historical"]
    event, = prior["segments"][0]["writes"]
    assert event["state"] == "accepted" and event["id"] == ref["write"] and event["actor"] == "midscene"
    report = workflow.owned(selected_suite(), "execution-report", "task_view")
    sources = report._references(prior["segments"][0], "历史引用", tmp_path, tmp_path, False)
    assert "原写入回执" in sources and "interactive-result-01.json" in sources and "原报告 unit-run" in sources
    tail = dict(run_id="new", stage="midscene", candidate="new", steps=[], writes=[], stop="E_STOP")
    view = summarize(link["task_binding"], "midscene", prior["required"], prior["segments"]+[tail], [])
    assert view["writes"] == [event] and not view["independent"] and "A03" in view["remaining"]
    short = summarize(link["task_binding"], "midscene", prior["required"], [tail], [])
    assert task_progress.restore_lineage(link, short) == view
    assert not short["writes"]
    assert not task_progress.prior_segment(link, original_format=True)
    assert (folder / "observations.json").read_bytes() == sealed
    for key in ("subject", "step_id", "write", "object"):
        wrong = dict(link, scope=dict(scope, resume_create=dict(ref, **{key:"unrelated"})))
        with pytest.raises(ValueError):
            task_progress.prior_segment(wrong)
    (folder / "interactive-result-01.json").rename(tmp_path / "missing-original.json")
    with pytest.raises((ValueError, OSError)):
        task_progress.prior_segment(link)
