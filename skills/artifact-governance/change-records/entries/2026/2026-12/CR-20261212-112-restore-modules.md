# CR-20261212-112 - 恢复模块入口与更正前链接

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | artifact-governance |
| Change Type | fixed |
| Scope | core-skill-md, scripts-and-validation |
| Source | [UI-TEST #112](https://github.com/Zengxiansheng007/UI-TEST/issues/112) · #95 G04、G06、G07、R10 |
| Baseline | a66810c |
| Author | Codex |
| Related Records | CR-20261212-107, CR-20261212-111 |

## Summary

恢复历史阶段时，从每个业务起步模块和原待归类入口均可打开同一份离线正文。

## Context And Problem

归档包含阶段记录、当时版本、原图与正文。原工作目录不可用时，恢复副本缺少模块入口。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| SKILL.md | Safety and operating rules | 指明恢复包内入口，核对原登记和当前版本。 |
| scripts/archive_history.py | restore_stage, restore_module_entries | 核实模块路径，发布相对入口。 |
| tests/test_offline_archive.py | restored modules | 离线、幂等、错误路径和临时包清理。 |

## Decision And Alternatives

在独立恢复包内按已核验的阶段记录重建入口。保持封存的字节不变，沿用已验证的阅读器和历史指针。

## Detailed Change

在临时目录构建业务模块和待归类入口，确认入口均指向同一恢复正文后再发布。重试沿用相同内容，遇到已有冲突文件时保留并停止。无模块归属的历史报告沿用原读取方式。

## Impact Analysis

沿用现有批准范围、逐件归档、释放日志及项目历史查询。无需重新执行用例、更新在用脚本或另建登记。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 模块恢复 | pytest 定向回归 | 见本地结果 | tests/test_offline_archive.py、主套件归档及释放回归 |
| 公开页面历史副本 | preview、approve、archive、release、restore、verify-archive | 通过 | #112 隔离样本 verified.json、runtime/result.json |
| Skill 结构及敏感信息 | validate_create_skill.py --require-change-records，差异扫描 | 见本地核验说明 | validation.log、scan.json |

## Safety And Privacy

仅使用新建的隔离演练副本。已有工作项目与原始历史证据保持原状。仅允许恢复包内的模块 HTML 路径，不覆盖冲突文件。

## Risks And Follow-up

复核采用本地文件、相对链接和真实命令入口。恢复内容保留在独立目录，不写入原模块目录。未运行在线业务或申请宿主晋级。

Refs: [#95](https://github.com/Zengxiansheng007/UI-TEST/issues/95)
