# CR-20261219-902 - 取图前后按两轴核实整页覆盖

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff |
| Source | #117 规格复审 R10 和离线合成回归 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 和 CR-20261219-901 本地候选 |
| Author | Codex |
| Related Records | CR-20261219-901 |

## Summary

取图前后文档宽度或高度变化时，保留两次测量，检查 PNG 是否覆盖增长的范围。此记录中的应用和验证范围为隔离候选副本。

## Context And Problem

原逻辑仅在确定新增纵向滚动条时采用后测尺寸。等宽增高、已有滚动条再增行、横向溢出时，旧尺寸的图可能通过现场审核，前后测量也无法一起复查。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/page_evidence.cjs | coverage, savePage | 两轴分别计算所需覆盖范围，尺寸变化时在原始回执中保留后测值 |
| tests/scrollbar_capture.test.cjs | 页面变化时的覆盖判定 | 新增五组回归，含双轴同时增长和一轴缩小一轴增长 |

## Decision And Alternatives

沿用两次实测。仅看后测尺寸会丢掉前测中较长的一轴。统一取两次最大宽度又会误拒出现纵向滚动条后的完整页面，因此保留前一版经测量证明的新滚动条例外。

## Detailed Change

尺寸未变化时保持原回执结构。尺寸变化时要求前后尺寸为有限正数，逐轴取较大值。仅满足原有同文档、同视口和缩放、内容区因新增纵向滚动条变窄等判据时采用实测新宽度。原有像素容差、原图存储和可读性核验继续生效。

## Impact Analysis

Chrome 与 Midscene 共用取图函数。不足覆盖的图保留原件和缺图原因，现场暂停判据继续生效。Chrome 交付核对整份回执，报告继续按各步取证状态呈现，最终图无法替代即时回执。两条路线的 Python 消费接口均保持兼容。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 旧版复现 | 旧实现配新增测试 | 原有 5 组通过，新增 5 组失败 | shot11/red.log |
| 扩展回归 | Node 离线执行取图、故障、现场审核和重访测试 | 23 组通过 | shot11/final-green.log |
| 交付复核 | 两路线各 4 种布局分别输入旧尺寸图和完整图，复读回执并生成报告 | 8 组缺图、8 组完整，原件未变。Chrome 另拒绝改写后的回执 | shot11/d2.log |
| 包与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见隔离副本校验结果 | shot11/validation.log |

## Safety And Privacy

使用合成 PNG、模拟页面和离线报告，无网络、模型或设备操作。保留初次缺少依赖时的日志。未改写历史业务证据。

## Risks And Follow-up

只能判断两次观测到的尺寸。过渡期间一轴收窄时可能保守拒收，需要复核原图。未校验真实页面内容、实时业务结果和宿主安装状态。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117
