"""Reconcile the observed native dialog against the approved trigger."""
from datetime import datetime
import re


def require(condition):
    if not condition:
        raise ValueError("E_CHROME_NATIVE_DIALOG")


def validate(step):
    spec = step["native_dialog"]
    target = step.get("target")
    visible = step["verify"].get("visible", {})
    require(isinstance(spec, dict) and isinstance(target, dict) and step["action"] == "click"
            and type(step.get("max_actions")) is int and step["max_actions"] == 1
            and target.get("strategy") == "snapshot" and target.get("role") == "button"
            and "allowed_actions" not in step and "from_step" not in step
            and set(step["verify"]) <= {"visible", "response", "write"}
            and visible.get("require_change") is True)
    kind, obj = spec.get("type"), spec.get("object")
    choice, message = spec.get("choice"), spec.get("message")
    prompt = choice == "accept" and kind == "prompt"
    require(kind in ("alert", "confirm", "prompt", "beforeunload")
            and choice in ("observe", "accept", "dismiss")
            and set(spec) == {"choice", "object", "message", "type"} | ({"prompt_text"} if prompt else set())
            and (not prompt or isinstance(spec["prompt_text"], str))
            and isinstance(obj, str) and obj.strip() and isinstance(message, str))
    fields = [target.get("name"), visible.get("before_text"), visible.get("text")]
    if kind != "beforeunload":
        fields.append(message)
    require(all(isinstance(field, str) and re.search(r"(?<![A-Za-z0-9_-])" + re.escape(obj) +
                                                    r"(?![A-Za-z0-9_-])", field) for field in fields)
            and visible["text"] != visible["before_text"])
    if "write" in step["verify"]:
        require(step["verify"].get("response", {}).get("object", {}).get("value") == obj)


def timestamp(value):
    require(isinstance(value, str))
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("E_CHROME_NATIVE_DIALOG") from None
    require(stamp.tzinfo is not None)
    return stamp


def evidence(step, row, binding):
    spec = step.get("native_dialog")
    event = row.get("native_dialog")
    extra = {}
    if spec and row.get("action_tool"):
        require(re.fullmatch("[0-9a-f]{64}", str(row.get("dialog_claim"))))
        if step.get("write_guard"):
            require(row["dialog_claim"] == row.get("claim"))
        extra["dialog_claim"] = row["dialog_claim"]
        require(event or row["status"] == "unknown" or row.get("dispatch_outcome") == "not-dispatched")
    if not event:
        return extra
    require(isinstance(event, dict) and event.get("binding") == binding and binding
            and event.get("type") in ("alert", "confirm", "prompt", "beforeunload")
            and isinstance(event.get("image_missing_reason"), str) and event["image_missing_reason"].strip()
            and type(event.get("matched")) is bool and type(event.get("count")) is int
            and event["count"] in (0, 1) and "handler" in event)
    trigger = event.get("trigger")
    actions = [child for child in row.get("subactions", [row]) if child.get("dispatched", True)]
    require(isinstance(trigger, dict) and trigger.get("step_id") == step["step_id"] and actions
            and trigger.get("sequence") == actions[-1].get("sequence", 1)
            and trigger.get("receipt") == actions[-1].get("action_receipt_ref")
            and trigger.get("tool") == actions[-1].get("tool", row.get("action_tool")))
    opened = timestamp(event.get("opened_at"))
    if event["matched"]:
        require(spec and spec["type"] == event["type"] and event.get("frame_id"))
    if "closed_at" in event:
        require(timestamp(event["closed_at"]) >= opened and event.get("result") in ("accept", "dismiss"))
    else:
        require("result" not in event)
    if event["count"]:
        require(event["matched"] and event.get("choice") == spec["choice"] != "observe"
                and event["handler"] in ("unknown", "chrome-devtools-mcp") and trigger.get("receipt")
                and timestamp(event.get("requested_at")) >= opened)
        if event["handler"] == "chrome-devtools-mcp":
            require(event.get("receipt") and event["receipt"] != trigger["receipt"]
                    and event.get("result") == spec["choice"] and not event.get("additional")
                    and not event.get("frame_mismatch")
                    and timestamp(event["closed_at"]) >= timestamp(event["requested_at"]))
        else:
            require(row["status"] == "unknown")
    else:
        require(row["status"] in ("blocked", "unknown") and "receipt" not in event and "choice" not in event
                and event["handler"] == ("unknown" if "closed_at" in event else None))
        if row["status"] == "blocked":
            require(event["matched"] and trigger.get("receipt") and "closed_at" not in event
                    and "write" not in step["verify"])
    extra["native_dialog"] = event
    return extra
