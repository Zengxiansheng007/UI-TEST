# CR-20261212-312 - Stage evidence review

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff |
| Source | #94 / #95 review |
| Baseline | ed57855d951f07428ffa685edb0c16bfad1d14ef |
| Author | Codex |
| Related Records | #97 #100 #102 #108 #111 #112 |

## Summary

在实际调用前同步标记派发，复用前比对框架和文档。共用行和控件的 UID 解析，单列选值及回读校验。

## Context And Problem

订阅后复查期间的请求会误作本次回执，P1 可能跨框架复用。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ | Evidence handling | 在实际调用前同步标记派发，复用前比对框架和文档。共用行和控件的 UID 解析，单列选值及回读校验。 |

## Decision And Alternatives

仅在当前能力和直接调用方核对来源，保留已有入口。

## Detailed Change

在实际调用前同步标记派发，复用前比对框架和文档。共用行和控件的 UID 解析，单列选值及回读校验。

## Impact Analysis

无法核实的证据不支持复用或交付。保留原始执行结果及历史文件。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Regression | Local offline tests | See individual results | review-fix/dispatch-write-green、frames-green、uid-green、publisher-green |
| Sensitive data | Changed files | See scan | review-fix/scan.log |

## Safety And Privacy

仅使用合成输入，无真实业务、外发、发布或全局安装。

## Risks And Follow-up

候选代码的独立浏览器验收由主开发对话记录，此处的离线验证不包含实跑。

Refs: #94 #95
