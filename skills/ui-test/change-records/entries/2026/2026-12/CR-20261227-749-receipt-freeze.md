# CR-20261227-749 - 核实完整写入提示并冻结窗口中断前的已核读值

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 联合规格 v1.3，#140 运管增补，W07 规格与规范轴复审 |
| Baseline | 6423a8b347be66e7aeddae4b0e9c549d852a838d |
| Author | Codex |
| Related Records | CR-20261227-748 |

## Summary

核实本次写入提示的完整含义。窗口中断时保留已核实项，不等候或采纳后到的结果。

## Context And Problem

普通包含断言可在否定句中命中，不能据此确认写入。窗口和双项读取独立结束时，首项此前只在局部变量中，可能赶不上步骤保存。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_native.cjs | 双项读取与提示 | 逐项发布已核实副本，按完整文案判断。 |
| scripts/interactive_monitor.cjs、scripts/interactive.cjs | 窗口与步骤调度 | 关闭和弹框同步通知读取方停止。直接受理核对计划。 |
| scripts/durable_readback.cjs、scripts/ui_test_core/interactive_projection.py | 接续和投影 | 复核本项声明与原文。 |
| tests/interactive.test.cjs、tests/test_native_interactive.py | 回归 | 比较两端直接受理和只读接续，窗口竞态、文件重开和原件核对。 |
| references/interactive-exploration.md | 原生即时提示 | 区分断言和写入，说明窗口停点。 |

## Decision And Alternatives

不扩充否定词，不改变普通 contains。整条按计划中的成功提示及有限标点判定，保留既有 Saved 仅凭标题继续时与保存成功的兼容。对无法确认的余文保留未知。使用窗口中断信号，不等待在途请求。

## Detailed Change

逐项完成本地安全与时间检查后，在同一步替换后置项及其原件引用，保留写前检查。后项已请求但被窗口中断时单列不可读，不用迟到结果覆盖停点。查回仍需同一对象、计划和原范围。

## Impact Analysis

限声明 midscene-receipt 的原生提示和双项窗口。业务流量、断言比较器、其他路线、删除的独立查回及既有防重规则不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 直接受理、查回和回放 | pytest 定向对照 | 修前误放，修后 9 项通过 | red-direct.log、red-single.log、red-pending.log、green-receipts.log |
| 窗口关闭与弹框 | node --test，pytest 重开 | 修前 6 项丢失，修后 6 项通过，重开 5 项通过 | red-window.log、green-window.log、window-replay.log |
| 关联回归 | 串行 Node、Python 与取证样本 | 见本地回执 | node-all.log、python-all.log、images.log |
| 技能校验 | validate_create_skill.py --require-change-records | 仅作离线候选检查 | skill.log、scan.json |

## Safety And Privacy

本地合成页面事件、文案与原件。新增内容仅扫描命中文件名和计数，不保存敏感值。未访问业务、设备、模型、凭据或远端。

## Risks And Follow-up

新项目如出现尚未核实的成功文案，将保留未知。需独立复审和另行现场验收。未作实际模型及浏览器试跑。

Refs: #117 / #140，checks/140/receipt-W08/result.md。
