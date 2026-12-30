# CR-20261228-998 - 封存创建接续与只读结果页面

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.4，#171、#140 |
| Baseline | f506dd48c46eb8c5469c106e12a5a9077bc821f2 |
| Author | Codex |
| Related Records | CR-20261228-830、CR-20261228-855 |

## Summary

封存的 Chrome 创建只能接续旧计划余项。新段可以补齐查询触发声明，两路按原计划核实可选结果页。

## Context And Problem

旧计划无查询触发清单，原样接续时被新规则拒绝。增加触发清单又会破坏原计划匹配。需要全量核验时，最后一次查询之后还有原定可选翻页与查看详情。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/chrome_continuation.py | compare_plan | 从封存动作独立推导可添加字段 |
| scripts/ui_test_core/interactive_native.py、interactive_projection.py | 计划和登记 | 核明示字段、顺序与重新执行边界 |
| scripts/interactive.cjs | 实际派发检查 | 逐动作核对宿主与原稿，不允许旧查询回执驱动结果页 |
| tests/test_chrome_continuation.py、tests/native_stop.test.cjs | 回归 | 正例与篡改对照 |
| references/interactive-exploration.md | 续段 | 说明输入、归属和停点 |

## Decision And Alternatives

不重写旧申请，不跳过新查询声明，也不将翻页算作再次按条件查询。没有明示尾随项时仍以末次触发为最后动作。

## Detailed Change

旧版 Chrome 创建凭据只能恢复原对象。严格匹配原计划与 Packet 后核对查询补充字段。原有声明不可变。需要查全结果时，在原稿中列明最后一组可选非写动作，继续查宿主动作与非触发证据。

## Impact Analysis

保留原版本、候选与效果归属。旧创建不增加本次独立操作数。普通查询、其他接续及正式执行不变。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 旧创建 | test_chrome_continuation.py | 复现旧计划拒绝并验证修复 | 本机 171prep/red-04.log、first-bind.log |
| 双路线 | native_stop.test.cjs、test_native_interactive.py | 定向结果以运行记录为准 | 171prep/Node.log、Python.log |
| 宿主 | 只读回放、负例与候选校验 | 封存验证通过，实跑另验 | 171prep/first-tail.log、validate.log |

## Safety And Privacy

提交限通用契约与合成数据，真实原件仅在项目本机。增量隐私扫描见 171prep/scan.log。没有安装、发布或新增业务许可。

## Risks And Follow-up

现场仍须核对当前对象、可见控件、自然反馈和剩余许可。宿主需按原件证明每个非触发动作，未经核准的查询停止。
