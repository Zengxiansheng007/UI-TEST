# CR-20261213-514 - 保留封存的截图故障和未进入的关联用例

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | evidence |
| Change Type | changed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T14 |
| Baseline | c7246645e38ad75c8ef6ed31cd74e08a29b7ca15 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-514 |

## Summary

保留封存的截图故障和未进入的关联用例

## Context And Problem

真实采集在点击前停住时，缺少成功截图和业务动作，证据索引拒绝登记该停点。上例受阻时未执行的关联用例带有关系标识，也不能被原有索引识别。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/__init__.py | T14 | 保留封存的截图故障和未进入的关联用例 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

采信有对应原始请求和缺图理由的提交前停点，核对原步骤和原尝试。只接收序号、角色均有效的关联标识。未启动下游不计执行，原停点不计成功或写入。

## Impact Analysis

真实采集在点击前停住时，缺少成功截图和业务动作，证据索引拒绝登记该停点。上例受阻时未执行的关联用例带有关系标识，也不能被原有索引识别。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_linked.py 对照原始采集失败、篡改、无原件、重新发布和下游未执行。test_chrome_receipts.py 核对既有占位拒绝。 |
| 结构与记录 | validate_create_skill.py skills/evidence --require-change-records | 见分票验收 | T14 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T14 验证记录。

## Risks And Follow-up

隔离验证。实际项目执行、分发与安装另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T14
