# CR-20261224-739 - 分别验证步骤许可失效与模型范围不符

| Field | Value |
|---|---|
| Status | validated |
| Target Skill | explore |
| Change Type | validation |
| Scope | scripts-and-validation, safety-and-governance |
| Source | #117 v1.3 授权规则、N26、N35，#170 AC3、AC4 |
| Baseline | 91c92a08f26dc3996a136b142575c35b6cf80283 |
| Author | Codex |
| Related Records | CR-20261223-677 |

## Summary

核实“提交一次”在模型、页面、路由或许可变化后停在哪里，能否查到发出的请求与实际页面操作次数。

## Context And Problem

12f79a7e 的范围反例把整步 allowed 置为 false。b895cffc 引入动作前复核，旧式单次许可曾提前返回。d31bfee0 使无项目编号且已明确禁用的步骤也在动作前停止，原反例因而先报 E_CONSENT_REVOKED。原数据没有引入模型差异，也没有发生项目撤销。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| tests/model_destination.test.cjs | 发送前检查 | 保留 PAGE、ROUTE、SCOPE 三个原因，另核单次许可失效及实际项目撤销 |

## Decision And Alternatives

保留现有授权优先级和原范围错误断言。先核有效步骤许可，有效时再比较实际模型与获批范围。未获准步骤不能为了核查模型而先进入 SDK。

## Detailed Change

页面改变、代理缺失及模型名称越界各自只能留下 action、stop 两个模型事件，越界还要标明缺项 model。单次决定失效仍按原始输入验证。另以项目变更入口撤销已批准许可，分别搭配匹配及不匹配的模型，核实授权停止记录关联准确变更和步骤，未进入 SDK。各反例均要求收件端零请求、页面零写入。

## Impact Analysis

生产实现、现有在途撤销保护、下游交付和统一测试清单不变。授权范围内的发送和备用模型切换由同文件正例核实。

## Validation Evidence

本地证据位于 checks/170/scope-repair，原始失败保留在相邻 dev 目录。

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 原始反例 | Node 24 回环与加强后的样本前提 | 原回环 24/25，定向复现 SCOPE 步骤许可无效 | ../dev/loopback-91c92a08/actual.log、red.log |
| 发送前阻断 | node --test --test-concurrency=1 按测试名筛选 | 3/3 通过 | focus.log |
| 本机回环 | node --test --test-concurrency=1，model_destination 和 model_egress | 27/27 通过，退出 0，无跳过 | host.log、host.exit |
| 包与记录 | validate_create_skill.py 常规和 --require-change-records | 本地候选通过 | package.log、strict.log |

## Safety And Privacy

仅用合成页面和本机回环接收端。新增内容敏感项扫描见 scan.log。未调用外部模型或业务。

## Risks And Follow-up

本次仅核两文件与包，不代表统一入口全量通过、真实模型资格、宿主强制或远程 PR 检查。

Refs: #117, #169, #170
