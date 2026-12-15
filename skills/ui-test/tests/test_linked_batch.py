"""A link is part of the approved Packet, not a hint supplied at dispatch."""
from test_chrome_batch import manifest


def test_mismatched_link_in_original_packet_stops_before_reservation(tmp_path):
    plan, packets, start = manifest(tmp_path)
    # The source requires a call. Running the flattened plan would miss it.
    packets[0]["linked_call"] = {"packet_id": "P-B", "resume_step": "query"}
    result = start()
    assert result["reason"] == "E_WORKFLOW_CHROME_PLAN_IDENTITY"
    assert not list(tmp_path.rglob("chrome-plan.json"))
