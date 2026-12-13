# CR-20261213-409 - 按批次复核 Chrome 待确认异常

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | review |
| Change Type | added |
| Scope | core-skill-md / scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | UI-TEST #114 T09 |
| Baseline | 8be39d2a09f4db741dce6b7fcd15b8e4774d0c5f |
| Author | Codex |
| Related Records | CR-20261212-102 |

## Summary

明确批次或报告打开 Chrome 待确认项，原步骤通过时同样可查。

## Context And Problem

失败归因只解释失败，不能覆盖额外提示。相同选择器或文案也不能证明发生源一致。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | Chrome 探索批末异常复核 | 路由与核查方法 |
| scripts/inspect_steps.py、scripts/__init__.py | --anomalies、review_anomalies | 独立只读入口 |
| scripts/anomaly_review.py | 批次和分组 | 核登记、原件、步骤、发生与代表证据 |
| tests/test_anomaly_review.py | CLI | 原件查回及混批反例 |

## Decision And Alternatives

沿用选定套件的 evidence 步骤及图片核查和现有阶段报告摘要。保留 P1 和原失败评审的返回结构。

## Detailed Change

按批次读原件，按发生标识区分重复渠道和多次发生。只合并来源、业务影响与建议均可核且一致的项。分组标识绑定运行与实际成员，保留原件摘要和每项指针。

## Impact Analysis

后续答复、报告与登记可引用同一成员范围。查回不改原判，不自动推进其他阶段。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 分组 | python -B -m pytest -q skills/review/tests/test_anomaly_review.py | 10 项分组测试通过，另 5 项失败归因回归通过 | 测试内覆盖二十例、保存、建议、来源、尝试、重复渠道与冲突 |
| 实跑材料 | 三入口只读查回 | 闪现一次，脚本异常两次各两渠道 | 本地 T09 flash-audit、script-audit，原件 44 份一致 |
| 受控材料 | 20+1 成员逐项对照 | 2 组 21 次 | 本地 T09 20plus1-audit |
| 技能校验 | validate_create_skill.py skills/review --require-change-records | P0/P1/P2 均为零 | 初版测试值形似凭据，改为保留域名邮箱后单项复测通过 |

## Safety And Privacy

输出原件指针、业务标签和已核步骤图。敏感标签保留指针，不转发原事件正文。受控材料和真实原件分列，未启动浏览器或外部调用。

## Risks And Follow-up

身份冲突要回到原件核对。跨对话查回、裁决追加与最新统计分别由后续工单验证。本地校验不授予安装或发布权限。

Refs: UI-TEST #114 T09, N11, N13.
