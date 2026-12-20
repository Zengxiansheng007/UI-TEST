"""Synthetic publish and blind hand-off regressions. No business/UI action."""
import base64
from hashlib import sha256
import json
from pathlib import Path

import pytest
from ui_test_core.suite import selected_suite


def deliver(folder, stage, steps, **kwargs):
    engine = selected_suite().load_package("execution-report")
    case = dict(case_id="A", branch_id="main", attempt_ref="1", run_id="batch",
                status="blocked", steps=steps, **kwargs)
    return engine, engine.publish_stage_report(stage, "batch", [case], folder)


def image(folder, name, **kwargs):
    path = folder / (name + ".gif")
    raw = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
    path.write_bytes(raw)
    return dict(path=str(path), sha256=sha256(raw).hexdigest(), role="ordinary", caption=name, **kwargs)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_direct_page_selected_without_reordering_index_or_renumbering(tmp_path, stage):
    images = [image(tmp_path, "locate", point="locator", full_page=False, support="context"),
              image(tmp_path, "before", point="before", full_page=True, support="direct"),
              image(tmp_path, "page", point="ordinary", full_page=True, support="direct")]
    step = dict(step_id="S", status="passed", action="查看", images=images)
    _, out = deliver(tmp_path, stage, [step])
    page = Path(out["report_html"]).read_text("utf8")
    primary, other = page.split('<div class="business-images">')[1].split('<details class="ordinary-images">')
    assert 'id="case-1-step-1-image-3"' in primary and 'class="ui-image-trigger"' in primary
    assert 'id="case-1-step-1-image-1"' in other and 'id="case-1-step-1-image-2"' in other
    original = json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert [r["point"] for r in original] == ["locator", "before", "ordinary"]
    assert [r["anchor"] for r in original] == [f"case-1-step-1-image-{i}" for i in range(1, 4)]
    for row in original:
        assert page.count('id="' + row["anchor"] + '"') == 1
        assert f'href="#{row["anchor"]}"' in page


@pytest.mark.parametrize("info", [dict(point="locator"), dict(moment_ref="locator"),
                                   dict(support="context"), dict(full_page=False), dict(point="before")])
def test_auxiliary_view_cannot_stand_in_for_missing_result(tmp_path, info):
    frames = [image(tmp_path, "aux", **info),
              dict(role="ordinary", point="ordinary", full_page=True, missing_reason="capture timeout")]
    _, out = deliver(tmp_path, "midscene", [dict(step_id="S", status="failed", images=frames)])
    page = Path(out["report_html"]).read_text("utf8")
    primary = page.split('<div class="business-images">')[1].split('<details')[0]
    assert "辅助画面" in primary and "不能证明" in primary
    assert 'class="ui-image-trigger"' in primary and 'data-page-proof="missing"' in page
    assert "capture timeout" in page


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_blind_packet_includes_only_observed_public_business_inputs(tmp_path, stage):
    inputs = {"标题": "A&B", "批次": 0, "置顶": False, "备注": "", "倍率": 1.25, "测试人员显示名称": "观察员",
              "业务编号": "A-019", "登录提示文案": "成功", "恢复时间": "14点"}
    data = dict(inputs, 用户名="hidden", 验证码="hidden", token_hint="hidden",
                status="verdict", recovery_code="hidden", 恢复码="hidden", 备份码="hidden",
                登录口令="hidden", 找回口令="hidden", backupCode="hidden", recoveryCode="hidden",
                nested={"value": "hidden"})
    steps = [dict(step_id="S1", status="passed", business_data=data, actual_result="original-decision"),
             dict(step_id="S2", status="passed", business_data={}),
             dict(step_id="S3", status="passed"),
             dict(step_id="AUTH", status="passed", business_data={"输入": "hidden"}),
             dict(step_id="S5", status="blocked", operation="login", business_data={"输入": "hidden"}),
             dict(step_id="S6", status="referenced", reference_only=True, business_data={"标题": "hidden"}),
             dict(step_id="S7", status="unknown", recorded=False, business_data={"标题": "hidden"}),
             dict(step_id="S8", status="not_executed", business_data={"标题": "hidden"}),
             dict(step_id="S9", status="failed", business_data={"账号": "hidden"}),
             dict(step_id="S10", status="blocked", dispatch_outcome="not-dispatched", business_data={"输入": "hidden"})]
    planned = [dict(step_id=s["step_id"], action="表单", expected_result="已展示", business_data={"标题": "planned"})
               for s in steps]
    engine, out = deliver(tmp_path, stage, steps, planned_steps=planned)
    packet = engine.prepare_business_review(out, tmp_path.parent / (tmp_path.name + "-blind"))
    raw = Path(packet["blind"]).read_text("utf8")
    facts = json.loads(raw)["steps"]
    assert facts[0]["business_data"] == inputs and facts[1]["business_data"] == {}
    assert all("business_data" not in row for row in facts[2:])
    assert not any(word in raw for word in ("planned", "original-decision", "hidden", "verdict", '"status"'))
    html = Path(out["report_html"]).read_text("utf8")
    assert "测试人员显示名称" in html and "观察员" in html and "恢复时间" in html
    assert "A&amp;B" in html and "hidden" not in html.split('<ol class="steps">')[1].split('</ol>')[0]


def test_formal_does_not_gain_exploration_data_or_ordinary_thumbnail(tmp_path):
    frames = [image(tmp_path, "locate", point="locator", full_page=False, support="context"),
              image(tmp_path, "page", point="ordinary", full_page=True)]
    _, out = deliver(tmp_path, "playwright", [dict(step_id="S", status="passed", images=frames,
                                                   business_data={"标题": "unrelated"})])
    page = Path(out["report_html"]).read_text("utf8")
    assert '<div class="business-images">' not in page
    assert 'class="ui-image-trigger"' not in page.split('<details class="ordinary-images">')[0]
    assert "business_data" not in json.loads(Path(out["evidence_index"]).read_bytes())["review_material"]["steps"][0]

@pytest.mark.parametrize("key", ["recovery_code", "recoveryCode", "backup-code", "恢复码", "备份码", "登录口令", "找回口令"])
def test_private_labels_are_not_shown_in_the_step(tmp_path, key):
    _, out = deliver(tmp_path, "midscene", [dict(step_id="S", status="passed",
                                                business_data={key: "DO_NOT_SHOW", "测试人员显示名称": "观察员"})])
    page = Path(out["report_html"]).read_text("utf8")
    assert "DO_NOT_SHOW" not in page and "观察员" in page

def test_credential_aliases_filtered_from_both_outputs_without_scanning_business_values(tmp_path):
    names = ("认证码 验证代码 登录码 重置码 安全码 恢复密钥 找回码 认证代码 恢复代码 备份代码 认证口令 "
             "passcode verification_code authCode authenticator_code authentication_code one_time_code two_factor_code "
             "2FA MFA PIN private_key access_key secret_key 用户名 登录账号 otpCode smsOtp TOTPCode").split()
    business = {"hotpot": "汤底", "测试人员显示名称": "观察员", "标题": "密码重置指南", "内容": "备份码的使用说明"}
    fields = {**business, **dict.fromkeys(names, "PRIVATE_SAMPLE")}
    engine, out = deliver(tmp_path, "midscene", [dict(step_id="S", status="passed", business_data=fields)])
    packet = engine.prepare_business_review(out, tmp_path.parent / (tmp_path.name + "-audit"))
    html = Path(out["report_html"]).read_text("utf8")
    assert "PRIVATE_SAMPLE" not in html and all(v in html for v in business.values())
    assert json.loads(Path(packet["blind"]).read_text("utf8"))["steps"][0]["business_data"] == business
