# CR-20261219-722 - 保留展示异常并按已核实前提继续

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.1 N06、N37 交互探索局部异常 |
| Baseline | 3b91c4d9f56dee1cfe18502a39b23633133e6f6a 及现有工作副本，interactive.cjs 3d2c7403c796，interactive_projection.py 396e916d82b0 |
| Author | Codex |
| Related Records | CR-20261218-719、CR-20261219-721 |

## Summary

记录展示断言失败，继续核实必要状态，仅在已核实的前提和原授权内继续。

## Context And Problem

零匹配和不可见的展示项与多目标歧义同样导致本批中断。合成流程已派发确认点击。额外标题匹配零项时，读值器在读取必要状态前报 E_INTERACTIVE_CHECK_AMBIGUOUS。展示异常不应丢失独立状态读值，或令已证实的业务成果变成未知。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | readChecks、runInteractive | 区分额外展示项缺失和依赖缺失 |
| scripts/ui_test_core/interactive_projection.py | checks | 依据计划核对零项、一项隐藏及原判失败 |
| references/interactive-exploration.md | Steps and ownership | 说明依赖与停点 |
| tests/interactive_non_dispatch.cjs、tests/interactive.test.cjs、tests/test_interactive_publish.py | 合成回归 | 校验串行后续步骤、写入结果、独立用例与错误回执 |

## Decision And Alternatives

沿用原计划 checks 和 required_for_next。禁止通过捕获全部读值错误来恢复，避免误放行页面变更、许可失效、条件未知或目标歧义。

## Detailed Change

仅在明确指定必需条件后，非登录、非预期拒绝的普通展示检查可记录缺失。display_count 为 0 表示同页没有匹配项，1 表示唯一项不可见。仅适用非私密文本、包含和期望可见的后置断言。投影核对原因、数量、适用范围及失败原判。写入前核验、同页归属、已批准顺序、未知写入禁止重提保持原约束。

## Impact Analysis

两条交互路线共用读值器。沿用现有报告失败步骤、写入状态和用例完成度字段。无新增依赖，历史无 display_count 的回执沿用原核对逻辑。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现和回归 | pytest 交互发布 | 通过 | 零匹配红测连续两次中断，修复后原测试及两路线读值差异对照通过。双路线串行只读、关联写入停点和伪造回执检查通过。 |
| 读值与约束 | node --test 三组交互测试 | 30 项通过 | 覆盖失联、前置、可见性返回未知及私密字段 |
| 整体 | pytest 交互入口、投影和业务数据 | 241 项通过 | 三文件串行运行，覆盖新旧流程 |
| 包检查 | validate_create_skill.py 普通及 --require-change-records | validated-candidate | 无 P0、P1、P2 发现 |

## Safety And Privacy

合成测试只使用虚构标识、页面替身及合成回执。未调用真实模型或操作业务。只在获准范围内核验展示内容，未扩大登录或项目披露权限。12 个变更文件的敏感信息扫描无命中。

## Risks And Follow-up

真实场景须由冻结计划区分业务前提与展示项。硬停时仍封存单页交互运行，未为错误或未知写入追加重试。实际业务、受控宿主验收和安装均不在本次本地验证内。

Refs: #117 N06、N37，CR-20261218-719，CR-20261219-721
