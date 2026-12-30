# CR-20261222-925 - 区分浏览器首次定位延迟和超时后的读值

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 #161 回归 |
| Baseline | d886c9b |
| Author | Codex |

## Summary

区分浏览器首次定位延迟和超时后的读值

## Context And Problem

合成页首次定位计数耗时 75 毫秒，读取完成接近 98 毫秒。旧反例给出的 60 毫秒不足以完成读取，误以为实值丢失。计时见 checks/late/timing-before/trace.log。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/step_observation.test.cjs | 合成页可见读值 | 分别测试归属和时限 |

## Decision And Alternatives

只调整测试样本，避免为机器速度修改产品等待或把过期数据当作读值。

## Detailed Change

实值、缺失与歧义使用 1500 毫秒测试窗口。另用受控迟到读值覆盖原 60 毫秒限制。

## Impact Analysis

保留所有原始比较与禁止旁行泄漏断言。运行时行为与业务时限不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 归属及截止 | Node 单测，串行 | 2 项通过 | checks/late/visible-fix/focused.log |

## Safety And Privacy

仅本机合成页及受控时钟，未访问业务、模型或发送页面。

## Risks And Follow-up

浏览器启动耗时因环境而异，验证不推断生产性能。

Refs: #117, #161
