# CR-20261212-111 - 独立归档与原图归属核验

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | artifact-governance |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation |
| Source | [UI-TEST #111](https://github.com/Zengxiansheng007/UI-TEST/issues/111) · #95 G04、G05 |
| Baseline | 291d9dfb24f3fe03d4bb779f40897ece6568a5a3 |
| Author | Codex |
| Related Records | CR-20261212-110 |

## Summary

按阶段记录查找机器文件，从模块报告解析图片和版本链接。保留原件和离线入口的对应关系。

## Context And Problem

旧读取器在模块目录查找执行摘要，未区分 URL 编码与文件名。步骤图片的索引、实际缩略图和登记摘要可能不一致。预演阶段已经转存的临时采集路径仍可能阻断归档。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | Safety and validation | 说明断开原工作目录后的核对入口、失败处理和回归。 |
| scripts/archive_reader.py | archive_view, ReportReader, verify_attempt | 分开解析基准，按步骤核实图片和引用。 |
| scripts/artifact_inventory.py | report, attempt | 核实转存后持久图片的归属。 |
| scripts/stage_archive.py | archive | 用批准时记录定位原件变化。 |
| scripts/stage_release.py | release | 在复核内容变化时返回文件及使用方。 |
| tests/test_offline_archive.py | offline daily reports | 共享、缺图、换图、缩略图及索引回归。 |

## Decision And Alternatives

沿用批准范围和封存目录，不借用便携 HTML。原文件逐一保留，显示版只改写可核实的本地链接。

## Detailed Change

机器结果和步骤索引从 stage.json 同级读取。正文及索引中的展示 URL 从 report_ref 位置解析，保留关联探索的步骤锚点。按用例、分支、尝试、步骤、采集号和摘要识别登记的持久原图。批准后发现内容不符时返回原路径和使用方。

## Impact Analysis

沿用现有预演、归档和释放前核查入口，不增加可释放范围。工作文件需保留时可按原有盘点入口复查。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 模块与离线归档 | pytest 定向回归 | 见本地结果 | tests/test_offline_archive.py、主套件归档及保留回归 |
| 已批准副本 | preview、approve、archive、verify-archive、inventory | 见本地逐件核验 | #111 隔离验收目录的 proof.json、archive.json、异常回执与运行记录 |
| Skill 结构和记录 | validate_create_skill.py --require-change-records | 见本地校验 | #111 变更记录和扫描输出 |

## Safety And Privacy

仅使用本地隔离材料和合成测试，不申请调度、安装、业务操作或远端写入。实际工作原件不变。

## Risks And Follow-up

本票核查独立读取和不合格保留。批准后的正常工作副本释放、恢复及中断接续另由后续任务核实。未申请宿主晋级。

Refs: [#95](https://github.com/Zengxiansheng007/UI-TEST/issues/95)
