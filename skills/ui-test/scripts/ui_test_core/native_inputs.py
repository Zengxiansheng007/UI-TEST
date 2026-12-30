"""Display only the argument bound to a completed tool call in the sealed plan."""
from hashlib import sha256
import json

from .interactive_projection import RESTRICTED


def _allowed(plan, label):
    return (not plan.get("credential_entry") and not plan.get("secret") and
            isinstance(label, str) and label.strip() and
            not any(RESTRICTED.search(str(value)) for value in (plan.get("step_id"), label)))


def chrome_data(plan, row):
    ref = row.get("action_receipt_ref")
    if (not ref or row.get("deviation") or row.get("dispatch_outcome") == "not-dispatched"
            or row.get("dispatch_count") != 1):
        return None
    if plan["action"] == "click" and row.get("action_tool") == "click":
        return {}
    label = plan["target"]["name"]
    value = plan.get("value")
    if (plan["action"] not in ("fill", "select") or row.get("action_tool") != "fill"
            or not isinstance(value, str) or not _allowed(plan, label)):
        return None
    uid = (row.get("locator") or {}).get("uid")
    raw = json.dumps([ref, uid, value], ensure_ascii=False, separators=(",", ":")).encode("utf8")
    if uid and row.get("input_fingerprint") == sha256(raw).hexdigest():
        return {label: value}
    return None


def midscene_data(plan, row):
    calls = row.get("native_actions")
    if (not isinstance(calls, list) or len(calls) != 1 or row.get("dispatch_count") != 1
            or not row.get("action_receipt_ref") or row.get("dispatch_outcome") != "returned"
            or row.get("action_actor") != "midscene" or row.get("dispatched") is not True):
        return None
    call, label = calls[0], plan.get("target")
    if (not isinstance(call, dict) or call.get("verified") is not True or call.get("actor") != "midscene"
            or call.get("action_receipt_ref") != row["action_receipt_ref"]
            or call.get("tool") != plan["operation"] or call.get("target") != label):
        return None
    if plan["operation"] == "aiTap":
        return {}
    value = call.get("input")
    if plan["operation"] == "aiInput" and isinstance(value, str) and value == plan.get("value") and _allowed(plan, label):
        return {label: value}
    return None
