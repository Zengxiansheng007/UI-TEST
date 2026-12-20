"""Recheck raw readback facts independently of outcome labels, including a recomputed digest."""
import hashlib
import json

import pytest

from ui_test_core.interactive_projection import verify_readback_original


def sample(effect):
    edit = effect == "edit"
    fields = dict(type="Post", source="Local", published="10")
    expected = dict(**fields, query_steps=["lookup", "old"] if edit else ["old", "old"])
    if edit:
        expected.update(body_sha256="a"*64, form_step="detail")
    ids = ["lookup", "detail", "old"] if edit else ["old"]
    request = dict(steps=ids, title="Revised", expected=expected)
    source = dict(sequence=2, step_id="commit", write=dict(id="action", action_id="save", subject="Original",
                                                         pending_readback=request))
    pending = dict(source=source, operation_ref="tool.json", target=dict(effect=effect), refs=[{"file": "write"}])
    row = dict(run_id="local", binding={"pageId": 1}, request_sha256="b"*64, plan_sha256="c"*64)
    facts = dict(row, source_step_id="commit", action_id="save", operation_ref="tool.json",
                 id="action", object_id="42", readonly_steps=ids, prior_records=pending["refs"],
                 observed_at="2026-12-20T10:00:01.000Z")
    row.update(started_at="2026-12-20T10:00:00.000Z", ended_at="2026-12-20T10:00:02.000Z")
    old = dict(step_id="old", title="Original", ids=[], rows=[], complete=True)
    current = dict(step_id="lookup" if edit else "old", title="Revised", complete=True,
                   ids=["42"] if edit else [], rows=[dict(title="Revised", **fields)] if edit else [])
    facts["queries"] = [current, old] if edit else [old, current]
    if edit:
        facts["form"] = dict(step_id="detail", title="Revised", body_sha256="a"*64, source="Local", type="Post")
    return pending, row, facts


def replay(pending, row, facts):
    raw = json.dumps(facts).encode()
    stamp = hashlib.sha256(raw).hexdigest()
    name = "interactive-readback-02.json"
    closure = dict(object_id="42", evidence_ref=dict(file=name, sha256=stamp))
    verify_readback_original(pending, row, closure, lambda _: json.loads(raw), {name: stamp})


@pytest.mark.parametrize("effect", ["edit", "delete"])
def test_readback_replay(effect):
    replay(*sample(effect))


@pytest.mark.parametrize("effect, fault", [
    ("edit", "form"), ("edit", "no-form"), ("edit", "stale"), ("edit", "wrong-step"),
    ("delete", "still-present"), ("delete", "missing-query"), ("delete", "different-run"),
    ("delete", "partial"), ("delete", "late"), ("edit", "different-page")])
def test_unproven_edit_or_delete_is_not_accepted(effect, fault):
    pending, row, facts = sample(effect)
    if fault == "form":
        facts["form"]["body_sha256"] = "b"*64
    if fault == "no-form":
        del facts["form"]
    if fault == "wrong-step":
        facts["form"]["step_id"] = "old"
    if fault == "stale":
        facts["queries"][0]["rows"][0]["published"] = "09"
    if fault == "still-present":
        facts["queries"][-1].update(ids=["42"], rows=[{"title": "Revised"}])
    if fault == "missing-query":
        facts["queries"].pop()
    if fault == "partial":
        facts["queries"][0]["complete"] = False
    if fault == "different-run":
        facts["run_id"] = "previous"
    if fault == "different-page":
        facts["binding"] = {"pageId": 2}
    if fault == "late":
        facts["observed_at"] = "2026-12-20T10:00:03.000Z"
    with pytest.raises(ValueError, match="READBACK|TIME"):
        replay(pending, row, facts)
