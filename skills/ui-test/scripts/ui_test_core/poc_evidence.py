"""Evidence contracts for approved, test-data-only Web POCs. Never grants access."""
from typing import Any


def confirmed_poc(poc: Any, scope: dict) -> bool:
    """Match the complete confirmation to the current project and test environment."""
    keys = ("project_group", "product", "system", "environment")
    return (isinstance(poc, dict) and isinstance(scope, dict)
            and set(poc) == {*keys, "source"} and poc["source"] == "confirmed-test-data"
            and poc["environment"] == "test"
            and all(isinstance(poc[k], str) and poc[k].strip() and poc[k] == scope.get(k) for k in keys))


def original_policy(policy: Any) -> bool:
    """Require original business evidence and isolated authentication, with no masking claim."""
    return (isinstance(policy, dict) and len(policy) == 3
            and policy.get("business_values") == "poc-original"
            and policy.get("credential_isolation") is True and policy.get("screenshot_on_ui_change") is True)
