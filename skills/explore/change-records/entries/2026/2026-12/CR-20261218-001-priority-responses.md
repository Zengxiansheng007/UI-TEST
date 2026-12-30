# CR-20261218-001 - High reasoning and priority Responses

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | User-approved model change for the current exploration, issue 117 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a, clean explore package |
| Author | Codex |
| Related Records | CR-20261215-719 |

## Summary

逐步核对高推理和优先服务授权，按请求记录实际参数、模型、服务级别和用量。

## Context And Problem

Midscene 1.17.7 的 GPT-6 定位请求默认使用低推理。原受控出口保留了默认请求体，服务级别未写入请求或回执，无法证明本轮执行条件。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/first_consent.cjs | requirements | 显式设置时同时收集两项授权 |
| scripts/project_consent.cjs | record | 与模型选择一起处理暂准和拒绝 |
| scripts/model_destination.cjs | send | 核实授权、构造最终字节、验证实际响应 |
| references/first-consent.md | Midscene 逐次模型请求 | 列出调用和回执字段 |
| tests/model_priority.test.cjs | model transport | 增加本地成功、拒绝、降级和兼容用例 |

## Decision And Alternatives

保留原 SDK、视口图文严格比对、项目撤销与计数逻辑。用既有模型传输层在验证之后覆写获准的两个参数。无环境变量覆盖或全局代理修改。

## Detailed Change

高推理配置同时来自步骤许可与本次服务。仅在 gpt-6.3-astra、GPT-6 Responses、无备用路线时启用。以最终请求字节计算摘要。响应模型仅允许原名或同一名称的日期快照。校验已完成状态、实际 priority 和用量。失败时在交回 SDK 之前停止，保留请求和非秘密回执。

## Impact Analysis

独立与主入口共用同一连接逻辑。原先没有指定高推理和优先级的调用保留默认行为。页面的定位、写入和独立回读没有变化。主机仍负责验证项目、身份、密钥和实际模型出口。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| Red | node --test tests/model_priority.test.cjs | 复现 | 请求为 low 且缺少 service_tier，后续用例复现未核实回执仍返回 |
| Green | node --test --test-concurrency=1 tests/model_priority.test.cjs tests/model_destination.test.cjs tests/model_viewport.test.cjs tests/local_enter.test.cjs | 30/30 | 本地合成请求、测试回执和原有回环样本 |
| Forward | 本轮独立服务配置与错误路由检查 | 2/2 | 仅本地配置，未触发实际凭据读取 |
| Installed builders | sdk-viewport.test.cjs | 1/1 | 本机 Midscene 1.17.7 定位模板与 GPT-6 参数生成器、合成视口、内存接收端。单条成功，篡改指令在传输前被拒 |
| Project | pytest ../ui-test/tests/test_first_consent.py -k "project or model" | 6/6 | 首次 4 通过，2 条跨入口用例缺 ui_test_core 导入。进程内设置 PYTHONPATH 为 ui-test/scripts 后单独补跑 test_project_consent_cross，两条通过 |
| Package | validate_create_skill.py . --require-change-records | validated-candidate | P0、P1、P2 均为 0，git diff --check 通过 |

## Safety And Privacy

认证头、提供商原始响应和未验证模型字符串均不进入新增日志。只保留已知级别、通过校验的模型名、安全整数用量和验证结论。本次技能变更文件扫描未发现密钥特征、私钥头、认证值或内部业务地址。

## Risks And Follow-up

没有调用外部模型或业务页面。现场模型可用性、实际回传级别、计费与定位效果留待获准的当前运行验证。仅作候选，不授予安装或主机级权限。

Refs: [index](../../../index.md) · [逐次模型请求](../../../../references/first-consent.md)
