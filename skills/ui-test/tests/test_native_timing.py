"""Native evidence must belong to the current observation, including reopened runs."""
import json
from hashlib import sha256

import pytest

from ui_test_core.native_results import verify_native, qualified_ids


def stamp(seconds):
    return f"2025-01-01T00:00:{seconds:02}.000Z"


def sample(root, kind, *, start=5, end=6, query_start=3):
    chrome = kind.startswith("chrome")
    stage, actor = ("explore-chrome", "codex") if chrome else ("midscene", "midscene")
    case = dict(case_id="C", branch_id="main", attempt_ref="one", run_id="R")
    spec = dict(id="title", area="Details", target="Title", expected="Same")
    if kind == "structured":
        spec["source"] = "midscene-assert"
    task = dict(tool="take_snapshot" if chrome else "aiAssert", result_id="title",
                started_at=stamp(start), ended_at=stamp(end), execution_ref="read",
                task_ref="t", request_id="r", passed=True, demand_sha256="1"*64)
    step = dict(step_id="S", verification_actor=actor, started_at=stamp(1), ended_at=stamp(9),
                checks=[dict(id="title", kind="native", actor=actor, phase="after", at=stamp(7))],
                action_receipt_ref="action", subactions=[dict(dispatched=True, action_receipt_ref="action",
                evidence=dict(ended_at=stamp(2)))], native_trace=[task])
    fact = dict(step_id="S", case_id="C", branch_id="main", attempt_id="one", run_id="R", id="title",
                area="Details", label="Title", ready=True, controls=1, verification_actor=actor,
                strategy="explore-chrome" if chrome else "explore", value="Same", assertion=task)
    if not chrome:
        fact["action_receipt_ref"] = "action"
    if kind == "query":
        fact["query"] = dict(tool="aiQuery", result_id="title", request_id="q", task_ref="tq",
                             execution_ref="eq", started_at=stamp(query_start), ended_at=stamp(4))
        step["native_trace"].insert(0, fact["query"])
    raw = json.dumps([fact]).encode()
    (root / "fact.json").write_bytes(raw)
    row = dict(status="passed", result_id="title", expected="Same", actual="Same", ownership="label",
               assertion=task, verification_actor=actor,
               evidence=dict(pointer="/0/value", file="fact.json", sha256=sha256(raw).hexdigest()))
    if "source" in spec:
        row["source"] = spec["source"]
    plan = dict(step_id="S", result_checks=[spec])
    step["results"] = [row]
    case["planned_steps"] = [plan]
    return stage, case, step, plan, spec, row, root


@pytest.mark.parametrize("kind", ["structured", "query", "chrome"])
@pytest.mark.parametrize("start,end", [(0, 1), (1, 5), (7, 8), (9, 10), (6, 5)])
def test_reopen_excludes_wrong_observation_time(tmp_path, kind, start, end):
    verify_native(*sample(tmp_path, kind))
    args = sample(tmp_path, kind, start=start, end=end)
    with pytest.raises(ValueError):
        verify_native(*args)
    assert not qualified_ids(*args[:4], tmp_path)


def test_query_must_also_follow_the_action_and_match_the_original_trace(tmp_path):
    with pytest.raises(ValueError):
        verify_native(*sample(tmp_path, "query", query_start=0))
    args = sample(tmp_path, "query")
    trace = args[2]["native_trace"]
    trace[0] = dict(trace[0], task_ref="wrong")
    with pytest.raises(ValueError):
        verify_native(*args)


@pytest.mark.parametrize("fault", ["valid", "prior", "foreign", "other-page", "source-changed",
                                  "changed-clock", "wrong-snapshot", "before-action", "read-only", "missing"])
def test_chrome_host_record_binds_the_actual_snapshot_clock(tmp_path, fault):
    stage, case, step, plan, spec, row, root = sample(tmp_path, "chrome")
    case["browser_binding"] = dict(pageId=2)
    snap = "uid=2 textbox Title value=Same"
    trace = dict(native_version=2, tool="take_snapshot", execution_ref="mcp-16",
                 action_receipt_ref="action", host=dict(source="chrome-devtools-mcp", version="1"),
                 pageId=2, snapshot_sha256=sha256(snap.encode()).hexdigest())
    if fault == "read-only":
        trace["action_receipt_ref"] = trace["execution_ref"]
        step.update(subactions=[], action_receipt_ref=None)
    start = 0 if fault == "prior" else 1 if fault == "before-action" else 5
    raw = dict(content=[dict(type="text", text=snap)])
    source = dict(name="take_snapshot", ref="mcp-16", started_at=stamp(start), ended_at=stamp(6),
                  args=dict(pageId=2), raw=raw)
    line = json.dumps(source).encode()
    record = dict(ref=source["ref"], tool=source["name"], started_at=source["started_at"],
                  ended_at=source["ended_at"], args=source["args"], raw=raw, pageId=2, run_id="R",
                  source=dict(file="official.jsonl", line=1, line_sha256=sha256(line).hexdigest()))
    if fault == "foreign":
        record["run_id"] = "other"
    if fault == "other-page":
        record["pageId"] = 3
    if fault == "changed-clock":
        record["started_at"] = stamp(4)
    if fault == "wrong-snapshot":
        trace["snapshot_sha256"] = "0" * 64
    if fault != "missing":
        (root / "mcp-16").write_text(json.dumps(record), encoding="utf8")
    (root / "official.jsonl").write_bytes(line + (b" " if fault == "source-changed" else b"") + b"\n")
    row["assertion"] = dict(trace, passed=True)
    step["native_trace"] = trace
    file = root / "fact.json"
    fact, = json.loads(file.read_bytes())
    fact["assertion"] = row["assertion"]
    file.write_text(json.dumps([fact]), encoding="utf8")
    row["evidence"]["sha256"] = sha256(file.read_bytes()).hexdigest()
    eligible = qualified_ids(stage, case, step, plan, root)
    assert eligible == ({"title"} if fault in {"valid", "read-only"} else set())


def test_old_trace_cannot_be_replaced_with_a_newer_assertion(tmp_path):
    args = sample(tmp_path, "chrome")
    trace = args[2]["native_trace"]
    trace[0] = dict(trace[0], started_at=stamp(0), ended_at=stamp(1))
    assert not qualified_ids(*args[:4], tmp_path)


def test_midscene_time_order_survives_a_pre_action_baseline(tmp_path):
    args = sample(tmp_path, "query")
    trace = args[2]["native_trace"]
    trace.insert(0, dict(trace[0], phase="before", started_at=stamp(1), ended_at=stamp(2),
                         execution_ref="before", task_ref="before", request_id="before"))
    verify_native(*args)
    with pytest.raises(ValueError):
        verify_native(*sample(tmp_path, "query", start=3, end=5))


@pytest.mark.parametrize("kind", ["structured", "query", "chrome"])
def test_reopened_task_cannot_predate_a_restored_view(tmp_path, kind):
    args = sample(tmp_path, kind)
    args[2]["limited_reads"] = [dict(result_id="title", outcome="restored", ended_at=stamp(6))]
    assert not qualified_ids(*args[:4], tmp_path)


def test_tool_only_trace_leaves_a_gap_but_can_still_be_published(tmp_path):
    from ui_test_core.case_results import validate_results
    stage, case, step, plan, spec, row, root = sample(tmp_path, "query")
    case["original_requirements"] = dict(version="1.3")
    file = root / "fact.json"
    fact, = json.loads(file.read_bytes())
    del fact["query"]
    step["native_trace"] = [dict(tool="aiQuery", result_id="title")]
    row["assertion"] = fact["assertion"] = dict(tool="aiAssert", execution_ref="legacy", passed=True)
    file.write_text(json.dumps([fact]), encoding="utf8")
    row["evidence"]["sha256"] = sha256(file.read_bytes()).hexdigest()
    validate_results(plan, step, root, case)
    assert qualified_ids(stage, case, step, plan, root) == set()
    assert row["status"] == "passed"


@pytest.mark.parametrize("kind", ["query", "chrome"])
def test_removing_trace_and_clock_does_not_bypass_a_recorded_window(tmp_path, kind):
    stage, case, step, plan, spec, row, root = sample(tmp_path, kind)
    file = root / "fact.json"
    fact, = json.loads(file.read_bytes())
    fact.pop("query", None)
    del step["native_trace"]
    row["assertion"] = fact["assertion"] = dict(tool=row["assertion"]["tool"], execution_ref="ref", passed=True)
    file.write_text(json.dumps([fact]), encoding="utf8")
    row["evidence"]["sha256"] = sha256(file.read_bytes()).hexdigest()
    assert not qualified_ids(stage, case, step, plan, root)
