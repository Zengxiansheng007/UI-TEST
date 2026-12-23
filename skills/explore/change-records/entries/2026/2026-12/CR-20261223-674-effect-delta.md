# CR-20261223-674 - 变更业务效果时单独确认新动作与写入次数

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets, downstream-and-handoff |
| Source | #169 G005 复核 |
| Baseline | bfbfa309cf946c57a4afdbc7f6c425519f6ed2b3 |
| Author | Codex |
| Related Records | CR-20261223-673 |

## Summary

编辑改为删除时，一次询问删除与可执行次数，附用途、期限和唯一对照依据。

## Context And Problem

联合规格 v1.3 第 128–146 行及 N24 要求只问新增许可。原实现把效果列入匹配条件，同一对象改动作时缺失基线，重复列 20 项。仅移除此条件会挪用原动作次数。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/project_consent.cjs | baseline、record、grant | 同身份单一对照，完整批准才登记新动作，保留有效上限 |
| scripts/first_consent.cjs | fieldSource、checkConsent | 独立核准写入额度，答复前回查已展示的许可 |
| scripts/p1_selection.cjs | grantFor | 共用字段来源核对，阻断跨效果复用旧答复 |
| references/first-consent.md、references/p1-exploration.md | 增量 | 明确说明新效果和次数须分别核准 |
| tests/p1_consistency.test.cjs | G005 | 正反、撤销、次数及 P1 受控验证 |

## Decision And Alternatives

先找同效果许可。只有项目、环境、入口、模块、对象、账号和角色一致，且不丢弃原有字段时，才取一条其他效果的许可作对照。

## Detailed Change

新动作及预算使用本次明确决定。跨动作不将部分答复拼成新组合。保留任务期限，保留长期上限和本次更严的限制，不把临时提额带给新动作。原对照撤销后旧答复不能借另一条许可生效。

## Impact Analysis

主入口和独立入口共用判定，P1 同步核对。没有改动实际派发、已用写入次数、正式执行和 Chrome。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 失败复现 | node --test --test-name-pattern G005 tests/p1_consistency.test.cjs | 原实现 20 项，补获撤销、临时上限及显式编辑次数错用反例 | checks/169/effect-delta/red.log、red2.log、red3.log |
| 原反例回放 | 复核脚本增加精确差异断言 | 10 次受控调用完成 | checks/169/effect-delta/counts.log |
| 定向回归 | G005、P1 delta、added field、N30 | 修复中 23 项通过，收紧显式答复后定向 11 项通过，不累计 | checks/169/effect-delta/green2.log、green3.log |
| 包与扫描 | validate_create_skill.py --require-change-records、增量扫描 | 候选无发现，新增行敏感模式 0 | checks/169/effect-delta/validated.log、scan.log |

## Safety And Privacy

仅离线合成数据与页面替身，不访问业务或模型。

## Risks And Follow-up

候选仅验证本地逻辑。真实对话次数、独立宿主强制和业务结果另验。

Refs: #117, #169
