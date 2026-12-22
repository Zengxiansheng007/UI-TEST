# CR-20261222-911 - 按原请求保留原生写入的迟到响应和观察归属

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 / #161 审查，minimal-change |
| Baseline | f03204153a0c360326bd1f4bf07ebd6ec7581c3a |
| Author | Codex |

## Summary

按原请求保留原生写入的迟到响应和观察归属

## Context And Problem

原生写入没有登记超时请求，后一步无法关联迟到拒绝。批次派发标记早于异步登录检查，校验期间的同对象响应可能被误计。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/chrome_page.cjs、scripts/chrome_step.cjs、tests/technical.test.cjs、tests/test_native_effects.py、tests/test_attribution.py | 探索交付 | 按原请求保留原生写入的迟到响应和观察归属 |

## Decision And Alternatives

复用活请求映射和发布校验，禁止仅凭对象名或时间关联。保留原时限结论，不增加页面操作。

## Detailed Change

独立调用在检查后标记，批次由已核准的宿主调用入口标记。原生观察携带实际框架、步骤及适用的动作凭据，把已核实文档和框架保存在写入及迟到观察步骤的回读中，沿用原发布核验。旧样本分别设置运行目录，隔离防重复记录。

## Impact Analysis

只变更 Chrome 被动观察和相应离线测试。保持原始写入预留、请求匹配和复核规则。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 兼容性 | node --test --test-concurrency=1 与 pytest 离线定向回归，分别 33 项、34 项通过（checks/late/node.log 和 isolated.log） | 通过 | 仅离线合成样本，故障复现见 checks/late/red-native.log、red-batch.log。旧样本共用预留目录的失败见 pytest.log |

## Safety And Privacy

仅使用受控程序路径。无新增模型、页面、安装或发布权限。增量敏感字段扫描见 checks/late/scan.log。

## Risks And Follow-up

本次授权仅限离线测试，未运行真实浏览器、网络或外部模型。窗口之间或原用例结束后的响应不在观察范围内。

Refs: #117, #161
