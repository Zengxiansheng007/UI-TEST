# CR-20261220-140 - 单次模型出口复核

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | changed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 v1.2 N32 及 #140 第三项 |
| Baseline | model_destination.cjs 62e4f1e5b3297a8e2ca845dd7150655fa6043bf8e25a4409f3b74683a5a83b42，model_viewport.cjs 3cab44b3b13f9ff52ae509d89b477475a00de45aa632ac2c89e52cf6a6873b5e |
| Author | Codex |
| Related Records | CR-20261219-005 / CR-20261218-001 |

## Summary

在模型请求的最终发送处比对已获准的定位消息，按请求号只读抽查一次。

## Context And Problem

原有图文证据在调整推理与服务档位前校验，回执未记录响应地址能否对应本次接收方。抽查实际请求不应要求持有原始报文。

## Sections Changed

- scripts/model_destination.cjs 复用发送选项并记录响应地址是否吻合。
- scripts/model_viewport.cjs 核对实际发送字节和认证隔离，提供复核入口。
- tests/model_egress.test.cjs 及统一隔离清单覆盖正反例。
- references/first-consent.md 说明复核输入与证据边界。

## Decision And Alternatives

使用现有绑定、计次和回执，保持旧日志可读，避免另设网络代理、拦截页面流量或留存原始请求。

## Detailed Change

发送前确认路由、当前 SDK 视口、完整定位语句、受检系统指令和唯一允许的档位调整。隔离地址、报文和认证方式按请求记录，回执 URL 无法核及时保留未知。已明确错配时停止使用该响应。抽查时只读核验同一许可、运行、步骤、动作、请求、图文、路由和档位状态。

## Impact Analysis

不改变正常请求数量、页面动作及本地原件格式。既有无出口证据的记录不能追认为已完成抽查。仅支持抽查主路优先档定位，其他请求沿原有逐次记录复核。

## Validation Evidence

- node --test tests/model_egress.test.cjs 通过四项，包含本机回环、输入越界、原件错配和内存中的合成 HTTPS 认证头。
- 模型路由、档位、重试、额度、视口和隔离清单按同版测试复核。隔离副本首次缺少兄弟套件，按同版源码补齐后定向重验。
- 复核提示为“核对这一条已准请求的发送地址、图文和回执。若原件被替换，不再发起请求。”受控原件与回执一致时返回摘要，替换后拒绝，接收器仍仅收到一次。

## Safety And Privacy

新增样本只含合成数据，合成模拟与实际业务分开。无真实凭据、业务地址或原始模型请求写入。对授权业务图文的复核仍由获准的本地审阅者完成。

## Risks And Follow-up

尚未由真实模型与真实宿主验收。客户端证据不覆盖接收方内部转发、保留或处理情况。无全局安装、宿主批准或发布权限变化。

Refs: [index](../../../index.md) · [逐次模型请求](../../../../references/first-consent.md)
