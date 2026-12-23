# CR-20261224-291 - 按真实文字范围校验命中并封存本次宿主快照判定

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 v1.3 与 #171 的兼容决策 |
| Baseline | 909f9d37 |
| Author | Codex |

## Summary

按真实文字范围校验命中并封存本次宿主快照判定

## Context And Problem

同一页的交互式读取必须可反查。仅有辅助检查、未取得的原生结果和已验证的不符需要分别记录。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/semantic.cjs、scripts/interactive.cjs、tests/semantic_*.test.cjs、tests/interactive_actor.test.cjs | 探索交付 | 按真实文字范围校验命中并封存本次宿主快照判定 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

文字节点仅接受唯一可见行框，保留禁用、遮挡检查。经批准的宿主选取绑定当前快照和唯一 UID，字面值按原判据重算，复合判定保留观察、依据和摘录。即时回执与原操作及同页绑定。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test tests/semantic_review.test.cjs tests/semantic_text.test.cjs tests/interactive_actor.test.cjs | 见本地候选检查记录 | 合成样本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #171
