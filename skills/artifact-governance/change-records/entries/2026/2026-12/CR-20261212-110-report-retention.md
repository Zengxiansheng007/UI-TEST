# CR-20261212-110 - 报告图片与阶段保留预演

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | artifact-governance |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation |
| Source | [UI-TEST #110](https://github.com/Zengxiansheng007/UI-TEST/issues/110) · #95 G01–G03 |
| Baseline | c4596b3b999816f4b59fe31736a405693eabd9e4 |
| Author | Codex |
| Related Records | CR-20261209-288 |

## Summary

在阶段预演中识别模块报告和按步骤使用的共享原图。

## Context And Problem

原盘点遗漏产品 report 目录，按普通路径读取 HTML 图片元数据，无法定位百分号编码的文件名。原步骤索引列为证据文件，索引独有的图片缺少使用方。任一问题都可能遗漏仍受保护的共享图片。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | Safety and validation | 说明保留规则和核验入口。 |
| scripts/artifact_inventory.py | report, stage, DEFAULT_ROOTS | 盘点正文及其链接和独立步骤图片索引。 |
| tests/test_report_retention.py | CLI | 正向核对跨步骤和跨阶段共享，反向核对异常引用。 |

## Decision And Alternatives

沿用项目阶段台账和既有按分支排名逻辑，保持调度入口和审批范围不变。报告入口和打包文件只按文件盘点。只有原生阶段或纳入范围的旧阶段参与保留排名。

## Detailed Change

把索引和日常报告关联到同一阶段，从报告所在位置解析图片 URL，按已知用例、分支、尝试和步骤保留使用方。历史本机绝对路径继续按原路径处理。索引错配和不可信引用标为待核。

## Impact Analysis

盘点、两种预演和后续复核共享文件归属。仍被受保护阶段引用的图片加入留用清单。未调整调度、打包、批准、归档或释放流程。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 入口、盘点、保留和调度 | pytest 定向离线回归 | 15 项通过 | test_report_retention.py、test_governance_entry.py 的盘点入口、test_artifact_inventory.py、test_retention_preview.py、test_scheduled_preview.py |
| 公开双阶段隔离副本和受控补充 | inventory、preview、scheduled-preview | 18 个阶段预演一致 | 本地 #110 验收目录中的清单、摘要和独立运行记录 |
| 调度 | 同条件复核 #50 第二次 Windows 触发、对应清单和调度逻辑 | 35 份原件摘要、16 项决定及原因一致 | 本地 #110 验收目录的 scheduler.json |
| Skill 结构与记录 | validate_create_skill.py --require-change-records 和敏感内容检查 | 通过 | 本地 #110 验收记录 |

## Safety And Privacy

只在隔离样本上运行盘点和预演。没有新增任务、批准、归档、释放或外部调用。未将现场样本或用户路径写入产品包。

## Risks And Follow-up

本轮同条件调度命令通过 CLI 验证。实际 Windows 触发沿用已验条件。新交付链路归档通读由 #111 验收。未申请安装或宿主晋级。

Refs: [#95](https://github.com/Zengxiansheng007/UI-TEST/issues/95)
