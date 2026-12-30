"""Synthetic publish and blind hand-off regressions. No business/UI action."""
import base64
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import unquote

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
def test_direct_page_leads_collapsed_thumbnails_without_reordering_index_or_renumbering(tmp_path, stage):
    images = [image(tmp_path, "locate", point="locator", full_page=False, support="context"),
              image(tmp_path, "before", point="before", full_page=True, support="direct"),
              image(tmp_path, "page", point="ordinary", full_page=True, support="direct")]
    step = dict(step_id="S", status="passed", action="查看", images=images)
    _, out = deliver(tmp_path, stage, [step])
    page = Path(out["report_html"]).read_text("utf8")
    primary, other = page.split('<div class="business-images">')[1].split('<details class="ordinary-images">')
    assert 'class="ui-image-trigger"' not in primary
    assert other.count('class="ui-image-trigger"') == 3
    assert other.index('id="case-1-step-1-image-3"') < other.index('id="case-1-step-1-image-1"')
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
    primary, folded = page.split('<div class="business-images">')[1].split('<details class="ordinary-images">')
    assert 'class="ui-image-trigger"' not in primary and 'data-page-proof="missing"' in page
    assert "辅助画面" in folded and "不能证明" in folded
    assert 'class="ui-image-trigger"' in folded and "capture timeout" in folded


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


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_preferred_viewport_cannot_displace_an_original_for_the_same_result(tmp_path, stage):
    state = dict(point="query", object_ref="T-07", state_ref="v3-ready", moment_ref="after")
    frames = [image(tmp_path, "locator", **state, full_page=False, preferred=True),
              image(tmp_path, "page", **state, full_page=True)]
    _, out = deliver(tmp_path, stage, [dict(step_id="S", status="passed", images=frames)])
    page = Path(out["report_html"]).read_text("utf8")
    assert '<figure id="case-1-step-1-image-2">' in page and page.count("<figure ") == 1
    assert '<li id="case-1-step-1-image-1">' in page.split('<details class="sources">')[1]
    rows = json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert [row["full_page"] for row in rows] == [False, True]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("operation", ["login", "recovery"])
def test_credential_surfaces_cannot_supply_business_pictures_or_inputs(tmp_path, stage, operation):
    frame = image(tmp_path, "private-screen", point="ordinary", full_page=True)
    protected = dict(step_id="C1", status="passed", operation=operation, images=[frame],
                     business_data={"输入": "PRIVATE_SAMPLE"})
    business = dict(step_id="B1", status="passed", operation="read", business_data={"显示名": "林沐 · 张**"})
    engine, out = deliver(tmp_path, stage, [protected, business])
    blind = engine.prepare_business_review(out, tmp_path.parent / (tmp_path.name + "-blind"))
    html = Path(out["report_html"]).read_text("utf8")
    assert "林沐 · 张**" in html and "凭据不展示" in html
    for artifact in (out["report_html"], out["evidence_index"], blind["blind"]):
        raw = Path(artifact).read_text("utf8")
        assert "PRIVATE_SAMPLE" not in raw and "private-screen" not in raw
    assert not json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert not list((tmp_path / "review-images").glob("*"))


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("kind", ["locator", "before"])
def test_full_page_dimensions_do_not_turn_context_into_result_evidence(tmp_path, stage, kind):
    frame = image(tmp_path, "context", point="query", moment_ref=kind, full_page=True,
                  run_id="batch", case_id="A", attempt_ref="1", step_id="S", object_ref="A7",
                  capture_id="only", captured_at="2026-12-23T00:00:01Z", preferred=True)
    _, out = deliver(tmp_path, stage, [dict(step_id="S", status="passed", images=[frame])])
    page = Path(out["report_html"]).read_text("utf8")
    assert 'data-page-proof="missing"' in page
    assert "<figure " not in page and "仅有辅助画面" in page


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_do_not_fill_an_unexecuted_step_from_this_or_a_different_attempt(tmp_path, stage):
    current = image(tmp_path, "stale", point="final", full_page=True, attempt_ref="1")
    for attempt, error in (("1", "E_STAGE_UNEXECUTED_IMAGE"), ("old", "E_STAGE_IMAGE_IDENTITY")):
        step = dict(step_id="S", status="not_executed", images=[dict(current, attempt_ref=attempt)])
        with pytest.raises(ValueError, match=error):
            deliver(tmp_path, stage, [step])
    assert not (tmp_path / "evidence-index.json").exists()


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_preserve_the_entire_observed_block_and_distinguish_a_later_failure(tmp_path, stage):
    actual = "甲 · 张**\n乙 · 林沐\n丙 · 周**\n" + "反馈 <第 3 行> " * 160 + "结尾"
    images = [image(tmp_path, name, point=point, full_page=True, object_ref="乙", state_ref=state)
              for name, point, state in [("提交前", "pre_submit", "draft"), ("受理", "receipt", "accepted"),
                                         ("结果失败", "failure", "failed")]]
    step = dict(step_id="S", status="failed", action="审核乙", actual_result=actual, images=images,
                business_data={"发起人": "林沐", "审核人": "张**", "接收人": "周**"})
    _, out = deliver(tmp_path, stage, [step])
    page = Path(out["report_html"]).read_text("utf8")
    assert actual.replace("<", "&lt;").replace(">", "&gt;") in page
    assert all(label in page for label in ("发起人", "审核人", "接收人"))
    assert page.count("<figure ") == 3
    assert all(f"{name}</figcaption>" in page for name in ("提交前", "受理", "结果失败"))
    rows = json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert [r["state_ref"] for r in rows] == ["draft", "accepted", "failed"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_a_late_retake_cannot_recover_a_transient_receipt(tmp_path, stage):
    event = dict(run_id="batch", case_id="A", attempt_ref="1", step_id="S", object_ref="A7",
                 point="receipt", moment_ref="receipt", full_page=True, document_time_origin=7)
    first = dict(event, request_id="old", missing_reason="dismissed", requested_at="2026-12-23T12:00:00Z",
                 onsite=dict(decision="retake", repair="storage fixed", repaired_at="2026-12-23T12:00:01Z"))
    late = image(tmp_path, "late", **event, captured_at="2026-12-23T12:00:02Z", capture_id="new",
                 repair_of="old", visual_review=dict(context="A7", at="2026-12-23T12:00:03Z"), original_origin=7)
    final = image(tmp_path, "result", **dict(event, point="final", moment_ref="final"),
                  captured_at="2026-12-23T12:00:03Z", capture_id="last")
    step = dict(step_id="S", status="passed", images=[first, late, final])
    _, out = deliver(tmp_path, stage, [step])
    page = Path(out["report_html"]).read_text("utf8")
    assert 'data-page-proof="missing"' in page
    assert 'dismissed' in page and '2026-12-23T12:00:02Z' in page
    assert '<figure id="case-1-step-1-image-2">' not in page
    assert '<figure id="case-1-step-1-image-3">' in page
    rows = json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert rows[1]["support"] == "context" and rows[1]["href"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("mode", ["origin", "neighbor", "unreviewed", "early", "valid", "state", "reused-request",
                                  "different-observation", "same-observation", "missing-observation",
                                  "boolean", "blank", "rejected"])
def test_preferred_retake_needs_the_original_failed_request_and_review(tmp_path, stage, mode):
    event = dict(run_id="batch", case_id="A", attempt_ref="1", step_id="S", object_ref="A7",
                 point="final", moment_ref="result", state_ref="v2", full_page=True, document_time_origin=7)
    if mode.endswith("-observation"):
        event.pop("state_ref")
        event["observation"] = "草稿"
    lost = dict(event, request_id="first", missing_reason="disk full", requested_at="2026-12-23T12:00:00Z",
                onsite=dict(decision="retake", repair="storage fixed", repaired_at="2026-12-23T12:00:01Z"))
    retake = image(tmp_path, "retake", **event, preferred=True, request_id="second", capture_id="replacement",
                   captured_at="2026-12-23T12:00:02Z", original_origin=7, repair_of="first",
                   visual_review=dict(context="A7", at="2026-12-23T12:00:03Z"))
    if mode == "origin":
        retake["original_origin"] = 3
    elif mode == "neighbor":
        retake["repair_of"] = "other"
    elif mode == "unreviewed":
        retake.pop("visual_review")
    elif mode == "boolean":
        retake["visual_review"] = True
    elif mode == "blank":
        retake["visual_review"] = dict(context=" ", at="2026-12-23T12:00:03Z")
    elif mode == "rejected":
        retake["onsite"] = dict(decision="missing")
    elif mode == "state":
        retake["state_ref"] = "v1"
    elif mode == "different-observation":
        retake["observation"] = "已发布"
    elif mode == "missing-observation":
        retake.pop("observation")
    elif mode == "reused-request":
        retake["request_id"] = "first"
    elif mode == "early":
        retake["captured_at"] = "2026-12-23T12:00:00Z"
    direct = image(tmp_path, "final", **event, capture_id="verified", captured_at="2026-12-23T12:00:03Z")
    step = dict(step_id="S", status="passed", images=[lost, retake, direct])
    untouched = json.dumps(step)
    engine, out = deliver(tmp_path, stage, [step])
    html = Path(out["report_html"]).read_text("utf8")
    valid = mode in ("valid", "same-observation")
    assert ('data-page-proof="present"' in html) is valid
    assert ('data-page-proof="missing"' in html) is not valid
    winner, alternate = (2, 3) if valid else (3, 2)
    assert f'<figure id="case-1-step-1-image-{winner}">' in html and html.count("<figure ") == 1
    assert f'<li id="case-1-step-1-image-{alternate}">' in html.split('<details class="sources">')[1]
    if not valid:
        assert "补拍依据不足，仅供参考" in html
    rows = json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert rows[1]["href"] and (rows[1].get("support") == "context") is not valid
    blind = engine.prepare_business_review(out, tmp_path.parent / (tmp_path.name + "-blind"))
    facts = json.loads(Path(blind["blind"]).read_bytes())["steps"][0]["images"]
    assert (facts[1].get("support") == "context") is not valid
    assert json.dumps(step) == untouched


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_step_local_folds_keep_business_keys_and_technical_details_separate(tmp_path, stage):
    steps = []
    for name, status, points in [
        ("open", "passed", ["ordinary"]),
        ("fill", "passed", ["ordinary", "ordinary"]),
        ("read", "passed", ["ordinary", "query"]),
        ("write", "passed", ["pre_submit", "receipt", "final"]),
        ("stop", "failed", ["locator", "failure"]),
        ("uncertain", "unknown", ["unknown"]),
        ("target", "blocked", ["locator"]),
        ("chosen", "passed", ["author"]),
    ]:
        shots = [image(tmp_path, f"{name}-{n}", point=point, full_page=point != "locator")
                 for n, point in enumerate(points)]
        steps.append(dict(step_id=name, status=status, images=shots, phase="test",
                          decision_reason="proof-" + name))
    _, out = deliver(tmp_path, stage, steps)
    html = Path(out["report_html"]).read_text("utf8")
    rows = json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert len(rows) == 13
    for i, (ordinary, key) in enumerate([(1, 0), (2, 0), (1, 1), (0, 3), (1, 1), (0, 1), (1, 0), (0, 1)], 1):
        anchor = f"case-1-step-{i}"
        step = html.split(f'<li id="{anchor}">')[1].split("</li>")[0]
        body, technical = step.split('<details class="step-technical">')
        proof = "proof-" + steps[i - 1]["step_id"]
        assert proof in technical and proof not in body
        visible, sep, hidden = body.partition('<details class="ordinary-images">')
        assert bool(sep) == bool(ordinary)
        assert hidden.count('class="ui-image-trigger"') == ordinary
        assert visible.count('class="ui-image-trigger"') == visible.count("<figure ") == key
        if key:
            assert f'href="#{anchor}"' in html
        if i == 7:
            assert "辅助画面，不能证明本步结果" in hidden and 'data-page-proof="missing"' in body
    for row in rows:
        assert html.count(f'id="{row["anchor"]}"') == 1
        assert f'href="#{row["anchor"]}"' in html
        assert sha256((tmp_path / unquote(row["href"])).read_bytes()).hexdigest() == row["sha256"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_same_pixels_do_not_reassign_receipt_and_final_evidence(tmp_path, stage):
    # All fixtures have identical bytes. Only the two known copies of the same result share a figure.
    def capture(name, point, moment, observed, **data):
        return image(tmp_path, name, point=point, object_ref="A7", moment_ref=moment, full_page=True,
                     document_time_origin=100, observation=observed, **data)

    frames = [capture("即时", "receipt", "receipt:create", "新增提示，结果另核"),
              capture("结果", "final", "final", "Created", state_ref="v1"),
              capture("指定结果", "final", "final", "Created", state_ref="v1", preferred=True),
              capture("后续变化", "final", "final", "Rejected", state_ref="v2")]
    dual = capture("已关闭", "receipt", "receipt:close", "Closed", final_goal="已关闭")
    _, out = deliver(tmp_path, stage, [dict(step_id="create", status="failed", images=frames),
                                      dict(step_id="close", status="passed", images=[dual])])
    html = Path(out["report_html"]).read_text("utf8")
    body, index = html.split('<details class="sources">')
    assert body.count("<figure ") == 4
    for i in (1, 3, 4):
        assert f'<figure id="case-1-step-1-image-{i}">' in body
    assert '<li id="case-1-step-1-image-2">' in index
    assert "回执同时证明最终目标「已关闭」" in body
    assert body.count("回执同时证明最终目标") == 1
    rows = json.loads(Path(out["evidence_index"]).read_bytes())["images"]
    assert [r["point"] for r in rows] == ["receipt", "final", "final", "final", "receipt"]
    assert len({r["sha256"] for r in rows}) == 1
    for r in rows:
        assert html.count(f'id="{r["anchor"]}"') == 1
        assert sha256((tmp_path / unquote(r["href"])).read_bytes()).hexdigest() == r["sha256"]


def test_chrome_preserves_viewport_gaps_without_publishing_locator_originals(tmp_path):
    raw = image(tmp_path, "local-only", point="before", full_page=False, locator_only=True)
    missing = dict(point="after", full_page=False, locator_only=True, missing_reason="host <unavailable>")
    steps = [dict(step_id="S1", status="passed", images=[raw, missing]),
             dict(step_id="S2", status="passed", viewport_gap="legacy reason", images=[raw]),
             dict(step_id="S3", status="passed", viewport_gap="same", images=[dict(missing, missing_reason="same")]),
             dict(step_id="AUTH", status="passed", images=[dict(missing, missing_reason="private gap")])]
    _, out = deliver(tmp_path, "explore-chrome", steps)
    page = Path(out["report_html"]).read_text("utf8")
    first, second, third, auth = page.split('<li id="case-1-step-')[1:]
    assert "视口图缺口" in first and "host &lt;unavailable&gt;" in first
    assert "legacy reason" in second and third.count("<dd>same</dd>") == 1
    assert "private gap" not in auth and "local-only" not in page
    assert not json.loads(Path(out["evidence_index"]).read_bytes())["images"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("status,label", [("passed", "符合预期"), ("failed", "失败"), ("unknown", "结果未知")])
def test_legacy_photo_does_not_replace_the_original_step_status(tmp_path, stage, status, label):
    frame = image(tmp_path, "legacy", point="ordinary", full_page=True)
    _, out = deliver(tmp_path, stage, [dict(step_id="S", status=status, action="核对", images=[frame])])
    html = Path(out["report_html"]).read_text("utf8")
    assert 'class="ui-image-thumb"' in html
    assert f'data-state="{status}"' in html and f"<span>{status} · {label}</span>" in html
    assert "本步无业务必验" not in html and "原始执行回执" not in html


def publish_with_requirements(tmp_path, stage, frame, **fields):
    engine = selected_suite().load_package("execution-report")
    req = dict(step_id="S", operation="read", action="核对", expected_result="Stage = Confirm",
               result_checks=[dict(id="stage", expected="Confirm")])
    original = dict(version="1.3", case_id="A", source="approved.md#A&B", steps=[req])
    step = dict(step_id="S", status="passed", action="核对", operation="read", images=[frame], **fields)
    case = dict(case_id="A", branch_id="main", run_id="r", attempt_ref="one", status="observed",
                original_requirements=original, steps=[step])
    cases = engine.assess_batch(dict(stage=stage, run_id="r", cases=[case]), tmp_path)
    return engine.publish_stage_report(stage, "r", cases, tmp_path)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_photo_source_cannot_override_the_approved_business_source(tmp_path, stage):
    frame = image(tmp_path, "screen", point="ordinary", full_page=True, source_ref="capture&A")
    report = publish_with_requirements(tmp_path, stage, frame)
    html = Path(report["report_html"]).read_text("utf8")
    details = html.split('<details class="step-technical">', 1)[1].split("</details>", 1)[0]
    assert "依据 approved.md#A&amp;B" in details and "capture" not in details
    assert "capture&amp;A" in html.split('<details class="sources">', 1)[1]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("receipt,missing,affected", [("gap", 0, 1), ("observed", 0, 0), ("observed", 1, 1)])
def test_recorded_image_loss_is_separate_from_page_coverage(tmp_path, stage, receipt, missing, affected):
    if missing:
        frame = dict(point="ordinary", full_page=True, missing_reason="disk full")
    else:
        frame = image(tmp_path, "page", point="ordinary", full_page=True, step_id="S", run_id="r",
                      attempt_ref="one", case_id="A", capture_id="page", object_ref="T1",
                      captured_at="2026-12-13T10:30:00Z")
    report = publish_with_requirements(tmp_path, stage, frame, receipt_evidence=receipt)
    summary = json.loads(Path(report["execution_summary"]).read_bytes())
    html = Path(report["report_html"]).read_text("utf8")
    assert summary["page_quality"]["missing_cases"] == affected
    assert summary["cases"][0]["assessment"]["evidence"]["missing_images"] == (["S"] if missing else [])
    assert f"原件标注缺图 {missing} 步" in html
    quality = html.split('id="page-quality">', 1)[1].split("</p>", 1)[0]
    assert f"截图待补 {affected} 例" in quality and "即时回执取图时段" in quality
    if not affected:
        assert "仍需独立校验" in quality and "整页齐备" not in quality
    if receipt == "gap":
        assert "无法核实即时提示与取图时段重合" in html
