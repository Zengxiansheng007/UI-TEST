"""Offline fixtures only. Test the sealed action-to-observation projection."""
from pathlib import Path
import runpy

import pytest

from ui_test_core.interactive_projection import business_data
from ui_test_core.interactive_publish import reconcile

fixtures = runpy.run_path(str(Path(__file__).with_name("test_interactive_publish.py")))
scope = dict(poc=dict(environment="test", source="confirmed-test-data",
                      project_group="local-testing", product="Synthetic", system="loopback"))


def action(**changes):
    return dict(dict(id="choose", kind="click", dispatched=True, disposition="dispatched",
                     evidence={"receipt": {"ref": "one"}}, business_data={"选择": False}), **changes)


def test_omission_empty_multiple_and_repeated_fields():
    def project(*actions):
        return business_data(dict(step_id="one", actions=actions), {}, scope)

    legacy = action()
    legacy.pop("business_data")
    empty = action(business_data={})
    assert project() is None and project(legacy, empty) is None
    assert project(empty) == {}
    assert project(legacy, action(), action(business_data={"选择": 0}),
                   action(kind="fill", business_data={"标题": "  *\n * "})) == {
                       "选择": False, "选择（2）": 0, "标题": "  *\n * "}


def test_invalid_action_metadata_never_becomes_observations():
    for changes in [dict(disposition="unknown"), dict(dispatched=False), dict(secret=True),
                    dict(id="AUTH"), dict(value_ref="Credential:first"), dict(evidence=None),
                    dict(business_data={"密码": "fixture"}), dict(business_data={"字段": []}),
                    dict(business_data={"字段": float("inf")}), dict(business_data={"一": 1, "二": 2}),
                    dict(kind="fill", business_data={}), dict(kind="fill", business_data={"字段": 0})]:
        with pytest.raises(ValueError, match="BUSINESS_DATA"):
            business_data(dict(step_id="one", actions=[action(**changes)]), {}, scope)
    for step, permission in [({"credential_entry": True}, scope), ({}, {})]:
        with pytest.raises(ValueError, match="BUSINESS_DATA"):
            business_data(dict(step_id="one", actions=[action()]), step, permission)


def test_private_label_rejected_on_reconciliation_without_scanning_business_text():
    for label in ("登录账号", "帐号", "用户名", "登录名", "令牌", "密钥", "恢复码", "备份码", "登录口令", "认证代码",
                  "API Key", "api_key", "recovery_code", "recoveryCode", "backup-code", "auth.code", "one_time_code",
                  "session id", "user_name", "account", "Cookie", "passcode", "OTP", "otpCode", "smsOtp", "TOTPCode", "PIN"):
        for item in (action(business_data={label: False}), action(kind="fill", value_ref="item." + label,
                                                                 business_data={"标题": "Sample"})):
            with pytest.raises(ValueError, match="BUSINESS_DATA"):
                business_data(dict(step_id="one", actions=[item]), {}, scope)
    for label in ("测试人员显示名称", "业务编号", "登录提示文案", "恢复时间", "hotpot", "author"):
        data = {label: "  显示名称 **\n恢复码说明  "}
        assert business_data(dict(step_id="one", actions=[action(business_data=data)]), {}, scope) == data


@pytest.mark.parametrize("executor", ["chrome", "midscene"])
def test_synthetic_receipt_to_case_step(tmp_path, executor):
    (plan, _, _), folder = fixtures["complete"](tmp_path, executor)
    load = fixtures["load"]
    # Isolate projection from consent/dispatch. These are generated fixture files.
    reserved = load(folder / "interactive-reservation.json")
    reserved["scope"].update(scope)
    fixtures["emit"](folder, "interactive-reservation.json", reserved)
    row = load(folder / "interactive-02.json")
    row["actions"][0]["business_data"] = {"选项": "原值**"}
    fixtures["replace_row"](folder, 2, row)
    steps = {s["step_id"]: (c, s) for c in plan["cases"] for s in c["steps"]}
    claim = {k: reserved[k] for k in ("request_sha256", "plan_sha256")}
    batch = reconcile(folder, plan, steps, reserved["stage"], claim, reserved["scope"])
    caller, child = batch["cases"]
    assert caller["steps"][1]["business_data"] == {"选项": "原值**"}
    assert "business_data" not in caller["steps"][0]
    assert all("business_data" not in s for s in child["steps"])
