# CR-20261220-117 - 盲审和格式复核按稳定 ID 关联查回步骤

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | execution-report |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / downstream-and-handoff |
| Source | #117 · #140、#141 合成链路复核 |
| Baseline | business_review.py SHA-256 ae6228112aa22f9543e90620486f79d923c36e497060dd89d55ce570d75a18a9 |
| Author | Codex |
| Related Records | CR-20261220-802 |

## Summary

探索材料可通过 readback_reference 找到查回对象的稳定 ID 和连续的只读步骤。

## Context And Problem

创建或编辑当步可能只知道显示名。独立查回后的稳定 ID 和关联步骤此前没有进入盲审材料，读者可能将显示名当作稳定 ID。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/business_review.py | review_material | 从已关联的原始观察中提取只读引用 |
| tests/test_readback_reference.py | 跨例核对 | 验证稳定 ID、顺序、原件、缺省和异常输入 |

## Decision And Alternatives

维持原 object_id 字段。只增加 readback_reference.object_id 和 readback_reference.step_ids。按各步原始 page_result.actual 查看事实，排除执行结论、查回总结与状态。

## Detailed Change

比对写入 ID、对象、初始稳定 ID（如有）、连续步骤、独立读取方和各步原件引用。缺失或矛盾时省略新增引用，不替执行方补证。

## Impact Analysis

业务盲包和格式输入共用材料。新引用参与版本计算。无关联的历史材料与正式 V5 路线保持既有行为。未改写运行记录、V5、历史材料和判定。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 缺口复现 | pytest test_readback_reference.py | 首测缺少字段，变更后跨例测试通过 | readback-red.log、readback-green.log |
| 引用核验 | pytest test_readback_reference.py | 14 项通过，包括 12 类异常、旧材料及正式路线 | regression3.log |
| 交付 | 本地合成创建、查回、编辑和查回 | 业务与格式材料版本相同，引用和原始读值吻合。独立意见待审 | fixed.log，样本 zc6c4 |
| 扩展回归 | 业务、格式、双审及新增引用测试 | 74 通过。初次缺少测试模块路径，其次测试目录超长。补齐测试导入路径并缩短临时目录名，未改断言 | regression.log、regression2.log、regression3.log |
| 本地包核验 | validate_create_skill.py --require-change-records | P0/P1/P2 均为 0 | skill-check.json |

## Safety And Privacy

仅本地合成样本。白名单不传递判定、原始凭据文件或附加自由文本。七个变更文件未检出凭据模式。

## Risks And Follow-up

受控样本的成功提示保留待核。真实模型、客户环境和双人正式复核未执行。包校验和扩展回归由集成记录另行汇总。

Refs: #117 / #140 / #141
