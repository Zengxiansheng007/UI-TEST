# CR-20261213-517 - 独立业务初判封存后再对照执行原判

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | changed |
| Scope | core-skill-md / scripts-and-validation / references-and-assets / downstream-and-handoff / safety-and-governance |
| Source | UIT-WEB-CONSISTENCY-20261213-V10 T17 |
| Baseline | 408dbd8668ad19da6d6a6c18b7f482cf8a40cdb7 |
| Author | Codex |
| Related Records | 同批各包 CR-20261213-517 |

## Summary

独立业务初判封存后再对照执行原判

## Context And Problem

统一报告可读，但交付正文、摘要和执行原件都含原判，缺少只读独立判断和同版交回的接口。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md、references/business-review.md、scripts/__init__.py、scripts/business_review.py、scripts/stage_report.py、tests/test_business_review.py | T17 | 独立业务初判封存后再对照执行原判 |
| scripts/business_review.py、scripts/observations.py、scripts/review_repairs.py、references/business-review.md、tests/test_business_review.py、tests/test_repair_review.py | #117 集成复审 | 盲审按白名单补齐两路线的交互事实，展示和修图复核共用批次标记校验。 |
| scripts/business_review.py、references/business-review.md、tests/test_business_review.py | #117 二次集成复审 | 首轮按原序号补齐迟到事件关联的只读请求，去重并保留响应与终态时点。 |
| scripts/business_review.py、references/business-review.md、tests/test_business_review.py | #117 六次集成复审 T03、T07、T17 | 盲审单列明确未派发写动作的匹配请求，保留时点和原序号。 |

## Decision And Alternatives

沿用套件的阶段与运行身份。缺证时保留当时记录，单独说明受影响的范围。

## Detailed Change

统一生成器返回版本，证据索引保存最小事实和原判。首轮只投影原预期、身份时点、回读、自然响应及改名原图。按步骤和整例核对依据后封存原始意见，仅向同一代理释放对照，复查版本、原图、尝试、覆盖与同一意见。旧意见不能覆盖现版。

同票跨入口复核发现控件及接手读值和独立观察起止未投影，且二轮一致标签可能掩盖明确相反的判定。补齐最小实值字段，拒绝自相矛盾的比较并保留初判。对照使用隔离合成记录，原独立意见只属于其初版。

集成复审基线 `588d83bd001a899cd2cd7b090fe58796ce15356b`。盲审按白名单补齐两路线的交互事实，展示和修图复核共用批次标记校验。

二次集成复审基线 `aacad4f09d8607c05bf4e884f9ce72921d7a307a`。首轮按原序号补齐迟到事件关联的只读请求，去重并保留响应与终态时点。

六次集成复审基线 `3d6dc06b2a27f71556ac0b1ad6ce1ce1dd78ae6a`。与 CR-20261214-524 的停点交付同版核对。区分写动作和后续导航，保留未归属请求用于追溯，不能按直接业务回执判通过。不提供执行原判。已有交付、历史输入和已封存意见不重写。

## Impact Analysis

统一报告可读，但交付正文、摘要和执行原件都含原判，缺少只读独立判断和同版交回的接口。 现通过上述入口统一处理，历史交付保留。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 行为 | 本地隔离回归 | 见分票验收 | test_business_review.py、test_timeline.py 及统一交付回归。独立上下文用五例隔离样本实查十个锚点，两项相反差异、两项一致和一项缺证。见 T17 本地分票记录。 |
| 结构与记录 | validate_create_skill.py skills/execution-report --require-change-records | 见分票验收 | T17 结构验证日志 |
| 集成复审 | test_business_review.py、test_repair_review.py | 隔离样本 | 见本地 #117 集成复审 588d83bd 实施日志，真实操作及独立复判另验。 |
| 二次集成复审 | test_business_review.py | 隔离样本 | 见本地 #117 集成复审 aacad4f0 实施日志，真实操作及独立复判另验。 |
| 六次集成复审 | test_interactive_publish.py、test_business_review.py、interactive.test.cjs | 离线合成样本 | 见本地 #117 集成复审 3d6dc06b 实施日志、结构与记录检查及敏感扫描。实际业务与独立复判另验。 |

## Safety And Privacy

合成输入不使用客户数据。差异与敏感数据扫描结果详见本地 T17 验证记录。

## Risks And Follow-up

程序校验绑定和覆盖。宿主负责独立调度、权限、范围和真实回传，不据本地摘要认证身份。未调用客户系统或外部模型，双检汇总与安装资格另验。

Refs: UIT-WEB-CONSISTENCY-20261213-V10 T17
