# CR-20261223-986 - 补拍和选图核对同一状态依据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance |
| Source | UI-TEST #117 v1.3 · #165 · b58740e 规格复审第 5 项 |
| Baseline | b58740e63619474d0b584d42b8690b38abed7183 |
| Author | Codex |
| Related Records | CR-20261223-985 |

## Summary

补拍与选图共用状态依据，缺少状态编号时检查原有的现场观察值。

## Context And Problem

同一文档里原先是草稿，补拍时已发布。两端均未提供 state_ref 时，原地补拍会错误抵消草稿缺图。复核沿用了这一错误关联。无请求号的旧图也可能抵消另一状态的缺口。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/page_proof.py | onsite_pair、inspect_pages | 检查状态来源和原值，按状态保留缺图 |
| scripts/stage_report.py | case_pictures | 代表图沿用同一状态取值 |
| scripts/observations.py | verify_capture | 已有回执记录了观察值时核实回填状态 |
| tests/test_report_step_facts.py、tests/test_repair_review.py、tests/test_page_evidence.py | 交付与重开 | 双路原值与冲突反例、重建、复核及历史兼容 |

## Decision And Alternatives

优先核实显式状态编号，没有编号时按原始观察值判断。复用先前的补拍资格和独立重访证明，避免把同一文档当成业务状态未变。

## Detailed Change

原地补拍状态冲突或仅一侧保留状态原值时不消除缺口。报告索引保留原图和限制，盲评不把它作为直接证据。不追补旧版没有记录的字段。

## Impact Analysis

报告正文、补拍历史、证据索引与复核材料采用相同补拍配对。原始回执、历史报告、业务结论来源与执行权限不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原地补拍 | 双路发布和复核 | 修前 5 失败，修后 8 通过 | checks/165/b58740e/red-state.log 和 green-state.log |
| 同时点缺图与重建 | pytest test_page_evidence.py | 修前 5 失败，修后 9 通过 | checks/165/b58740e/red-binding.log 和 green-binding.log |
| 扩展回归 | 报告、复核、原图、便携及重访测试 | 162 项通过，随后补充空值冲突定向复测 | checks/165/b58740e/regression.log |
| 显式空编号 | 回执不可改称另一个编号 | 修前 1 失败，修后结果见回执 | checks/165/b58740e/red-null.log 和 green-null.log |
| 包和记录 | validate_create_skill.py 与 --require-change-records | 本地候选校验 | checks/165/b58740e/package.log 和 records.log |

## Safety And Privacy

仅使用离线合成数据和本机历史原件。对本次提交新增行检查凭据、密钥、外部地址等敏感模式，扫描未命中，结果及比对范围见 checks/165/b58740e/scan.json。未新增外部调用。

## Risks And Follow-up

仅处理规格复审第 5 项，不涉及 P1 图像可辨识度判定或现场验收。未修改安装、原件或外部状态。

Refs: #117, #165
