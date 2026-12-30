# core-skill-md

## Purpose

Changes affecting core-skill-md.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-24 | CR-20261224-168 | core-skill-md | changed | 主入口区分请求范围与批末异常 | applied |
| 2026-12-23 | CR-20261223-867 | core-skill-md | fixed | 探索交付按实际判定衔接 | applied |
| 2026-12-15 | CR-20261215-528 | core-skill-md | changed | Midscene 分项授权、撤销和派发前复查 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-15 | CR-20261215-532 | core-skill-md | changed | P1 原目标只读补查与新增目标集中选择 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-527 | core-skill-md | changed | 跨对话复用同一项目的 Midscene 许可 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-526 | core-skill-md | changed | Midscene 首次业务许可集中核对 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-521 | core-skill-md | changed | 从三个入口核对动态目标、交互选择与关联用例的适用能力 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-509 | core-skill-md | changed | 两条探索路线按批复核与限定引用 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-503 | core-skill-md | changed | 交互式 Chrome 步骤沿用标准执行和来源核对 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-410 | core-skill-md | changed | 批末复核交接 | validated |

- [CR-20261212-108 · Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- CR-20261207-104 · Web exploration routing

- CR-20261120-026 · 入口与共享待办示例、决定复用函数及针对性测试。

See the linked change records.


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-801 | core-skill-md | changed | 统一主入口与同版用例适配 | applied |
| 2026-12-23 | CR-20261223-963 | core-skill-md | changed | 主入口按本轮选路并核验原生观察 | applied |
| 2026-12-23 | CR-20261223-773 | 主入口选路和历史查看 | fixed | 在所选主包按原报告核验 P1 事实 | applied |

## Detailed Records

### CR-20261215-528 - Midscene 分项授权、撤销和派发前复查

- Section changed: core-skill-md
- Before: 项目许可只支持整组匹配，任务启动后未回读最新决定。
- After: 两个入口按单个组合列出差异，保留长期和仅本次决定。查看及变更不启动业务。恢复、写入和各次模型传输核对有效范围，保留已用次数和未知结果。
- Why: Web 探索执行一致性与阶段报告 T28
- Impact: 既有运行原件保留。本地项目、受控模型和页面替身。真实项目、独立宿主约束及安装另验。
- Validation: test_first_consent.py、model_destination.test.cjs 和 T28 本地证据
- Detail record: [CR-20261215-528](../entries/2026/2026-12/CR-20261215-528-web-consistency.md)


### CR-20261215-532 - P1 原目标只读补查与新增目标集中选择

- Section changed: core-skill-md
- Before: Midscene 只按显式步骤清单补探，原范围缺证也需重新选择。
- After: 对照封存计划与原始观察，已准的原目标读值仅做必要抵达和补查。新增目标及缺少的许可一次列出，逐项核对选择和许可。保留原失败、监测缺口与待审事实。重开复用交接。Chrome 逐项批准和异常决定继续独立。
- Why: Web 探索执行一致性与阶段报告 T32
- Impact: 既有运行原件保留。合成页面、受控替身。正式业务、外部模型和独立宿主边界另验。
- Validation: tests/p1_consistency.test.cjs 及 P1 双路线、授权和尝试回归。详见本地 T32 验收。
- Detail record: [CR-20261215-532](../entries/2026/2026-12/CR-20261215-532-web-consistency.md)


### CR-20261214-527 - 跨对话复用同一项目的 Midscene 许可

- Section changed: core-skill-md
- Before: 仅按单次用户决定核实步骤，临时日志无法跨任务授权。
- After: 两个入口按设备、本机用户与实际项目核对完整组合。用户本次要求限制动作，查询与归档不执行。旧单次决定仍按原范围使用。
- Why: Web 探索执行一致性与阶段报告 T27
- Impact: 既有运行原件保留。隔离样本及模拟主体，实际设备迁移与宿主身份认证未验。
- Validation: test_first_consent.py、Node CLI 及 T27 隔离验证记录
- Detail record: [CR-20261214-527](../entries/2026/2026-12/CR-20261214-527-web-consistency.md)


### CR-20261214-526 - Midscene 首次业务许可集中核对

- Section changed: core-skill-md
- Before: 旧入口检查任务包，缺单次任务的分项询问与重入记录。
- After: 主入口按实际步骤与 Packet 核对，独立入口在阶段前复核。合并缺项、分列资料与人工中断，未准组合和依赖不派发。
- Why: Web 探索执行一致性与阶段报告 T26
- Impact: 既有运行原件保留。隔离验证。实际项目执行、分发与安装另验。
- Validation: test_first_consent.py、test_interactive.py、node --check 和 T26 验收日志
- Detail record: [CR-20261214-526](../entries/2026/2026-12/CR-20261214-526-web-consistency.md)


### CR-20261213-521 - 从三个入口核对动态目标、交互选择与关联用例的适用能力

- Section changed: core-skill-md
- Before: 套件目录没有列出三类触发条件。原执行器已支持对应处理，使用者缺少按当前动作判断覆盖与停点的共同入口。
- After: 通过所选套件目录及各包入口导航到原执行器，动作前逐项核对监测、写入保护、同页核验和登记。区分辅助缺口、安全后续、必验不足与不派发条件。保留独立交付边界。
- Why: Web 探索执行一致性与阶段报告 T21
- Impact: 既有运行原件保留。合成页适配器，不接触真实业务或模型。新对话发现与集成复核另验。
- Validation: 隔离阶段 scope21 两例只读，普通附注继续，必验无报错缺证。pytest test_exploration_navigation.py 及双路线回归见 T21 实现与回归。
- Detail record: [CR-20261213-521](../entries/2026/2026-12/CR-20261213-521-web-consistency.md)


### CR-20261213-509 - 两条探索路线按批复核与限定引用

- Section changed: core-skill-md
- Before: Chrome 独有的阶段查回导致 Midscene 待审组无法通过已登记报告、项目和主入口查回。原引用未核对回读冲突。
- After: 依登记身份定位本批，重放逐次答复和有效统计，按原件与当前报告版本刷新。仅明确记住且环境、预期、证据均相符时提供跨批参考。
- Why: Web 探索执行一致性与阶段报告 T09
- Impact: 既有运行原件保留。仅隔离合成输入，未接入客户业务或安装到全局。
- Validation: T09/实现与回归.md。双路线四例、单例多项、重开、目录查回、跨批正反例及报告版本。
- Detail record: [CR-20261213-509](../entries/2026/2026-12/CR-20261213-509-web-consistency.md)


### CR-20261213-503 - 交互式 Chrome 步骤沿用标准执行和来源核对

- Section changed: core-skill-md
- Before: 动态选择未接入原步骤执行。再次整理的观察材料可凭自述获得标准监测标记。
- After: 主入口与独立入口使用当前官方快照选择、同页复核和原动作监测。按本轮计划及每步执行摘要核对采集来源，报告重建复核封存投影。人工与缺口另列。
- Why: Web 探索执行一致性与阶段报告 T03
- Impact: 既有运行原件保留。本机一致性检查。正式工具联验按所用提交单列。未证明宿主防篡改或安装状态。
- Validation: T03/实现与回归.md，interactive.test.cjs、test_interactive.py、test_delivery_origin.py 和分票验证日志
- Detail record: [CR-20261213-503](../entries/2026/2026-12/CR-20261213-503-web-consistency.md)


### CR-20261213-410 - 批末复核交接

- Section changed: core-skill-md
- Before: 首版缺少待审与风险汇总。
- After: Chrome 批末先交还本批统计。仅有待审组时，按 review_handoff 的报告与版本交给 $review。仍须保留原停点和写入未知限制。无待审组时不发起复核。
- Why: 同一批次需要区分实际进度和最终通过。
- Impact: Chrome 探索首版及其复核交接。
- Validation: 受控混批及主入口回归，详见记录。
- Detail record: [CR-20261213-410](../entries/2026/2026-12/CR-20261213-410-mixed-batch.md)

- [CR-20261209-591](../entries/2026/2026-12/CR-20261209-591-p1-review-route.md) · Open and continue P1 review from the selected suite.

- [CR-20261209-288 · 双路线探索目录](../entries/2026/2026-12/CR-20261209-288-dual-exploration-catalog.md)
- [CR-20261209-489](../entries/2026/2026-12/CR-20261209-489-chrome-p1-route.md) · Chrome P1 selected route.

### CR-20261209-085 - Chrome exploration choice

- The main Packet uses one exploration stage. The current round selects Chrome or the existing Midscene child. An approved Chrome handoff reserves the run and returns to the main workflow after publication.
- [Detail record](../entries/2026/2026-12/CR-20261209-085-chrome-exploration-route.md)

- [CR-20261207-104](../entries/2026/2026-12/CR-20261207-104-web-exploration.md) · Route P0 to runExplorationStage, completed P1 to runP1Exploration and its handoff to reviewP1. Formal Playwright regression remains separate.

- [CR-20261119-015 · 用例资产选择](../entries/2026/2026-11/CR-20261119-015-case-asset-selection.md)


- [CR-20261118-004 · Packet 3.0](../entries/2026/2026-11/CR-20261118-004-packet.md)
- [CR-20261118-007 · 指定用例启动](../entries/2026/2026-11/CR-20261118-007-specified-runner.md)
- [CR-20261118-006 · ModuleReadyContext 2.0](../entries/2026/2026-11/CR-20261118-006-module-ready.md)

- [CR-20261118-009 · Passive network evidence](../entries/2026/2026-11/CR-20261118-009-passive-network.md)


---

# Core Skill MD Change Ledger

## Purpose

Track normative routing, workflow, validation and escalation changes in `SKILL.md`.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-09-04 | CR-20260904-002 | Project Asset Governance, Validation and Escalation | changed | Require 2.2/V3/AttemptV2/V5 transactional close-out and external process acceptance | applied |
| 2026-09-04 | CR-20260904-001 | Execution Context Governance | changed | Require root pytest plugin, v2.1 execution, origin/approval separation and manual A/B completion gate | applied |
| 2026-09-03 | CR-20260903-001 | Project Asset Governance | changed | Require registry-backed module postconditions, recursive product hierarchy and two-phase activation | validated |
| 2026-09-02 | CR-20260902-001 | Project Asset Governance and validation | changed | Route editable branch data through test-data v2 and require v2 compile/sync/execution gates | validated |
| 2026-08-18 | CR-20260818-001 | Unified Packet Contract | changed | Document validator entrypoint and fail-closed boundary | applied |
| 2026-08-22 | CR-20260822-007 | Escalation | added | Add explicit private-page, R2, installation and production gates | validated |

## Detailed Records

### CR-20260904-002 - pycharm-finalization-transaction-v2

- Section changed: formal execution, completion validation and migration boundary.
- Before: V2/V1/V4 allowed terminal-before-finalizer behavior and RunResult self-attested PyCharm/human status.
- After: 2.2/V3/AttemptV2/V5 requires commit plus receipt before terminal, SessionResult and external AcceptanceResult.
- Why: prevent terminal, result and real helper exit from splitting.
- Impact: old 2.1/V2/V1/V4 is audit-only; no installation or R2 authority is granted.
- Validation: focused runtime/contracts passed; full candidate and helper canary remain pending.
- Detail record: `../entries/2026/2026-09/CR-20260904-002-pycharm-finalization-transaction-v2.md`.

### CR-20260822-007 - candidate-validation-and-pilot-runtime

- Section changed: Validation and Escalation.
- Before: no validator-recognized escalation section.
- After: explicit approval and refusal conditions.
- Why: candidate quality gate required a visible safety boundary.
- Impact: no new execution authority.
- Validation: create-skill validator and package tests.
- Detail record: `../entries/2026/2026-08/CR-20260822-007-candidate-validation-and-pilot-runtime.md`.

### CR-20260912-001 - visible-browser-and-run-scope

- Section changed: 可见浏览器与运行额度。
- Before: 未明确显示窗口，批次额度与人工回归容易混淆。
- After: 显式可见窗口、fixture 覆盖检查、按授权范围隔离额度。
- Why: 用户授权修复。
- Impact: 不增加业务写入或模型发送权限。
- Validation: 副本及部署后结构检查零问题、敏感扫描 clear、49 项回归及六例可见窗口零提交资格通过。
- Status: validated
- Detail record: [CR-20260912-001](../entries/2026/2026-09/CR-20260912-001-visible-browser-and-run-scope.md).

### CR-20261120-026 · 编写前核对共享状态

正式脚本派发前核对用户消息、批次节点和具体冲突。 验证及范围见[详细变更记录](../entries/2026/2026-11/CR-20261120-026-shared-state.md)。

### CR-20261120-028 · 人工并行与显式串行

- 变更了正常 pytest 入口的显式范围、重投保护与结果投影。
- [变更详情](../entries/2026/2026-11/CR-20261120-028-manual-concurrency.md)

### CR-20261120-029 · Codex 明确指令并行

- [变更详情](../entries/2026/2026-11/CR-20261120-029-codex-parallel.md)记录指令范围、冲突复用、派发与逐例验收。

- [CR-20261124-135 · R0 正式断言、V5 与零提交收据](../entries/2026/2026-11/CR-20261124-135-read-only-finalization.md)

- [CR-20261125-044 · 执行时版本绑定](../entries/2026/2026-11/CR-20261125-044-execution-version.md)

- [CR-20261125-048 · 项目产物盘点与使用方](../entries/2026/2026-11/CR-20261125-048-project-inventory.md)

- [CR-20261125-046 · 阶段原件与关联报告](../entries/2026/2026-11/CR-20261125-046-stage-links.md)

- [CR-20261125-049 · 阶段保留与预演](../entries/2026/2026-11/CR-20261125-049-stage-retention.md)

- [CR-20261125-047 · 按中文用例名查当前脚本](../entries/2026/2026-11/CR-20261125-047-current-scripts.md)

- [CR-20261125-050 · Windows 定时生成待审清单](../entries/2026/2026-11/CR-20261125-050-windows-preview.md)

- [CR-20261125-051 · 批准与阶段归档核验](../entries/2026/2026-11/CR-20261125-051-stage-archive.md)

- [CR-20261125-052 · 批准范围内释放工作副本](../entries/2026/2026-11/CR-20261125-052-stage-release.md)

- [CR-20261125-053 · 离线历史目录与阶段恢复](../entries/2026/2026-11/CR-20261125-053-archive-history.md)


- [CR-20261125-054 · 从已批准批次继续归档与释放](../entries/2026/2026-11/CR-20261125-054-resume-archive.md)

- [CR-20261127-058 · Selected stage report owner](../entries/2026/2026-11/CR-20261127-058-report-suite.md) — Select a single suite catalog, core and report owner for both producers.

- [CR-20261127-071 · Selected suite routing](../entries/2026/2026-11/CR-20261127-071-selected-suite-routing.md)

- [CR-20261127-068](../entries/2026/2026-11/CR-20261127-068-artifact-governance.md)

- [CR-20261127-072 · Approved multi-stage workflow](../entries/2026/2026-11/CR-20261127-072-selected-workflow.md)

### CR-20261212-106 - Module reports

- Section changed: core-skill-md
- Before: Consumers assumed a stage-local report.html.
- After: Resolve workflow and exploration history through the original stage registration. Expose an offline pending-classification command.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-108 - Portable HTML

- Section changed: core-skill-md
- Before: Daily reports depended on relative files.
- After: Route an explicit portable HTML request to the selected report package without triggering a new stage.
- Why: UI-TEST #108 requires one offline file on explicit request.
- Impact: Original catalog, reports, attempts and archives remain unchanged.
- Validation: See #108 local results in the detail record.
- Detail record: [Portable HTML](../entries/2026/2026-12/CR-20261212-108-portable-html.md)

### CR-20261222-801 - 统一主入口与同版用例适配

- Section changed: SKILL.md、case-result-delivery.md、case_results.py、case_delivery.py
- Before: 050f867 + 65d4bdb
- After: 保留动态对象和关联调用，按照冻结的用例计划验证来源及逐项证据，登记后交由受信任适配层索引。
- Why: #117 与 #172 使用同一交付入口
- Impact: ui-test 的探索交接
- Validation: pytest test_packet_validator.py、test_linked_batch.py
- Detail record: [CR-20261222-801](../entries/2026/2026-12/CR-20261222-801-integration.md)

### CR-20261223-963 - 主入口按本轮选路并核验原生观察

- Section changed: SKILL.md、scripts/p1_round.cjs、scripts/p1_native.py
- Before: 旧版依赖固定定位及第二次读取，无法逐项复用原生断言。
- After: 主入口按本轮选路并核验原生观察。保留各独立事实的原始来源、缺口和已有失败。
- Why: #117 的 #163 要求按原始业务事实判断是否需要补探。
- Impact: 初稿完成后的交接可复用原件。编写前的审批和手动启动保持独立。
- Validation: 12 次交接检查核对 71 份未变原件。另有原生引用与选项反例，实际补探单独验收。
- Detail record: [CR-20261223-963](../entries/2026/2026-12/CR-20261223-963-native-p1.md)

### CR-20261223-773 - 在所选主包按原报告核验 P1 事实

- Section changed: 主入口选路和历史查看。SKILL.md、scripts/p1_round.cjs、scripts/p1_native.py
- Before: 原先按相邻路径查读取器，逐项原件合格时未核观察来源。历史查看被指向新建交接。
- After: 向子入口传递主包绝对目录和 Python。使用所选报告包重算来源、断言和写入层级，复核整页原图及回执。历史查看只打开原交接。
- Why: #163 只沿用可归属到同一目标、同一输入和时点的事实，保留缺项并避免重提。
- Impact: 主入口、异地子包、两路观察原件和历史查回。未变更既有权限或历史原件。
- Validation: 纯离线原生 P1 回归 27 项通过，细分整页证明状态及复核后定向 8 项通过。
- Detail record: [CR-20261223-773](../entries/2026/2026-12/CR-20261223-773-p1-source-review.md)

### CR-20261223-867 - 探索交付按实际判定衔接

- Section changed: SKILL.md, scripts/ui_test_core/interactive_flow.py, scripts/ui_test_core/workflow.py, tests/test_chrome_batch.py
- Before: 计划和交互入口沿用执行阶段旧状态，仅额外待审也会拦截业务已通过的交付。
- After: 两入口共用本批有效判定，保留原登记状态。额外待审单独交接。写入未知保持停止，不以答复替代授权。
- Why: #164 要求同一批次可由原件复算两类统计，裁决与写入许可分开。
- Impact: 本套件 Midscene 和 Chrome 的探索交付。旧批保留原判。
- Validation: 入口与原件回归见 checks/164/implementation/entry.log、four.log。严格校验见 strict-ui-test.log。
- Detail record: [CR-20261223-867](../entries/2026/2026-12/CR-20261223-867-batch-decisions.md)

### CR-20261224-168 - 主入口区分请求范围与批末异常

- Section changed: core-skill-md
- Before: 主入口只说明批末待审交接。
- After: 先交付报告，再按实际请求交接独立意见。正式结果仍由本次 V5 决定。
- Why: 联合规格 v1.3 N16 与 N17
- Impact: 探索报告的复核、收件和下游查询
- Validation: 见 #166 的受控回归与候选包检查
- Detail record: [CR-20261224-168](../entries/2026/2026-12/CR-20261224-168-review-scope.md)
