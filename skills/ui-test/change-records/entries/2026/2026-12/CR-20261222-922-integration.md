# CR-20261222-922 - 原生写入的响应时限从首次实际派发开始

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 / #161 截止时钟增量审查，minimal-change |
| Baseline | 1653bb9391262d329283ae8415157f214330d945 |
| Author | Codex |

## Summary

原生写入的响应时限从首次实际派发开始

## Context And Problem

核准延迟 140 毫秒时，原生写入的 100 毫秒响应观察在实际派发前已结束。派发后立即收到的正确回执被误判为证据不足，见 checks/late/deadline-red.log。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/observer/technical.cjs、scripts/observer/step_observation.cjs、tests/native_deadline.test.cjs | 探索交付 | 原生写入的响应时限从首次实际派发开始 |

## Decision And Alternatives

复用既有观察器，只为原生写入设置首次派发起算选项。时限长度不变，核准等待不占用响应观察时长。

## Detailed Change

原生写入在核准前挂接被动监听，派发前不认领请求。首次派发时同步设置请求计时原点及截止定时器，重复标记不续期。未派发时直接结束监听。旧路径仍沿用原有 UI 核验时钟。

## Impact Analysis

不改变非原生路径时限、响应归属、被动限制及原用例截止后的处理。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test --test-concurrency=1，离线 26 项通过，见 checks/late/deadline-offline.log | 通过 | 延迟核准、截止后重复标记、未派发退出、关联回归 |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。增量敏感信息扫描见 checks/late/deadline-scan.log。

## Risks And Follow-up

误选旧脚本 step_observation.test.cjs，额外启动本机无头 Edge 和回环合成页，合并组 28 项通过、1 项失败。失败项只核验可见文本，时限 60 毫秒，未取得 B，见 checks/late/deadline-node.log。未重跑浏览器，不作真实业务验收。

Refs: #117, #161
