# CR-20261212-408 - 受阻保留与独立换窗

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | UI-TEST #114 T08 · REQ-001、004、005、007 · N08、N09、N11、N18 |
| Baseline | 4d84ab53b52716e63b8a136080141780926a875c |
| Author | Codex |
| Related Records | CR-20261212-102 |

## Summary

按原 Packet 顺序交接同批 Chrome 多例，保留受阻窗口，隔离依赖并为独立例重新核对窗口、登录、页面与同页绑定。

## Context And Problem

主入口拒绝多例计划。分别调用单例入口会丢失原批次的停止范围与授权次数。仅凭不同标签页不能证明受阻现场已隔离。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/workflow.py | Chrome 批次 | 逐例核对 Packet、依赖、授权与原步骤并保留唯一交接 |
| scripts/chrome_batch.cjs | 串行编排 | 共享失效和未执行原因，逐例记录、一次交付 |
| scripts/chrome_window.cjs | 新旧目标 | 复用空白顶层窗口和同页独立核验，MCP 独占业务导航与动作 |
| references/selected-workflow.md | Chrome exploration handoff | 清单字段、使用方式和停止规则 |
| tests/test_chrome_batch.py、tests/chrome_batch.test.cjs | 反例 | 逐例身份、授权拆分、重复交接、同窗标签页 |

## Decision And Alternatives

沿用选定套件的原执行器、同页核验和发布器。额外的 CDP 操作只用于空白独立窗口与窗口身份核对。批准引用在项目内保留，不因批号或尝试变化刷新。

## Detailed Change

真实页面清单可能包含标题。匹配后还需核对 MCP 页号、文档时间、URL、目标和浏览器窗口。受阻后保留旧现场，再执行已批准的独立例。未执行只保留计划和原因，不能凭恢复或交付生成新尝试。

## Impact Analysis

只扩展明确选择 Chrome 的主流程。原单例、默认路线和正式执行停点保留。每例终点仍由原证据与发布规则判定。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 主入口 | pytest tests/test_chrome_batch.py | 10 passed | 逐例顺序、身份、版本、授权、依赖和跨批次复用 |
| 原路由与批次 | pytest tests/test_chrome_batch.py tests/test_exploration_route.py | 22 passed | 含前述 10 项、单例与双路线停点 |
| 技能检查 | validate_create_skill.py --require-change-records | P0 / P1 / P2 均为 0 | 本机候选 |
| 受控能力限制 | node --test tests/chrome_batch.test.cjs | 1 passed | 同一窗口新标签页不能接续，原页保留 |
| 真实隔离验收 | 官方 Chrome MCP 与同页 Playwright | 四组主场景通过，另保留双请求反例 | WEB114-T-w4-ambiguous、WEB114-T-w4-login、WEB114-T-w5-saved、WEB114-T-w5-lost |

## Safety And Privacy

仅使用环回合成数据，网络只观察页面自然请求。保留用户原工作区，不外发、不安装。12 个改动文件的敏感内容扫描未命中。

## Risks And Follow-up

真实候选 05235e1。额外样本 WEB114-T-w4-saved 仅一次点击，服务端观察两次请求、一次有效存储，重复请求来源未确认。整例保持未知。
本地工作流不提供宿主级强制执行。主入口的原件和批准引用需保留在同一项目内。完整四例统计及跨对话复核由后续工单负责。
