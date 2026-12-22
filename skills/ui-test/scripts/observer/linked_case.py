"""Validate approved call boundaries and index the original observations in dispatch order."""
from datetime import datetime


def require(ok):
    if not ok:
        raise ValueError("E_CHROME_LINK")


def identity(item):
    return {k: item[k] for k in ("packet_id", "case_id", "branch_id", "attempt_ref")}


def layout(plan, cases, validate_chain):
    """Count preceding writes across both attempts, without rewriting either approved step."""
    preceding = {}
    for i, outer in enumerate(cases):
        if "linked_call" not in outer:
            continue
        require("cases" in plan and i+1 < len(cases))
        other = cases[i+1]
        link = outer["linked_call"]
        require(isinstance(link, dict) and link.keys() == {"packet_id", "resume_step", "object", "state", "permission"})
        guard = outer.get("session_guard")
        require(isinstance(guard, dict) and guard.keys() == {"selector", "text"})
        for key, f in (("session", guard), *((k, link[k]) for k in ("object", "state", "permission"))):
            keys = {"selector", "text"} if key in ("object", "session") else {"selector", "text", "after"}
            require(isinstance(f, dict) and f.keys() == keys and all(isinstance(v, str) and v.strip() for v in f.values()))
        require(len({guard["selector"], *(link[k]["selector"] for k in ("object", "state", "permission"))}) == 4)
        require("linked_call" not in other and other.get("packet_id") == link["packet_id"]
                and outer["case_id"] != other["case_id"] and outer.get("approval_ref") == plan["approval_ref"]
                and isinstance(outer.get("depends_on"), list)
                and all(outer.get(k) == other.get(k) for k in ("session_guard", "depends_on", "target_url", "approval_ref")))
        for side in (outer, other):
            require(isinstance(side.get("packet_id"), str) and side["packet_id"].strip()
                    and sum(c.get("packet_id") == side["packet_id"] for c in cases) == 1
                    and all("navigation_recovery" not in s for s in side["steps"]))
        cut = next((j for j, s in enumerate(outer["steps"]) if s["step_id"] == link["resume_step"]), 0)
        require(cut > 0)
        prefix, tail = outer["steps"][:cut], outer["steps"][cut:]
        preceding[i], preceding[i+1] = {}, {}
        writes = []
        for pos, steps in ((i, prefix), (i+1, other["steps"]), (i, tail)):
            for s in steps:
                preceding[pos][s["step_id"]] = len(writes)
                if "write" in s["verify"] or "write_guard" in s:
                    writes.append(s)
        validate_chain(writes)
        require(any(s.get("write_guard") for s in prefix) and any(s.get("write_guard") for s in other["steps"])
                and all(s["write_guard"]["object"] == link["object"] for s in writes))
        guards = [s["write_guard"] for s in other["steps"] if "write_guard" in s]
        first, last = guards[0], guards[-1]
        require(first["state"]["selector"] == link["state"]["selector"]
                and first["state"]["text"] == link["state"]["text"]
                and last["state"]["after"] == link["state"]["after"]
                and all(first["permission"][k] == link["permission"][k] for k in ("text", "selector")))
        after = next((s["write_guard"] for s in tail if "write_guard" in s), None)
        if after:
            require(after["permission"] == dict(selector=link["permission"]["selector"], text=link["permission"]["after"]))
    return preceding


def boundary(observed, outer, binding, history, claims, count, returning):
    link = outer["linked_call"]
    expected = {"session": outer["session_guard"]["text"], "object": link["object"]["text"]}
    expected.update({field: link[field]["after" if returning else "text"] for field in ("state", "permission")})
    expected.update({f"prior_{i}": link["object"]["text"] for i in range(history)})
    require(isinstance(observed, dict) and observed.get("binding") == binding
            and observed.get("source_sequence") == count and observed.get("claims") == claims
            and observed.get("verification_actor") == "playwright" and type(observed.get("authorized")) is bool)
    actual = observed.get("actual")
    require(actual is None or isinstance(actual, dict) and actual.keys() == expected.keys())
    changed = [k for k, v in expected.items() if (actual or {}).get(k) != v]
    require(observed.get("changed") == changed)
    return observed["authorized"] and not changed


def project(batch, plans, receipt):
    """An index points to each original row once, including the partial prefix at a stop."""
    timeline, links = [], []
    batch.update(timeline=timeline, linked_calls=links)
    cases = batch["cases"]
    for i, plan in enumerate(plans):
        if i and plans[i-1].get("linked_call"):
            continue
        outer = cases[i]
        if not plan.get("linked_call"):
            for s in outer["steps"]:
                s["sequence"] = len(timeline)+1
                timeline.append(dict(**identity(plan), step_id=s["step_id"], sequence=s["sequence"]))
            continue
        other = cases[i+1]
        link = plan["linked_call"]
        proofs = receipt.get("transfers", [])
        require(len(proofs) == len(plans))
        proof = proofs[i]
        trace = proof.get("linked_call")
        if not outer["steps"] and not other["steps"] and trace is None:
            continue
        cut = next(j for j, s in enumerate(plan["steps"]) if s["step_id"] == link["resume_step"])
        require(isinstance(trace, dict) and trace.get("caller") == identity(plan)
                and trace.get("callee") == identity(plans[i+1]) and trace.get("approval_ref") == plan["approval_ref"]
                and trace.get("source_step") == plan["steps"][cut-1]["step_id"] and trace.get("resume_step") == link["resume_step"])
        for case, role in ((outer, "caller"), (other, "callee")):
            case["linked_call"] = dict(index=len(links), role=role)
        links.append(trace)
        events = trace.get("timeline")
        require(isinstance(events, list) and len(events) == len(outer["steps"]) + len(other["steps"]))
        binding = outer["browser_binding"]
        claims, count, history = [], 0, 0
        at = datetime.fromisoformat(proof["actions_started_at"])
        for phase, pos, start, rows in (("call", i, 0, outer["steps"][:cut]),
                                         ("returned", i+1, 0, other["steps"]),
                                         (None, i, cut, outer["steps"][cut:])):
            for j, step in enumerate(rows, start):
                event = events[count]
                raw = receipt["cases"][pos]["steps"][j]
                count += 1
                require(all(event.get(k) == v for k, v in identity(plans[pos]).items())
                        and event.get("sequence") == count and event.get("step_id") == step["step_id"]
                        and event.get("action_receipt_ref") == raw.get("action_receipt_ref")
                        and event.get("status") == raw["status"] and event.get("claim") == raw.get("claim")
                        and cases[pos]["browser_binding"] == binding)
                begin, end = (datetime.fromisoformat(event[k]) for k in ("started_at", "ended_at"))
                require(at <= begin <= end)
                at = end
                step["sequence"] = len(timeline)+1
                timeline.append(dict(event, sequence=step["sequence"]))
                if raw.get("claim"):
                    claims.append(raw["claim"])
                if count < len(events) or phase and phase in trace:
                    approved = plans[pos]["steps"][j]
                    require(raw["status"] == "passed" or approved.get("display_only") and raw.get("guard_after"))
                    if approved.get("write_guard"):
                        require(raw.get("claim") and not set(raw["guard_after"]["changed"]) - {"display"})
                        history += 1
            if not phase:
                continue
            if phase not in trace:
                require(count == len(events) and (phase == "returned" or "returned" not in trace))
                break
            require(len(rows) == (cut if phase == "call" else len(plans[pos]["steps"])))
            ok = boundary(trace[phase], plan, binding, history, claims, count, phase == "returned")
            instant = datetime.fromisoformat(trace[phase]["at"])
            require(at <= instant and (ok or count == len(events)))
            at = instant
        require(count == len(events) and at <= datetime.fromisoformat(proof["actions_ended_at"]))
