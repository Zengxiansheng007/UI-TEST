"""Controlled readback originals. No page actions, requests, or model calls."""
import copy
from hashlib import sha256
import json

import pytest

from ui_test_core.artifact_layout import ProjectLayout

from ui_test_core.task_progress import UNKNOWN_EFFECT, summarize, progress
from ui_test_core.suite import selected_suite
from ui_test_core import task_progress


@pytest.fixture(scope="module", autouse=True)
def _load_report_before_stubbing_predecessors():
    # Package imports bind the verifier once. Never cache a test's temporary
    # prior_segment in the report reader used by subsequent tests.
    selected_suite().load_package("execution-report")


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


def _legacy_creation(tmp_path, monkeypatch):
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
    _, later, resumed = pub["fixtures"]["resume_items"](tmp_path)
    scope.update(account_ref="operator", poc=resumed["poc"])
    scope.pop("model_calls")
    for packet in packets:
        packet["scope"]["poc"] = resumed["poc"]
        packet["evidence_policy"] = later[0]["evidence_policy"]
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
    return pub, folder, sealed, scope, ref, link


def test_legacy_midscene_creation_counts_only_with_verified_originals(tmp_path, monkeypatch):
    from ui_test_core import workflow
    pub, folder, sealed, scope, ref, link = _legacy_creation(tmp_path, monkeypatch)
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


def test_unknown_locator_and_its_verified_fulfillment_count_once(tmp_path, monkeypatch):
    """Only the ledger verifier can establish cancellation. Raw receipts and the old stop survive."""
    from types import SimpleNamespace
    import subprocess
    new = ProjectLayout(tmp_path).run_dir("midscene", "fulfilled")
    new.mkdir(parents=True)
    binding = dict(task_id="job", candidate="v")
    owner = dict(case_id="B", branch_id="main", case_version="1")
    ref = dict(step_id="B03", write="create-B", run_id="cancelled", dispatch_ref="previous", subject="Second",
               check="read-check/check-03/B.json", sha256="a"*64)
    target = dict(object="generated.B", effect="create")
    scope = dict(write_targets={"create-B":target}, resume_cancelled=ref, resume_create=dict(run_id="first"))
    event = dict(id="create-B", run_id="cancelled", step_id="B03", actor="midscene", **target,
                 state="unknown", initial="unknown")
    previous = dict(run_id="cancelled", stage="midscene", candidate="v", steps=[], writes=[event],
                    stop="E_MIDSCENE_UNCONFIRMED")
    prior = summarize(binding, "midscene", {"B03":owner}, [previous], [])
    before = copy.deepcopy(prior)
    monkeypatch.setattr(task_progress, "prior_segment", lambda h, **kw:prior)
    attempt = dict(task_id="job", run_id="fulfilled", previous_ref="previous", dispatch_ref="current", scope=scope)
    h = dict(stage="midscene", task_binding=binding, project=str(tmp_path), run_id="fulfilled", scope=scope,
             attempt=attempt, plan="midscene-plan.json", request_sha256="r", plan_sha256="p", dispatch_ref="current")
    row = dict(step_id="B03", phase="test", sequence=1, action_actor="midscene", source_record={},
               write=dict(id="create-B", subject="Second", outcome="accepted"), write_state="accepted")
    batch = dict(cases=[dict(owner, attempt_ref="next", steps=[row])], stop=None)
    plan = dict(executor="midscene", cases=batch["cases"])
    def run():
        return progress(selected_suite(), new, h, plan, batch)

    with pytest.raises(ValueError):
        run()  # No cancellation journal or empty lookup.

    timeouts = []
    def timed_out(*args, **kwargs):
        timeouts.append(kwargs["timeout"])
        raise subprocess.TimeoutExpired("node", kwargs["timeout"])
    monkeypatch.setattr(subprocess, "run", timed_out)
    with pytest.raises(ValueError, match="TASK_SOURCE"):
        run()
    # The same verifier is reached during offline expansion of an old short edition.
    # Its timeout must withhold credit without aborting the report.
    def save(name, item):
        data = json.dumps(item).encode()
        (new / name).write_bytes(data)
        return sha256(data).hexdigest()
    header = dict(h, plan_sha256=save("midscene-plan.json", plan))
    tail = task_progress.current_segment(selected_suite(), new, header, plan, batch)
    short = summarize(binding, "midscene", {"B03":owner}, [tail], [])
    sealed = dict(batch, stage="midscene", run_id="fulfilled", plan_sha256=header["plan_sha256"],
                  request_sha256="r", task_progress=short,
                  source_files={"interactive-reservation.json": save("interactive-reservation.json", header)})
    save("observations.json", sealed)
    (new / ".midscene-projection.sha256").write_text(sha256(json.dumps(sealed, sort_keys=True).encode()).hexdigest())
    with monkeypatch.context() as legacy:
        legacy.setattr(task_progress, "prior_segment", lambda *a, **kw: dict(
            prior, segments=[dict(previous, historical=True, candidate=None)]))
        result = selected_suite().load_package("execution-report").task_edition(sealed, new, [])
        assert result["source_unavailable"] and not result["independent"]
        assert "不能据此续验" in result["limitations"][-1]
        assert result["writes"] == short["writes"] and timeouts == [90, 90]
    (new / ".midscene-projection.sha256").unlink()

    def checked(args, **kwargs):
        assert json.loads(kwargs["input"]) == attempt and str(tmp_path) in args
        return SimpleNamespace(returncode=0, stdout=b"true")
    monkeypatch.setattr(subprocess, "run", checked)
    view = run()
    assert prior == before and view["segments"][0] == previous
    assert [(w["run_id"], w["state"]) for w in view["writes"]] == [("fulfilled", "accepted")]
    assert UNKNOWN_EFFECT not in view["limitations"]
    row.update(write_state="unknown")
    assert UNKNOWN_EFFECT in run()["limitations"]
    for key, value in (("actor", "none"), ("state", "accepted"), ("id", "other"), ("step_id", "other")):
        saved, event[key] = event[key], value
        with pytest.raises(ValueError):
            run()
        event[key] = saved
    del scope["resume_cancelled"]
    with pytest.raises(ValueError, match="TASK_DUPLICATE"):
        run()


@pytest.mark.parametrize("bound", [True, False])
def test_resume_from_a_short_cancelled_projection_recovers_first_original(tmp_path, monkeypatch, bound):
    from ui_test_core import workflow
    from ui_test_core.interactive_flow import authorized
    from ui_test_core.interactive_publish import finish

    pub, first, frozen, _, created, link = _legacy_creation(tmp_path, monkeypatch)
    emit, load = pub["emit"], pub["load"]
    plan, packets, scope = pub["fixtures"]["resume_items"](tmp_path)
    scope.update(resume_create=created, account_ref="operator")
    plan["run_id"] = "interrupted"
    for packet in packets:
        packet["run"]["run_id"] = plan["run_id"]
    cancelled = dict(run_id=plan["run_id"], dispatch_ref="2329c23d-044b-417d-b04c-ae92784dc898",
                     step_id="B03", write="create-B", subject="Second",
                     check="read-check/check-03/B.json", sha256="a"*64)

    def consent(suite, project, data, result):
        attempt = dict(task_id="job", run_id="interrupted", scope=scope, executor="midscene", mode="interactive",
                       serial_batch=True, previous_ref=created["dispatch_ref"], dispatch_ref=cancelled["dispatch_ref"],
                       files=data["execution"]["explore"]["files"], decisions=[], request_sha256=result["request_sha256"])
        result["consent"] = dict(task_id="job", run_id="interrupted", decisions=[], journal="local",
                                 allowed=True, stopped_before=[], attempt=attempt)
    monkeypatch.setattr(workflow, "evaluate_consent", consent)
    monkeypatch.setitem(pub["fixtures"], "serial_items", lambda root: (plan, packets, scope))
    _, folder = pub["complete"](tmp_path, "midscene", serial=True, unknown=True)
    end = load(folder / "interactive-end.json")
    (folder / "interactive-02.json").rename(tmp_path / "unused-tail.json")
    row = load(folder / "interactive-01.json")
    row["stop"] = end["stop"] = "E_MIDSCENE_UNCONFIRMED"
    row["write"]["traffic"] = row["signals"]["traffic"] = []
    action = row["actions"][-1]
    action.update(disposition="unknown", dispatched=False)
    receipt = action["evidence"]["receipt"]
    receipt.pop("hit")
    receipt.update(verified=False, returned=False, model_stop="PRIORITY_UNVERIFIED")
    receipt["locate"]["status"] = "failed"
    receipt["execution"].update(status="cancelled", start_ms=None, end_ms=None)
    raw = {k: v for k, v in receipt.items() if k not in ("ref", "sha256")}
    receipt["sha256"] = emit(folder, receipt["ref"], raw)["sha256"]
    end["records"][0] = emit(folder, "interactive-01.json", row)
    emit(folder, "interactive-end.json", end)
    cmd = load(folder / "interactive-reservation.json")
    if not bound:
        del cmd["task_binding"]
        emit(folder, "interactive-reservation.json", cmd)
        (tmp_path / "临时/workflow/interrupted/task-binding.json").rename(tmp_path / "unused-second.json")
    steps = authorized(plan, packets, scope, "midscene", cmd["run_id"], historical=True)
    with monkeypatch.context() as old:
        # Earlier releases dropped the unbound first segment. Seal that exact format.
        old.setattr(task_progress, "prior_segment", lambda h, **kwargs:{})
        finish(selected_suite(), tmp_path, folder, plan, steps, "midscene",
               {k:cmd[k] for k in ("request_sha256", "plan_sha256")}, scope)
    short = (folder / "observations.json").read_bytes()
    continuation = dict(link, scope=dict(scope, resume_cancelled=cancelled))
    prior = task_progress.prior_segment(continuation, preflight=True)
    assert [s["run_id"] for s in prior["segments"]] == ["unit-run", "interrupted"]
    assert prior["segments"][0]["historical"] and prior["segments"][0]["candidate"] is None
    assert prior["segments"][0]["writes"][0]["receipt"]["file"] == "interactive-result-01.json"
    assert prior["segments"][1]["writes"][0]["state"] == "unknown"
    assert (folder / "observations.json").read_bytes() == short
    assert (first / "observations.json").read_bytes() == frozen
    if not bound:
        _check_historical_report(tmp_path, prior, continuation, folder, pub)
    changed = dict(scope, resume_create=dict(created, identity="unrelated"), resume_cancelled=cancelled)
    with pytest.raises(ValueError):
        task_progress.prior_segment(dict(link, scope=changed))
    (first / "interactive-result-01.json").rename(tmp_path / "missing.json")
    with pytest.raises((ValueError, OSError)):
        task_progress.prior_segment(continuation)


def _check_historical_report(root, prior, h, cancelled, pub):
    # Two real pre-binding publications above, then a controlled sealed tail.
    from ui_test_core.workflow import owned
    from pathlib import Path
    import runpy
    suite = selected_suite()
    reports = suite.load_package("execution-report")
    emit, load = pub["emit"], pub["load"]
    run, stage = "tail", "midscene"
    folder = ProjectLayout(root).reserve_run(stage, run, exclusive=True)
    helpers = runpy.run_path(str(Path(__file__).parents[2] / "review/tests/test_decisions.py"))
    case = helpers["sample"](2, verdict=None)
    case.update(run_id=run, attempt_ref=run)
    plan = emit(folder, "midscene-plan.json", dict(cases=[dict(steps=[dict(step_id="Q1", actions=[])])]))
    identity = dict(stage=stage, run_id=run, plan_sha256=plan["sha256"], request_sha256="b"*64)
    reservation = emit(folder, "interactive-reservation.json", dict(h, attempt=dict(task_id="job"), **identity))
    tail = dict(identity, candidate=h["task_binding"]["candidate"], plan=plan["file"],
                steps=[], writes=[], stop="E_TEST_STOP")
    view = summarize(h["task_binding"], stage, prior["required"], prior["segments"] + [tail], [])
    batch = dict(identity, cases=[case], task_progress=view, source_files={reservation["file"]:reservation["sha256"]})
    (folder / ".midscene-projection.sha256").write_text(sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest())
    trace = root / "临时/workflow" / run
    trace.mkdir(parents=True)
    emit(trace, "task-binding.json", h["task_binding"])
    delivery = reports.deliver_observations(suite, batch, folder)

    def check(damaged):
        reports.rebuild_daily(Path(delivery["stage_record"]))
        current = load(folder / "execution-summary.json")["task_progress"]
        assert bool(current.get("source_unavailable")) is damaged, current["limitations"]
        assert not current["independent"] and not current["checked"] and current["writes"] == view["writes"]
        doc = Path(delivery["report_html"]).read_text("utf8")
        assert ("原件或分段归属无法核实" in doc) is damaged
        if not damaged:
            assert "原报告 unit-run" in doc and "原报告 interrupted" in doc and "原写入回执" in doc
        suite.load_package("run-catalog").refresh_catalog(root)
        lookup = owned(suite, "run-catalog", "lookup").lookup
        assert lookup(root, stage=run, read_only=True)["matches"][0]["task_progress"] == current

    check(False)
    for original in (cancelled / "interactive-01.json",
                     ProjectLayout(root).run_dir(stage, "unit-run") / "interactive-result-01.json"):
        saved = original.read_bytes()
        try:
            original.write_bytes(b"{}")
            check(True)
        finally:
            original.write_bytes(saved)
    check(False)
