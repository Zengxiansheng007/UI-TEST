"""Full Packet and reservation checks for confirmed POC business originals."""
import runpy
from pathlib import Path

import pytest

fixtures = runpy.run_path(str(Path(__file__).with_name("test_interactive.py")))
example, execute = fixtures["example"], fixtures["execute"]
from ui_test_core.packet_validator import validate_packet

build = runpy.run_path(str(Path(__file__).resolve().parents[2] / "plan/scripts/build_plan.py"))["build"]
POLICY = dict(screenshot_on_ui_change=True, business_values="poc-original", credential_isolation=True)


def inputs(root):
    plan, packets, scope = example(root, "midscene")
    project = packets[0]["scope"]
    scope["poc"] = dict(source="confirmed-test-data", **{k: project[k] for k in
                        ("project_group", "product", "system", "environment")})
    for packet in packets:
        packet["scope"]["poc"] = scope["poc"].copy()
        packet["evidence_policy"] = POLICY.copy()
    return plan, packets, scope


def approved(root, items):
    plan, packets, scope = items
    grants = {}
    for case in plan["cases"]:
        for step in case["steps"]:
            permission = dict(project="Synthetic", environment="test", entry="https://example.invalid/",
                              account="owner", role="reader", module="applications", effect="read",
                              object="current", recovery="stop", delivery="local")
            if step["actions"]:
                permission.update(effect="approve" if step["step_id"] == "confirm" else "create", count=1,
                                  provider="sample", model="fixture", fallback="none", proxy="direct",
                                  destination="fixture", cost="zero", viewport="sample", data="sample")
            grants[step["step_id"]] = step["permission"] = permission
    config = root / "ui-test.project.yaml"
    if not config.exists():
        config.write_text("name: example", encoding="utf8")
    return execute(root, items, consent=dict(task_id="synthetic", instruction=dict(
        mode="explore", source="user", ref="initial", text="Verify the synthetic cases.",
        requested=grants, decisions=grants)))


def test_unapproved_originals_cannot_reserve_even_when_both_consent_inputs_are_missing(tmp_path):
    result = execute(tmp_path, inputs(tmp_path))
    assert result["status"] == "stopped" and "exploration_handoff" not in result
    assert not list(tmp_path.glob("运行/*"))


def test_original_values_move_from_plan_to_the_approved_exploration(tmp_path):
    plan, packets, scope = inputs(tmp_path)
    packet = packets[0]
    source = {**packet, **packet["handoff"]}
    source.pop("evidence_policy")
    built, questions = build(source)
    assert not questions, questions
    assert built["evidence_policy"] == POLICY
    assert not validate_packet(built)
    packets[0] = built
    assert approved(tmp_path, (plan, packets, scope))["exploration_handoff"]["scope"]["poc"] == scope["poc"]


@pytest.mark.parametrize("change", ["mixed", "project", "production", "unknown", "unbound", "mask", "secret"])
def test_invalid_policy_stops_before_any_reservation(tmp_path, change):
    plan, packets, scope = inputs(tmp_path)
    policy = packets[0]["evidence_policy"]
    if change == "mixed":
        packets[1]["scope"].pop("poc")
        packets[1]["evidence_policy"] = {"screenshot_on_ui_change": True, "redaction_required": True}
    elif change == "project":
        scope["poc"]["product"] = "different"
    elif change == "production":
        packets[0]["scope"]["environment"] = "production"
    elif change == "unknown":
        packets[0]["scope"]["poc"]["source"] = "unknown"
    elif change == "unbound":
        scope.pop("poc")
    elif change == "mask":
        policy["redaction_required"] = True
    else:
        policy["credential_isolation"] = False
    result = approved(tmp_path, (plan, packets, scope))
    assert result["status"] == "stopped" and "exploration_handoff" not in result
    assert not list(tmp_path.glob("运行/*"))


@pytest.mark.parametrize("fault", ["ok", "unreviewed", "unreviewed-disk", "production", "other", "unknown", "non-poc", "recovery", "read-secret", "transient",
                                  "withdrawn", "during-prepare"])
def test_runtime_checks_live_identity_and_isolation_before_capturing(tmp_path, fault):
    import json
    import subprocess

    plan, packets, scope = inputs(tmp_path)
    plan.pop("linked_call")
    plan["cases"] = plan["cases"][:1]
    plan["order"] = ["read"]
    plan["cases"][0]["steps"] = plan["cases"][0]["steps"][:1]
    packets[0]["steps"] = packets[0]["steps"][:1]
    packets[0]["scope"]["risk_level"] = packets[0]["risk_level"] = "r0-read-only"
    scope["writes"] = []
    request = plan, packets[:1], scope
    row = approved(tmp_path, request)["exploration_handoff"]
    stats = json.loads(subprocess.check_output(["node", str(Path(__file__).with_name("poc_sample.cjs")),
                                                row["output"], fault]))
    assert not stats["unsafe"]
    if fault in ("ok", "unreviewed", "unreviewed-disk"):
        assert stats["original"] and stats["captures"] == 1 and stats["reviewed"] == int(fault == "ok")
    else:
        assert stats["stop"] and stats["captures"] == stats["reviewed"] == stats["actions"] == 0
        assert stats["missing"] and stats["read"] == int(fault == "read-secret")
    if fault in ("withdrawn", "during-prepare"):
        assert stats["stop"] == "E_CONSENT_REVOKED"
        assert stats["prepared"] == int(fault == "during-prepare")
        return
    finished = approved(tmp_path, request)
    assert "report" in finished["deliveries"]["explore"], finished
    html = Path(finished["deliveries"]["explore"]["report"]).read_text(encoding="utf8")
    if fault in ("ok", "unreviewed", "unreviewed-disk"):
        assert "林沐 · 试验任务 007 · 张**" in html and "受控值一致" not in html
        if fault == "unreviewed-disk":
            assert not stats["stop"] and stats["missing"] and "ENOSPC" in html
            assert "业务通过 1 · 截图待补 1 例 · 报告质量未通过" in html
    else:
        assert finished["status"] == "stopped" and "未能" in html


@pytest.mark.parametrize("fault,stop,timeouts", [
    ("slow-once", None, 1),
    ("slow-twice", "E_INTERACTIVE_POC_TIMEOUT", 2),
    ("withdraw-slow", "E_CONSENT_REVOKED", 1),
    ("leave-slow", "E_INTERACTIVE_POC_SCOPE", 1),
])
def test_business_page_retry_is_read_only_and_bounded(tmp_path, fault, stop, timeouts):
    import json
    import subprocess

    plan, packets, scope = inputs(tmp_path)
    plan.pop("linked_call")
    plan.update(cases=plan["cases"][:1], order=["read"])
    plan["cases"][0]["steps"] = plan["cases"][0]["steps"][:1]
    packets[0]["steps"] = packets[0]["steps"][:1]
    packets[0]["scope"]["risk_level"] = packets[0]["risk_level"] = "r0-read-only"
    scope["writes"] = []
    items = plan, packets[:1], scope
    output = approved(tmp_path, items)["exploration_handoff"]["output"]
    host = Path(__file__).with_name("poc_sample.cjs")
    stats = json.loads(subprocess.check_output(["node", str(host), output, fault], timeout=30))
    assert not stats["unsafe"] and stats["prepared"] == 1 and stats["actions"] == 0
    assert stats["stop"] == stop and stats["timeouts"] == timeouts
    assert stats["captures"] == stats["reviewed"] == stats["read"] == int(stop is None)
    if fault != "withdraw-slow":
        finish = approved(tmp_path, items)
        batch = json.loads((Path(output) / "observations.json").read_bytes())
        step = batch["cases"][0]["steps"][0]
        assert step.get("surface_retries", 0) == int(fault != "leave-slow")
        assert Path(finish["deliveries"]["explore"]["report"]).is_file()
        assert stats["original"] == (stop is None)
