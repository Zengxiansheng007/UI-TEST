# CR-20261213-411 - 按组答复并保留改判历史

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | review |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UI-TEST #114 T11 |
| Baseline | 83801ab，集成核验 aec008c |
| Author | Codex |
| Related Records | CR-20261213-409 |

## Summary

显式批次、展示范围、所选成员及版本共同绑定答复，重读不重复计数。

## Context And Problem

明确的用户答复需要改变额外问题的当前结论，同时保留原始业务回读、明确失败和写入风险。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | 人工复核 | 明确当前范围、重读与恢复边界 |
| scripts/anomaly_review.py、scripts/decisions.py、scripts/inspect_steps.py、scripts/__init__.py、tests/test_decisions.py | 复核及报告 | 显式批次、展示范围、所选成员及版本共同绑定答复，重读不重复计数。 |

## Decision And Alternatives

复用 T09 的分组和原件校验。独立答复历史保持先后与范围，沿用既有日常报告路径、图像及运行标识。

## Detailed Change

按本批的 occurrence_id 计算有效答复。确认缺陷不计最终通过，确认无关仅消除该发生项的影响。暂缓与请求补证仍待审。原始状态与后续改判均可核对。

## Impact Analysis

不改正式执行、补探批准和写入次数。导出及归档副本保留原时点。项目跨批筛选与空库重建另在 T13 联验。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 四例及拆例 | python -B -m pytest -q skills/review/tests/test_decisions.py | 四例完整 3，确认缺陷通过 1，改判无关通过 2 | 受控拆例新增通过 18 例，暂缓及影响保存者仍待审 |
| 已有图片 | 离线复核 T03 重定位衍生样本 | 两张原图不变 | 本机 T11 sample3/T03-path-map.json 及 T03-audit.json |
| 包校验 | validate_create_skill.py skills/review --require-change-records | P0、P1、P2 均为零，见本机 T11 validate.log | 候选校验与敏感数据扫描 |

## Safety And Privacy

review 23 项与 execution-report 35 项通过。全量回归曾识别出遗漏的答复范围检查。已恢复同一校验并用全包复测。独立离线阅读器不会主动加载正式执行组件。

仅使用隔离测试材料和脱敏答复。真实 T03 副本先重定位图片引用，受控答复不代表真实用户裁决。无浏览器动作、模型外发和业务请求。

## Risks And Follow-up

本次核对已登记运行。来源冲突、缺图和不同步须按实际材料处理。新对话与真实四例贯通由 T17 验证。

Refs: UI-TEST #114 T11, Q008, N11, N13, N14, N18.
