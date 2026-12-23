# CR-20261223-892 - 探索补图后只按需复查受影响的范围

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | references-and-assets, downstream-and-handoff |
| Source | #117 联合规格 v1.3 第 8 节、N16、N17，#166 T48 |
| Baseline | references/p0-runtime.md SHA-256 64322cc7a62e58ebc8c8101fea46d13be68c39e17d38bd814c7137b73dd21acf |
| Author | Codex |
| Related Records | CR-20261223-891 |

## Summary

日常探索可先交付，业务和格式分别按需请求。

## Context And Problem

离页补拍的旧说明把正式报告重建的要求也用于日常探索，导致没有请求复核时仍需两位代理。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md | 离页后只读补拍 | 区分复核登记、只读查看与独立核查 |

## Decision And Alternatives

以意见的版本、范围和实际变化决定复用与复查。不能只因重建就重启两项复核。

## Detailed Change

登记仅限所需类别。补图或改判后保留失效原因，未请求项不自动启动。正式重建和明确要求双检的交付保留两份适用意见。

## Impact Analysis

适用于主入口及独立调用的报告交接。原补拍条件、历史原件、回执和执行方权限不变。

## Validation Evidence

证据在同级 checks/166/routes 下。初次解释器缺少 yaml（initial-*.log），改用本机 Python 3.11 及其已有 PyYAML。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 说明核查 | verify_routes.py | 两路基线均要求重新双检 | red.log |
| 修订核查 | verify_routes.py 与敏感内容扫描 | 两路共 14 项通过，新增内容无匹配 | green.log、scan.json |
| 候选包 | validate_create_skill.py，含 --require-change-records | Python 3.11 两项均通过，P0、P1、P2 各 0 | explore-chrome-base.log、explore-chrome-strict.log |

## Safety And Privacy

只核对本地说明与变更记录。复核人不得操作业务，登记不能充当独立意见。

## Risks And Follow-up

minimal-change。本次未修改脚本，未运行浏览器、模型、业务或独立代理。两类意见的实际收取与版本流转由 #166 集成验收。

Refs: #117, #166
