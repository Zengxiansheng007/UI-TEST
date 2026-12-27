# CR-20261228-828 - 按原请求收尾并防止错占 Chrome 批量审批

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 / #140、#171 运管端 W20 双轴复核 |
| Baseline | 54342b182666d98af12a03efd3afb6f66e803372 |
| Author | Codex |
| Related Records | CR-20261228-825、CR-20261228-826、CR-20261228-827 |

## Summary

按原请求收尾并防止错占 Chrome 批量审批。

## Context And Problem

仅按运行号与登记文件判断重开，交互式已结束的原请求在出报告前受阻。不同请求还可能先占新审批。两种批量入口也能在换号后复用同一审批。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/workflow.py | workflow、reopening_chrome | 新占用前核验绑定。旧请求不重新占号 |
| scripts/ui_test_core/interactive_flow.py | interactive_workflow | 保留原计划、Packet、预约和结束回执复核 |
| tests/test_chrome_batch.py | 批量交接 | 同号异批准拒绝和双向切换防重 |
| tests/test_interactive_publish.py | 交互式交付 | 合成旧回执、缺件停下、审批未消耗与正常再读 |

## Decision And Alternatives

派发规则在新交接和执行器中继续生效。原件不删提示，不以同号或一份回执代替审批和归属。沿用原预约结构及独占创建，按项目的串行执行约束核对跨入口审批。

## Detailed Change

核对本次请求与原运行、具体批准的绑定。既有交接只核回执、完成交付或读取原报告。新交接先验计划，并在串行流程中核另一批量入口是否已经保留该具体批准。

## Impact Analysis

不得重派既有操作。项目许可与具体审批分开。只核当前支持的原交付路径，保留原缺证和待审结论。未引入跨进程并发保证。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | 旧版合成输入与本地入口 | 发现首封、交互收尾及新审批错占 | receipt-W21/red.log、first-seal.log、r0.log、r1.log |
| 历史回执 | 核原件和重开 | 首封及重开通过，交互式零重派 | receipt-W21/green-seal/test.log、green.log、reopen.log |
| 批量切换 | 标准及交互式两向 | 串行换入口和换号不追加同审批交接 | receipt-W21/switch.log、switch-green.log |
| 关联回归 | pytest 和 node --test | 逐组结果见原件 | receipt-W21/regression.log、regression-final.log |
| 包和记录 | validate_create_skill.py --require-change-records | 仅候选检查 | receipt-W21/ui-test.log |

## Safety And Privacy

仅离线合成数据。增量检查见 receipt-W21/scan.log。不调用浏览器、模型或业务。

## Risks And Follow-up

已生成报告后才中断的历史冲突不在本次修复内。独立审查、全量检查、实际 PR、现场与安装另行核验。

Refs: #117、#140、#171。
