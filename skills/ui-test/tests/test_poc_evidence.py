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
    assert execute(tmp_path, (plan, packets, scope))["exploration_handoff"]["scope"]["poc"] == scope["poc"]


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
    result = execute(tmp_path, (plan, packets, scope))
    assert result["status"] == "stopped" and "exploration_handoff" not in result
    assert not list(tmp_path.glob("运行/*"))


@pytest.mark.parametrize("fault", ["ok", "production", "other", "unknown", "non-poc", "recovery", "read-secret", "transient"])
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
    row = execute(tmp_path, request)["exploration_handoff"]
    stats = json.loads(subprocess.check_output(["node", str(Path(__file__).with_name("poc_sample.cjs")),
                                                row["output"], fault]))
    assert not stats["unsafe"]
    if fault == "ok":
        assert stats["original"] and stats["captures"] == stats["reviewed"] == 1
    else:
        assert stats["stop"] and stats["captures"] == stats["reviewed"] == stats["actions"] == 0
        assert stats["missing"] and stats["read"] == int(fault == "read-secret")
    finished = execute(tmp_path, request)
    assert "report" in finished["deliveries"]["explore"], finished
    html = Path(finished["deliveries"]["explore"]["report"]).read_text(encoding="utf8")
    if fault == "ok":
        assert "林沐 · 试验任务 007 · 张**" in html and "受控值一致" not in html
    else:
        assert finished["status"] == "stopped" and "未能" in html
