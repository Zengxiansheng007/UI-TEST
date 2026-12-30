# CR-20261213-502 - 稳定隔离检查中合成请求的归因样本

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T02 |
| Baseline | acf759b4eeb4f0d15611ae1a719d38343296b476 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-502 |

## Summary

稳定隔离检查中合成请求的归因样本

## Context And Problem

技术事件归因样本包含派发前的本地写入预留。180 ms 观察窗可能在合成事件发生前结束。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/technical.test.cjs | T02 | 稳定隔离检查中合成请求的归因样本 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

仅 technical.test.cjs 复用合成样本的 responseTimeout 参数，在本组使用 1500 ms。保持事件归属、冲突回执和脱敏断言。生产设置与专用超时测试不变。

## Impact Analysis

技术事件归因样本包含派发前的本地写入预留。180 ms 观察窗可能在合成事件发生前结束。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | python tests/run_isolated.py，包含 3 项技术事件归因检查及独立超时反例，详见 T02 两份干净副本回执。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T02 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T02 验证记录。

## Risks And Follow-up

本次仅调整合成测试。真实环境、模型与 PR 运行均另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T02
