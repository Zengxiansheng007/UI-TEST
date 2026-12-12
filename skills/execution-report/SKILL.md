---
name: execution-report
description: Use when rebuilding an offline stage report from Chrome or Midscene observations, a published Playwright dispatch batch, or a sealed standalone pytest session with its original attempts and screenshots.
---

# Rebuild a stage report

Open the scripts directory of the selected main UI-Test Skill and run `python ui_test_suite.py --suite <ui-test> execution-report --observations <observations.json> --output <new-directory>` for exploration.

For a dispatched Playwright stage, use `execution-report --task-ref <original-dispatch-journal> --batch-ref <batch-id> --output <new-directory>`. Keep the journal at its original path and retain the published stage record, all referenced sessions, terminal receipts, V5 and evidence. Select an output outside the original project. This command reassembles every journal row in order under the published PB stage ID.

For a standalone pytest session, use `execution-report --session <evidence/sessions/SESSION-…json> --output <new-directory>`. This selects exactly that session. Ask for the source and batch ID if several stages match.

The [report reader](scripts/__init__.py) loads the producer for the selected input. Both stages use the [shared stage renderer](scripts/stage_report.py).

## Daily images

Keep the published report with its stage evidence. Open it offline at the returned path. Do not distribute a detached HTML as a self-contained report. Ordinary images expand within each step. Key states remain visible and alternate captures remain available through the evidence index.

The [daily image resolver](scripts/daily_images.py) reuses durable originals in the owning stage. Mark a short-lived capture with `temporary: true` or its known `expires_at`. The resolver preserves temporary, external, cross-volume and approved embedded pixels in `review-images/` before publication. Check `images` in the index for the original reference, owner, step, SHA-256 and HTML-relative URL or the missing reason. Keep the original capture identities and masking. Never substitute pixels or a new browser run.

## Validation

Read the returned HTML, execution summary and evidence index. Verify the stage ID, case identities and recorded attempts against the supplied original. Return those three artifacts and finish.

## Safety and escalation

For missing, ambiguous or conflicting inputs, return the diagnostic and request the named original or selected installation. The output directory must be new. An offline rebuild consumes recorded evidence and performs no business actions.

## 发布和更正日常报告

实际阶段收尾（含受阻、失败、未知）交付一次 `report_url`。正文位于所选产品的 `report/<业务起步模块>/日期-主题-阶段-短号.html`，摘要、证据索引、原图及 `stage.json` 保持在原阶段。用 `stage.json` 的 `report_ref` 相对产品根目录找到正文，按正文目录解析图片，按原阶段解析证据。引用历史资料或 P1 全覆盖时仅交回原链接。

产品不明时保留观察原件、封存会话或派发日志，先问所属产品。本次任务的产品根目录可提供 UTF-8 无 BOM 的 `report-owner.json`，按批准的业务信息填写。单一主题可用 `{"start_module":"消息管理","topic":"发送消息"}`。逐例指定时用 `{"cases":[{"case_id":"A","branch_id":"main","start_module":"消息管理","topic":"发送消息"}]}`。探索用例也可直接声明这两个字段。首例的起步模块决定归属，不从公共登录、菜单路径或结果页推断。缺失和冲突都先在“待归类”交付，报告说明原因。

确认模块后执行 `python ui_test_suite.py --suite <ui-test> execution-report --stage-record <原运行目录/stage.json> --start-module 消息管理`。按[归属核验](scripts/module_report.py)检查阶段、摘要、图片及正文，成功后切换原记录、刷新项目目录并为旧链接保留跳转。切换中断可重发同一更正命令。正文或图片冲突先核实原件。历史同名报告、缺件及脚本通过原登记或已配置的历史目录查询，保持原位。显式离线重建和历史诊断输出不增项目登记。

## 跨模块批次

在获准清单中逐例核对业务起步模块。按用例和分支提供归属，例如 `{"cases":[{"case_id":"A","branch_id":"main","start_module":"消息管理"},{"case_id":"B","branch_id":"main","start_module":"公告管理"}]}`。先完成的用例和失败顺序均不改变首例归属。首例待归类期间，仍可从其他已确认模块打开报告。

交付原阶段的唯一 `report_ref`。其余模块目录下的 HTML 是相对跳转，禁用脚本时点击文中链接。按产品根目录解析 `report_owner.entry_refs`。更正后重新打开各入口，核对同一阶段号、用例及末尾的版本、尝试和证据索引。仅依据登记的来源查回探索，有多次关联正式执行时从探索末尾进入项目目录。保留独立执行和来源未知的原标记。入口内容冲突时核实原件后再重试，保留无关历史文件。
