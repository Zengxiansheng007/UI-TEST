# CR-20261227-750 - 按写入类型核对提示并保留窗口中断状态

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3，#140 运管增补，W08 两轴意见 |
| Baseline | 34521476d1c2f5b3bdb95841136c6328620b43c9 |
| Author | Codex |
| Related Records | CR-20261227-749 |

## Summary

区分原生核验的进度与已验证事实。成功提示须与获准的写入类型相符。

## Context And Problem

以首个完成读值为起点会丢失在途核验和已知缺帧。执行器忙时关闭异常会阻止结束索引落盘。完整匹配文案也可能属于另一项业务操作。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive_native.cjs | 原生双项 | 每项在调用前记录状态，通过局部检查才发布读值和原件。 |
| scripts/interactive.cjs | 收尾与直接受理 | 记录已中断的忙态，保护已封存写入。 |
| scripts/durable_readback.cjs | 查回 | 以核准效果排除相斥提示。 |
| scripts/ui_test_core/interactive_native.py、interactive_projection.py、interactive_publish.py | 计划与投影 | 统一效果约束，保留中断和清理风险。 |
| tests/interactive.test.cjs、native_interactive.test.cjs、native_stop.test.cjs、test_native_interactive.py | 回归 | 受控事件、延迟、主循环、重放和错误匹配。 |
| references/interactive-exploration.md | 使用边界 | 说明受理与收尾。 |

## Decision And Alternatives

不等待挂起调用。已完成结果与缺口分别记录，不把调用入口转写成任务或用量。保留普通比较器和旧读取，不用其他效果的文案或标题强行判定成功。

## Detailed Change

先保存未执行与缺帧的两项投影，在调用对应核验接口时仅改变该项状态。保存可验证前缀后再进行下一步。断开后拒绝迟到结果，忙态下先交付停止索引，原调用返回后再尝试释放。

## Impact Analysis

不改变实际网页流量、写入次数、删除的独立查回和模型权限。终态索引只记录封存时的清理情况。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 中断 | Node 窗口与主循环 | 修前丢失状态和索引，修后定向通过 | red-window.log、green-window.log、red-stop.log、green-stop.log |
| 错配提示 | JS 与 Python 同组样本 | 修前误放，修后通过 | red-plan.log、red-effects.log、green-effects.log |
| 重开 | pytest 与合成原件 | 详见本地回执 | replay.log、result.md |
| 关联回归与技能检查 | Node、pytest、validate_create_skill.py --require-change-records | 仅限离线候选 | result.md、skill.log、scan.json |

## Safety And Privacy

只用本地合成对象、模拟执行器、内存事件和隔离目录。新增行扫描结果见 scan.json。本次未调用真实服务。

## Risks And Follow-up

实际 SDK 调用可能持续挂起，清理完成仍待独立确认。技术回归不代表现场通过。未做安装、真实业务或外部模型验收。

Refs: #117 / #140，checks/140/receipt-W09/result.md。
