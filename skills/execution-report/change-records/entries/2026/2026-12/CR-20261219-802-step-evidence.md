# CR-20261219-802 - 优先展示业务整页，按同一步传递可核对的实际输入

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | review finding · N33 / N34 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a + CR-20261219-801，原文件按覆盖清单 SHA-256 核对 |
| Author | Codex |
| Related Records | CR-20261219-801 |

## Summary

保持原图归属与顺序，修复普通图预览和同版盲评数据缺口。

## Context And Problem

普通图旧逻辑只按是否可点击选择第一张，定位画面可盖过操作后整页。盲评原始事实未保留业务输入，输入过滤缺少恢复码等字段。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | 核对探索报告 | 说明辅助图与原始输入 |
| references/business-review.md | 复判使用数据 | 说明授权、空对象和缺项 |
| scripts/stage_report.py | render_step | 保留代表图，按元数据选择普通图 |
| scripts/business_step.py | public_inputs | 共用授权字段投影和凭据标签过滤 |
| scripts/business_review.py | review_material | 只投影当步输入，不采纳计划值和原判 |
| tests/test_report_step_facts.py | 合成回归 | 比较两路线、缺图、登录、恢复、业务显示名称和正式入口 |

## Decision And Alternatives

复用已校验并绑定到本步骤的图片序列。索引与证据定位保持原值，不依赖图片标题或 HTML 片段推断图像用途。

## Detailed Change

已有关键代表图保持常显。无代表图时在同一步选择可用的直接业务整页，操作前、辅助视口和定位图明确标注证据边界。折叠区保留其余图。盲评只接收已记录步骤中获准的业务标量，对确认无输入保留空对象，对未采集、引用、未执行或未派发不补值。

## Impact Analysis

只调整探索的业务视图与盲评输入。Playwright 仍用原 V5。生成后的报告与复判材料须按新版本重新独立审查。已有历史文件不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Reproduction | pytest tests/test_report_step_facts.py | 原版 9 项失败、正式兼容通过，恢复与备份别名另 5 项失败 | 合成样本 |
| Regression | pytest tests | 核心修复 166 passed，随后仅对齐凭据别名及追加别名测试 | 离线报告包 |
| Focused | pytest 5 focused modules | 最终 18 项新增检查通过，连同业务视图、业务复判、日常和便携图像检查共 65 passed | 业务输入、辅助图与正式兼容 |
| Package | validate_create_skill.py --require-change-records | validated-candidate，P0/P1/P2 均为 0 | 本地候选 |
| Sensitive | changed-line scan | 13 文件新增内容扫描未命中 | 增量检查 |

## Safety And Privacy

登录与恢复标记按业务字段名过滤，保留业务显示名和正常文本。只允许已批准的标量输入，不采集请求、凭据或原始日志。生成阶段过滤不能代替采集阶段的许可检查。

## Risks And Follow-up

仅用本地合成样本。真实页面、业务身份、外发权限和新版独立复核由集成方另验。无截图时保留证据缺口，未知业务值不能从计划倒推。

Refs: [Index](../../../index.md)
