# CR-20261219-005 - 优先档位定位请求无响应时按原许可重试一次

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | #117 v1.1，N26、N32、N36 |
| Baseline | model_destination.cjs SHA-256 b137a675b1f8aecc29cea384a8022f7a3c05e214a0593821928956337b40096f |
| Author | Codex |
| Related Records | CR-20261219-002、CR-20261219-003 |

## Summary

优先档位首个模型请求在收到任何 HTTP 响应前发生传输异常时，按原授权在同一动作内重试一次。每次传输单独登记、核验和计费计数。

## Context And Problem

定位阶段未收到 HTTP 响应时，账本保留了 unknown 和 invalid_response，随后档位检查立即抛出 PRIORITY_UNVERIFIED，未进入已批准的传输恢复分支。相同内存输入分别带余量和不限次数时均复现。使用普通模型配置则完成两次传输。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/model_destination.cjs | send | 区分无响应传输失败和收到响应后的失败，在原有请求循环内重试 |
| tests/model_priority.test.cjs | sample、内存传输断言 | 覆盖两个请求的关联、上限、页面复核、动作边界和档位对照 |

## Decision And Alternatives

复用原有 choices、页面核对、授权和预算扣次。SDK 级自动重试看不到逐次扣减和授权变化，重新调用业务动作可能重复提交，故均不采用。

## Detailed Change

仅首个请求抛出传输异常且无 HTTP 响应时，检查原路由重试许可、已有模型结果、页面动作及中止状态。符合条件才再次进入请求循环。第二次请求沿用同一输入并重新核实视口、服务去向、许可和剩余额度。原动作编号不变，两次请求各有独立编号。原失败回执保持原状。成功结果缺档位仍待确认，显式降档、非法档位、重定向、拒绝、错误模型及用量不符均停止。

## Impact Analysis

仅变更高推理优先档位请求的无响应路径。既有普通路由和项目授权规则不变。没有重新调用 SDK 操作、业务写入、历史接续或补写现场结果。未知业务写入仍须单独只读核对。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Red | node --test --test-name-pattern=no-response tests/model_priority.test.cjs | 0/1 | model-retry/red.txt，原版报 E_MIDSCENE_MODEL_PRIORITY_UNVERIFIED |
| Contrast | 同请求内存桩对照有上限、无上限与普通配置 | 定位到档位处理 | model-retry/diagnosis.txt |
| Green | node --test tests/model_priority.test.cjs | 15/15 | model-retry/green.txt |
| Package | validate_create_skill.py --require-change-records | 见校验记录 | model-retry/package-records.txt |

## Safety And Privacy

仅使用内存响应桩和本地临时文件。测试不发起任何真实网络或模型请求，不读取认证秘密，不存储现场业务数据。传输异常正文和不可信档位名称不会写入模型账本。

## Risks And Follow-up

本地检查覆盖传输分支和授权边界。真实网络、模型提供方及业务执行结果留给另行授权的测试。本次不改动已冻结的运行包、原件或全局安装。

Refs: [index](../../../index.md) · [逐次模型请求](../../../../references/first-consent.md)
