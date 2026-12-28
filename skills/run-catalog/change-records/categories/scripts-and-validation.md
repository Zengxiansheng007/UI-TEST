# Scripts and validation

## Purpose

Track changes to the published run catalog and query behavior.

## Outline

| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-28 | CR-20261228-999 | scripts-and-validation | changed | 从分段登记核对任务判断 | applied |
| 2026-12-24 | CR-20261224-167 | scripts-and-validation | changed | 查回当前登记版本的独立复核进度 | applied |
| 2026-12-23 | CR-20261223-866 | scripts-and-validation | fixed | 登记与报告使用同一组统计 | applied |
| 2026-12-13 | CR-20261213-509 | scripts-and-validation | changed | 两条探索路线按批复核与限定引用 | applied |


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-13 | CR-20261213-511 | scripts-and-validation | fixed | 首次交付绑定原尝试版本 | applied |
| 2026-12-13 | CR-20261213-416 | scripts-and-validation | changed | 复用 Chrome 计划与尝试绑定 | applied |
| 2026-12-13 | CR-20261213-413 | scripts-and-validation | changed | 按项目、模块与待审状态查回本批 | validated |
| 2026-12-12 | CR-20261212-102 | 多例计划登记与缺证定位 | fixed | 查询沿用证据核查，损坏的受阻记录必须列为缺证。 | applied |

- [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)

- [CR-20261212-106 · Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

- CR-20261209-288 · 双路线探索目录


| Date | Change ID | Section | Change Type | Summary | Status |
|---|---|---|---|---|---|
| 2026-12-22 | CR-20261222-812 | scripts-and-validation | changed | 按运行号和尝试查回同版结论 | applied |

## Detailed Records

### CR-20261213-509 - 两条探索路线按批复核与限定引用

- Section changed: scripts-and-validation
- Before: Chrome 独有的阶段查回导致 Midscene 待审组无法通过已登记报告、项目和主入口查回。原引用未核对回读冲突。
- After: 依登记身份定位本批，重放逐次答复和有效统计，按原件与当前报告版本刷新。仅明确记住且环境、预期、证据均相符时提供跨批参考。
- Why: Web 探索执行一致性与阶段报告 T09
- Impact: 既有运行原件保留。仅隔离合成输入，未接入客户业务或安装到全局。
- Validation: T09/实现与回归.md。双路线四例、单例多项、重开、目录查回、跨批正反例及报告版本。
- Detail record: [CR-20261213-509](../entries/2026/2026-12/CR-20261213-509-web-consistency.md)


### CR-20261212-102 - 多例计划登记与缺证定位

- Section changed: scripts-and-validation
- Before: 登记查回只查顶层计划身份，多例误报缺少执行版本。
- After: 在已核对摘要的批准清单逐例匹配，保留实际派发数和原件位置，尝试损坏时列缺口。
- Why: UI-TEST #114 T02
- Impact: Chrome 探索混批的原件、报告、复核和实际尝试。
- Validation: 跨入口受控回归，真实页面验收另记。
- Detail record: [变更及验证](../entries/2026/2026-12/CR-20261212-102-chrome-empty-cases.md)

- [CR-20261209-288 · 双路线探索目录](../entries/2026/2026-12/CR-20261209-288-dual-exploration-catalog.md)

### CR-20261212-106 - Module reports

- Section changed: scripts-and-validation
- Before: Consumers assumed a stage-local report.html.
- After: Register the relative report path and owner with the stage. Resolve origin from the execution summary folder.
- Why: UI-TEST #106 requires module lookup from each actual stage.
- Impact: One stage retains a single canonical daily HTML and machine-readable evidence.
- Validation: See the linked record and #106 local receipts.
- Detail record: [Module reports](../entries/2026/2026-12/CR-20261212-106-module-reports.md)

### CR-20261212-109 - Catalog lookup and replay

- Section changed: scripts-and-validation
- Before: The reader could omit missing evidence and could not reverse search an unbound Chrome plan.
- After: Combine date, status, route and version filters. Project verified Chrome plan digests into existing bindings.
- Why: UI-TEST #109 requires the same historical identity in new sessions and reconstructed catalogs.
- Impact: Retains stage identifiers and reads original artifacts for verification.
- Validation: See local #109 focused tests, runtime receipts and isolated rebuild.
- Detail record: [CR-20261212-109 · Catalog lookup and replay](../entries/2026/2026-12/CR-20261212-109-catalog-replay.md)

### CR-20261213-413 - 按项目、模块与待审状态查回本批

- Section changed: scripts-and-validation
- Before: 项目查询缺少异常复核版本，重发或登记中断可能留下旧统计。
- After: 在内存或项目 SQLite 中从原件与历次答复重建 stage_reviews。保留原尝试状态并返回有效统计与同步缺口。
- Why: UI-TEST #114 T13，N11、N12、N14、N17。
- Impact: 同一阶段的日常正文、跨模块入口和登记。原始判定与导出保留当时版本。
- Validation: 本机 T13 隔离副本、SQLite 和离线回归，见详情。
- Detail record: [CR-20261213-413](../entries/2026/2026-12/CR-20261213-413-review-catalog.md)

### CR-20261213-416 - 复用 Chrome 计划与尝试绑定

- Section changed: scripts-and-validation
- Before: 已裁决的 Chrome 批次在离线环境缺少复核核验。
- After: 从同一份计划和观察内容核对运行、摘要、分支和尝试。离线读取无需打开原工作路径。
- Why: UI-TEST #114 T16，N12、N14、N17。
- Impact: 仅隔离归档核验，沿用原判及操作授权。
- Validation: 本机 T16 隔离归档恢复和离线回归，见详情。
- Detail record: [CR-20261213-416](../entries/2026/2026-12/CR-20261213-416-archive-review.md)

### CR-20261213-511 - 首次交付绑定原尝试版本

- Section changed: scripts-and-validation
- Before: 目录推导的 Chrome 计划未持久化到首次交付，重建也可能接受其他批次的绑定。
- After: 首发和索引重放共用运行、用例、分支、尝试和计划摘要核对。错绑列缺项，已归档版本沿用封存记录。
- Why: T11 / N11 要求首次登记能定位实际版本和原尝试。
- Impact: 正常交付、重建和离线查阅。原观察与 V5 不变。
- Validation: 隔离原件、目录和报告回归，见本次变更详情。
- Detail record: [CR-20261213-511](../entries/2026/2026-12/CR-20261213-511-first-delivery.md)

### CR-20261222-812 - 按运行号和尝试查回同版结论

- Section changed: SKILL.md、assessments.py、lookup.py、catalog_html.py
- Before: b051af3
- After: 从本次原件及复核版本核对每项依据，项目目录按运行号展示原稿与实际读值。SQLite 只保留汇总状态，待审与缺图不改业务原判。
- Why: #158 统一报告与登记中的四项判定
- Impact: run-catalog 的探索交接
- Validation: pytest skills/execution-report/tests/test_four_results.py 及本包变更记录校验
- Detail record: [CR-20261222-812](../entries/2026/2026-12/CR-20261222-812-integration.md)

### CR-20261223-866 - 登记与报告使用同一组统计

- Section changed: SKILL.md, scripts/catalog_html.py, scripts/review_catalog.py
- Before: 运行登记只查询旧版八项计数，缺少业务失败、未判定、待补张数。
- After: 在可重建索引中保存新增计数，按原件恢复业务判断。旧版列表仍可查，不把原件业务值写入索引。
- Why: #164 要求同一批次可由原件复算两类统计，裁决与写入许可分开。
- Impact: 本套件 Midscene 和 Chrome 的探索交付。旧批保留原判。
- Validation: 入口与原件回归见 checks/164/implementation/entry.log、four.log。严格校验见 strict-run-catalog.log。
- Detail record: [CR-20261223-866](../entries/2026/2026-12/CR-20261223-866-batch-decisions.md)

### CR-20261224-167 - 查回当前登记版本的独立复核进度

- Section changed: scripts-and-validation
- Before: 运行目录只给出批末异常答复。
- After: 只读查回已登记报告的 independent_review，刷新项目页时展示实际版号和两个角色状态，原批次的 review 分列。
- Why: 联合规格 v1.3 N16 与 N17
- Impact: 探索报告的复核、收件和下游查询
- Validation: 见 #166 的受控回归与候选包检查
- Detail record: [CR-20261224-167](../entries/2026/2026-12/CR-20261224-167-review-scope.md)

### CR-20261224-272 - 两路按调用顺序查回实际计划

- Section changed: scripts-and-validation
- Before: 按用例名排序导致查询丢失跨用例的尝试次序，Midscene 交互计划未进入索引。
- After: 两路交互计划按运行号、路线、计划原字节摘要、用例、分支和尝试核对。按原观察记录顺序查回 attempts，用 source_pointer 定位原尝试，按用例或尝试筛选不改变身份。已有登记明确缺绑定时仍列缺口，旧 Chrome 仅在原登记无绑定字段且有可核实的原计划和观察摘要时显示对应历史版本。
- Why: #117 v1.3，#167 对当时版本、有效意见和历史原件的要求。
- Impact: 影响本套件内的探索交付、查询与归档核验，不改变执行权限。
- Validation: checks/167/implementation 下的 green-plan.txt、green-plan-r2.txt 和 run-catalog-strict.txt
- Detail record: [CR-20261224-272](../entries/2026/2026-12/CR-20261224-272-stage-delivery.md)

### CR-20261228-999 - 从分段登记核对任务判断

- Section changed: scripts-and-validation
- Before: 运行、用例与历史查询缺少分段任务的覆盖和累计写入。
- After: 项目目录及按运行、用例或分支查回的登记从同一批原件计算任务判断，保留原段独立身份。
- Why: #198，H21 与 W033。
- Impact: 沿用各段登记，不合并运行，不重做页面操作。
- Validation: 两路隔离回执、封存副本与离线导出，详见本条记录。
- Detail record: [CR-20261228-999](../entries/2026/2026-12/CR-20261228-999-stage-lineage.md)
