"""Only the observation identity and ordered read steps may enter the blind handoff."""
import json

import pytest

from ui_test_core.suite import selected_suite


def records():
    def step(n, key, actual):
        return dict(step_id=key, sequence=n, verification_actor="playwright", object_ref="Title",
                    source_record=dict(file=f"interactive-{n:02}.json", sha256=str(n)*64),
                    page_result=dict(actual=actual), status="passed", decision_reason="hidden judgment")
    write, first, final = step(1, "submit", "Returned"), step(2, "search", "Title"), step(3, "detail", "ID 025")
    write.update(write=dict(id="create-A", subject="Title", outcome="unknown",
                            pending_readback=dict(steps=["search", "detail"], object_id=None)),
                 write_result=dict(object_id="Title", acceptance="accepted"),
                 reconciliation=dict(id="create-A", subject="Title", basis="durable_readback", object_id="025",
                                     steps=["search", "detail"], actual="hidden summary", status="hidden verdict",
                                     prior_records=[write["source_record"], first["source_record"]],
                                     final_record=final["source_record"]))
    return write, first, final


def handoff(rows, exploration=True):
    engine = selected_suite().load_package("execution-report")
    cases = [dict(case_id="A", steps=[rows[0]]), dict(case_id="D", steps=list(rows[1:]))]
    return engine.business_review.review_material(cases, exploration=exploration)["steps"]


def test_separate_stable_identity_and_ordered_cross_case_reads_without_judgment():
    rows = records()
    facts = handoff(rows)
    assert facts[0]["object_id"] == "Title"
    assert facts[0]["readback_reference"] == {"object_id": "025", "step_ids": ["search", "detail"]}
    assert [f["readback"] for f in facts[1:]] == ["Title", "ID 025"]
    assert not any("readback_reference" in f for f in facts[1:])
    assert "hidden" not in json.dumps(facts) and "accepted" not in json.dumps(facts)


@pytest.mark.parametrize("fault", ["duplicate", "swapped", "missing", "changed", "foreign", "nonread",
                                   "wrong-id", "nested", "prior", "subject", "empty", "unobserved"])
def test_invalid_or_unbound_identity_does_not_enter_blind_input(fault):
    rows = write, first, final = records()
    ref = write["reconciliation"]
    if fault == "duplicate":
        final.update(step_id="search")
    elif fault == "swapped":
        first["sequence"], final["sequence"] = 3, 2
    elif fault == "missing":
        rows = rows[:-1]
    elif fault == "changed":
        ref["final_record"] = first["source_record"]
    elif fault == "foreign":
        final.update(object_ref="Other")
    elif fault == "nonread":
        final.update(write={"id": "edit"})
    elif fault == "wrong-id":
        write["write"]["pending_readback"]["object_id"] = "026"
    elif fault == "nested":
        ref["object_id"] = {"status": "hidden verdict"}
    elif fault == "prior":
        ref["prior_records"] = []
    elif fault == "subject":
        ref["subject"] = "Other"
    elif fault == "empty":
        ref["object_id"] = " "
    elif fault == "unobserved":
        del first["page_result"]
    assert "readback_reference" not in handoff(rows)[0]


def test_no_change_to_formal_or_legacy_facts():
    rows = records()
    formal = handoff(rows, exploration=False)
    del rows[0]["reconciliation"]
    assert formal == handoff(rows, exploration=False) == handoff(rows)
    assert all("readback_reference" not in row for row in formal)
