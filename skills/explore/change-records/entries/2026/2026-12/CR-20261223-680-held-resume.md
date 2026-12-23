# CR-20261223-680 - 恢复首次暂停时已获完整指令的原步骤

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, safety-and-governance, references-and-assets |
| Source | #169 规格复审，联合规格 v1.3 第 125 至 148 行、N27、N35 |
| Baseline | 1caa1c6a625844d8b3c2157114c5c192590745fa |
| Author | Codex |
| Related Records | CR-20261223-679 |

## Summary

首次指令已明确一项，另一项同范围待答。解除宿主、系统或验证码暂停后，按原编号核对各自状态。

## Context And Problem

首次暂停时项目尚未登记。只恢复已明确的一项或把它移到待答项之后，跨计划核对误将其视为未知编号，套用了待答项的停点。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/first_consent.cjs | rememberRestriction、checkConsent | 区分原指令完整但暂停的步骤和未知编号 |
| references/first-consent.md | 项目许可的差异与撤销 | 补充暂停后恢复条件 |
| tests/p1_consistency.test.cjs | N27 held | 覆盖三个暂停来源、子集、重排、原题补答、拒绝、外任务和撤销 |

## Decision And Alternatives

只保留完整指令所对应的步骤身份，不能从日志取出已给字段授权。本步已有停点优先，其他无法区分的编号继续等待。

## Detailed Change

同一任务和指令内，按范围及具体对象记录暂停前材料齐全、每个许可字段均来自原指令的步骤编号。恢复时仍要求当前完整指令、相同编号和材料齐全，才跳过同范围其他步骤的停点。继续经过撤销、逐字段及派发前复核。

## Impact Analysis

主入口和独立入口共用许可复核。未改变批准来源、项目登记时机、实际请求计数和写入权限。

## Validation Evidence

证据位于本轮工作树同级的 checks/169/held-resume 目录。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线复现 | verify-held-169.cjs、node --test | 两组各 15 项，均在子集 a 和重排 ba 复现 6 项误停 | red/results.json、red-node.log |
| 修复复核 | verify-held-169.cjs、node --test | 两组各 15 项通过 | green/results.json、green-node.log |
| 定向回归 | node --test --test-concurrency=1，筛选 N27 held、N27 revised、N28 reopen、N30、G005、P1 scoped reuses、native read-only | 75 项通过 | suite.log |
| 候选包与变更 | validate_create_skill.py --require-change-records，增量扫描及 git diff --check | 本地候选通过，新增行无敏感模式命中 | validated.log、scan.log |

## Safety And Privacy

仅用本地离线合成数据。未执行外部模型调用、浏览器操作或业务写入。

## Risks And Follow-up

minimal-change。只复核本次误停及相关许可边界。未重跑无关组，未验证真实宿主或模型。调用者仍须确认原用户指令及执行身份。

Refs: #117, #169
