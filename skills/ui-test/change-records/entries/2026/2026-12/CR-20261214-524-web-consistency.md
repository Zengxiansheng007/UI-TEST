# CR-20261214-524 - 按原步骤管理两条路线的多次交互、独立回读与关联返回

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T24 |
| Baseline | 30f8a3dc5ca1878e2a787fea3c706934eb902a3b |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-524 |

## Summary

按原步骤管理两条路线的多次交互、独立回读与关联返回

## Context And Problem

旧批次依赖固定对象和多个页面同时可见的字段，不能核验在创建步骤生成并跨模块流转的业务对象。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/interactive-exploration.md、references/selected-workflow.md、scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_flow.py、scripts/ui_test_core/interactive_projection.py、scripts/ui_test_core/interactive_publish.py、scripts/ui_test_core/workflow.py、tests/interactive.test.cjs、tests/test_interactive.py、tests/test_interactive_publish.py | T24 | 按原步骤管理两条路线的多次交互、独立回读与关联返回 |
| scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_flow.py、scripts/ui_test_core/interactive_projection.py、scripts/ui_test_core/interactive_publish.py、references/interactive-exploration.md、tests/interactive.test.cjs、tests/test_interactive.py、tests/test_interactive_publish.py | #117 集成复审 | 绑定授权版本和回读清单，按帧复核提示，分开核验业务效果、显示断言和迟到响应。 |
| scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_projection.py、references/interactive-exploration.md、tests/interactive.test.cjs、tests/test_interactive_publish.py | #117 二次集成复审 | 逐帧复核时段和实际动作，保留确认框待审与具名成功组件的独立核验，区分跨步响应和传输终态。 |
| scripts/interactive.cjs、scripts/interactive_monitor.cjs、scripts/ui_test_core/interactive_projection.py、references/interactive-exploration.md、tests/interactive.test.cjs、tests/test_interactive_publish.py | #117 三次集成复审 T03、T07 | 按实际动作核对同页回读时点，写前基线对应当次写入，结果须在末次动作结束后读取，纯读仅按观察窗核对。 |
| scripts/interactive.cjs、scripts/ui_test_core/interactive_projection.py、references/interactive-exploration.md、tests/interactive.test.cjs、tests/test_interactive_publish.py | #117 四次集成复审 T03、T07 | 按两路线的动作开始时刻核对写请求，观察收尾后才可登记写入结论。 |
| scripts/interactive.cjs、scripts/ui_test_core/interactive_projection.py、references/interactive-exploration.md、tests/interactive.test.cjs、tests/test_interactive_publish.py | #117 五次集成复审 T03、T07 | 以实际 MCP 工具调用或 Midscene 定位后的动作起点核验写请求，保留冲突流量并停步。 |
| scripts/interactive.cjs、scripts/ui_test_core/interactive_projection.py、tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py、references/interactive-exploration.md | #117 六次集成复审 T03、T07 | 保留 MCP 未派发回执和匹配但归属冲突的请求，登记停点且不重试。 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

所选工作流原样绑定项目、执行方、用例、期望及调用顺序。每个业务写入先核对当前对象和授权，再独占领取。两条路线保留各自实际动作、同页独立观察、整页核图和原始凭据引用。核验回执后交回同一登记与报告入口。

集成复审基线 `588d83bd001a899cd2cd7b090fe58796ce15356b`。绑定授权版本和回读清单，按帧复核提示，分开核验业务效果、显示断言和迟到响应。

二次集成复审基线 `aacad4f09d8607c05bf4e884f9ce72921d7a307a`。逐帧复核时段和实际动作，保留确认框待审与具名成功组件的独立核验，区分跨步响应和传输终态。

三次集成复审基线 `4c47f2086f9ebdefc013f9a237b8634da20679e9`。按实际动作核对同页回读时点，写前基线对应当次写入，结果须在末次动作结束后读取，纯读仅按观察窗核对。 保留写前停步记录，继续独立复核成功组件。

四次集成复审基线 `12e4922b6c16133f5495aaee4e2463328fff8195`。按两路线的动作开始时刻核对写请求，观察收尾后才可登记写入结论。匹配请求早于动作时保留原始流量并停止，结果未知。同毫秒允许相等。封存复核沿用原观察窗，拒绝结论后的证明。

五次集成复审基线 `35f60ff55439d854cfcb8b50299bfb5f11109bfa`。以实际 MCP 工具调用或 Midscene 定位后的动作起点核验写请求，保留冲突流量并停步。 采集初判、同一步后续动作及收尾重新核对，发布与只读复核读取已验证的回执原件。同毫秒有效，原件和历史投影格式不变。

六次集成复审基线 `3d6dc06b2a27f71556ac0b1ad6ce1ce1dd78ae6a`。刷新快照时可能已有匹配请求。按原件核对调用时点、未派发回执和领取后两份流量的一致性。多请求与延迟返回不改变未派发的事实。关联用例保持未启动，盲审分列见 CR-20261213-517。

## Impact Analysis

旧批次依赖固定对象和多个页面同时可见的字段，不能核验在创建步骤生成并跨模块流转的业务对象。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地主入口 35 项、交付 46 项、节点 6 项、旧流程兼容和两例五步本地浏览器联调。见 T23 和 T24 分票验收。 |
| 结构与记录 | validate_create_skill.py skills/ui-test --require-change-records | 见分票验收 | T24 结构验证日志 |
| 集成复审 | test_interactive.py、test_interactive_publish.py、interactive.test.cjs | 隔离样本 | 见本地 #117 集成复审 588d83bd 实施日志，真实操作及独立复判另验。 |
| 二次集成复审 | test_interactive.py、test_interactive_publish.py、interactive.test.cjs | 隔离样本 | 见本地 #117 集成复审 aacad4f0 实施日志，真实操作及独立复判另验。 |
| 三次集成复审 | test_interactive_publish.py、interactive.test.cjs | 两路线合成样本 | 见本地 #117 集成复审 4c47f208 实施日志，实际业务运行另验。 |
| 四次集成复审 | test_interactive_publish.py、interactive.test.cjs | 两路线合成样本 | 见本地 #117 集成复审 12e4922b 实施日志，含红测、时序及停止对照、结构与敏感扫描，实际业务运行另验。 |
| 五次集成复审 | test_interactive_publish.py、interactive.test.cjs | 双路线离线合成样本 | 见本地 #117 集成复审 35f60ff5 实施日志。覆盖定位期间请求、动作同毫秒、拒绝和未知停步，真实业务另验。 |
| 六次集成复审 | test_interactive_publish.py、test_business_review.py、interactive.test.cjs | 离线合成样本 | 见本地 #117 集成复审 3d6dc06b 实施日志、结构与记录检查及敏感扫描。实际业务与独立复判另验。 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T24 验证记录。

## Risks And Follow-up

本地可复位页面只证明场景内行为。真实业务验收、模型可见范围、人工复核和 PR 检查分开记录。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T24
