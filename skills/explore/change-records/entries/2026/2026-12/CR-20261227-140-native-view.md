# CR-20261227-140 - 交互式原生核验按字段准备视口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #140 运管端核验，跨屏字段缺少必要读值 |
| Baseline | 9b79d11b208cc87ef2cc7a3bb21854b5963562a4 |
| Author | Codex |
| Related Records | CR-20261223-169 |

## Summary

minimal-change。仅为交互式 Midscene 原生观察增加受信宿主的可选视口准备接口。

## Context And Problem

操作结束时的当前视口可能仅覆盖长表单底部。同一步涉及数个字段时，只在步骤开始时调整一次，后续读值仍可能缺失。另有不可见控件的唯一性问题，须由计划解释观测区域，保持原有唯一性和布尔值检查。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | createInteractiveActor | 透传可选宿主函数，逐次复核归属，提供版本号 |
| scripts/native_results.cjs | inspect | 在两个原生工具派发前分别准备，失败时保留已有事实 |
| tests/interactive.test.cjs | actor | 核实回执和页面失效 |
| tests/native_results.test.cjs | 原生查询 | 双字段、撤销、错误和前后读 |
| references/exploration-delivery.md | 按字段核对当前视口 | 回调约定与授权范围 |

## Decision And Alternatives

复用主入口的宿主注入、同页核对与现有 Midscene 模型出口。视口准备无业务返回值，不发送整页，不将辅助读值或静态图用作原生断言。

## Detailed Change

每次操作前查询、操作后查询及断言均单独核准。宿主只收到用例、步骤、判据和工具标识。准备完成后再次校验授权、页面、动作回执和当前 SDK 执行记录。异常停止后续请求，避免输出回调原文。

## Impact Analysis

未提供回调时保持现有路径。其他执行者、发布、写入登记及 V5 无变更。已发生的写入遇到中断仍由主入口保留为未知，禁止重提。

## Validation Evidence

下列证据保存在本地 checks/140/false-W03。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 先复现再修复 | node --test | 双字段从 blocked 到 passed，方法被替换时在派发前停止 | red.log、green.log、negative-red.log、regression.log |
| 本地合成接口 | node --test --test-concurrency=1 | 37 项通过 | regression.log |
| 未知状态和写入防重 | node --test --test-concurrency=1 | 197 项通过 | writes.log |
| 两项独立离线运行 | runtime-verify | 首轮误要求真实 SDK 被阻塞，离线正例和撤销通过 | runtime-1/result.json、runtime-offline/result.json |
| 变更追溯 | validate_create_skill.py --require-change-records | 包级结果单列 | skill.log |

## Safety And Privacy

仅合成数据。未读取凭据、未访问业务、未调用模型。新增内容敏感字段扫描见 scan.json。

## Risks And Follow-up

受信宿主仍须确认目标未被遮挡并保持同一对象。未执行真实业务、全套现场回归、远端检查或全局安装。本记录不证明真实任务已通过。

Refs: #117, #140
