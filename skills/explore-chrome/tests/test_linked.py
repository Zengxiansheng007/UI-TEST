import copy
import hashlib
import json

import pytest

from test_write_chain import case, publisher


def approved(plan):
    raw = json.dumps(plan).encode()
    return publisher["validate_plan"](raw, hashlib.sha256(raw).hexdigest())


def test_publish_accepts_the_original_cross_case_order_only():
    plan = case("link")["plan"]
    assert approved(plan) == plan
    for field in ("resume_step", "packet_id", "object", "permission", "state"):
        changed = copy.deepcopy(plan)
        call = changed["cases"][0]["linked_call"]
        if field in ("resume_step", "packet_id"):
            call[field] = "absent"
        else:
            call[field]["text"] = "other"
        with pytest.raises(ValueError, match="E_CHROME"):
            approved(changed)


def sample_receipt(mode):
    sample = case(mode)
    plan, result = sample["plan"], sample["result"]
    linked = result.pop("linked")
    trace = linked["trace"]
    rows, proofs = [], []
    for idx, (item, row) in enumerate(zip(plan["cases"], [result, linked["result"]])):
        ids = {k: item[k] for k in ("case_id", "branch_id", "attempt_ref")}
        rows.append(dict(row, **ids))
        events = [event for event in trace["timeline"] if not idx or event["packet_id"] == item["packet_id"]]
        begin = events[0]["started_at"] if events else "2099-01-01T00:00:00Z"
        end = events[-1]["ended_at"] if idx and events else "2099-01-01T00:00:00Z"
        proof = dict(ids, packet_id=item["packet_id"], started_at=begin, ended_at=end)
        if events:
            proof.update(actions_started_at=begin, actions_ended_at=end, login_verified=True,
                         login_retained=True, current=dict(row["binding"], windowId=3))
        if not idx:
            proof["linked_call"] = trace
        proofs.append(proof)
    return plan, dict(run_id=plan["run_id"], cases=rows, transfers=proofs, plan_sha256="sample",
                      started_at="2000-01-01T00:00:00Z", ended_at="2099-01-01T00:00:00Z")


@pytest.mark.parametrize("mode,count", [("link", 3), ("link-user", 1), ("link-revoke", 2)])
def test_timeline_and_attempts_come_from_the_actual_prefix(tmp_path, mode, count):
    plan, receipt = sample_receipt(mode)
    obs = publisher["build_batch"](tmp_path, approved(plan), "sample", receipt)
    assert [row["step_id"] for row in obs["timeline"]] == ["w0", "w1", "w2"][:count]
    assert len(obs["linked_calls"]) == 1 and len(obs["cases"]) == 2
    assert sum(c["dispatch_count"] for c in obs["cases"]) == count
    assert [s["sequence"] for s in obs["cases"][0]["steps"]] == ([1, 3] if count == 3 else [1])
    if count == 3:
        assert obs["summary"]["completed"] == 2
        for key in ["actual", "claims", "timeline"]:
            damaged = copy.deepcopy(receipt)
            trace = damaged["transfers"][0]["linked_call"]
            if key == "timeline":
                trace["timeline"].reverse()
            elif key == "actual":
                trace["returned"]["actual"]["object"] = "T-01"
            else:
                trace["returned"]["claims"].pop()
            with pytest.raises(ValueError, match="E_CHROME_LINK"):
                publisher["build_batch"](tmp_path, plan, "sample", damaged)
