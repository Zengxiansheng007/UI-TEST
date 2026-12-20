# CR-20261219-801 - 在探索步骤内并排查看输入、预期、实际与截图

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | user request |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a |
| Author | Codex |
| Related Records | CR-20261214-539, CR-20261214-520 |

## Summary

每步在同一视野内展示操作、业务数据、预期、实际和证据。保持独立复判及历史报告不变。

## Context And Problem

旧页混排执行来源、回读、监测诊断和截图。预期和实际可能隐藏在折叠详情里，输入没有单独位置。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | 业务步骤 | 说明阅读顺序和输入边界 |
| scripts/business_step.py | business_step | 显示本步事实并转义文本 |
| scripts/stage_report.py | render_step, render_stage_html | 保持步骤归属及缩略图查看器，分离诊断 |
| assets/stage-report.css | 探索业务视图 | 同行比较、窄屏换行 |
| tests/test_business_step.py | 离线合成 | 两路线、失败与缺证、隐私及图像归属 |

## Decision And Alternatives

直接复用原时间线、原图查看器与索引，不新增第二套步骤或重编序号。

## Detailed Change

只读本次步骤中允许展示的 business_data。保留 0、false、空字符串。区分未采集、无输入、无执行记录、只引用和明确未执行。技术详情可展开核实，截图与整页缺口仍在原步骤。正式执行不增加探索字段。

## Impact Analysis

原入口及原图链接不变，历史观察可单独离线重建到新目录。新页面需按新版重新复核。未新增执行、安装、审批或外发权限。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Offline | pytest tests/test_business_step.py | 7 passed, included in full suite | tests/test_business_step.py |
| Regression | pytest tests | 149 passed in 288.11s including 27 focused regressions | 离线合成回归 |
| Package | validate_create_skill.py --require-change-records | validated-candidate, P0/P1/P2 all zero | 本地检查 |
| Sensitive | changed-line scan | no findings across the 12 changed files | 新增内容扫描 |

## Safety And Privacy

只展示业务标量。登录信息使用说明文字。不得向输入字段写入凭据或原始请求，不从登录回执、请求或计划推断业务值。

## Risks And Follow-up

旧记录的未采集字段无法恢复。浏览器目视检查、真实授权数据接入与独立复核由集成方另验。本次无新业务执行。

Refs: [Index](../../../index.md)
