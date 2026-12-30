# CR-20261229-231 - 按执行与判定版本核对跨段证据和公告身份

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff, safety-and-governance |
| Source | #117 v1.4，#196、#197、#199 的集成复审 |
| Baseline | 9237bc18e996b614b1a004b5f528399610f96511 |
| Author | Codex |
| Related Records | CR-20261228-859 |

## Summary

按执行与判定版本核对跨段证据和公告身份。

## Context And Problem

接续任务原先没有把决定步骤覆盖的报告代码计入版本。同名同时间的原行即使带有可靠编号也无法比较编辑后的行序。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/task_progress.py | candidate | 纳入本套件的报告判定脚本及依赖 |
| scripts/interactive.cjs | verifyCandidate | 派发时按同一套件布局复核脚本内容 |
| scripts/ui_test_core/interactive_projection.py | project_order 调用 | 传递当次已有的编辑读回依据 |
| scripts/ui_test_core/display_order.py | visible_positions | 使用编辑编号核实基准位置与置顶行 |
| references/interactive-exploration.md | 首返与版本 | 补充同名同时间处理和跨版边界 |
| tests/test_task_progress.py、tests/test_visible_order.py | 双路线回归 | 仅改变判定代码、同名同时间、错序、错号和缺证 |

## Decision And Alternatives

沿用现有脚本字节清单及双端复核。报告模块包含步骤评估和证据要求，按安装套件的实际位置解析。旧版本保留自己的身份。编辑编号优先来自该写入已绑定的只读核验。只在可唯一关联的情况下按编号判断显示位置。

## Detailed Change

两端对同一组脚本计算版本。已有登记、写入占用及原有判定均保留。若基准里有多个同题同时间的对象，核已知编号。确实缺标识时保留未判定。仅对可见顺序使用前后页稳定编号，不向写入入口传入定位目标。

## Impact Analysis

两条路线的串行探索都要核对报告判定代码。新旧版本不相同的段不能合并为独立完成。行序使用当次首返信息，不新增页面查询、操作或模型调用。

## Validation Evidence

隔离检查位置为本轮 checks/Tstamp。真实运管回执按其实际候选单列。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 版本复现 | pytest test_task_progress.py -k report_judgment | 两路均复现 | red.txt |
| 版本修复 | pytest test_task_progress.py | 7 项通过，含真实 Node 判定函数 | green.txt |
| 行序复现 | pytest test_visible_order.py -k edit_same_title_time | 两路均复现 | order-red.txt |
| 行序复验 | pytest test_visible_order.py test_native_order.py | 42 项通过 | order-green.txt |
| 变更校验 | validate_create_skill.py | 候选常规与记录校验，结果见本轮记录 | skill.txt、records.txt |

## Safety And Privacy

只读本机合成用例和脚本原件。保留授权和写入防重。增量敏感内容扫描另见 scan.txt。

## Risks And Follow-up

尚不能从没有可靠标识的同名记录推断具体编辑对象。新旧指纹不互换，历史原证保留在原候选。原有包未声明宿主提升用的 gate-contract.json，严格宿主检查未通过。普通检查和变更记录检查通过。未修改全局安装。

Refs: #117, #196, #197, #199
