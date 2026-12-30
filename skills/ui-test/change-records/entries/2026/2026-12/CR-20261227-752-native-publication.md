# CR-20261227-752 - 原生回读在本地检查期间中断时保留调用缺口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3、#140 运管增补第 5、7 项，W10 规范轴复审 |
| Baseline | 0daecd93e3e1b0f47fcc3ba94e12475cc92ef31f |
| Author | Codex |
| Related Records | CR-20261227-751 |

## Summary

单项即时回执、普通直读及普通成组在异步检查期间遇到关闭或弹框时，各保留一份已调用而未核实的记录。

## Context And Problem

SDK 返回后本地仍须检查内容和时序。过早解除监听使中断索引看似尚未开始原生读取。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_native.cjs | readNative | 在本地检查及同步发布结束或报错后统一移除监听。 |
| tests/native_stop.test.cjs | 受控窗口与读取 | 核对中断前后、部分原件、拒绝及无中断对照。 |
| tests/test_native_interactive.py | 重开 | 核对原始结果、未知账与报告中的调用缺口。 |

## Decision And Alternatives

保留原单次监听，覆盖完整检查窗口。提前存入 SDK 返回值可能交付未过检查的内容。成组调用不能推定组内各项实际请求。

## Detailed Change

中断同步登记缺口。等待结束后核对原中断信号，迟返不能发布读值。正常发布、检查拒绝及 SDK 异常都执行清理。

## Impact Analysis

沿用原缺口格式及交互说明，保持成对分路、Chrome、许可与写入判定。受影响的报告由原投影重开，无迁移或历史补写。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 时点与中断 | node --test tests/native_stop.test.cjs | 修前新增 18 项中 12 项失败，6 项对照通过。修后见回执 | red.log、result.md |
| 离线交付 | pytest、reconcile、finish、verify_sealed | 受控原件及 HTML 结果见回执 | result.md |
| 候选与敏感信息 | validate_create_skill.py --require-change-records、差异扫描 | 见候选回执 | skill.log、scan.json |

## Safety And Privacy

本地合成数据和受控 SDK 返回。未使用凭据、真实模型、业务站点、设备或网络。未安装或发布。

## Risks And Follow-up

调用缺口不证明实际模型请求、费用、最终资源释放或写入效果。现场验收和独立复审另记。

Refs: #117 / #140，checks/140/receipt-W11/result.md。
