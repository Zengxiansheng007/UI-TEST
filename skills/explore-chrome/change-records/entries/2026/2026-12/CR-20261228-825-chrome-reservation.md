# CR-20261228-825 - 预约前核对 Chrome 批量顶层原稿

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3 / #140、#171 运管端 W19 规范复核 |
| Baseline | 68271519eb154fd86e231d481a96a50e97f843ae |
| Author | Codex |
| Related Records | CR-20261228-823、CR-20261228-824、CR-20261228-826 |

## Summary

预约前核对 Chrome 批量顶层原稿。

## Context And Problem

准备入口拆分用例后仅校验子项。顶层原稿的读法提示会在独占运行号之后才被执行器拒绝。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/publish.py | validate_plan、validate_recorded_plan、undispatched | 分离新预约限制和原有记录校验 |
| tests/test_semantic.py | prepare | 核对拒绝时机、历史读取、同号重试与原始字节 |

## Decision And Alternatives

沿用现有 result_checks 字段检查，不丢弃原稿，不因批量有额外无提示原稿就拒绝。保留 JavaScript 实际执行前的检查。

## Detailed Change

准备和预检复用原读法校验。批量顶层原稿与子项都检查，历史未派发核对及封存读取仍用原判据。

## Impact Analysis

主流程保留预约绑定、原始计划摘要和交付核对。P1 的已证项引用、未选项处理和必要抵达选择没有变化。已预约的历史运行号不重新分配。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | Python prepare 与交互式主入口 | 修改前错误预约 | receipt-W20/red.log、red-interactive.log |
| 回归 | pytest | 标准批量 14 项、交互式 91 项、语义 5 项、关联 7 项通过 | receipt-W20/regression-0.log 至 regression-3.log |
| 实际预检 | Python check-plan 与 JavaScript checkChromePlan | 12 组决策一致 | receipt-W20/matrix.log |
| 实际准备 | runtime-verify 调用 prepare | 拒绝后同项目同号准备成功 | receipt-W20/runtime/result.json |
| 兼容 | 旧版合成封存重开 | 两套交付保留且文件未变 | receipt-W20/history-after.log |
| 包和记录 | validate_create_skill.py --require-change-records | 仅候选验证 | receipt-W20/explore-chrome.log |

## Safety And Privacy

仅使用离线合成数据。增量敏感内容检查见 receipt-W20/scan.log。无真实页面、账号或模型调用。

## Risks And Follow-up

本次限本地技术退修。全量 CI、独立双轴评审、真实 PR、运管端现场与宿主安装均不在本次候选验证内。

Refs: #117、#140、#171。
