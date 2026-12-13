"""Controlled offline Chrome deliveries, read through the public Skill APIs."""
from datetime import datetime, timedelta, timezone
import json

import pytest

from ui_test_core.artifact_layout import ProjectLayout
from ui_test_core.suite import selected_suite


SCOPE = dict(project="local", project_group="local-group", product="tasks", system="query",
             environment="sandbox", module="状态查询", function="search", checkpoint="list",
             risk_level="r0-read-only", version="v1")


def deliver(project, run, *, source="Q", text="加载错误", impact="侧栏刷新",
            verdict="pending", expectation="查询完成", location="https://example.test/query",
            module="状态查询", status="passed", route="explore-chrome", update=None):
    folder = ProjectLayout(project).run_dir(route, run)
    folder.mkdir(parents=True)
    event = dict(visible=True, text=text, source=source, channel=0, node=1, at_ms=2, change="added")
    finding = dict(occurrence_id="E1", source="toast .toast", impact=impact, status=verdict,
                   recommendation="confirm", source_step_id="Q1", event_index=0)
    step = dict(step_id="Q1", status=status, action_tool="click", action="查询",
                expected_result=expectation, actual_result="查询完成", page_result=dict(status="passed"),
                feedback=dict(events=[event], expectation="observe", frame=None, binding=dict(pageId=1),
                              document=dict(timeOrigin=1), actions=[], baseline=[], channels=[dict(kind="toast")],
                              coverage=dict(started_ms=0, ended_ms=4, termination="complete")),
                findings=[finding])
    case = dict(run_id=run, case_id="C1", branch_id="main", attempt_ref="1", status="blocked",
                dispatch_count=1, browser_binding=dict(pageId=1, targetId="controlled", url=location),
                start_module=module, attempt_progress="complete", progress="complete",
                final_passed=False, steps=[step])
    now = datetime.now(timezone.utc).isoformat()
    if update:
        update(step)
    batch = dict(stage=route, run_id=run, cases=[case], started_at=now, ended_at=now)
    suite = selected_suite()
    return suite.load_package("execution-report").deliver_observations(suite, batch, folder)["stage_record"]


def decide(stage, decision="unrelated", ref="A1"):
    reviewer = selected_suite().load_package("review")
    view = reviewer.review_anomalies(stage)
    reply = dict(run_id=view["run_id"], source_sha256=view["source_sha256"],
                 group_id=view["original_groups"][0]["group_id"], displayed=["E1"], selected=["E1"],
                 revision=view["revision"], reply_id=ref, decision=decision, revise=bool(view["revision"]),
                 basis="隔离合成答复")
    return reviewer.decide_anomalies(stage, reply)


def lookup(project, run, scope=SCOPE):
    return selected_suite().load_package("experience").query(
        project=project, scope=scope, anomaly=dict(run_id=run, occurrence_id="E1"))


def remember(project, run="one", **changes):
    args = dict(project=project, scope=SCOPE, run_id=run, occurrence_id="E1", reply_id="A1",
                request_id="explicit-" + run, remember=True)
    return selected_suite().load_package("experience").remember_anomaly(**{**args, **changes})


def test_only_subsequent_observations_can_cite_an_explicitly_remembered_decision(tmp_path):
    decision = decide(deliver(tmp_path, "one"))
    deliver(tmp_path, "two")
    assert not lookup(tmp_path, "two")["records"]
    assert not (tmp_path / "reuse-experiences").exists()
    saved = remember(tmp_path)
    assert saved == remember(tmp_path)
    assert not lookup(tmp_path, "two")["records"]
    stage = deliver(tmp_path, "three")
    before = {f: f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()}
    result = lookup(tmp_path, "three")
    record, = result["records"]
    assert record["source"]["run_id"] == "one" and record["source"]["reply_id"] == "A1"
    assert record["decision"] == decision["effective"]["E1"]["decision"] == "unrelated"
    assert record["scope"] == SCOPE and record["match"]["phenomenon"] == "加载错误"
    assert result["current"]["status"] == "pending" and result["advisory_only"]
    assert result["business_attempts_added"] == 0
    assert {f: f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()} == before
    assert selected_suite().load_package("review").review_anomalies(stage)["summary"]["passed"] == 0


def test_explicit_scope_decision_and_source_are_required(tmp_path):
    stage = deliver(tmp_path, "one")
    for decision in ("defer", "request_evidence", "unrelated"):
        if decision != "unrelated":
            decide(stage, decision, decision)
            with pytest.raises(ValueError):
                remember(tmp_path, reply_id=decision)
        else:
            decide(stage, "unrelated")
    for change in (dict(remember=False), dict(remember=1), dict(reply_id="other"),
                   dict(request_id=""), dict(request_id="https://example.test"),
                   dict(scope=dict(SCOPE, version="unknown")), dict(scope=dict(SCOPE, module="other")),
                   dict(scope=dict(SCOPE, valid_until="2020-01-02T00:00:00Z")),
                   dict(scope=dict(SCOPE, valid_until="2028-01-02"))):
        with pytest.raises(ValueError):
            remember(tmp_path, **change)
    for field in SCOPE:
        with pytest.raises(ValueError):
            remember(tmp_path, scope={k: v for k, v in SCOPE.items() if k != field})
    assert not (tmp_path / "reuse-experiences").exists()
    remember(tmp_path)
    decide(stage, "defect", "correction")
    deliver(tmp_path, "next")
    assert lookup(tmp_path, "next")["reasons"] == ["source-decision-changed"]
    assert not lookup(tmp_path, "next")["records"]
    with pytest.raises(ValueError):
        remember(tmp_path)


def test_match_conditions_expiry_and_current_findings(tmp_path):
    decide(deliver(tmp_path, "one"))
    remember(tmp_path)
    deliver(tmp_path, "next")
    for key in SCOPE:
        for changed in (dict(SCOPE, **{key: "other"}), {k: v for k, v in SCOPE.items() if k != key}):
            result = lookup(tmp_path, "next", changed)
            assert not result["records"] and result["reasons"], (key, changed)
    for index, changes in enumerate((dict(source="save"), dict(text="服务器拒绝"), dict(impact="影响保存"),
                                     dict(location="https://other.test/query"), dict(module="其他"),
                                     dict(expectation="全程不得报错"), dict(status="failed"),
                                     dict(verdict="failed"), dict(source=None), dict(impact="影响待核"))):
        run = f"change-{index}"
        deliver(tmp_path, run, **changes)
        result = lookup(tmp_path, run)
        assert not result["records"] and result["reasons"], changes
        if changes.get("verdict") == "failed":
            assert result["current"]["status"] == "failed"
    assert not lookup(tmp_path, "one")["records"]


def test_conflicts_explicit_deadline_and_invalid_history(tmp_path):
    deadline = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    limited = dict(SCOPE, valid_until=deadline)
    del limited["version"]
    decide(deliver(tmp_path, "one"))
    remember(tmp_path, scope=limited)
    stage = deliver(tmp_path, "two")
    assert len(lookup(tmp_path, "two", limited)["records"]) == 1
    decide(stage, "defect")
    remember(tmp_path, "two", scope=limited)
    deliver(tmp_path, "three")
    result = lookup(tmp_path, "three", limited)
    assert not result["records"] and "conflicting-decisions" in result["reasons"]
    path = next((tmp_path / "reuse-experiences/anomalies").glob("*.json"))
    entry = json.loads(path.read_bytes())
    entry["decision"] = "unrelated"
    entry["remembered_at"] = "2000-01-01T00:00:00Z"
    path.write_text(json.dumps(entry), "utf8")
    broken = lookup(tmp_path, "three", limited)
    assert not broken["records"] and broken["reasons"]


def test_fresh_cli_project_copy_and_missing_source(tmp_path):
    from pathlib import Path
    import shutil
    import subprocess
    import sys

    project = tmp_path / "a"
    project.mkdir()
    stage = Path(deliver(project, "one"))
    decide(stage)
    remember(project)
    deliver(project, "two")
    request = tmp_path / "request.json"
    request.write_text(json.dumps(dict(project=str(project), scope=SCOPE,
                                       anomaly=dict(run_id="two", occurrence_id="E1"))), "utf8")
    entry = selected_suite().root / "scripts/ui_test_suite.py"
    result = json.loads(subprocess.check_output([sys.executable, "-B", str(entry),
                                                "experience", "--input", str(request)]))
    assert result["calls"] == ["experience"] and result["business_attempts_added"] == 0
    assert result["records"][0]["source"]["run_id"] == "one"
    other = shutil.copytree(project, tmp_path / "b")
    assert not lookup(other, "two")["records"]
    source = stage.with_name("anomaly-decisions.json")
    source.rename(source.with_suffix(".unavailable"))
    assert not lookup(project, "two")["records"]


def test_an_expired_record_cannot_be_extended_at_lookup(tmp_path):
    # Stand-in for elapsed wall time. Keep every source file intact.
    from unittest.mock import patch
    import importlib

    decide(deliver(tmp_path, "one"))
    expires = datetime.now(timezone.utc) + timedelta(days=1)
    remember(tmp_path, scope=dict(SCOPE, valid_until=expires.isoformat()))
    deliver(tmp_path, "two")
    assert lookup(tmp_path, "two")["records"]

    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return expires.astimezone(tz)

    package = selected_suite().load_package("experience")
    module = importlib.import_module(package.__name__ + ".anomaly_experience")
    with patch.object(module, "datetime", Later):
        result = lookup(tmp_path, "two", dict(SCOPE, valid_until=(expires + timedelta(days=1)).isoformat()))
        assert result["reasons"] == ["expired"] and not result["records"]


def test_legacy_scope_is_preserved_but_not_combined_with_current_fields(tmp_path):
    import hashlib
    decide(deliver(tmp_path, "one"))
    remember(tmp_path)
    deliver(tmp_path, "two")
    path, = (tmp_path / "reuse-experiences/anomalies").glob("*.json")
    entry = json.loads(path.read_bytes())
    entry.pop("sha256")
    entry["scope"] = {k: SCOPE[k] for k in ("project", "environment", "module", "version")}
    entry["sha256"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
    path.write_bytes(json.dumps(entry).encode())
    before = path.read_bytes()
    result = lookup(tmp_path, "two")
    assert not result["records"] and "incomplete-scope" in result["reasons"]
    assert path.read_bytes() == before


@pytest.mark.parametrize("route", ["midscene", "explore-chrome"])
def test_same_route_memory_requires_concordant_evidence(tmp_path, route):
    decide(deliver(tmp_path, "one", route=route))
    deliver(tmp_path, "before", route=route)
    assert not lookup(tmp_path, "before")["records"]
    with pytest.raises(ValueError, match="explicit-request-required"):
        remember(tmp_path, remember=1)
    remember(tmp_path)
    deliver(tmp_path, "after", route=route)
    entry, = lookup(tmp_path, "after")["records"]
    assert entry["source"]["reply_id"] == "A1"
    assert not lookup(tmp_path, "after", dict(SCOPE, environment="live"))["records"]
    for i, changes in enumerate((
        dict(expectation="另一个要求"), dict(location="https://other.test/query"),
        dict(update=lambda s: s.update(readback={"status": "failed"})),
        dict(update=lambda s: s["feedback"]["document"].update(url="https://other.test/query")),
        dict(update=lambda s: s["feedback"]["coverage"].update(gap="lost")),
        dict(update=lambda s: s.update(interface_result={"status": "failed"})),
        dict(update=lambda s: s.update(write_state="write_outcome_unknown")),
        dict(update=lambda s: s.update(expected_result=None)),
        dict(update=lambda s: s["feedback"]["events"][0].update(visible=False)),
    )):
        run = f"changed-{i}"
        deliver(tmp_path, run, route=route, **changes)
        result = lookup(tmp_path, run)
        assert not result["records"] and result["reasons"], i
