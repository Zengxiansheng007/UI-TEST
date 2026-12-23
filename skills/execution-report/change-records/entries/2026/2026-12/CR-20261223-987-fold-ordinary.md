# CR-20261223-987 - 普通图逐步折叠并保留关键图与原图索引

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 · #165 AC1 · N13 · Q5 |
| Baseline | b051684bc4934a7980431829169419159e337c0d |
| Author | Codex |
| Related Records | CR-20261223-965, CR-20261223-986 |

## Summary

Midscene 和 Chrome 每个步骤的普通图默认折叠。关键图和页首链接继续直接可见。

## Context And Problem

没有关键代表图时，渲染器把一张普通图移到常显区。单图步骤因此失去独立的折叠入口，只有辅助画面时也会直接显示定位图。旧回归将业务整页优先和默认展开绑定在一起。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | 核对探索报告中的业务步骤 | 区分关键、普通及定位画面 |
| scripts/stage_report.py | render_step | 优先图移到折叠区首位，保留原始索引 |
| tests/test_report_step_facts.py | 双路交付 | 核对多步展开、代表图、归属、辅助警示与技术详情 |
| tests/test_business_step.py | 单图 | 核对普通与停点图分别显示，查看器仍引用原图一次 |

## Decision And Alternatives

沿用采集方记录的时点和用途。决定结论的只读、失败、未知及作者指定等关键图仍由原有分类选取。步骤最终状态不会将普通图或视口图改认作该状态的证据。未改变正式分支。

## Detailed Change

只调整探索步骤中首选普通图的展示位置。无关键代表图时，展开后先看可用的业务整页。每张原图仍用原编号和索引。技术说明保留单独的折叠入口。

## Impact Analysis

关键图仍在同次尝试内按对象、用途、时点和状态选取指定代表图，其他可用原图保留在索引。无状态号时还需同一步及相同观察。单图双用途沿用原件明确声明的最终目标。两份不同用途的独立回执和最终图即使字节相同也不互相补作断言。盲评、便携导出、补拍依据和原判来源保持原样。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | pytest 步骤交付与单图 | 普通图在折叠区外，修正样本技术字段后两路仍失败 | checks/165/fold/red-fold.log、red-corrected.log |
| 定向 | pytest 业务图、定位与技术详情 | 14 项通过 | checks/165/fold/green-fold.log |
| 关联 | pytest 两路、复核、打包和补拍 | 见逐项记录 | checks/165/fold/验收映射.md |
| 候选校验 | validate_create_skill.py 及 --require-change-records | 见本地记录 | checks/165/fold/package.log、records.log |

## Safety And Privacy

占位图和合成数据仅用于离线结构核对。既有合成页样本只读核对原图摘要、时点和用途。新增行敏感信息扫描见 checks/165/fold/scan.json。无网络、浏览器、模型调用或实际业务操作。

## Risks And Follow-up

离线结构测试不能证明浏览器交互、取图完整性或真实场景覆盖。需独立验证断网查看、原尺寸、放大及焦点返回。未更改全局安装或历史报告。

Refs: #117, #165
