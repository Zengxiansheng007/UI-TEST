# CR-20261224-292 - 保留交互式写入的原生回执和已核同名对照

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 v1.3 与 #171 的兼容决策 |
| Baseline | 909f9d37 |
| Author | Codex |

## Summary

保留交互式写入的原生回执和已核同名对照

## Context And Problem

同一页的交互式读取必须可反查。仅有辅助检查、未取得的原生结果和已验证的不符需要分别记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs、scripts/interactive_native.cjs、scripts/ui_test_core/interactive_projection.py、scripts/*peers*、tests/test_snapshot_publication.py | 探索交付 | 保留交互式写入的原生回执和已核同名对照 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

即时回执在同一写入窗口内只读捕获。仅有写前检查时不报告后态通过。按稳定标识核对同名行并拒绝身份不明、改值与缺项。合并 59baf198 后，visible_identity.cjs 和 visible_identity.py 在相同回读链上区分 Chrome 操作与 Codex 核验，effect_guard.cjs 保留直接标识校验。durable_readback.cjs 与投影仅允许本轮改名前的完整独立查询作为同名对照，原题与删除后均按标识和原值核验，允许显示顺序变化。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | pytest tests/test_snapshot_publication.py tests/test_native_interactive.py tests/test_original_peers.py | 见本地候选检查记录 | 合成样本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #171
