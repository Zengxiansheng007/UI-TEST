# CR-20261213-418 - 跨路线核对原用例版本

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UI-TEST #114 终评 |
| Baseline | fb4497695faf228545c1ae8fa3b13799d56c2569 |
| Author | Codex |
| Related Records | CR-20261213-417 |

## Summary

跨路线核对原用例版本

## Context And Problem

原计划的用例版本被摘要替代。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/chrome_p0.cjs、scripts/p1_exploration.cjs、scripts/p1_facts.cjs | Chrome 探索 | 跨路线核对原用例版本 |

## Decision And Alternatives

保留同一份原件与适用范围，缺失的依据按实际影响处理。旧材料只读，缺失的字段不能自行推定。

## Detailed Change

读取选定用例及分支尝试，核对业务版本和计划摘要，版本冲突保留缺口。

## Impact Analysis

对照同一批准计划、尝试及真实业务读值。只处理受影响的范围，复核不能扩大写入次数。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 受控回归 | node --test 或 pytest，详见本地验证记录 | 通过 | version-green.log |
| 结构及变更记录 | validate_create_skill.py skills/explore 及 --require-change-records | 通过 | validate-explore.log 与 validate-explore-cr.log |
| 差异 | git diff --cached --check 及敏感项检查 | 通过 | diff-scan.log |

## Safety And Privacy

仅使用脱敏合成输入和只读原件。本地改动未发现敏感信息。

## Risks And Follow-up

本轮为离线候选验证。未重新运行浏览器、真实业务、外部模型或全局安装。现场执行以实际宿主和当次授权为准。

Refs: UI-TEST #114 规格 v1.0，implementation-114/review-fix。
