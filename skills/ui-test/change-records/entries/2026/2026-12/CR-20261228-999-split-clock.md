# CR-20261228-999 - 分步查询的首发时间核验

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation |
| Source | #117 v1.4 与 #140，N07，W007 |
| Baseline | ae624e921ad6806032d0b33ce0e006cbcbf9c1df |
| Author | Codex |
| Related Records | CR-20261228-856、CR-20261228-998 |

## Summary

创建操作缺少服务器时间时，核实本机双钟依据所需的每次查询及结果归属。

## Context And Problem

首次返回后的两次查询可以在同一步内完成，也可以分为完整标题查询和指定来源查询。旧判据要求全部结果来自最后一步，导致后者无法核定时间。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/display_order.py | local_timing | 核查询声明、顺序及原记录对应关系 |
| tests/test_visible_order.py | test_creation_clock_split_queries | 用合成原生首返覆盖两步查询及反例 |

## Decision And Alternatives

先核同次回执中的只读顺序，再核查询结果。单靠任意一条命中无法排除第二次查询缺失。已有单步查询合同继续支持一步多查。

## Detailed Change

分步时，首返后的只读步骤清单、声明的查询步骤和实际结果逐项对应。每次必须查全并且唯一命中同一对象，首发、来源和字段必须一致。缺任何一项仍为未判定。服务器时间优先，当次提示和两个本机时刻的判定条件保持不变。

## Impact Analysis

仅作用于已声明本机时间替代条件的创建首返。当前两次分步查询的完整顺序受核对。既有同一步双查继续生效。未新增操作或改变写入结论。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | 原生首返，分为两个查询步骤 | 修复前误判 blocked | 140prep/clock-red.log |
| 回归 | 分步、同一步双查、原生时间与顺序对照 | 75 项通过 | 140prep/clock-green.log |
| 集成前检查 | 归入已有隔离清单覆盖的可见顺序测试，另核 Skill 记录 | 以本地候选回执为准 | 140prep/clock-final.log、140prep/validate.log |

## Safety And Privacy

合成原件不含真实身份、业务记录、网络凭据或模型输入。另查本次增量，见 140prep/scan.log。没有派发、安装和对外发布。

## Risks And Follow-up

本项仅证明本地判定逻辑。当前候选的实际现场证据和服务器时间是否可得需另行核实。
