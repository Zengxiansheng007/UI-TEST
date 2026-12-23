# CR-20261224-281 - 原生核验保留首次列表与独立顺序判定

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / downstream-and-handoff |
| Source | UI-TEST #140、#117 v1.3 首次返回及原生断言要求 |
| Baseline | 909f9d374c5789bca34197d89f08ac123df7d7dc |
| Author | Codex |
| Related Records | CR-20261223-964 |

## Summary

v1.3 原生断言路径先返回，旧列表对照仅在辅助读取路径上取值，并且依赖旧式页面结果。现在仅在已声明列表对照的只读步骤用 readOrder(step_id) 取得同轮首次列表快照。保留权限复查和 POC 内容检查。仍由当次原生执行者核对首行，辅助数据不得替代该结果。没有辅助数据时保留待核。

## Context And Problem

旧执行路径从辅助定位器取得标题及排序。原生路径的结果不含辅助页面判定，首次列表因此无法登记。

## Decision And Alternatives

以独立回调提供纯列表数据。借用辅助标题或伪造原生来源会使结果失真。未提供对照时仅保留未核实项。

## Detailed Change

先核对只读步骤和标题约束，复制并清理原始观察，再独立读取原生结果。投影时核验角色、标题标识及实际读值。后续查询不能反向覆盖首次返回。

## Sections Changed

- scripts/interactive.cjs、scripts/interactive_native.cjs 传递独立的列表观察入口，普通步骤不调用。
- scripts/ui_test_core/display_order.py 按实际执行者、结果标识和首行实值复核，再按已有规则比较顺序、时间、筛选和分页。继续兼容原文本检查。
- tests/native_order.test.cjs、tests/test_native_order.py 覆盖未提供、冲突、撤权、顺序变化和新旧投影。

## Impact Analysis

适用于在 POC 中声明列表顺序的原生只读步骤。原登录、写入、额度和普通步骤保持不变。下游消费原生实值及独立的列表对照。

## Validation Evidence

| Check | Result |
|---|---|
| Node 原生读取和顺序测试 | 6 通过，保留修改前失败 |
| Python 顺序投影 | 两路新增用例及旧版边界、时钟用例共 4 项通过 |
| 变更范围扫描 | 仅通用实现和测试，未写入项目身份、凭据或测试数据 |

## Safety And Privacy

原始对照经现有 POC 清理校验，缺失结果不能补为成功。业务样本和用户资料均保留在仓库外。

## Risks And Follow-up

当前记录限本地技术校验。业务页面、手机、真实模型出口和票级验收另行核对。新增适配器应从实际首次返回提供不可变业务原值。
