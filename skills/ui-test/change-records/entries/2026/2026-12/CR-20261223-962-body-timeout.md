# CR-20261223-962 - 写入响应正文未结束时按时收尾

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | UI-TEST #117 v1.3 #162，N04、N36，C162U |
| Baseline | fcc9ebde6d968e531842f3802ad6cc616f3f4a95 |
| Author | Codex |
| Related Records | CR-20261223-161 |

## Summary

给写入后的被动正文读取设置上限，保留现场并让原有写入判定和交付流程继续收尾。

## Context And Problem

C162U 记录一次可信点击、服务器两次到达、监测一条 409，原生回读已经记录不符，直至关页才封存。没有现场堆栈。用纯内存反例确认，一条始终不结束的正文就能令 flush 等待，即使请求已有结束事件。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_monitor.cjs | observeTraffic、beginWindow.finish | 限时读取与技术缺口 |
| tests/interactive.test.cjs | 写入窗口 | 正文悬挂和迟到，确认两个读取入口及窗口关闭 |
| tests/interactive_non_dispatch.cjs | 合成事件 | 409 响应不结束 |
| tests/test_interactive_publish.py | 串行交付 | 核对三张图、结束文件、未知结果、写入次数与后续步骤 |

## Decision And Alternatives

沿用交互读值的 3 秒时限，从响应事件开始，两个收尾点共享同一次读取。只在观察者侧停止等候，不中断网页请求，不关闭页面，不补调。仅给汇总等待加超时会留下能迟到修改判定的回调。

## Detailed Change

在读取返回值交给分类器前限定时间。到期记 body_timeout，缺失回执记 missing，已有歧义保留。监测记录部分覆盖，保留原状态码、传输状态及其他缺口。已获准的独立业务查回继续沿用既有判据。

## Impact Analysis

主入口两路交互式探索共享监听器。写入额度、依赖、正式运行和历史证据均保持原样。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 最小反例 | node repro.cjs 源码目录 stalled settled finished json | 原版正文挂起超出 5.5 秒，已结束正文不受影响 | checks/162/stall/probes.jsonl |
| 窗口 | node --test-name-pattern="unfinished response" skills/ui-test/tests/interactive.test.cjs | 从超时到通过 | checks/162/stall/red-test.log、green-test.log |
| 交付 | 合成页面与主入口测试 body-timeout | 一次写入，停止依赖步骤，已封存未知结果和三张整页图 | checks/162/stall/first-serial.log |
| 复测 | node repro.cjs 源码目录 stalled settled finished json | 三组正文约 3 秒超时，迟到未改判 | checks/162/stall/green.jsonl |
| Node | node --test --test-concurrency=1 "skills/ui-test/tests/*.test.cjs" | 135 通过 | checks/162/stall/node.log |
| 联合回归 | pytest 串行写入与跨窗被动流量两组 | 15 通过 | checks/162/stall/integration.log |
| Skill 和变更记录 | validate_create_skill.py 普通与 --require-change-records | 候选校验通过 | checks/162/stall/structure.log、records.log |
| 敏感信息 | 核对变更行与本地扫描 | 仅合成样本，无敏感信息 | checks/162/stall/scan.log |

## Safety And Privacy

仅合成事件和本地回执，不落响应原文。无真实页面、网络、模型、安装或发布操作。

## Risks And Follow-up

实际服务器收到第二条请求的来源未由浏览器调用栈证实。仅确认离线能稳定复现及修复正文阻塞。原 C162U 未重试，真实入口仍待独立现场验证。

Refs: #117、#162
