"""Unordered peer comparisons are replayed on opening the report."""
from ui_test_core.original_peers import same_peers, valid_peers


def test_original_peers_exclude_target_and_reorder_only():
    target = dict(title="Old", source="N", type="A", published="Before", region="East")
    peers = dict(title="Old", complete=True, ids=["2", "3"],
                 rows=[dict(target, source="S"), dict(target, type="B")])
    assert valid_peers(peers, "1", "Old", target)
    assert same_peers(peers, dict(peers, ids=["3", "2"], rows=peers["rows"][::-1]))
    for change in (dict(ids=["1", "3"]), dict(ids=["2", "2"]), dict(title="Other"),
                   dict(rows=[dict(target, published="Later"), peers["rows"][1]])):
        assert not valid_peers(dict(peers, **change), "1", "Old", target)
    assert not same_peers(peers, dict(peers, ids=["7", "3"]))
    assert not same_peers(peers, dict(peers, ids=["3", "2"]))


def test_chrome_selection_preserves_scope_and_exact_actual():
    from ui_test_core.visible_identity import selected, track
    context = dict(run_id="r", request_sha256="packet", plan_sha256="plan", binding=dict(pageId=7),
                   stage="explore-chrome", object_ref="Original")
    row = dict(title="Original", type="Kind", source="N", region="East", published="Before")
    hits = dict(title="Original", ids=["1"], rows=[row])
    prior = track(None, dict(context, sequence=1), dict(effect="create"), "1", "Original", [hits])
    query = dict(context, sequence=2, step_id="find", native_readback=dict(verification_actor="codex"),
                 actions=[dict(dispatched=True, evidence=dict(actor="chrome-devtools-mcp", receipt=dict(ref="find")))],
                 checks=[dict(phase="after", actor="codex", passed=True, kind="native", actual="Original", expected="Orig")])
    selection = dict(hits, run_id="r", step_id="find", operation_ref="find", complete=True)
    fields = dict(object=dict(actual="Original"), identity=dict(actual="Before", selection=selection))
    current = dict(context, sequence=3)
    assert selected(prior, current, query, fields, "1")
    for patch in (dict(run_id="other"), dict(actions=[]), dict(sequence=3), dict(binding=dict(pageId=8)),
                  dict(checks=[dict(query["checks"][0], actual="Wrong")])):
        assert not selected(prior, current, dict(query, **patch), fields, "1")
