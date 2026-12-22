# CR-20261222-926 - 重发封存回执时保留首次审查队列

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 #161 封存回查 |
| Baseline | 06e8210 |
| Author | Codex |

## Summary

重发封存回执时保留首次审查队列

## Context And Problem

C161R03 完成且业务通过，首发保留一项非预期红框。复核答复尚未发生时没有人工决策文件，原重发流程省略了初判，待审次数变成零。已有报告、原始证据和登记未变。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/publish.py | seal | 重建复核视图并返回待审交接 |
| tests/test_feedback.py | 首发与重发 | 核对结果、队列和原件 |

## Decision And Alternatives

沿用主入口和首次报告的原件复核。不能硬编码待审数，也不能按历史 HTML 文本反推。

## Detailed Change

核实既有交付后，带 1.3 原稿且具备尝试进度的回执按原观察和已生效的人工决定重建视图。继续拒绝未同步的人工记录。缺旧版尝试信息时沿用既有路径。

## Impact Analysis

仅影响 Chrome 旧回执重发摘要和复核入口。报告、动作次数、原件归属、首发和正式 V5 不变。独立 Midscene 入口沿用原有流程。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 重发 | 受控原件先复现，再核 Chrome 反馈、写入、报告和复核 | 通过 | checks/reissue-161 |
| 真实历史 | 只读核对已封存样本 | 四份核对通过 | 原件摘要、业务结论、待审数及报告路径 |

## Safety And Privacy

不重新调用执行器，不发送业务信息，不写入原始记录。

## Risks And Follow-up

历史回查不能替代新一轮双路线验收。

Refs: #117, #161
