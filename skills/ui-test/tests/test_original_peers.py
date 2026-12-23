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
