# core-skill-md

## Purpose

Record changes to core-skill-md.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-15 | CR-20261215-528 | core-skill-md | changed | Midscene 分项授权、撤销和派发前复查 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-527 | core-skill-md | changed | 跨对话复用同一项目的 Midscene 许可 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-536 | core-skill-md | changed | 核对本次获准的模型视口和唯一操作对象 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-537 | core-skill-md | changed | 两条探索路线逐时点保留已确认 POC 的业务原件 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-533 | core-skill-md | changed | 逐次核对模型接收组合与恢复尝试 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-526 | core-skill-md | changed | Midscene 首次业务许可集中核对 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-14 | CR-20261214-523 | core-skill-md | changed | 真实页面绑定的单动作执行与定位摘要 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-521 | core-skill-md | changed | 从三个入口核对动态目标、交互选择与关联用例的适用能力 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-508 | core-skill-md | changed | Midscene 关联审核、原对象重核和中断接续 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-507 | core-skill-md | changed | 两条探索路线共用反馈与技术异常判定 | applied |


- CR-20261207-102 · Midscene-led exploration
| 2026-12-22 | CR-20261222-824 | core-skill-md | changed | 按原稿执行并保留同页原生观察与断言 | applied |

## Detailed Records

### CR-20261215-528 - Midscene 分项授权、撤销和派发前复查

- Section changed: core-skill-md
- Before: 项目许可只支持整组匹配，任务启动后未回读最新决定。
- After: 两个入口按单个组合列出差异，保留长期和仅本次决定。查看及变更不启动业务。恢复、写入和各次模型传输核对有效范围，保留已用次数和未知结果。
- Why: Web 探索执行一致性与阶段报告 T28
- Impact: 既有运行原件保留。本地项目、受控模型和页面替身。真实项目、独立宿主约束及安装另验。
- Validation: test_first_consent.py、model_destination.test.cjs 和 T28 本地证据
- Detail record: [CR-20261215-528](../entries/2026/2026-12/CR-20261215-528-web-consistency.md)


### CR-20261214-527 - 跨对话复用同一项目的 Midscene 许可

- Section changed: core-skill-md
- Before: 仅按单次用户决定核实步骤，临时日志无法跨任务授权。
- After: 两个入口按设备、本机用户与实际项目核对完整组合。用户本次要求限制动作，查询与归档不执行。旧单次决定仍按原范围使用。
- Why: Web 探索执行一致性与阶段报告 T27
- Impact: 既有运行原件保留。隔离样本及模拟主体，实际设备迁移与宿主身份认证未验。
- Validation: test_first_consent.py、Node CLI 及 T27 隔离验证记录
- Detail record: [CR-20261214-527](../entries/2026/2026-12/CR-20261214-527-web-consistency.md)


### CR-20261214-536 - 核对本次获准的模型视口和唯一操作对象

- Section changed: core-skill-md
- Before: 此前 SDK 发往模型的实际图文未经逐项核对，标准动作可能在回读前误点邻行。
- After: 沿用许可、现场核对和 SDK。逐次检查当前页、原始定位视口、定位指令和静态消息，保留受控原件引用。执行前核对唯一命中，失效时停止操作。
- Why: Web 探索执行一致性与阶段报告 T36
- Impact: 既有运行原件保留。只验证合成项目、实际 SDK 及本地接收端。真实模型、独立宿主强制边界和安装未验。
- Validation: model_viewport.test.cjs、入口及模型去向回归，T36 本机 Chrome、SDK、备用服务和代理接收对照。
- Detail record: [CR-20261214-536](../entries/2026/2026-12/CR-20261214-536-web-consistency.md)


### CR-20261214-537 - 两条探索路线逐时点保留已确认 POC 的业务原件

- Section changed: core-skill-md
- Before: 标准入口拒绝获准的测试项目，批次遗漏嵌套范围，页面遮罩和提示截断导致人员及反馈原件不完整。
- After: 核对逐票项目、原批准与当前业务画面。标准及交互采集保留业务原值和长提示，视口、整页、只读补图和缺口单列。发现凭据或项目变化即停。
- Why: Web 探索执行一致性与阶段报告 T37
- Impact: 既有运行原件保留。项目适配器仍负责认证隔离与视觉核查。测试仅用本机样本、官方浏览器工具与受控模型替身。独立双审、真实业务、全局安装另验。
- Validation: test_standard_originals.py、feedback.test.cjs 与 test_feedback.py 覆盖授权、采集和反馈。隔离双路线各 7 步含预设失败。T37 验收与受控原始日志分列。
- Detail record: [CR-20261214-537](../entries/2026/2026-12/CR-20261214-537-web-consistency.md)


### CR-20261214-533 - 逐次核对模型接收组合与恢复尝试

- Section changed: core-skill-md
- Before: 阶段只知道业务动作，SDK 实际请求、备用接收方及用量无法分项追查。
- After: 主流程及独立入口将本次许可交给阶段持有的 SDK 客户端。规划、定位、读取及默认角色在传输前核实接收组合，只在请求层恢复。记录实际去向、使用量和停点。保留未执行与未知结果。
- Why: Web 探索执行一致性与阶段报告 T33
- Impact: 既有运行原件保留。本机合成页面和受控模型端。外部服务到达情况、宿主强制边界、全局安装未验。
- Validation: model_destination.test.cjs、test_first_consent.py 及 T33 本机 Chrome 与官方 SDK 对照，详见验收记录。
- Detail record: [CR-20261214-533](../entries/2026/2026-12/CR-20261214-533-web-consistency.md)


### CR-20261214-526 - Midscene 首次业务许可集中核对

- Section changed: core-skill-md
- Before: 旧入口检查任务包，缺单次任务的分项询问与重入记录。
- After: 主入口按实际步骤与 Packet 核对，独立入口在阶段前复核。合并缺项、分列资料与人工中断，未准组合和依赖不派发。
- Why: Web 探索执行一致性与阶段报告 T26
- Impact: 既有运行原件保留。隔离验证。实际项目执行、分发与安装另验。
- Validation: test_first_consent.py、test_interactive.py、node --check 和 T26 验收日志
- Detail record: [CR-20261214-526](../entries/2026/2026-12/CR-20261214-526-web-consistency.md)


### CR-20261214-523 - 真实页面绑定的单动作执行与定位摘要

- Section changed: core-skill-md
- Before: 批次入口无法向主流程返回每次语义操作的 SDK 定位证据或核实最终命中点。
- After: 沿用标准计划与阶段入口，提供页面代理构造、语义动作、防重复与只读命中核验。限制日志、上传和报告副本，按本次增量保留动作摘要。
- Why: Web 探索执行一致性与阶段报告 T23
- Impact: 既有运行原件保留。本地契约与构造验证。真实模型、业务、报告与独立复核由主流程另行核实。
- Validation: node --test skills/explore/tests/interactive.test.cjs 及原有阶段回归。宿主另据本机已装 SDK 验证构造、日志隔离和未授权拦截。
- Detail record: [CR-20261214-523](../entries/2026/2026-12/CR-20261214-523-web-consistency.md)


### CR-20261213-521 - 从三个入口核对动态目标、交互选择与关联用例的适用能力

- Section changed: core-skill-md
- Before: 套件目录没有列出三类触发条件。原执行器已支持对应处理，使用者缺少按当前动作判断覆盖与停点的共同入口。
- After: 通过所选套件目录及各包入口导航到原执行器，动作前逐项核对监测、写入保护、同页核验和登记。区分辅助缺口、安全后续、必验不足与不派发条件。保留独立交付边界。
- Why: Web 探索执行一致性与阶段报告 T21
- Impact: 既有运行原件保留。合成页适配器，不接触真实业务或模型。新对话发现与集成复核另验。
- Validation: 隔离阶段 scope21 两例只读，普通附注继续，必验无报错缺证。pytest test_exploration_navigation.py 及双路线回归见 T21 实现与回归。
- Detail record: [CR-20261213-521](../entries/2026/2026-12/CR-20261213-521-web-consistency.md)


### CR-20261213-508 - Midscene 关联审核、原对象重核和中断接续

- Section changed: core-skill-md
- Before: 标准入口依次执行各用例，没有建立关联调用与一次性写入约束，也不能在原步骤保留纯读与二次确认。
- After: 标准主入口和独立探索入口复用同一已选套件的关联时间线、接续对账和写入账。每步重读当前页面事实和权限。纯读不产生点击，双确认保留两次 SDK 调用但只登记一项业务写入。失败或未知时停止依赖步骤，独立例另开窗口。 新旧子动作回执均可在报告中查看。旧版只展示能核实的字段，来源冲突时不采信自动操作。
- Why: Web 探索执行一致性与阶段报告 T08
- Impact: 既有运行原件保留。隔离样本使用明确标识的替代执行器，未调用真实模型、访问客户系统或更新安装。目标由真实 SDK 自行定位，运行后还需独立核实业务效果。
- Validation: node --test skills/explore/tests/linked_stage.test.cjs 及本机合成页对照。工作区工单 T08 验收记录另列各组实测。 test_timeline.py、test_business_review.py 回归及已采集原件只读恢复。
- Detail record: [CR-20261213-508](../entries/2026/2026-12/CR-20261213-508-web-consistency.md)


### CR-20261213-507 - 两条探索路线共用反馈与技术异常判定

- Section changed: core-skill-md
- Before: Midscene 普通动作只在声明观察时回读，交互选择未传到执行器，注入构造器一律显示为模型动作。
- After: 在单独和主入口共用的阶段内核对原预期，绑定页面与子文档，按唯一交互候选执行，记录实际执行方、独立回读、两个观察区间、正负向结果与迟到归属。外部回调不能提供标准覆盖。保留旧报告和正式执行来源。
- Why: Web 探索执行一致性与阶段报告 T07
- Impact: 既有运行原件保留。本机构造器匹配只证明加载的 SDK 导出身份，替身不证明模型运行。真实路线、模型授权和安装另验。
- Validation: stage_monitor.test.cjs 六项受控样本、Chrome 关联回归和阶段报告验证。来源、工作树增量扫描与各包结构检查见 T07 本地验证记录。
- Detail record: [CR-20261213-507](../entries/2026/2026-12/CR-20261213-507-web-consistency.md)


- [CR-20261207-102](../entries/2026/2026-12/CR-20261207-102-web-exploration.md) · Bind actions to the selected page, verify both visible fields and naturally observed business responses, preserve fresh failure scenes, and explore only evidenced P1 gaps and their arrival steps.

### CR-20261222-824 - 按原稿执行并保留同页原生观察与断言

- Section changed: SKILL.md, references/exploration-delivery.md, references/first-consent.md, scripts/native_results.cjs, page_actions.cjs, stage_monitor.cjs, interactive.cjs, model_destination.cjs, model_viewport.cjs, first_consent.cjs, attempt_binding.cjs, tests
- Before: 12c9b5a + 1da3c13
- After: 依据原稿逐项核对本次 SDK 观察、断言、操作凭据和同页身份。只读仍核实模型许可，原生证据与附加回读分开，未派发才允许获准的只读重定位。
- Why: #159 同页原生核验也受模型权限约束
- Impact: explore 的探索交接
- Validation: node --test skills/explore/tests/native_results.test.cjs skills/explore/tests/stage_monitor.test.cjs 及受控 SDK 消息结构复核
- Detail record: [CR-20261222-824](../entries/2026/2026-12/CR-20261222-824-integration.md)
