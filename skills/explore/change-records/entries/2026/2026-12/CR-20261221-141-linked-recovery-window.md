# CR-20261221-141 - 串行恢复测试覆盖审批确认的完整时段

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | validation |
| Scope | scripts-and-validation |
| Source | #117 隔离回归，minimal-change |
| Baseline | 67c1cb5 对应候选，linked_stage.test.cjs SHA-256 edcc4695d65de43aeeaa1dbe56ae6a46f1b566a60ca726599a2b88280e342c88 |
| Author | Codex |
| Related Records | 本次为合成恢复用例的定向修正 |

## Summary

仅调整合成恢复场景中审批步骤的观察时间，并在缺少预期请求时输出该步骤的诊断。业务脚本没有变更。

## Context And Problem

两次完整隔离检查中，分别有五项及四项在测试第 341 行收到两次请求，预期为三次。恢复变体的业务差异还未注入。原始日志无审批计时。独立注入 1100 毫秒延迟可复现相同断言，不能据此认定所有历史失败的唯一诱因。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/linked_stage.test.cjs | execute | 串行恢复及独立新任务对照中的合成审批计时和失败诊断 |

## Decision And Alternatives

保留完整请求顺序、点击次数、登记、拒绝及查回断言。单纯换短路径不能防止确认时超窗。不改变真实执行的观察规则，亦不重试发送。

## Detailed Change

审批的合成观察窗从一秒调整为四秒。该窗涵盖审批、提交前取图、再次检查和确认。恢复和独立新任务仍须严格匹配 [0,1,2]。失败时附上变体、动作序列、请求序列、审批状态、时序、匹配数和原因。

## Impact Analysis

限制在 reconcile-* 及其内部 fresh 对照的 B02，其他步骤和生产代码保持原样。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障签名 | 原始隔离结果与受控延迟对照 | 两轮相同断言，延迟可复现 | isolated-planA.json、isolated05.json、linked-fix/reproduced.log |
| 定向检查 | node --test --test-concurrency=1 配合名称筛选 | project、both、sent、tail 四项通过，无跳过 | linked-stable/targeted.log |
| 增量核对 | 新增行敏感值检查与前后摘要 | 未发现凭据值 | linked-stable/changes.json |

## Safety And Privacy

只运行合成页面和代理替身。未连接站点、模型或真实服务。诊断只含夹具数据。

## Risks And Follow-up

四秒仍为有限观察窗。若主机再次出现长停顿，应核实时序和匹配数。完整隔离回归由主流程统一执行。本轮未重复全量，未运行真实业务或模型。

Refs: #117 / #140 / #141
