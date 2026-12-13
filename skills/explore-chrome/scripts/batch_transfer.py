"""Audit the serial handoff without replaying actions or changing verified business values."""
from datetime import datetime
import json


def _matches(path, expected):
    try:
        return not path.is_symlink() and json.loads(path.read_bytes()) == expected
    except (OSError, ValueError):
        return False


def _ordered(proof, previous, end, attempted):
    fields = ["started_at", "ended_at"]
    if attempted:
        fields[1:1] = ["actions_started_at", "actions_ended_at"]
    try:
        stamps = [previous, *(datetime.fromisoformat(proof[key]) for key in fields), end]
        if all(a <= b for a, b in zip(stamps, stamps[1:])):
            return stamps[-2]
    except (TypeError, ValueError, KeyError):
        pass
    return None


def _new_window(old, proof, protected):
    current, blank = proof.get("current"), proof.get("blank")
    if not all(isinstance(entry, dict) for entry in (current, blank, old)):
        return False
    return (all(proof.get(key) == old for key in ("original", "retained", "retained_after"))
            and proof.get("opened") == dict(original_window_id=old.get("windowId"), window_id=current.get("windowId"))
            and all(current.get(key) == blank.get(key) for key in ("windowId", "targetId", "pageId"))
            and blank.get("url") == "about:blank"
            and all(p and all(p.get(key) != current.get(key) for key in ("windowId", "targetId", "pageId"))
                    for p in protected))


def _usable(plan, row, case):
    if row.get("reason") or len(case["steps"]) != len(plan["steps"]):
        return False
    for approved, step in zip(plan["steps"], case["steps"]):
        if step["status"] != "passed" and not (
                approved.get("display_only") and step.get("read_verified") and step.get("source_valid", True)):
            return False
        if "write_guard" in approved and set(step["guard_after"]["changed"]) - {"display"}:
            return False
    return True


def _block(case, issues, finding):
    reason = "批次交接不合规，" + "、".join(issues)
    case["reason"] = "。".join(filter(None, [case.get("reason"), reason]))
    if case["steps"]:
        case["status"] = "blocked"
        step = case["steps"][0]
        step.setdefault("findings", []).append(finding(
            case, step, "batch/transfer", "failed", "批次交接", reason,
            "保留同页原件，禁止使用该例放行依赖操作或重提"))


def audit(output, batch, plans, receipt, finding):
    # The independent Chrome adapter also accepts packet metadata. Only the
    # orchestrator issues a batch reservation and individual transfer files.
    start = output / ".batch-start.json"
    reserved = start.exists() or (output / "transfer-1.json").exists()
    managed = reserved or "transfers" in receipt
    proofs = receipt.get("transfers")
    if not isinstance(proofs, list):
        proofs = []
    if len(proofs) > len(plans):
        raise ValueError("E_CHROME_UNPLANNED_TRANSFER")
    valid_start = not reserved or _matches(start, {k: batch[k] for k in ("run_id", "plan_sha256")})
    previous = datetime.fromisoformat(batch["started_at"])
    end = datetime.fromisoformat(batch["ended_at"])
    usable, seen, expired = set(), set(), set()
    protected = []
    for i, (plan, row, case) in enumerate(zip(plans, receipt["cases"], batch["cases"], strict=True)):
        attempted = bool(case["steps"])
        issues = []
        packet = plan.get("packet_id")
        depends = plan.get("depends_on", [])
        if attempted and (not isinstance(depends, list) or any(
                not isinstance(key, str) or key not in usable for key in depends)):
            issues.append("依赖成果未证实或已失效")
        if packet and packet in seen:
            issues.append("批准身份重复")
        if packet:
            seen.add(packet)
        retained = True
        if managed:
            proof = proofs[i] if i < len(proofs) and isinstance(proofs[i], dict) else {}
            if not valid_start or receipt.get("run_id") != batch["run_id"] or not packet or any(
                    proof.get(k) != plan[k] for k in ("packet_id", "case_id", "branch_id", "attempt_ref")):
                issues.append("批次或用例交接身份缺失或不符")
            if reserved and not _matches(output / f"transfer-{i+1}.json", dict(proof=proof, result=row)):
                issues.append("逐例交接原件缺失或与回执不符")
            parent = plans[i-1] if i else {}
            nested = attempted and bool(parent.get("linked_call")) and parent["linked_call"]["packet_id"] == packet
            if nested:
                outer = proofs[i-1]
                begin = datetime.fromisoformat(outer["actions_started_at"])
                limit = datetime.fromisoformat(outer["actions_ended_at"])
                if not _ordered(proof, begin, limit, True) or proof.get("current") != outer.get("current"):
                    issues.append("关联动作超出调用时段或原窗口")
                finished = previous
            else:
                finished = _ordered(proof, previous, end, attempted)
            if finished:
                previous = finished
            else:
                issues.append("交接与动作时序无法证实")
            login = (plan.get("session_guard") or {}).get("text")
            current = proof.get("current")
            if attempted:
                if (proof.get("login_verified") is not True or not login or login in expired
                        or type(proof.get("login_retained")) is not bool):
                    issues.append("登录失效或身份未核实")
                if (not isinstance(current, dict) or type(current.get("windowId")) is not int
                        or current != dict(case["browser_binding"], windowId=current["windowId"])):
                    issues.append("窗口与同页回读不符")
                if protected and not nested and not _new_window(protected[-1], proof, protected):
                    issues.append("原现场保留或独立换窗未证实")
                retained = proof.get("login_retained") is True
            elif any(k in proof for k in ("actions_started_at", "actions_ended_at", "login_retained")):
                issues.append("未启动例含动作记录")
            # A failed post-check protects this scene and its dependencies.
            # Only an observed identity mismatch expires the shared login.
            if proof.get("session_invalid") is True:
                expired.add(login)
        if issues:
            _block(case, issues, finding)
        if attempted and not issues and retained and _usable(plan, row, case):
            if packet:
                usable.add(packet)
        elif managed and not nested and (attempted or proof.get("login_verified") is False):
            protected.append(current if isinstance(current, dict) else None)
