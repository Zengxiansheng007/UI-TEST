# CR-20261223-990 - 分列本步业务必验与原始执行回执

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | #117 v1.3、#165 步骤判定展示差异 |
| Baseline | 205a93f8cd937e6b302afb8c017210832a9a7750 |
| Author | Codex |
| Related Records | CR-20261222-862、CR-20261222-874、CR-20261223-989 |

## Summary

Midscene 和 Chrome 探索报告在本步显示业务必验结论。展开技术详情可查执行回执。

## Context And Problem

离线样本第 4 步执行回执为 passed，必验项未取得可核实的读值。步骤标题与颜色沿用回执，和该项及整例的未判定结论相冲突。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/four_results.py | _attempt、business_checks | 保留本步业务结论，区分没有业务必验与漏验 |
| scripts/stage_report.py | render_step | 标题状态来自业务判据，保留原始回执 |
| tests/test_business_step.py | 离线重建 | 双路线缺值和未执行反例 |
| tests/test_four_results.py | 日常交付 | 已证失败、同时缺项、技术缺口、无必验、必要整页与旧版 |

## Decision And Alternatives

沿用同一次判定中产生的业务缺口和不符项。无需解析展示文案、重复断言或按整例结果覆盖本步。

## Detailed Change

派生的 assessment.steps[].business 记录本步结论。已证不符优先，其余有业务缺口时未判定，有业务检查且均满足时通过。没有业务检查和缺口时为 null。明确未执行或仅引用的步骤按实际情况展示。

## Impact Analysis

不改写 observation、步骤原状态或登记中的通过数。日常版和重建版沿用同一生成器，历史正文不回写。旧版及正式 V5 沿用原路径。新派生字段供报告和登记查询读取。

## Validation Evidence

本地离线证据目录为 checks/accept-9c/label165。复验任务为“从原观察重建报告，核对第 4 步及整例的状态与依据”。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原件与红例 | 双路线 pytest 离线重建 | 两路均复现绿色回执，追加用例复现未执行与无必验表述问题 | onsite-before.log、red3.log、red4.log |
| 定向验证 | pytest 业务步骤、四项结果、原生回执和时间线 | 84 通过 | green.log |
| 关联验证 | pytest 步骤事实、整页、回读、便携、共享报告、正式批次、日常图片和监测 | 138 通过 | related.log |
| 入口验证 | ui_test_suite.py execution-report --observations | 只读重建后原件摘要未变，原有判定字段一致。第 4 步展示未判定，详情保留 passed | rebuilt/report.html、verify.log |
| 错步反例 | 仅在隔离副本注入归属其他步骤的图片 | 拒绝并返回 E_STAGE_IMAGE_IDENTITY，退出码 2 | invalid-err.log |
| 包与记录 | validate_create_skill.py 普通及 --require-change-records | 两项均通过，无发现 | package.log、records.log |

## Safety And Privacy

仅用隔离样本及指定本地观察原件。新增内容初扫见 scan.log，144 行中命中 1 处（从 0 计的索引 104）。原件、原始图像和私有数据不进入补丁。

勘误记录补充了误报原因和复扫结果。初扫将补丁行首的 `+` 与测试装饰器 `@pytest.mark.parametrize` 一起识别为邮箱，属误报（见 candidate.diff）。仅去掉补丁标记后，对同一批 144 行新增内容复扫，命中 0 处，见 scan-final.log。

## Risks And Follow-up

本次只验证离线报告。现场业务执行及整票验收由集成流程负责。未启动浏览器、网络、外部模型或安装推广流程。前两次测试样本缺少预期字段及 Chrome 动作记录，修正样本后复现，保留 red.log 与 red2.log。

Refs: #117, #165
