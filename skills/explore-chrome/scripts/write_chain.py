"""Re-evaluate each guarded effect from the approved sequence and original observations."""
import hashlib
import json


LABELS = {"object": "对象", "content": "正文", "audience": "受众", "permission": "授权",
          "state": "状态", "attachments": "附件", "records": "写入记录", "display": "展示"}


def require(ok):
    if not ok:
        raise ValueError("E_CHROME_WRITE_CHAIN")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def validate(steps):
    targets, records = set(), set()
    prior = None
    for step in steps:
        if step["action"] == "read":
            require("write_guard" not in step and "write" not in step["verify"] and not step.get("from_step"))
            continue
        guard = step.get("write_guard")
        target = step.get("target") or {}
        verify = step["verify"]
        require(isinstance(guard, dict) and
                {"object", "content", "audience", "permission", "state", "records"} <= guard.keys() <= LABELS.keys()
                and isinstance(verify.get("write"), dict) and verify["write"]["level"] in ("accepted", "sent", "delivered")
                and step.get("risk_level") == "r2-ui-write-test" and step.get("max_actions") == 1
                and target.get("strategy") in ("snapshot", "row") and target["name"] not in targets
                and "frame" not in verify and "from_step" not in step and "allowed_actions" not in step)
        for key, field in guard.items():
            require(isinstance(field, dict) and set(field) == ({"selector", "text", "after"} if key == "state"
                    else {"selector", "text"}) and all(map(text, field.values())))
        require(guard["object"]["text"] == verify["response"]["object"]["value"] != guard["records"]["text"]
                and guard["state"]["text"] != guard["state"]["after"]
                and len({f["selector"] for f in guard.values()}) == len(guard)
                and guard["records"]["selector"] not in records)
        if target["strategy"] == "row":
            expected = [field.get("expected") for field in target["fields"] if not field.get("optional")]
            require(guard["object"]["text"] != guard["state"]["text"]
                    and all(expected.count(guard[key]["text"]) == 1 for key in ("object", "state")))
        if prior:
            require(prior["state"]["after"] == guard["state"]["text"]
                    and prior["state"]["selector"] == guard["state"]["selector"]
                    and all(prior.get(key) == guard.get(key) for key in ("object", "content", "audience", "attachments")))
        targets.add(target["name"])
        records.add(guard["records"]["selector"])
        prior = guard


def compare(guard, evidence, binding, index, *, after=False):
    expected = {key: field["text"] for key, field in guard.items()
                if key != ("permission" if after else "display")}
    if after:
        expected.update(state=guard["state"]["after"], records=guard["object"]["text"])
    expected.update({f"prior_{i}": guard["object"]["text"] for i in range(index)})
    require(isinstance(evidence, dict) and evidence.get("verification_actor") == "playwright"
            and evidence.get("binding") == binding and "actual" in evidence)
    actual = evidence["actual"]
    require(actual is None or isinstance(actual, dict) and actual.keys() == expected.keys()
            and all(v is None or isinstance(v, str) for v in actual.values()))
    changed = [k for k in expected if (actual or {}).get(k) != expected[k]]
    require(evidence.get("changed") == changed)
    return changed


def claim_key(plan, step):
    fields = [plan["approval_ref"], [step["write_guard"]["object"]["text"]], "click", step["target"]["name"]]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def describe(values):
    return "、".join(LABELS.get(key, "前序记录") + " " + (val if val is not None else "未核实")
                     for key, val in (values or {}).items()) or "无法读取"


def check(plan, rows, recorded, binding, identity, finding, guarded_reads, preceding=None, *, cell_owner=None):
    """Keep the original receipt intact. A subsequent rollback blocks only subsequent effects."""
    if preceding is None:
        validate(plan["steps"])
    complete = False
    writes = 0
    for i, (step, row, item) in enumerate(zip(plan["steps"], rows, recorded)):
        more = i+1 < len(rows)
        next_step = plan["steps"][i+1]["step_id"] if i+1 < len(plan["steps"]) else None
        at_end = not next_step or next_step == plan.get("stopped_before")
        if preceding is not None:
            writes = preceding[step["step_id"]]
            if "write_guard" not in step and step["action"] != "read":
                require(not more or item["status"] == "passed")
                complete = at_end and item["status"] == "passed"
                continue
        if step["action"] == "read":
            require("claim" not in row and "dispatch_count" not in row)
            verified = item["status"] == "passed"
            if "read_guard" in plan:
                verified = guarded_reads({**plan, "steps": [step]}, [row], [item])
            nonblocking = verified and item.get("source_valid", True) and (item["status"] == "passed" or step.get("display_only") is True)
            require(not more or nonblocking)
            complete = at_end and verified
            if more:
                detail = "展示不符，保留失败。 " if item["status"] == "failed" else ""
                item.update(disposition="continue", decision_reason=detail + "只读核验完成，下一步重新核对 " + next_step)
            elif complete:
                item.update(disposition="finish", decision_reason="已完成批准的末步回读")
            else:
                item.update(disposition="stop", decision_reason=item.get("reason") or "未完成后续前提核验")
            continue
        guard = step["write_guard"]
        actor = row.get("action_tool")
        before = row.get("guard_before")
        if not before:
            require(not actor and not more and not row.get("claim") and item["status"] == "blocked")
            item.update(disposition="stop", decision_reason=item["reason"])
            continue
        changed = compare(guard, before, binding, writes)
        require(type(before.get("authorized")) is bool)
        if "claim" in row:
            require(before["authorized"] and row["claim"] == claim_key(plan, step)
                    and type(before.get("remaining")) is int and before["remaining"] == 1 and "budget_error" not in row)
        else:
            require(not actor and (not before["authorized"] or row.get("budget_error") in ("reserved", "unavailable"))
                    and before.get("remaining") == (0 if row.get("budget_error") == "reserved" else None))
        if actor:
            loc = row["locator"]
            name = json.dumps(step["target"]["name"], ensure_ascii=False)
            require(not changed and row.get("claim"))
            button = f'uid={loc["uid"]} button {name}'
            if step["target"]["strategy"] == "row":
                # The publisher checks unique ownership and the complete identity.
                # Also bind the two snapshot lines to this row and this button.
                lines = loc["snapshot_excerpt"].splitlines()
                last = row["target_evidence"]["attempts"][-1]
                candidate = last["candidates"][last["selected"]["index"]]
                title = " ".join(filter(None, loc["actual"]))
                owner = candidate.get("ownerName")
                require(owner == title or (candidate["association"] == "same-row" and
                                           owner == title + " " + step["target"]["name"]))
                named = (len(lines) == 2 and lines[0].startswith("uid=")
                         and lines[0].partition(" ")[2] == "row " + json.dumps(owner, ensure_ascii=False)
                         and lines[1] == button)
                require(row.get("row_rechecked") is True and
                        (named or cell_owner and cell_owner(step["target"], loc, candidate, loc["actual"])))
            else:
                require(loc["snapshot_excerpt"] == button)
        remaining = before["remaining"] if before.get("remaining") is not None else "未核实"
        detail = [f'派发前剩余 {remaining} 次，' + describe(before["actual"])]
        item.update(guard_before=before, claim=row.get("claim"), max_actions=1)
        if not row.get("dispatch_count"):
            require(not more and "guard_after" not in row)
            detail.append(item["reason"])
            item.update(disposition="stop", decision_reason="。".join(detail))
            continue
        require(row.get("action_receipt_ref") or row.get("dispatch_outcome") == "unconfirmed")
        safe = False
        if "readback" in row:
            doc = {key: binding[key] for key in ("url", "timeOrigin")}
            require(item.get("document") == {"before": doc, "after": doc})
            after = row.get("guard_after")
            changes = compare(guard, after, binding, writes, after=True)
            writes += 1
            item["guard_after"] = after
            actual = after["actual"] or {}
            detail.append("动作后 " + describe(actual))
            for key in changes:
                value = actual.get(key)
                impact = LABELS.get(key, "前序记录") + "与预期不符"
                if key == "records" and value:
                    if len(value.splitlines()) > 1:
                        impact = "同一动作存在多条写入记录，重复落库"
                    elif value != guard["records"]["text"]:
                        impact = "错改其他对象 " + value
                if value is None:
                    impact = LABELS.get(key, "前序记录") + "缺少依据"
                detail.append(impact)
                item.setdefault("findings", []).append(finding(
                    identity, item, "effect/" + key, "insufficient" if value is None else "failed",
                    "展示检查" if key == "display" else "业务详情", impact,
                    "保留展示原判" if key == "display" else "核实受影响成果，禁止重提"))
            safe = item["status"] == "passed" and not set(changes) - {"display"}
        require(not more or safe)
        complete = at_end and item["status"] in ("passed", "failed") and bool(item.get("action_receipt_ref"))
        if more:
            item["disposition"] = "continue"
            detail.append("成果已核实，下一步重新核对 " + next_step)
        elif complete:
            item["disposition"] = "finish"
            detail.append("已抵达批准停点" if next_step else "完成计划末步")
        else:
            item["disposition"] = "stop"
            detail.append(item.get("reason") or "停止依赖写入，禁止重提")
        item["decision_reason"] = "。".join(detail)
    return complete
