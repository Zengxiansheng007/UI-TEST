# CR-20261213-504 - 核对行内操作、拒绝提示、可读性与迟到响应

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T04 |
| Baseline | 033c5b0c7b2f77ddd4d8519289e98f8f241d6a54 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-504 |

## Summary

核对行内操作、拒绝提示、可读性与迟到响应

## Context And Problem

详细快照缺少行名称时会误停，零蓝色通道会被判为透明。已证实的负向拒绝提示会误报，跨步迟到的原请求缺少归属。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md、scripts/chrome_page.cjs、scripts/chrome_step.cjs、scripts/feedback.cjs、scripts/feedback.py、scripts/monitoring.py、scripts/presentation.cjs、scripts/publish.py、scripts/row_target.cjs、scripts/step_actions.cjs、scripts/technical.cjs、scripts/technical.py、tests/p1_exploration.test.cjs、tests/read_fixture.cjs、tests/test_chrome_progress.py、tests/attribution.cjs、tests/chrome_case.test.cjs、tests/row_target.test.cjs、tests/technical.test.cjs、tests/test_attribution.py、tests/test_row_target.py | T04 | 核对行内操作、拒绝提示、可读性与迟到响应 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

保留区域、逐格身份及按钮层级，核实原节点与未写入证据，分开颜色和透明度。仅以同次绑定的原请求对象补充观察，报告区分观察时段和来源步骤。过期断言保持原样，前提失效时不派发。

补充核对 T03 后的存量测试。P1 和批次读操作在准备计划后通过标准适配器产生原件。手工回执只能进入复核，受损交接和已封存历史继续作为反例。

## Impact Analysis

详细快照缺少行名称时会误停，零蓝色通道会被判为透明。已证实的负向拒绝提示会误报，跨步迟到的原请求缺少归属。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 离线行归属、可读性、技术信号和计划与交互式迟到回归。详见 #121 的分票记录。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T04 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T04 验证记录。

## Risks And Follow-up

未覆盖观察窗口之外的事件。真实 MCP 对照由开发主会话独立验收，不含安装。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T04
