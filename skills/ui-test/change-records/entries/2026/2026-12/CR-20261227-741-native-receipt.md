# CR-20261227-741 - 将即时回执绑定到本步末次写入

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #140 运管端瞬时回执 |
| Baseline | d3efd1970bcf4a38dcdb808afe1cf1fb9be62579 |
| Author | Codex |
| Related Records | CR-20261227-740 |

## Summary

从真实写入的观察窗口交接本次即时提示，沿用原有归属与查回要求。

## Context And Problem

观察窗已捕获即时信号，但后续取图、回读期间提示可能已消失。对即时信号单独判定无法代替必要的模型观察。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、interactive_monitor.cjs、durable_readback.cjs、ui_test_core 下的计划与回放校验 | 原生回执 | 从真实写入的观察窗口交接本次即时提示，沿用原有归属与查回要求。 |
| references/interactive-exploration.md | 瞬时提示 | 说明适用条件、证据和中断边界。 |

## Decision And Alternatives

仅在本步末次真实写入且唯一必验业务项同时声明 receipt 和 midscene-receipt 时启用。绑定 SDK 1.17.7 实采本次授权视口，避免提示消失后补拍或重做业务。

## Detailed Change

Midscene 瞬时提示。同一页、文档、对象、动作、用例、步骤和尝试下的 aiQuery 与 aiAssert 仅复用本次画面。两次请求仍须逐次授权并核对模型实际输入，所有结束路径均须解冻。

## Impact Analysis

核对末项真实写入及唯一必验项，拒绝旧帧或错误动作归属，保留未知写入防重。不改变普通视口、Chrome、正式 V5 或原有删除判据。接口仅被动观察。

## Validation Evidence

隔离样本与回归记录保存在 checks/140/receipt-W04。原生 SDK 1.17.7 与本地模拟响应验证提示消失后仍使用同一原图，两个请求有独立编号。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 同帧及错误归属 | 正反例与中断回归 | Node 328 项、Python 677 项通过 | node-confirm.log、py-group.log |
| 包和记录 | validate_create_skill.py skills/ui-test --require-change-records | 已通过 | checks/140/receipt-W04/skill-ui-test.log |

## Safety And Privacy

只用已批准的登录后业务视口，禁止引入认证秘密或扩大接收范围。已扫描新增内容，无凭据或业务标识命中。

## Risks And Follow-up

受控回归覆盖采样、解冻、错页、错误时点和凭据隔离。现场业务和真实模型效果另按 #140 核验。写入未知时按原许可只读核对，不重复提交。

Refs: #117, #140
