# CR-20261223-969 - 保全删除查回期间的迟到反证与断线派发

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 v1.3 第 5 节、删除成功判据、#162 AC1、AC3、AC4、N36 |
| Baseline | 23f71f102681d5373b15c9105cfbd11729bf2b6b |
| Author | Codex |
| Related Records | CR-20261223-964 |

## Summary

按原始请求核对步骤签收前后出现的删除反证。仅凭计划中的真实只读派发可报告断线，不能证明查回成功。

## Context And Problem

窗口封存后仍在等待查回凭据和进度回调。此时到达的响应既可能未进入末步，也可能只在下一步移动异常而不更新原删除。原生核实断线后，查询缺少原生读值，旧逻辑无法识别已核对的派发原件。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | flush、snapshot、checkpoint | 收齐已到达的响应分类，收尾停监听后完成剩余正文分类 |
| scripts/interactive.cjs | 运行收尾 | 在进度回调后、推进查回前核对收尾，原签收不动 |
| scripts/ui_test_core/interactive_projection.py | pending_delete_lookup、late_responses、attribute_late | 复核派发、归属、冲突和有效业务结论 |
| scripts/ui_test_core/interactive_publish.py | reconcile | 校验运行末尾的响应和停止原因 |
| tests/readback_guard.test.cjs、tests/test_readback_replay.py | 两路原生查回 | 异步等待、断线、错配、明确冲突及对照 |
| references/interactive-exploration.md | 原生删除 | 明确判定和来源 |

## Decision And Alternatives

运行结束记录只保存已签收步骤之后尚未归档的自然事件。发布时用此前的在途请求表、观察时段及原查回顺序复核。不修改原查回、写入账本和已签收步骤。未归属事件和单纯超时不能撤销业务成功。

## Detailed Change

在同一监听器内等待已收到的正文。保留预定首查之前的空回执，按下一步实际对象和授权核实。原生查回期间对拒绝、冲突和已归属的非 2xx 停止依赖，原成功改判未知。验证断线沿用已核实的真实派发、路线、业务对象和只读计划，要求无结果、无查回结论、存在停点。不能据此重新写入。

## Impact Analysis

两路原生删除都输出可追溯的判定和技术事实。写入状态未知时原查回仍可供人工复核。没有后续动作获得新的许可，旧运行不补造终止事件。

## Validation Evidence

本地原件位于 checks/accept-9c/late162。模拟场景为本地单元测试及既有隔离页记录的内存变体。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 红灯 | Node 和 Python 受控样本、封存记录内存副本 | 已复现 | red-*.log、controlled-red.log |
| 监听 | node --test --test-concurrency=1，四份测试文件 | 224 通过，首查前四种时序均符合预期 | final-node.log、within-green.log |
| 复算 | pytest test_readback_replay.py | 254 通过 | final-python.log |
| 串行与发布 | pytest test_interactive_publish.py 定向 | 29 通过，Windows 子进程创建失败的 1 项单独复测通过 | reg-publish.log、recheck-forged.log |
| 两路整批复算 | 内存变体 controlled.py | 22 项符合预期，保留错误回执和错对象的拒绝结果 | controlled-green.log |
| 候选校验 | validate_create_skill.py 普通及 --require-change-records，增量扫描 | 两项通过，扫描 0 命中 | structure.log、records.log、scan.log |

## Safety And Privacy

仅检查被动监听产生的有限分类。没有原始响应正文输出，未运行真实业务、访问外部模型、更新安装或发布。

## Risks And Follow-up

没有对真实现场制造断线或冲突。当前为本地候选，独立复核与宿主验收另行办理。

Refs: #117、#162
