# CR-20261223-965 - 核实关键图来源并隔离登录及恢复画面

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #117 v1.3 · #165 |
| Baseline | fc43456787362ea51554e1c80949b7ad156a7a75 |
| Author | Codex |
| Related Records | CR-20261222-874 |

## Summary

缩略图、关键图和整页核验共用业务图判据。登录和恢复步骤不交付画面或输入值。

## Context And Problem

首选视口图可能挤掉同状态整页，定位时点可能被当作已经取得的业务结果。旧版登录输入过滤未覆盖恢复动作，图像持久化也早于认证隔离。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/page_proof.py | 整页与必验画面 | 按用途和时点排除上下文图 |
| scripts/stage_report.py | 选择代表图 | 筛选后再比较首选标志，认证画面不进入报告索引 |
| scripts/business_step.py | 使用数据 | 识别恢复凭据的操作 |
| tests/test_report_step_facts.py | 离线交付 | 两阶段选图、输入和复核反例，跨尝试、原值及长反馈 |

## Decision And Alternatives

沿用已封存的步骤、时点和原图身份。没有把旧版缺省图类型当作已核整页，旧报告和登记不作改写。

## Detailed Change

定位视口或操作前上下文不能作为本步结果。与采集及复核的时点规则一致，事后补拍的瞬时提示仅留在索引中，原缺口继续可查。保留业务图索引顺序。登录和恢复步骤的图在日常报告解析、持久化和复核交接前隔离。登录后独立业务步骤继续使用可见业务原文。

## Impact Analysis

日常报告和打包、盲评使用同一版报告索引。采集许可、写入预算、正式离页核图和 V5 业务结果来源均未变更。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 候选反例 | pytest test_report_step_facts.py | 修复前双路线均能复现 | checks/165/continue/red-viewport.log、red-auth.log、red-locator.log、red-transient.log |
| 修复验证 | pytest test_report_step_facts.py test_page_evidence.py test_revisit.py | 以离线回执为准 | checks/165/continue/green-locator.log、green-transient.log |
| 其余回归 | 受控页面替身、报告与原值样本 | 分组记录，不能计作真实浏览器测试 | checks/165/continue/验收映射.md |

## Safety And Privacy

仅使用合成名称、标记值和占位图片。未从实际账户读取认证值。改动范围的静态检查与候选验证见本地记录。

## Risks And Follow-up

未安装或晋级。真实两路的关键时点、肉眼辨认及正式离页核图需实跑验收。采集端仍须在保存画面前核实项目身份和凭据隔离，离线报告无法从图片重建授权。

Refs: #117, #165
