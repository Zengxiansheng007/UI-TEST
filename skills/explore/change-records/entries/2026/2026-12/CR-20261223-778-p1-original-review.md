# CR-20261223-778 - Midscene 分开引用页面事实、接口和原图

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance, references-and-assets |
| Source | UI-TEST #117 #163，b58740e 双轴复审 |
| Baseline | b58740e |
| Author | Codex |

## Summary

Midscene 分开引用页面事实、接口和原图。

## Context And Problem

受理已查明仍因接口未知而丢失独立页面读值，必验整页未绑定对象和时点。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/p1_facts.cjs、references/p1-exploration.md | 原生 P1 和只读复核 | 按本轮目标核可辨整页和现场依据。按原始提示复核受理，接口未知或归属不足分列，不推定接口通过。 |
| tests/test_native_p1.py、Chrome 未派发与报告补拍测试 | 关联回归 | 覆盖两个使用方、既有证据和受控缺口。 |

## Decision And Alternatives

复用采集器的 PNG 检查、报告所有者的现场复核和发布器的未派发证明。对真实封存结构逐项查验，避免因单个布尔值、空白图或无归属响应误判。

## Detailed Change

按本轮目标核可辨整页和现场依据。按原始提示复核受理，接口未知或归属不足分列，不推定接口通过。 只读比较和评审不提供新写入权限，未查明写入仍需停止。

## Impact Analysis

Midscene 初稿比对和离线评审。非视觉事实继续按逐项原件判断，未修改正式 V5、已有报告或原始观察。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原生引用 | python -B -m pytest tests/test_native_p1.py 定向回归 | 见离线验收索引 | checks/163/final-b58740e/验收.md |
| 补拍与原件 | 报告所有者定向 pytest | 40 项通过 | checks/163/final-b58740e/green-retake.log |
| 未派发 | 真实发布器封存受控反馈，重定位后核对 | 2 项通过 | checks/163/final-b58740e/green-relocate.log |
| 敏感信息扫描 | 检查本次新增行中的凭据和密钥模式 | 未命中 | checks/163/final-b58740e/scan.log |

## Safety And Privacy

测试使用本地隔离样本和已有读取器。未使用在线模型、浏览器或外部服务，未写入业务，未在样本中记录真实凭据。扫描结论仅限本次新增行和已列模式。

## Risks And Follow-up

像素与元数据校验不能代替现场人员核对画面。离线样本不代表新的现场操作或宿主安装验收。保留已封存材料供最终整合复核。

Refs: #117, #163
