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
    emit(old, source["file"], dict(raw, write=None))
    with pytest.raises(ValueError):
        run()
