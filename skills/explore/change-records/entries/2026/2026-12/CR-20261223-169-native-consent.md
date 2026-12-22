# CR-20261223-169 - 原生读值与断言复核当前业务视口

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | security |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance |
| Source | UI-TEST #117 v1.3 T51 #169 |
| Baseline | 56ba693 |
| Author | Codex |
| Related Records | CR-20261222-824 |

## Summary

标准 1.3 步骤、标记原生核验的交互步骤及所有原生读值和断言必须有当前页的 POC 边界。缺失时在 SDK 回调前停止，保留许可和请求日志。

## Context And Problem

#159 的原生核验需要发送当前视口。旧版仅文字范围在未提供 POC 时会跳过视口比对，导致原生模型请求也能使用该路径。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/first_consent.cjs | checkConsent | 标注本次原生要求，保留原项目许可的组合 |
| scripts/model_destination.cjs | run | 无来源时禁止启动原生模型回调 |
| references/first-consent.md | POC 模型视口 | 说明具体要求和停止处理 |
| tests/native_consent.test.cjs | 新回归 | 原生操作与核验、合并询问、项目复用和撤销 |

## Decision And Alternatives

保留主入口及独立入口共用的许可与按请求扣减，不另外复制许可或计数。仅依赖历史描述无法证明当前画面来源。

## Detailed Change

标准 1.3 步骤、标记原生核验的交互步骤及所有原生读值和断言必须有当前页的 POC 边界。缺失时在 SDK 回调前停止，保留许可和请求日志。 不在项目授权中增加可复用的画面来源断言。错误 VIEW_SCOPE 需要恢复相同业务页、核对当前站点及许可后再作决定。

## Impact Analysis

原版非原生任务保留既有行为。已核实业务画面仍逐次核对输入、目的地、撤销和额度。未改 Chrome、正式执行或 P1 决策。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原生入口 | node --test skills/explore/tests/native_consent.test.cjs。离线接收端、代理和许可验证见工单 #169 的 checks/169/continue。 | 参见本地候选结果 | red-loopback.log、red-action.log、green-cross.log |

## Safety And Privacy

仅用合成数据。站点适配器、勘验用户指令与宿主强制执行须独立验证。敏感信息增量扫描结果见工单验收记录。

## Risks And Follow-up

离线测试不能验证真实对话、网页会话、外部服务和安装状态。真实模型出口按 #140 另验。

Refs: #117, #159, #169
