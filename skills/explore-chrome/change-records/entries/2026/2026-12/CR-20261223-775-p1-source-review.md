# CR-20261223-775 - 在 Chrome 按所选套件复核页面与技术证据

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, safety-and-governance, references-and-assets |
| Source | UI-TEST #117 #163，增量双轴审查 |
| Baseline | cd2cb69 |
| Author | Codex |

## Summary

在 Chrome 按所选套件复核页面与技术证据。

## Context And Problem

子包搬迁可能选错读取器。已证整页及独立页面事实被遗漏，指定技术缺项未交付。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/p1_exploration.cjs、scripts/p1_facts.cjs、references/p1-runtime.md | P1 | 使用主包传入的套件与 Python 复核原件及写入预留。区分独立页面断言、整页原件、接口未知和指定技术核验。 |
| tests/test_native_p1.py、tests/p1_native_binding.test.cjs | 原件、复核及写入 | 使用隔离数据验证两路完整引用及反例。 |

## Decision And Alternatives

复用所选报告包首次评定逻辑和原件回执。两路线保留独立判定，复核从同一套件打开相应规则。受理与生效分开记录，保留写入未知或冲突的停点。

## Detailed Change

使用主包传入的套件与 Python 复核原件及写入预留。区分独立页面断言、整页原件、接口未知和指定技术核验。 对真实缺项保留原作用范围，指定技术检查不触发额外页面动作。复核不能继承编写或补查许可。

## Impact Analysis

Chrome 计划准备、原件引用与防重提检查。不合格原件不能通过换路线、改输入或重开评审恢复资格。保留原报告、原交接和业务写入保护。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 离线复现 | 隔离样本与真实文件读取器 | 保留原始失败日志及图像样本依赖修正记录 | checks/163/review-cd2cb69/red.log、red-image.log |
| 双路线 | python -B -m pytest tests/test_native_p1.py | 首轮 27 项通过，细化原图状态后定向 8 项通过 | checks/163/review-cd2cb69/green1.log、green2.log |
| 接口与防重 | node --test tests/p1_native_binding.test.cjs | 两路有保护对象的页面事实、未知和冲突分开判定 | checks/163/review-cd2cb69/layers.log |
| 敏感信息检查 | 提交 b10216f 新增行扫描 | 高风险匹配 0 | checks/163/review-cd2cb69/scan.log |

## Safety And Privacy

只读历史原件或隔离合成文件。无网页操作、外部模型调用、远端写入及全局安装。

## Risks And Follow-up

以上结果仅适用于本地候选。本轮未新增现场探索、授权或外部发布。整合方在最终候选复核已有现场记录的适用范围。

Refs: #117, #163
