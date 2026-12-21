# CR-20261218-719 - 串行批次的对象绑定和写入复核

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | changed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 公告七例验收 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a |
| Author | Codex |
| Related Records | CR-20261215-718 |

## Summary

显式串行批次逐个绑定新建、编辑、删除的对象引用、原始名称及操作效果。

## Context And Problem

原流程限制一至两例。原许可用写入编号表示效果，原回执要求全批同一名称。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| interactive_flow.py, workflow.py | 计划及许可 | 逐例排序并区分许可编号与效果 |
| interactive.cjs, effect_guard.cjs | 写入 | 按对象核对名称、受理、身份和额度 |
| interactive_projection.py | 交付 | 对照每项许可、首次名称、序号和原件 |
| interactive-exploration.md, tests | 接口及回归 | 双对象改名及清理、旧调用兼容 |

## Decision And Alternatives

保留关联调用规则，新路径必须显式指定并绑定准确清单。

## Detailed Change

冻结原始创建标题，单次字面替换仅用于核实实际显示值。创建回执确定对象，删除前再次核对。

## Impact Analysis

沿用主入口许可、同页核验、凭据隔离及被动监听。没有修改子技能或安装目录。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 失败复现 | pytest、node --test | 已复现 | 入口 E_INTERACTIVE_SCOPE，不同对象同名未拒绝 |
| 离线回归 | pytest、node --test | 首轮 13 项及 26 项通过 | 七例合成发布及回读、双路线对象保护与关联调用 |
| 封存反例 | pytest -k serial_delivery_refuses | 已复现 | 缺受理依据的原件曾被当作成功，改为显式检查本次唯一完成的受理请求 |
| 变更记录 | validate_create_skill.py --require-change-records | validated-candidate | P0、P1、P2 均为 0 |
| 增量隐私检查 | git diff、人工检查样例 | 未见凭据或真实业务数据 | 使用测试身份及保留域名 |

## Safety And Privacy

没有业务值、凭据或登录网址。公开示例域名仅在离线测试使用。

## Risks And Follow-up

本记录只描述候选实现。现场操作、模型调用与产品验收分别需要独立依据。

Refs: #117
