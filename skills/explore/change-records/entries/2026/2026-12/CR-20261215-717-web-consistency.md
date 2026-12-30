# CR-20261215-717 - 收证前复查当步许可并保留撤销停点

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | references-and-assets / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审 |
| Baseline | 21364ab1593834b18975ca92daabcd5a372ce844 |
| Author | Codex |
| Related Records | 同批各包 CR-20261215-717 |

## Summary

收证前复查当步许可并保留撤销停点

## Context And Problem

普通步骤可在最后身份读取返回时撤销许可，原先仅检查已有错误，收证仍可能继续查询、截图、复核或补拍。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/first-consent.md、scripts/exploration_stage.cjs、scripts/linked_stage.cjs、scripts/page_actions.cjs、scripts/stage_capture.cjs、tests/capture_page.test.cjs | #117 集成复审 | 收证前复查当步许可并保留撤销停点 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

普通及关联步骤把实时许可检查交给收证器。异步检查后的每次取图、复核、修复和重访字段读取均按当前范围判定。项目来源判定完成后复核再读各框架。异常停点和未知结果也核对当步许可。拒绝时保留已获回执并记录缺图。未绑定许可的其他入口沿用原流程。

## Impact Analysis

普通步骤可在最后身份读取返回时撤销许可，原先仅检查已有错误，收证仍可能继续查询、截图、复核或补拍。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | CR-20261215-717。capture_page.test.cjs 核对授权撤销和正常回退，21364ab1 复审的 candidate-browser.log 记录本机 Chromium 同页读取、关联与补图对照。另见 POC 来源、关联回归及各包结构检查。 |
| 结构与记录 | validate_create_skill.py skills/explore --require-change-records | 见分票验收 | #117 集成复审 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 #117 集成复审 验证记录。

## Risks And Follow-up

本机离线浏览器与合成许可，未验真实项目、外部模型、独立宿主或实际 PR。

Refs: UIT-WEB-CONSISTENCY-20261214-V11 #117 集成复审
