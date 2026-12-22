# CR-20261222-831 - 按当前业务对象派发并以最新快照逐项判断

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md, references-and-assets, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 与 #160 的兼容决策 |
| Baseline | 12c9b5a + efd51ed |
| Author | Codex |

## Summary

按当前业务对象派发并以最新快照逐项判断

## Context And Problem

原先 Chrome 计划要求预填选择器并依赖另一条探索路线的共享脚本。普通计划与交互需要按当前页面选择对象，以新的实际状态逐项判断。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md, references/p0-runtime.md, scripts/{semantic,chrome_page,chrome_step,interactive,step_actions}.cjs, scripts/publish.py, tests/{semantic,chrome_page}.test.cjs, tests/test_semantic.py | 探索交付 | 按当前业务对象派发并以最新快照逐项判断 |

## Decision And Alternatives

沿用原有阶段交付和证据索引，不另起执行器或报告。

## Detailed Change

两种入口使用最新区域、行、弹框和菜单，保留派发和快照引用，未知派发停止，封存逐项观察。旧计划继续按原约定核验。

C160S01 首次实测在真实 verbose 快照中出现 ignored 结构祖先和同名 LabelText 文字叶子，未派发。保留原记录，按该结构补充受控输入与选择回归。明确业务禁用和遮挡继续阻止派发。旧交互仅在使用原生执行宿主或语义目标时增加命中检查。

## Impact Analysis

未绑定步骤保留原路径。正式测试仍使用 V5。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test skills/explore-chrome/tests/semantic.test.cjs, pytest skills/explore-chrome/tests/test_semantic.py | 受控回归详见 #160 的 node.log 和 python.log | 受控样本，未作为真实业务验收 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。敏感字段扫描随候选验证。

## Risks And Follow-up

原生路线和真实环境需分别验收。历史观察不得追认为新执行。

Refs: #117, #160
