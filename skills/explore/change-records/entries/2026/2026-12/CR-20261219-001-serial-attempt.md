# CR-20261219-001 - 交互串行批次按核准顺序记录和查回

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 交互多例的首次步骤登记失败 |
| Baseline | attempt_binding.cjs SHA-256 da5a7e0f5814c9867f7a71d41e3b839b66ef8bcd75027347ae4a4f8585c94d6d |
| Author | Codex |
| Related Records | CR-20261215-711, CR-20261218-001 |

## Summary

保留已核准的串行标记，让尝试登记和中断核对按同一顺序查回每步。

## Context And Problem

主入口已核对串行计划及逐项写入目标。尝试回执只记录顺序和关联调用，未保留显式串行标记，导致交互多例在首步登记时报 E_RECONCILE_ORDER。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/attempt_binding.cjs | reserve, reviewedChanges, executionOrder, recordStep, observedSteps | 核对串行标记、完整计划和已登记前缀 |
| tests/serial_attempt.test.cjs | 记录和只读查回 | 首步、中断、末步、旧单例和关联双例、篡改拒绝 |
| references/first-consent.md | 断线对账 | 说明顺序来源、原件缺失及停止条件 |
| ../../tests/isolated.json, ../../tests/test_isolated_runner.py | execution | 纳入隔离套件并防止遗漏 |

## Decision And Alternatives

仅接受原计划的显式串行标记。根据用例数量或缺少关联调用推断批次会把无效的双例也放行。

## Detailed Change

交互串行模式依次连接各用例的步骤，拒绝同时声明关联调用、重复步骤或计划乱序。登记时对照原尝试及已登记前缀。只读核对检查记录顺序和原件。修复时不能改变批次模式或改排步骤。整组移入单层目录时，仍须复核上次派发、执行者及每个改动的技术文件。旧尝试缺少标记时，按原路径、文件摘要、回执、顺序和快照核实原串行输入，仅供新的修复尝试比对。

## Impact Analysis

旧单例及带关联调用的双例保留原路径。没有串行标记的旧多例不能据此补记。独立和标准计划的既有顺序不变。仅更新本地候选，原始回执及预留保持原状。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Red | node --test tests/serial_attempt.test.cjs | 复现 | 首步登记 E_RECONCILE_ORDER，单独放开多例后四个反例仍失败。整组迁移复现 E_ATTEMPT_IDENTITY |
| Green | node --test tests/serial_attempt.test.cjs | 16/16 | 合成七例 83 步，首步和末步完整查回，跳步及重排拒绝，整组迁移与旧包核对正反例 |
| Scope | 主入口和现场实跑 | 待集成 | 当前离线测试只调用尝试登记和只读核对函数 |

## Safety And Privacy

测试使用合成读操作和本地临时目录。新增行扫描未发现认证值、私钥头或内部业务地址。未调用模型或操作业务页面。

## Risks And Follow-up

minimal-change。保留原任务历史，集成候选还需验证主入口和套件。现场操作由宿主另行核准。仅凭历史缺失的标记无法判断原写入状态。

Refs: [index](../../../index.md) · [尝试登记](../../../../references/first-consent.md)
