"""Synthetic, read-only rebuilds. No browser, endpoint, accounts or model."""
import base64
import hashlib
import json
from pathlib import Path

import pytest
from ui_test_core.suite import selected_suite


def rebuild(folder, stage, steps, **extra):
    run = folder / "r"
    run.mkdir()
    case = dict(case_id="A", branch_id="main", attempt_ref="first", run_id="r",
                browser_binding=dict(pageId=1, targetId="sample"), status="blocked", steps=steps, **extra)
    archive = run / "observations.json"
    raw = json.dumps(dict(stage=stage, run_id="r", cases=[case]), ensure_ascii=False).encode()
    archive.write_bytes(raw)
    result = selected_suite().load_package("execution-report").rebuild(archive, None, folder / "result")
    assert archive.read_bytes() == raw
    return Path(result["report_html"]).read_text("utf8")


def row(page, number):
    return page.split(f'<li id="case-1-step-{number}"', 1)[1].split('</li>', 1)[0]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_step_compares_facts_before_receipts_and_keeps_non_execution_separate(tmp_path, stage):
    steps = [
        dict(step_id="AUTH", action="登录", status="passed", operation="login", business_data={"输入": "NEVER_RENDER"},
             verification_actor="playwright", actual_result="工作台可见"),
        dict(step_id="S1", action="提交 <稿件>", expected_result="列表可见\n共 1 条", actual_result="未取得回读",
             reason="E_FEEDBACK_GAP", status="blocked", action_actor="chrome-devtools-mcp", phase="test",
             action_tool="click", action_receipt_ref="ref-one", business_data={"标题": "<script>draft</script>",
             "序号": 0, "发布": False, "备注": "", "密码": "HIDDEN_SAMPLE", "嵌套": ["INVALID_FIELD"]}),
    ]
    planned = [dict(step_id=s["step_id"], action=s["action"]) for s in steps]
    planned += [dict(step_id="S2", action="核对", expected_result="列表包含稿件", business_data={"标题": "PLANNED_ONLY"})]
    html = rebuild(tmp_path, stage, steps, planned_steps=planned, stopped_before="S2")
    assert "受控账号 · 凭据不展示" in row(html, 1)
    assert all(word not in html for word in ("NEVER_RENDER", "HIDDEN_SAMPLE", "INVALID_FIELD", "PLANNED_ONLY"))
    second = row(html, 2)
    business, details = second.split('<details class="step-technical">', 1)
    assert all(word in business for word in ("S1 · 提交 &lt;稿件&gt;", "使用数据", "预期结果", "实际结果", "业务截图",
        "标题", "&lt;script&gt;draft&lt;/script&gt;", "序号</b>　0", "发布</b>　false", "空字符串",
        "列表可见\n共 1 条", "未取得回读", "E_FEEDBACK_GAP", 'data-page-proof="missing"'))
    assert "ref-one" in details and "启动" not in business
    assert "未执行 · 无实际结果" in row(html, 3) and "列表包含稿件" in row(html, 3)
    assert "整页待补" not in row(html, 3)


def test_distinguish_empty_missing_reference_and_uncertain_steps(tmp_path):
    steps = [dict(step_id="S1", action="查询", business_data={}, page_result=dict(actual=False), status="passed"),
             dict(step_id="S2", action="读取", expected_result=0, actual_result=False, status="unknown")]
    plans = [dict(step_id="S3", action="沿用", reference_only=True), dict(step_id="S4", action="待查")]
    html = rebuild(tmp_path, "midscene", steps, planned_steps=plans)
    assert "无输入数据" in row(html, 1) and "页面回读</dt><dd>false" in row(html, 1)
    assert "未采集使用数据" in row(html, 2) and "预期结果</h4>0" in row(html, 2)
    assert "实际结果</dt><dd>false" in row(html, 2)
    assert "引用已有事实，本次无新动作" in row(html, 3)
    assert "缺少记录，无法判断是否执行" in row(html, 4)
    assert "未执行 · 无实际结果" not in row(html, 4)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("point", ["blocked", "ordinary"])
def test_thumbnail_uses_existing_viewer_and_never_duplicates_the_evidence(tmp_path, stage, point):
    engine = selected_suite().load_package("execution-report")
    img = tmp_path / "capture.gif"
    raw = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
    img.write_bytes(raw)
    frame = dict(path=str(img), point=point, sha256=hashlib.sha256(raw).hexdigest(), caption="原图")
    step = dict(step_id="S", action="打开", status="blocked", images=[frame])
    case = dict(case_id="A", branch_id="main", attempt_ref="first", run_id="r", status="blocked", steps=[step])
    result = engine.publish_stage_report(stage, "r", [case], tmp_path)
    page = Path(result["report_html"]).read_text("utf8")
    visible, divider, folded = row(page, 1).split('<div class="business-images">', 1)[1].partition(
        '<details class="ordinary-images">')
    assert bool(divider) == (point == "ordinary")
    business = folded if divider else visible
    assert 'class="ui-image-trigger"' in business and 'class="ui-image-thumb"' in business
    assert page.count('id="case-1-step-1-image-1"') == 1 and page.count('<img class="ui-image-thumb" ') == 1
    assert img.read_bytes() == raw


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_successful_action_does_not_prove_an_unreadable_required_result(tmp_path, stage):
    step = dict(step_id="open", action="Review", status="passed", expected_result="Stage = Confirm",
                operation="aiTap" if stage == "midscene" else "click", action_receipt_ref="act",
                action_tool="aiTap" if stage == "midscene" else "click", actual_result="未取得",
                action_actor="midscene" if stage == "midscene" else "chrome-devtools-mcp",
                results=[dict(result_id="open-0", expected="Confirm", status="unreadable")])
    req = dict(step_id="open", action="Review", operation=step["operation"], expected_result="Stage = Confirm",
               result_checks=[dict(id="open-0", expected="Confirm")])
    original = dict(version="1.3", case_id="A", source="case.md", steps=[req])
    next_step = dict(req, step_id="later", action="Next")
    original["steps"].append(next_step)
    html = rebuild(tmp_path, stage, [step], original_requirements=original,
                   planned_steps=[req, next_step], stopped_before="later")
    business, details = row(html, 1).split('<details class="step-technical">', 1)
    assert "业务必验 · open-0" in business and "未取得读值 · 未判定" in business
    assert "本步业务必验 · 未判定" in business and 'data-state="unknown"' in business
    assert "passed" not in business and "原始执行回执</dt><dd>passed" in details
    assert "业务结果 · 未判定" in html
    later = row(html, 2)
    assert "未执行 · 无实际结果" in later and "<span>未执行</span>" in later
    assert "原始执行回执" not in later


@pytest.mark.parametrize("stage", ["explore-chrome", "midscene"])
def test_supplemental_observation_belongs_to_the_recorded_step_only(tmp_path, stage):
    proof = dict(result_id="region", object_ref="item <2>", approval_ref="scope-22", at="12:10:11",
                 observed_at="12:10:13", actor="codex", phase="p1-after", outcome="restored", reason="outside",
                 observation_ref="previous", impact="符合", actual=False,
                 evidence=dict(file="trace.json", pointer="/1/actual"))
    step = dict(step_id="S1", action="读取区域", status="passed", limited_reads=[proof], phase="test",
                action_actor="chrome-devtools-mcp", action_tool="click", action_receipt_ref="tool-record")
    page = rebuild(tmp_path, stage, [step, dict(step, step_id="S2", reference_only=True, status="referenced")])
    body = row(page, 1).split('<details class="step-technical">')[0]
    assert all(value in body for value in ("缺项 region", "移出视口", "许可 scope-22", "item &lt;2&gt;",
        "12:10:11", "12:10:13", "所见 false", "来源 trace.json#/1/actual", "符合", "p1-after"))
    assert page.count("临场补读 · region") == 1 and "所见 false" not in row(page, 2)
