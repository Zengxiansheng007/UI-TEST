# CR-20261228-816 - 原生观察分开核对目标短名、读法与实际值

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3、#140 运管端增补 AC2、W04 A02 拒绝记录 |
| Baseline | 532a4eaaf958911a940bbd5714f0aeda0eb7e0a8 |
| Author | Codex |
| Related Records | CR-20261227-140、CR-20261227-747 |

## Summary

原生判据以区域和目标短名核对归属，以独立说明限定可见值的读取范围。

## Context And Problem

将长观察说明直接写入目标名时，正确返回可见短名也会触发归属拒绝。旧现场没有原始 SDK 回答，无法断定具体失败字段。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/native_results.cjs | nativeBefore、nativeResults | 共享只读说明，精确拒绝不匹配项 |
| references/exploration-delivery.md | 原稿 1.3 | 增加可选 read_hint 的使用条件 |
| tests/native_results.test.cjs | 合成原生检查 | 正常、歧义、无效输入和失败保真 |

## Decision And Alternatives

保留 SDK 1.17.7 aiQuery 和 aiAssert，沿用原生任务及请求校验。禁止模糊匹配、回填标签、脚本代读或语义失败后自动重试。

## Detailed Change

原稿区域和目标仍须逐字一致。新说明需同时声明区域和目标，进入查询和断言需求摘要。不可确认时只存固定原因，不保存模型原文。保留可证实的不符及证据。与已绑定对象相冲突的返回不得被采信。

## Impact Analysis

影响独立及主交互入口的 Midscene 原生观察。未提供说明时维持旧需求格式。原帧、变更基线和技术项规则继续生效。新包和既有用例的来源、范围及摘要另核。

## Validation Evidence

证据目录为 checks/140/receipt-W16n。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 说明、拒绝、输入 | Node 串行定向回归 | 改前逐项失败，修复后合成验证见日志 | red1.log、red2.log、red3.log、green3.log |
| 独立复核 | 合成 SDK 经真实核验函数读取 | 核查唯一目标、歧义和实际不符 | runtime-plan.json、result.md |
| 包与记录 | validate_create_skill.py | 本地检查，不授予安装权限 | validate.log、records.log |

## Safety And Privacy

仅用虚构文本与合成 SDK 任务。拒绝值无原文回传。新增内容敏感信息扫描见 scan.json。

## Risks And Follow-up

未执行浏览器、模型、真实业务或全量 CI。现场识别和授权由新包单独核验。不得追认历史失败或重放写入。

Refs: #117, #140
