# CR-20261220-729 - 最终取图时滚动条消失仍保留原定只读查回

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation / references-and-assets / safety-and-governance / downstream-and-handoff |
| Source | #117 方案 A，串行写入后的独立查回 |
| Baseline | interactive.cjs SHA-256 56acde938b0a323cc8487db1779a3d075d8331580161ac85f24941519067f0e4 |
| Author | Codex |
| Related Records | CR-20261220-728 |

## Summary

最终图出现同文档滚动条消失引起的宽高变化时，保留缺图并按原计划独立查回。不得通过重办写入修图。

## Context And Problem

提交前图和即时回执已有独立核图，但写后首次列表的整页截图在取图后宽度不足。原流程终止，无法按已批准的计划执行独立核对。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | 最终图采集 | 核对文档、滚动条变化、派发主体和读值。缺口另记证据不足 |
| scripts/ui_test_core/interactive_projection.py | 发布复核 | 复核落盘元数据、尺寸、时间、同一文档和原件关联 |
| tests/interactive_non_dispatch.cjs、tests/test_interactive_publish.py | 合成现场 | 覆盖滚动条变化、重拍结果、拒绝与错配 |
| references/interactive-exploration.md | 最终取图 | 明确边界与失败处理 |

## Decision And Alternatives

沿用既有同文档补图机制。保留原有整页覆盖判据。原图宽度不足不作为核图成功，也不允许重放业务或瞬态提示。

## Detailed Change

执行器只对最后一个动作已派发且已进入计划内查回的写入处理本类故障。独立读值必须完整通过。保留缺证需要原始 PNG 与现场元数据、同一文档的尺寸依据、后续核对及缺证发现记录。对补图失败保留两次记录。

## Impact Analysis

不改变普通步骤、定位图、提交前图、即时回执、安全停点或既有批准范围。未更改 V5。未改变写入次数。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 复现 | 合成工作流配合取图尺寸变化 | 3 项停止，3 项对照通过 | red.log |
| 初次修改 | 同一组回归 | 3 项仍失败，监测结果尚未生成 | first-green.log |
| 修正 | 监测结束后登记缺口 | 6 项通过 | second-green.log |
| 交互模块 | Node 测试 | 38 项通过 | node-product.log |

## Safety And Privacy

仅本地合成回归。历史图与回执只读，没有复制业务图片、用户身份或凭据至产品源文件。未执行真实业务、安装或模型调用。

## Risks And Follow-up

同页补图需宿主独立证明稳定列表仍可见。单独适配器须随新版本核验。原业务停点和历史缺证保持原样。

Refs: #117 / #140 / #141
