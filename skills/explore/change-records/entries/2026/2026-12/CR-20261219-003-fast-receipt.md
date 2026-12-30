# CR-20261219-003 - 核实快速服务别名并区分无值回执

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 模型档位回执复核，OpenAI Fast mode 文档 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a，保留工作树已有变更。传输脚本修改前 SHA-256 为 83fab4e300eb71324e2925488caef52f2e42ab19cdcec153bab44be9caf662eb |
| Author | Codex |
| Related Records | CR-20261219-002 / CR-20261218-001 |

## Summary

请求沿用 gpt-6.3-astra、high、priority。校验成功后保留实际返回的快速服务名称。缺字段或显式 null 时标记待确认。

## Context And Problem

旧版在其余校验通过时仍将 fast 和 null 归入 invalid_tier。旧回执没有保存原值，无法判断特定历史失败是否由此引起。错误响应中的已知档位也可能被误读为实际服务。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/model_destination.cjs | verifyPriority | 仅采信有效回执的已知档位，另记字段类型 |
| tests/model_priority.test.cjs | 合成回执 | 比对出站字节与接收原值，覆盖空值、未知值、对象和传输失败 |
| references/first-consent.md | Midscene 逐次模型请求 | 区分已核实、待确认、非法档位和无效响应 |

## Decision And Alternatives

[OpenAI 快速服务说明](https://developers.openai.com/api/docs/guides/fast-mode) 确认两种名称含义相同，有效响应返回 default 代表标准档位。保持原批准的出站参数，不用请求值填充实际值。显式 null 按本轮无值处理约定归入待确认。

## Detailed Change

HTTP、模型、完成标识、错误、推理强度和用量校验均通过时，priority 或 fast 可核实，缺字段或 null 仅交回原响应并保留待确认。其他类型及未知字符串拒绝，不做字符串转换或纠正。无效回执不能证明降档。

## Impact Analysis

交互与常规执行共用传输检查。不改变授权、重试、扣次和页面动作边界，历史结果不追认。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Red / Green | node --test tests/model_priority.test.cjs | 两次 8/9 后 9/9 | fast 原先触发 PRIORITY_UNVERIFIED，修复后保留 fast |
| Red / Green | 同组按名称筛选 null 及失败 HTTP | 各自出现预期失败后通过，全组 11/11 | null 回传待确认，错误响应不再写入 default |
| Forward | 以 2062 个合成 token 的快速服务回执核对一次定位请求 | 通过 | 单次出站仍为 high 和 priority，原响应交回 SDK，关联同一 request_id |
| Regression | node --test --test-concurrency=1 tests/model_priority.test.cjs tests/model_destination.test.cjs tests/model_viewport.test.cjs tests/local_enter.test.cjs | 沙箱内 24/36，允许本机回环后 36/36 | 首次失败保留，接收器未收到请求。测试与脚本均未更改 |

## Safety And Privacy

只保留固定类型标签与已知服务枚举。恶意对象、未知字符串和传输错误详情未进入测试日志。敏感值扫描和包检查结果随本次开发证据保留。

## Risks And Follow-up

仅覆盖内存与本机合成回环。未使用真实凭据、外部模型或业务页面。现场档位以新请求回执为准，未申请全局安装或宿主验收。

Refs: [index](../../../index.md) · [逐次模型请求](../../../../references/first-consent.md)
