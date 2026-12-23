# CR-20261223-964 - 单条辅助流量与公告删除只读核验

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | UI-TEST #117 v1.3 第 5 节、删除成功判据、#162 AC1 和 AC4 |
| Baseline | 205a93f8cd937e6b302afb8c017210832a9a7750 |
| Author | Codex |
| Related Records | CR-20261223-462、CR-20261223-962 |

## Summary

将原生删除业务结论与单条未归属候选及传输超时分开，保持本次动作、对象、提示、对照和独立重查要求。

## Context And Problem

监听器将未归属候选排除在写入匹配列表之外。完整观察窗封存及离线复核却要求该候选已完成且为 2xx。已匹配删除但传输超时时，原有跨窗保护连已声明的独立查询也一并拦截。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/durable_readback.cjs | begin、anchor、permitsPending | 核对唯一请求、所属时段和原定查询 |
| scripts/interactive.cjs | permit | 写入仍走原检查，仅只读动作可核对查询例外 |
| scripts/interactive_monitor.cjs | observeTraffic | 只记明确超时标志和迟到分类，保留拒绝及冲突 |
| scripts/ui_test_core/interactive_projection.py | deletion_evidence、late_responses | 复算受理依据、请求身份和查询范围 |
| tests/readback_guard.test.cjs、tests/test_readback_replay.py | 两条路线 | 超时、未归属、错误状态、重复、拒绝、旧提示及错对象 |
| references/interactive-exploration.md | 删除 | 网络事实和查回边界 |

## Decision And Alternatives

维持原生路线和既有对象保护。未归属候选单独返回 503 不证明拒绝。已匹配的请求缺少判定时，待定或浏览器明确报超时且未见非 2xx 才新增只读处理。普通传输错误不推定为超时。

## Detailed Change

只核对本次确认起至封窗的单条候选。跨步依据原步骤号和原请求序号核对同对象、同路线、下一条计划内只读查询。出现明确拒绝、冲突或匹配非 2xx 时保留未知及原始材料。未决写入不能授权另一写入。业务通过不改变原始派发记录。

## Impact Analysis

涉及 Midscene、Chrome 原生删除及发布复算。保留既有创建、修改和非原生判据。无新增模型或网络请求。迟到分类和明确超时为可选材料，不推断旧记录缺失的原因。

## Validation Evidence

本地证据目录为 checks/accept-9c/net162。原件复算和内存变体单列。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 失败复现 | Node 与 pytest 分别复现两路 | 未归属 8 加 8，已匹配待定 9 加 8，明确超时 2 加 2，跨窗异常 1 加 2 | red-*.log |
| 运行时 | node --test --test-concurrency=1，readback_guard、interactive、write_reconciliation | 206 通过 | final-node.log |
| 发布 | pytest test_readback_replay.py | 208 通过 | final-python.log |
| 跨窗及串行 | pytest test_interactive_publish.py 定向检查 | 默认临时路径过长，另用隔离短路径复测，含入口诊断共 35 通过 | reg-publish.log、diag.log、publish-short.log |
| 封存原件 | recheck.py，原件只读 reconcile | 新提示 +23、+16 毫秒均确认删除且受理未知，旧提示 -150581、-3583 毫秒均未判定 | replay-originals.log |
| 内存对照 | controlled-next.py，两个原件的内存副本 | 分别核对未归属待定、未归属 503、匹配待定、匹配 409，共 8 项 | replay-controlled.log |
| 候选校验 | validate_create_skill.py 普通及 --require-change-records，变更行敏感模式扫描 | 两项候选校验通过，扫描 0 命中 | structure.log、records.log、scan.log |

## Safety And Privacy

全程使用本地样本和既有隔离页封存记录。无浏览器、模型、业务写入、网络、凭据或全局安装。只记录超时布尔值，不保存出错载荷。

## Risks And Follow-up

原四份均为已匹配、2xx、缺受理，新增网络分支由受控样本验证。未在真实业务现场制造网络故障。宿主接纳与安装、全票现场验收由对应流程另行核对。

Refs: #117、#162
