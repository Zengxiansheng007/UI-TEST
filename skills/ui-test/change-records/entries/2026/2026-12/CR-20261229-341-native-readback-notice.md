# CR-20261229-341 - 查回创建和编辑后逐条核对原生成功提示

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, downstream-and-handoff |
| Source | #117 v1.4 第 187、350、482 行，#199、#140，W014、N02 |
| Baseline | ba533dd2b33bb202766ee519339b0d175c4933d0 |
| Author | Codex |
| Related Records | CR-20261229-311，CR-20261229-332 |

## Summary

同对象独立查回后只将有原生即时断言依据的正常提示列为附注，保留同屏其他异常和历史原判。

## Context And Problem

写入采集时效果未知，原始提示待审。创建、编辑查回后只检查完整回执图与自然回执，遗漏已由原生即时帧和当前值共同证明的成功提示。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/ui_test_core/interactive_projection.py | reconcile_readback | 核对原生提示并按事件位置归为附注。 |
| scripts/ui_test_core/interactive_publish.py | reconcile | 按完整封存摘要识别旧判定。 |
| references/interactive-exploration.md | 同页查回 | 区分原生双项、回执图及删除规则。 |
| tests/test_reconciled_notice.py | 受控合成 | 正反例、错误并存、旧封存和篡改。 |

## Decision And Alternatives

保留采集时的未知和原始待审。复用原生读值及 SDK 时间窗、查回原件、动作和文档绑定，不靠成功关键字或截图放行。业务查回沿用原有业务状态和受理字段，未记录可归属请求时仍保留原账本未知和网络归属缺失说明。

## Detailed Change

仅在本次创建或编辑的即时提示与当前值均符合时核对提示出现位置。独立查询原件、稳定对象和前序引用核实后标记单条附注，保留同屏错误、技术异常和部分覆盖。新判定与旧封存不符时，只有完整旧版重算与原摘要一致才能采用旧判，重开仍须复核原观察。

## Impact Analysis

不改变写入权限、次数、原件、监测采集、删除业务判据、Chrome 或正式 V5。仅影响双原生断言的成功提示及引用其待审状态的交付。未给其他路径新增凭文案消审的权限。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 基线 | 原件只读重算和合成创建、编辑 | 两条出现业务通过仍待审。首次合成缺前置检查，补正后复现 | Nw14/before.log、red.log、red2.log |
| 定向 | pytest test_reconciled_notice、test_readback_replay 与 test_native_interactive 相关分支 | 342 项通过，124 项未选取 | Nw14/reg.log |
| 原件 | 按原计划、动作、原生断言、写入账本及指定后续查回重算 | 两条提示转为附注，原始待审和写入未知保持，未新增请求 | Nw14/after.log |
| 包检查 | validate_create_skill.py 普通及 --require-change-records | 见本地校验日志 | Nw14/base.log、records.log |
| 隐私 | 新增行扫描 | 见本地校验日志 | Nw14/scan.log |

## Safety And Privacy

仅限隔离合成及指定业务步骤的只读核对。未接触登录凭据、操作页面、发送业务请求、调用模型、全局安装或发布。

## Risks And Follow-up

历史材料仅核对指定步骤和查回链，不重写历史封存，不代表新一轮真实验收。未重新执行整批或外部审查。建议新验收按原稿核对“创建并查回记录，区分即时成功与同屏异常”。

Refs: #199，#140，W014，N02。
