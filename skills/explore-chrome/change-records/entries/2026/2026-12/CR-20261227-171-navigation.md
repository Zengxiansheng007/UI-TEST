# CR-20261227-171 - 预先绑定同一文档内的目标路由

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation / safety-and-governance / references-and-assets / downstream-and-handoff |
| Source | #117 v1.3 N08，#171 的 Chrome 菜单切换后断言阻断 |
| Baseline | f40c728cb0c333f5cb714029af336914ba6ac30b |
| Author | Codex |
| Related Records | CR-20261224-291, CR-20261224-726 |

## Summary

点击前由审核过的宿主给出同一页面内此次操作的准确目的片段。核对当前真实页面和两端视图后，才取结果快照。

## Context And Problem

现场三次导航均有官方派发回执。最后一次点击后没有结果快照，定位图与阻断图的文档起始时间相同。两端当时的地址未留存，无法据此排除短时读值不一致。内存样本只改变地址片段，原版在 verify 中因比较点击前完整地址而报 E_CHROME_INTERACTIVE_PAGE。地址不变的对照通过。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | perform、inspect、verify | 点击派发前绑定目标，校验快照和页面回执。 |
| tests/interactive_navigation.test.cjs | 公开交互入口 | 正向、错误目的地、身份漂移、授权及回执边界。 |
| references/p0-runtime.md | Native snapshot checks | 说明宿主如何给出精确目的片段与等待就绪。 |

## Decision And Alternatives

仅比较 origin 或只看 timeOrigin 都会接受错误模块。改为从原 URL 构造唯一预期目的地，保留原文档时间、主机、路径、查询和标签校验。没有声明时继续严格比较原地址。

## Detailed Change

声明仅用于带步骤号的非秘密点击。核对当次步骤、用例和动作回执，不能用只读步骤消耗尚未核验的导航。当前许可复查后再次核实地址，再采集新快照。宿主复核后和后续动作仍需校验目标，原生即时回执继续要求原页。宿主就绪等待和实际目标规则随授权项目封包。

## Impact Analysis

沿用原动作授权、同页核验、命中判定、写前防重、被动监听及断言机制。无跳转声明的既有入口与独立非交互路线不获得额外许可。协议本身不证明宿主受信。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 重现 | node --test skills/explore-chrome/tests/interactive_navigation.test.cjs | 原错误、时序缺口、只读错误消耗均在修复前失败 | checks/171/fix-v7/red.log、matrix-red.log、red-next.log、red-read.log |
| 联合 | node --test，五组 Chrome 及四组 ui-test 脚本 | 321 通过，含 26 项导航用例 | checks/171/fix-v7/joint-green.log |
| Skill | validate_create_skill.py --require-change-records | P0/P1/P2 均为零 | checks/171/fix-v7/skill.log |

## Safety And Privacy

仅离线合成主机与内存事件，执行证据写入隔离临时目录。变更行敏感信息扫描见 checks/171/fix-v7/scan.json。没有读账号、调用模型、浏览器或业务写入。

## Risks And Follow-up

新增路由仅限重新审核的宿主声明。旧现场缺两端精确地址，需独立核实实际目的地、加载完成和现场业务结果。未改全局安装，未发布。额外 --require-gate-contract 检查见 checks/171/fix-v7/gates.log，基线不含 gate-contract.json，宿主提升条件仍未满足。此次不添加或授予全局安装与提升权限。

Refs: #117, #171
