# CR-20261219-721 - 采集和投影时拦截认证字段

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | security |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | N34 独立审查 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 及 CR-20261219-720 候选 |
| Author | Codex |
| Related Records | CR-20261219-720 |

## Summary

Chrome 和 Midscene 交互流程在采集和投影时使用与报告相同的认证字段识别规则。

## Context And Problem

宿主凭据检查始终返回通过的合成样本中，恢复码等被记录并进入展示。账号、令牌、API Key 能进入原始记录和投影。原始动作和展示端使用的字段识别规则不完整且不同。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | recordBusinessData | 采集前跳过受控字段和引用 |
| scripts/ui_test_core/interactive_projection.py | business_data | 拒绝包含受控业务数据标签的回执 |
| references/interactive-exploration.md | 数据边界 | 说明原始记录和重读行为 |
| tests/interactive_business_data.test.cjs, tests/test_interactive_business_data.py | 合成回归 | 检查认证标签、标识及普通业务值 |

## Decision And Alternatives

沿用既有检查位置，匹配字段名和动作标识，保留宿主本地凭据核验。避免通过扫描普通业务值替代来源核对。

## Detailed Change

覆盖中文和英文的账号、登录名、密码、验证码、恢复码、备份码、令牌、密钥、会话和认证标签。继续保留已核实的业务显示名称、星号、换行和正文。

## Impact Analysis

未保存凭据，未改变操作目标、派发、写入额度和业务结果。对历史回执只读核验，若命中受控标签则拒绝投影。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 修复前 | 旧版合成输入、新增回归 | 已复现 | 认证码和恢复码可展示，登录账号未被拦截 |
| 采集 | node --test | 29 项通过 | 三组交互及数据边界测试 |
| 投影 | pytest | 26 项通过 | 原始字段、POC 及双路线合成发布 |
| 跨层 | 同一组合成标签分别送入各层 | 67 项通过 | 56 个认证相关字段被拦截，11 个普通标签保留 |
| 环境 | 先前隔离目录缺少兄弟组件 | 已恢复 | 从同一基线补齐本地依赖后重新测试 |

## Safety And Privacy

仅使用合成数据。没有复制真实输入、凭据或客户数据，未访问页面或模型。增量检查覆盖字段名称和样例。

## Risks And Follow-up

字段名无法证明任意业务值不含凭据，仍依赖已核实的宿主、同页可见数据和本地检查。离线验证不代表实际页面验收。

Refs: N34, CR-20261219-720
