# CR-20261229-343 - 为迟到冲突合成回归补齐前段与取消引用

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | validation |
| Scope | scripts-and-validation |
| Source | #199 隔离回归，关联 #140，Web v1.4 分段接续及防重 |
| Baseline | fa57e19316d27d461504dd89906290426d62e6c7 |
| Author | Codex |
| Related Records | CR-20261229-342，CR-20261229-303 |

## Summary

为十种迟到冲突样本提供与原合成授权一致的历史创建和中断段。保持原有写后证据、冲突归因、停止和封存重开检查。

## Context And Problem

native_stop.test.cjs 模拟了前次授权、取消与占用，并为本次请求保留了快照。Python 用真实发布入口重算时，没有前次登记，prior_segment 返回空值。69c129e2 的 _fulfillment 因此按预期拒绝任务来源。与 W014 提示投影和系统超时无关。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/test_native_interactive.py | synthetic_cancelled_history、test_resumed_create_preserves_after_proof_on_late_conflict | 限定合成前件和台账读取，验证一次履行与原有未知停止并存。 |

## Decision And Alternatives

对照 references/interactive-exploration.md 中的 resume_cancelled、task_progress 的 prior_segment、_fulfillment、summarize 及 explore/scripts/attempt_binding.cjs 的 verifyCancelledProjection。未删除快照或取消引用，未放松生产规则。原文件已登记在 tests/isolated.json。

## Detailed Change

两次历史输入分别代表首次创建和定位停止。正例只按原交接、任务、目录、调用及完整 attempt 匹配返回合成的前段与台账校验输入。_fulfillment、去重、效果核验、封存、重开和迟到冲突判定走实际代码。无前件时直接复核拒绝，有前件但无账本时运行实际 Node 校验器并拒绝。原对象不符及去掉履行关联也必须拒绝。

## Impact Analysis

仅限本地合成回归。原创建保留，取消段仍为未知，接续仅记一次且保持未知。未修改产品代码、实际账本、授权、报告或 V5。测试输入不证明任何真实写入已取消。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 初始故障 | 干净同树检出，单参数隔离复现 | 失败码 1，Node 采集通过，Python 拒绝 TASK_SOURCE | Nwreg/baseline.log、baseline.code |
| 修复回归 | tests/run_isolated.py 逐文件执行 test_native_interactive.py | 146 项通过，含十个迟到冲突场景 | Nwreg/native.json |
| 实际台账代码 | explore/tests/serial_attempt.test.cjs 第 602、621、637、766、941、963 行，核对取消、空查、单次履行及篡改 | 42 项通过，目录联接场景因沙箱 EPERM 失败，获准后仅该项重跑通过 | Nwreg/serial.json、failure-serial/output.log、redirect.log、redirect.code |
| 关联回归 | native_stop.test.cjs、test_task_readback.py | 分别为 135 项与 6 项通过 | Nwreg/stop.json、readback.json |
| 包检查 | validate_create_skill.py 普通及 --require-change-records | 零发现 | Nwreg/base.log、records.log |
| 隐私 | 新增行扫描 | 见本地日志 | Nwreg/scan.log |

## Safety And Privacy

使用本地合成页面、SDK 和历史输入。真实 Node 台账验证使用独立隔离样本，保留前次授权及写入防重条件。未登录、访问真实服务、发送网络请求、调用模型、安装或发布。

## Risks And Follow-up

当前正例按限定接口模拟前段和账本输入。真实台账的读写、取消证明和唯一履行由独立 Node 回归覆盖。未执行整套仓库、实际业务或远端 PR。

Refs: #199，#140。
