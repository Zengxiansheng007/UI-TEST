# CR-20261229-212 - 核对原对象并接续待查编辑

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff, references-and-assets |
| Source | #117 v1.4 · W033、W034 · #140、#142 · 集成复审 4、6 |
| Baseline | 9237bc18e996b614b1a004b5f528399610f96511 |
| Author | Codex |
| Related Records | CR-20261229-211 |

## Summary

核对原候选和每笔结果，用旧身份和新显示名复验，待查编辑先只读核实。

## Context And Problem

接续入口只识别创建，清理时无法复核已改名对象。 已撤销定位动作的旧接续方式不适用于已经派发的编辑。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_flow.py、workflow.py | 入口 | 限制引用、执行器、写入顺序和候选，跨候选仅准核实既有写入 |
| scripts/interactive.cjs、effect_guard.cjs | 派发 | 已用写入不重领。当前账号、标识、改名和查回依据必须一致 |
| scripts/ui_test_core/interactive_projection.py、interactive_publish.py | 封存 | 复核每个对象的原件和显示名，保留原段归属和首返缺口 |
| tests/interactive_resume.test.cjs、test_interactive.py、test_interactive_publish.py | 离线验证 | 许可、摘要、身份、展示值、重放和拒绝路径 |
| references/interactive-exploration.md | 同一任务的串行断点接续 | 记录引用数据结构及本轮技术复核要求 |

## Decision And Alternatives

沿用原始派发和封存记录，拒绝重建、改写原件或重置额度。新批准快照须与新段运行和计划一致，保留旧段文件和原许可范围。

## Detailed Change

先对同段多次已办写入和待查编辑逐项核对。D05 未取得时不补认。待查编辑仅开放既定查回，不能在结果不明时清理。跨候选只允许在原范围内查既有写入，不合并为独立完成。

## Impact Analysis

需配套两个 Skill，跨段查回与最终登记依赖本轮共用查回和任务汇总实现。保留旧版单笔、未派发证明以及独立重开路径。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | 同一合成批次的改名前后、授权换轮 | 原判拒绝多写和新快照，旧展示值未被拒绝 | Tmidr/red-js.txt、red2-py.txt |
| 定向 | node --test skills/ui-test/tests/interactive_resume.test.cjs 与 pytest -k "resume or p1_selection or checked_prefix or midscene_seeds" | 已核离线回归。Windows 临时目录联接单独验证 | Tmidr/green1-js.txt、green2-js.txt、green1-py.txt、green2-py.txt、redirect-js.txt |
| 包检查 | validate_create_skill.py --require-change-records | 见本轮本机候选检查输出 | Tmidr/ui-test-validation.txt |

## Safety And Privacy

只使用离线合成数据。新增行敏感字段扫描见 Tmidr/scan.txt。不更改全局安装，不发布，不调用外部模型。结构检查不能授予执行许可。

## Risks And Follow-up

未实跑客户环境、真实模型或独立新对话。共用查回和任务结算须在同一候选上联验，单包不代表现场验收。
