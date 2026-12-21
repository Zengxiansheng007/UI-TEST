# CR-20261221-734 - 便携导出保留辅助画面及其证明限制

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | #117 便携报告复核发现 |
| Baseline | portable_report.py SHA-256 1a9d3cd3a0b3ad98c0df707b58fb6c83faadf2bda53cc619a2626a3e98d765a4 |
| Author | Codex |
| Related Records | CR-20261219-802、CR-20261221-730 |

## Summary

导出器与便携读回器精确识别普通图前的辅助说明。导出时丢图也保留这段说明。

## Context And Problem

日常报告渲染定位、操作前及其他辅助图时在图片锚点内增加限制段落。便携导出的图片匹配只允许纯文本。实际登记的 69 个图片锚点中，33 个匹配原图，12 个匹配缺图，其余 24 个定位图均未匹配，导致 E_STAGE_PORTABLE_INDEX。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/stage_report.py | render_step | 提取原有辅助段落供两端共用，日常输出不变 |
| scripts/portable_report.py | PICTURE | 仅允许普通图容器中出现这一完整段落，连同锚点原样保留 |
| tests/test_portable_report.py | 导出与读回 | 两种探索来源各测有图和导出丢图，另测四种冲突 |

## Decision And Alternatives

沿用受控标记匹配，将共用常量按字面量转义。任意 HTML 会模糊相邻证据的边界，丢弃说明会影响读者理解，故排除这两种处理。

## Detailed Change

在普通图 div 锚点后匹配完整辅助段落或原有纯文本。图片替换或降级为缺图时仍返回同一个前缀。便携复核读取相同的图片结构。图注和索引列表沿用原语法。

## Impact Analysis

保持步骤身份、原路径、内容摘要、索引完整性和缺图核对。没有新增采集、报告登记、业务操作或复核裁决。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 修复前 | pytest -k auxiliary | 4 个导出正例复现索引错误，4 个拒绝用例通过 | synthetic-red.log |
| 修复后 | pytest 测试 portable_report、report_step_facts、report_lifecycle | 首轮 42 通过，4 项缺 review/tests 导入路径，补齐测试路径后 4 项通过 | green.log、lifecycle.log |
| 原件对照 | 对同一已登记日常报告调用 export_portable、inspect_portable | 69 个锚点与摘要一致，57 张图、12 处缺图和 24 条限制，原登记等五个文件摘要未变 | real-red.log、real-green.log |

## Safety And Privacy

使用合成回归和获准的本机只读原件。包内仅记录计数和缺陷，不收录业务内容、凭据或原图。六个变更文件的敏感字段及本机私有标识扫描未发现匹配。validate_create_skill.py --require-change-records 返回 validated-candidate，各级问题数为零。原件和导出副本留在本机。

## Risks And Follow-up

测试只覆盖本次变更。新增自定义图片容器须同步验证读写与错绑。整套回归由集成方完成，程序检查不代替独立目视复核。

Refs: #117 / #140 / #141
