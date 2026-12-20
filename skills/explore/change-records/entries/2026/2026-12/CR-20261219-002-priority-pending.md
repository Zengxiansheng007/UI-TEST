# CR-20261219-002 - 实际档位待确认

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117、#140 本轮用户对模型回执的决定 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a，保留原工作树变更。传输脚本修改前 SHA-256 为 0cb8735f22f9c615386809c66dbf832d0977673eecce6e2def7096ca4b29df28 |
| Author | Codex |
| Related Records | CR-20261218-001 |

## Summary

缺少实际服务档位时，其他校验通过才交回原响应。保留请求的优先服务和待确认状态。

## Context And Problem

旧逻辑把缺失与非法字段均归入 unverified，再按 priority_verified 拒绝。历史回执只可证明未核实，不能反推字段是否存在。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/model_destination.cjs | verifyPriority、send | 记录实际验证状态，分开判断是否继续 |
| tests/model_priority.test.cjs | 合成响应 | 核对单次请求、拒绝、用量与回执 |
| references/first-consent.md | Midscene 逐次模型请求 | 说明状态及待确认时的交付用语 |

## Decision And Alternatives

保持 gpt-6.3-astra、high、priority 的请求条件，不降级、不补发。不能用请求的档位填充缺失的实际档位。

## Detailed Change

在原始回执上判断 service_tier 是否缺失。校验 HTTP 状态、完成标记、错误与未完成信息、模型、回传的推理强度及用量。仅 verified 和 pending_confirmation 返回原响应。其余情况保留停止事件。

## Impact Analysis

interactive.cjs 和 page_actions.cjs 共用传输实现。主入口与独立调用沿用原授权、扣次、同页验证和可见范围。原未选优先模式的路径不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Red | node --test tests/model_priority.test.cjs | 连续两次 5/6 | 唯一失败为缺字段时抛出 PRIORITY_UNVERIFIED |
| Green | 同上 | 6/6 | 缺字段返回原响应，priority_verified 仍为 false |
| Red / Green | 同上，补充错误回执 | 7/8 后 8/8 | completed 与错误信息并存时停止，明确降档和非法档位分开记录 |
| Forward | 已请求优先服务，回执省略档位，核对原响应、请求次数与实际服务状态 | 通过 | 内存客户端仅发一次，记录 pending_confirmation |
| Regression | node --test --test-concurrency=1 tests/model_priority.test.cjs tests/model_destination.test.cjs tests/model_viewport.test.cjs tests/local_enter.test.cjs | 33/33 | 串行执行，本机合成及回环数据 |
| Package | validate_create_skill.py . --require-change-records | validated-candidate | P0、P1、P2 均为 0，git diff --check 通过 |

## Safety And Privacy

保留既有脱敏策略，新增状态为固定枚举。测试断言未知值和错误详情不进入日志。9 个变更文件的密钥、认证值、私钥标记和内网地址规则扫描无命中。

## Risks And Follow-up

未使用真实模型、凭据或业务页面。实际服务档位、现场定位与业务验收待对应运行验证，未申请安装或主机晋级。

Refs: [index](../../../index.md) · [逐次模型请求](../../../../references/first-consent.md)
