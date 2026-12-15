# CR-20261214-524 - 在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | changed |
| Scope | core-skill-md / references-and-assets / scripts-and-validation / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T24 |
| Baseline | 70de0e019e47cb1bfe9b50754a0b1f96c9af545a |
| Author | Codex |
| Related Records | 同批各包 CR-20261214-524 |

## Summary

在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作

## Context And Problem

原关联流程仅适用于固定可见字段与已声明的动作组合，无法表达通用的多动作选择与业务行切换。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/p0-runtime.md、scripts/chrome_step.cjs、scripts/interactive.cjs、tests/interactive_actor.test.cjs | T24 | 在原业务步骤内按当前页面和业务目标执行 Chrome 交互动作 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

保留原批次与单步入口，新增所选套件的交互执行器。逐动作验证同页身份、当前快照和业务行，等待授权并重新核验后才可调用官方工具。回传脱敏引用，结果未知时停止。

## Impact Analysis

原关联流程仅适用于固定可见字段与已声明的动作组合，无法表达通用的多动作选择与业务行切换。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | 本地合成测试 interactive_actor.test.cjs 及原入口定向回归，详见 T24 实现目录。 |
| 结构与记录 | validate_create_skill.py skills/explore-chrome --require-change-records | 见分票验收 | T24 结构验证日志 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T24 验证记录。

## Risks And Follow-up

此执行器依赖主工作流核准范围、监测、写入预留、独立回读和登记。受控替身不计入真实业务验收。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T24

## T24 补充 · 在已聚焦正文中追加第二行

补充基线为 89509a9fd5eb6e2761402cd4fbce0016b1e9428b。原执行器只能填值或按键，无法在一次 Enter 后单独追加文本。已核本地 chrome-devtools-mcp 1.15.0 的 tools/input.js 与 config/cli-options.js。type_text 以 pageId、text 向聚焦元素输入，不传 uid 或 submitKey。

- scripts/interactive.cjs 复用原选择和授权流程，两次快照中只允许唯一聚焦的同一业务目标。追加动作仅接受非凭据的受控输入引用，拒绝原始值、额外按键、写入、秘密输入和内嵌换行。宿主须保留脱敏引用，不能记录回显的正文。
- tests/interactive_actor.test.cjs 用隔离替身核对 fill → press_key(Enter) → type_text 的三次实际工具调用参数、焦点丢失、歧义、业务目标切换和回执未知。32 项执行器断言通过。另跑交互选择、原步骤与关联恢复定向回归。证据见本地 T24 实现目录的追加文本记录。
- 尚未在客户页面执行。本次没有修改主工作流的数据契约、全局安装或真实写入次数。

### 1.16.0 快照中的纯文字叶节点

补充基线 588d83bd001a899cd2cd7b090fe58796ce15356b。官方 SnapshotFormatter 在 StaticText 省去角色，旧解析器遇到带 UID 的纯引号文案返回空。scripts/snapshot_node.cjs 单独解析完整行，按原 UID、缩进和文案保留 text 身份，不赋予按钮或输入框角色。scripts/interactive.cjs 仅接受对这类目标的点击与悬停，核对父级、原文和作用域内唯一性，保留授权前后的两次检查。

tests/interactive_actor.test.cjs 用通用合成文案验证父控件与文案的不同 UID、转义、重名、禁用、换区及文字变化。修复前 3 项失败，修复后定向结果见本地 T24 无角色文案记录。合成回归不证明真实业务动作成功。
