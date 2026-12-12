# CR-20261213-414 - P1 引用原判和复核历史

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UI-TEST #114 T14，REQ-006、REQ-008、REQ-010 |
| Baseline | 11217aa，集成核验 8d07503 |
| Author | Codex |
| Related Records | CR-20261212-202，CR-20261213-411 |

## Summary

从同一原尝试引用已证实结果。原失败、待审、监测缺口及改判依据随引用交接。

## Context And Problem

原比对只看整步状态，不能区分页面状态和过程监测。初稿可能误用同按钮的另一任务。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/p1_facts.cjs | P1 | P1 引用原判和复核历史，按对象、证据与历史复核。 |
| scripts/p1_exploration.cjs | P1 | P1 引用原判和复核历史，按对象、证据与历史复核。 |
| references/p1-runtime.md | P1 | P1 引用原判和复核历史，按对象、证据与历史复核。 |

## Decision And Alternatives

沿用两条路线各自的比对入口，复用所选套件的只读异常复核。按封存原件、步骤和对象判断，不能从复核后的总通过数推导单项事实。

## Detailed Change

结果断言使用原计划和可验证的同页回读。历史写入核对业务记录及唯一自然响应。保留原始发现、有效决定与答复依据。未知或冲突保留缺口。

## Impact Analysis

使用 compare_only 检查逐项分类，使用 review_only 交出含缺口的初稿。独立调用交接后结束。 旧材料继续可读，有答复的材料依赖所选套件。未改正式执行和历史原件。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 红绿 | node --test tests/p1_facts.test.cjs | 已补充回归 | T14 本机 red1、red3、red4、red5 与分项复测 |
| 正反例 | 仅用原件说明哪些审核状态已证实，哪些步骤仍缺过程证据 | 双路线范围一致 | T14 本机 approved-status/audit.json、reviewed/audit.json |
| 包校验 | validate_create_skill.py --require-change-records | 三档零发现 | T14 本机 validate.log |

## Safety And Privacy

只读本地隔离合成样本，历史答复为受控验证输入。无需浏览器或外部模型。五组串行 P1 回归 56 项通过，未跳过。新增内容敏感模式扫描无命中。

## Risks And Follow-up

全程无错需逐段足够证据。审批后的新增动作归 T15，本次未执行。未申请宿主安装、部署或发布。

Refs: UI-TEST #114 N14、N16、N17、N18。
