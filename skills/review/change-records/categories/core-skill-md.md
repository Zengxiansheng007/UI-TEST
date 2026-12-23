# core-skill-md

## Purpose

Record changes to core-skill-md.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-24 | CR-20261224-169 | core-skill-md | changed | 分开提交代理争议与原始异常答复 | applied |
| 2026-12-23 | CR-20261223-864 | core-skill-md | fixed | 单项重开、反证与跨批沿用 | applied |
| 2026-12-14 | CR-20261214-520 | core-skill-md | changed | 同一运行的日常重建、离线复核与原件查回 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-519 | core-skill-md | changed | 日常报告同版独立校验与逐项裁决 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-509 | core-skill-md | changed | 两条探索路线按批复核与限定引用 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-505 | core-skill-md | changed | 查回关联用例实际观察到的迟到回执 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-413 | core-skill-md | changed | 答复后更新登记并核对恢复来源 | validated |
| 2026-12-13 | CR-20261213-410 | core-skill-md | changed | 按获准目标判定写入未知 | validated |

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-411 | core-skill-md | changed | 按明确的用户答复记录裁决与改判，核对当前结论。 | validated |
| 2026-12-13 | CR-20261213-409 | core-skill-md | changed | 按复核意图选择异常分支，保留失败归因和 P1 独立入口。 | applied |
| 2026-12-12 | CR-20261212-102 | 含未启动例的失败复核 | fixed | 复核沿用证据核查，不能以无依据的受阻行代替实际尝试。 | applied |

- CR-20261207-103 · P1 case revision and user decisions


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-813 | core-skill-md | changed | 复核重播保留原稿的业务判定 | applied |

## Detailed Records

### CR-20261214-520 - 同一运行的日常重建、离线复核与原件查回

- Section changed: core-skill-md
- Before: 补拍、历史摘要及搬移图片缺少同链接重建和单文件独立校验。
- After: 核对原运行、回执和原图。重建保留旧版及决定，预期修订单列。按同版复用业务意见，导出件独立核验。
- Why: Web 探索执行一致性与阶段报告 T20
- Impact: 既有运行原件保留。只在本地合成副本验证。真实审阅、授权和安装由宿主独立核实。
- Validation: test_report_lifecycle.py、test_portable_report.py；本机隔离样本核对历史摘要、补拍与负例。
- Detail record: [CR-20261214-520](../entries/2026/2026-12/CR-20261214-520-web-consistency.md)


### CR-20261214-519 - 日常报告同版独立校验与逐项裁决

- Section changed: core-skill-md
- Before: 两路独立判定缺少同版展示、恢复和用户处理入口。
- After: 沿用已选套件登记、业务两轮封存、格式逐图验收与批末答复约束。原链接保存进度、覆盖、争议及答复。更正材料重新双检。
- Why: Web 探索执行一致性与阶段报告 T19
- Impact: 既有运行原件保留。程序核对同版身份和范围，实际独立上下文及其操作仍须宿主核验。无业务重放或安装。
- Validation: test_dual_review.py 及 T19 的实现与回归记录。先复现两处缺失，另查出显式纠正误失败后统计未变，修复后五项通过。
- Detail record: [CR-20261214-519](../entries/2026/2026-12/CR-20261214-519-web-consistency.md)


### CR-20261213-509 - 两条探索路线按批复核与限定引用

- Section changed: core-skill-md
- Before: Chrome 独有的阶段查回导致 Midscene 待审组无法通过已登记报告、项目和主入口查回。原引用未核对回读冲突。
- After: 依登记身份定位本批，重放逐次答复和有效统计，按原件与当前报告版本刷新。仅明确记住且环境、预期、证据均相符时提供跨批参考。
- Why: Web 探索执行一致性与阶段报告 T09
- Impact: 既有运行原件保留。仅隔离合成输入，未接入客户业务或安装到全局。
- Validation: T09/实现与回归.md。双路线四例、单例多项、重开、目录查回、跨批正反例及报告版本。
- Detail record: [CR-20261213-509](../entries/2026/2026-12/CR-20261213-509-web-consistency.md)


### CR-20261213-505 - 查回关联用例实际观察到的迟到回执

- Section changed: core-skill-md
- Before: 按原用例查找观察步骤，使批末复核丢失另一用例的迟到响应。
- After: 通过关联计划、双方 Packet、尝试身份和原动作回执核实真实观察位置与事件指针。冲突时不采用同名步骤。
- Why: Web 探索执行一致性与阶段报告 T05
- Impact: 既有运行原件保留。隔离验证。实际项目执行、分发与安装另验。
- Validation: test_anomaly_review.py 及 T05 实际迟到拒绝的标准发布入口。
- Detail record: [CR-20261213-505](../entries/2026/2026-12/CR-20261213-505-web-consistency.md)


### CR-20261213-410 - 按获准目标判定写入未知

- Section changed: core-skill-md
- Before: 首版缺少待审与风险汇总。
- After: 独立核实发送或送达后，不因上一层受理未核单独新增写入未知。显式未知、必验项未知及同层冲突继续阻止通过。不要据此推定其他层成功。
- Why: 同一批次需要区分实际进度和最终通过。
- Impact: Chrome 探索首版及其复核交接。
- Validation: 受控混批及主入口回归，详见记录。
- Detail record: [CR-20261213-410](../entries/2026/2026-12/CR-20261213-410-mixed-batch.md)

### CR-20261213-411 - 按组答复并保留改判历史

- Section changed: core-skill-md
- Before: 仅可读取额外异常的初判。
- After: 按明确的用户答复记录裁决与改判，核对当前结论。
- Why: UI-TEST #114 T11 及 Q008。
- Impact: 显式批次、展示范围、所选成员及版本共同绑定答复，重读不重复计数。
- Validation: 对照隔离四例、二十加一、T03 路径重定位衍生样本及双包测试。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261213-411-review-decisions.md)

### CR-20261213-409 - 按批次复核 Chrome 待确认异常

- Section changed: core-skill-md
- Before: 失败归因会略过业务成功的步骤，不能集中查看额外异常。
- After: 按复核意图选择异常分支，保留失败归因和 P1 独立入口。
- Why: UI-TEST #114 T09
- Impact: 只读异常复核与下游成员范围。
- Validation: 真实 Chrome 原件离线查回和隔离样本测试。
- Detail record: [变更与核验](../entries/2026/2026-12/CR-20261213-409-anomaly-groups.md)

### CR-20261212-102 - 含未启动例的失败复核

- Section changed: core-skill-md
- Before: 一条例外会使同批失败无法复核。
- After: 原件与索引走同一证据核对。旧索引仍逐字段比对原件摘要及全部原步骤。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

- [CR-20261207-103](../entries/2026/2026-12/CR-20261207-103-web-exploration.md) · Use the selected P1 handoff and actual step evidence to revise wording, order or references. Keep conflicting expectations and unverified points visible. Record each reply and execute only an approved point.

### CR-20261213-413 - 答复后更新登记并核对恢复来源

- Section changed: core-skill-md
- Before: 项目查询缺少异常复核版本，重发或登记中断可能留下旧统计。
- After: 复用同一套裁决与身份核验。对照阶段、原件摘要、日常报告、跨模块链接和执行摘要。登记中断保留答复并提示未同步。
- Why: UI-TEST #114 T13，N11、N12、N14、N17。
- Impact: 同一阶段的日常正文、跨模块入口和登记。原始判定与导出保留当时版本。
- Validation: 本机 T13 隔离副本、SQLite 和离线回归，见详情。
- Detail record: [CR-20261213-413](../entries/2026/2026-12/CR-20261213-413-review-catalog.md)

### CR-20261222-813 - 复核重播保留原稿的业务判定

- Section changed: SKILL.md、decisions.py
- Before: b051af3
- After: 用同版原稿与实测值重算业务结果，额外发现的处理与已成立的业务结论分列。旧版继续沿用当时口径。
- Why: #158 统一报告与登记中的四项判定
- Impact: review 的探索交接
- Validation: pytest skills/execution-report/tests/test_four_results.py 及本包变更记录校验
- Detail record: [CR-20261222-813](../entries/2026/2026-12/CR-20261222-813-integration.md)

### CR-20261223-864 - 单项重开、反证与跨批沿用

- Section changed: SKILL.md, scripts/decisions.py, tests/test_decisions.py
- Before: 旧答复只能改变异常分类，不能标识可靠反证或明确的跨批范围。
- After: 重放每次答复，保留选中项和依据。仅同批同一步的可核读值可纠正初判。沿用旧答复时核对明确要求、原始范围与当前有效版本。
- Why: #164 要求同一批次可由原件复算两类统计，裁决与写入许可分开。
- Impact: 本套件 Midscene 和 Chrome 的探索交付。旧批保留原判。
- Validation: 入口与原件回归见 checks/164/implementation/entry.log、four.log。严格校验见 strict-review.log。
- Detail record: [CR-20261223-864](../entries/2026/2026-12/CR-20261223-864-batch-decisions.md)

### CR-20261224-169 - 分开提交代理争议与原始异常答复

- Section changed: core-skill-md
- Before: 原入口易混淆复判争议与异常发生项。
- After: 各自按原始发生项收取用户答复。可靠反证同对象同层级核对，按受影响范围复查。
- Why: 联合规格 v1.3 N16 与 N17
- Impact: 探索报告的复核、收件和下游查询
- Validation: 见 #166 的受控回归与候选包检查
- Detail record: [CR-20261224-169](../entries/2026/2026-12/CR-20261224-169-review-scope.md)
