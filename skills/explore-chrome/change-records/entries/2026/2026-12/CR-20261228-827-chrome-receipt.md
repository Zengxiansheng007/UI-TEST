# CR-20261228-827 - 按已批准计划核对 Chrome 首次封存的回执

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 / #140、#171 运管端 W20 双轴复核 |
| Baseline | 54342b182666d98af12a03efd3afb6f66e803372 |
| Author | Codex |
| Related Records | CR-20261228-825、CR-20261228-826、CR-20261228-828 |

## Summary

按已批准计划核对 Chrome 首次封存的回执。

## Context And Problem

此前有顶层读法的历史批量虽然已有原审批与回执，首次封存仍被新计划的派发条件拒绝。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/publish.py | seal | 核对已绑定的计划、批准、来源和观察，沿用历史重开判据 |
| tests/test_semantic.py | 批量首次封存 | 核未执行的合成批量、缺审批、回执摘要不符及重开 |

## Decision And Alternatives

派发规则在新交接和执行器中继续生效。原件不删提示，不以同号或一份回执代替审批和归属。沿用原预约结构及独占创建，按项目的串行执行约束核对跨入口审批。

## Detailed Change

seal 使用既有记录校验。只有已存在观察原件的运行沿用 archived 语义。新交接仍检查完整计划。

## Impact Analysis

不得重派既有操作。项目许可与具体审批分开。只核当前支持的原交付路径，保留原缺证和待审结论。未引入跨进程并发保证。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | 旧版合成输入与本地入口 | 发现首封、交互收尾及新审批错占 | receipt-W21/red.log、first-seal.log、r0.log、r1.log |
| 历史回执 | 核原件和重开 | 首封及重开通过，交互式零重派 | receipt-W21/green-seal/test.log、green.log、reopen.log |
| 批量切换 | 标准及交互式两向 | 串行换入口和换号不追加同审批交接 | receipt-W21/switch.log、switch-green.log |
| 关联回归 | pytest 和 node --test | 逐组结果见原件 | receipt-W21/regression.log、regression-final.log |
| 包和记录 | validate_create_skill.py --require-change-records | 仅候选检查 | receipt-W21/explore-chrome.log |

## Safety And Privacy

仅离线合成数据。增量检查见 receipt-W21/scan.log。不调用浏览器、模型或业务。

## Risks And Follow-up

已生成报告后才中断的历史冲突不在本次修复内。独立审查、全量检查、实际 PR、现场与安装另行核验。

Refs: #117、#140、#171。
