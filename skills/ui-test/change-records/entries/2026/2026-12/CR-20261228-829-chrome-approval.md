# CR-20261228-829 - 核对 Chrome 批量批准原件并提前检查跨阶段占号

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 第 144 行及 #140、#171 运管端 W21 规格复核 |
| Baseline | 1debad1a5f3d40249b0869c4ec5610c018c2f5fa |
| Author | Codex |
| Related Records | CR-20261228-828 |

## Summary

核对 Chrome 批量批准原件并提前检查跨阶段占号。

## Context And Problem

缺少临时批准文件时，即使旧运行已封存，换号仍能再次取得交接。其他阶段已占号时，拒绝前会先占用新批准。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/artifact_layout.py | ProjectLayout | 仅枚举项目内指定阶段直系目录。共享跨阶段占号判据 |
| scripts/ui_test_core/workflow.py | reopening_chrome、check_recorded_batch_approval | 核对同项目已有具体批准和其他阶段占号 |
| scripts/ui_test_core/interactive_flow.py | interactive_workflow | 交互入口向共用预检传递具体批准 |
| tests/test_chrome_batch.py | 串行交接 | 标准及交互式的同号、换号、切换、还原与新批准对照 |

## Decision And Alternatives

从同项目既有运行的标准批准和交互预约核对具体批准，兼容未增加索引的历史数据。不创建第二份临时批准，不将项目长期许可作为每轮派发凭据。原件只能阻止再次交接，不能授权新操作。

## Detailed Change

新批量交接在写声明前核对项目其他阶段的运行号及本项目两种 Chrome 预约原件。原请求仍须完整原绑定，保留最终锁内预约。 仅在标准批准引用命中时，才查看对应原计划，按批准摘要和运行身份区分标准单例。已有交付不重新预约。原批准丢失时不自动补造。

## Impact Analysis

限定主入口串行 Chrome 批量。沿用原计划预检、交互预约和收尾恢复。未改标准单例申请流程、Midscene 许可或正式执行判定。最终预约仍在锁内复查，未扩展并发保证。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 跨阶段占号 | 两入口与 Playwright、Midscene 交叉 | 4 项先失败后通过 | receipt-W22/r0.log、g0.log |
| 临时批准丢失 | 首次交接及交付后双向切换 | 8 项先失败后通过 | receipt-W22/s0.log、h0.log |
| 兼容 | 标准单例、其他目录 | 1 项通过 | receipt-W22/k0.log |
| 关联检查 | pytest 与实际 workflow CLI | 按候选回执另验 | receipt-W22/regression.log、cli-result/result.json |
| 包和记录 | validate_create_skill.py --require-change-records | 仅候选检查 | receipt-W22/ui-test.log |

## Safety And Privacy

只读核对项目内固定预约路径和命中批准的标准计划。未遍历报告、截图或历史命令所指文件。仅本地合成数据，增量扫描见 receipt-W22/scan.log。

## Risks And Follow-up

新交接核对成本随同项目 Chrome 运行数增长。无法读取或核实的预约可能阻止交接，须核对原件。多件同时缺失、历史交付链接与登记冲突不在本次复现范围。全量检查、独立审查、现场和安装另行核验。

Refs: #117、#140、#171。
