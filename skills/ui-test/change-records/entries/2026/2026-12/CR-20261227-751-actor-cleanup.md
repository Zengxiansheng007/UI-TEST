# CR-20261227-751 - 保留中断索引并按当前调用释放执行器

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | ui-test |
| Change Type | fixed |
| Scope | scripts-and-validation, references-and-assets, safety-and-governance, downstream-and-handoff |
| Source | #117 v1.3，#140 运管补充及 W09 复审 |
| Baseline | 7c74f637212a366b74bb45264c46f154cad4ba45 |
| Author | Codex |
| Related Records | CR-20261227-750 |

## Summary

关闭页面或弹框打断步骤时，清理故障不得阻断结束索引。

## Context And Problem

先前依赖双项任务，单项和普通读取没有相同保护。尚未捕帧时尚无登记，丢帧解冻时又可能指向已结束的捕帧。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| scripts/interactive.cjs | 交互执行与中断收尾 | 绑定当前窗口和实际调用，限制中断清理等待。 |
| scripts/interactive_native.cjs | 原生读取 | 在途单项保留调用缺口，阻止迟到推进。 |
| scripts/ui_test_core/interactive_publish.py | 重开 | 识别关闭超时。 |
| tests/native_stop.test.cjs、test_native_interactive.py | 受控仿真 | 从主循环验证写入、原件与交付。 |
| references/interactive-exploration.md | 中断说明 | 明确资源和状态边界。 |

## Decision And Alternatives

普通路径按原接口传递异常。仅窗口中断后限定等待并保留清理状态。用整个采样任务涵盖等待、捕帧、校验和解冻，避免在解冻结束前重试关闭。

## Detailed Change

已进入核验但未证实的值不能代表模型任务。忙时待原调用归还后尝试释放一次。明确失败或超时均不重复销毁，迟到结果不覆盖原索引。

## Impact Analysis

原生单项、双项和普通核验共用中断保护。按原写入效果和独立查回判据判断，保留终止位置和已核项。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 收尾 | node --test tests/native_stop.test.cjs | 修前发现索引缺失、提前关闭和超时，修后详见回执 | red-stop.log、result.md |
| 重开 | pytest，reconcile、finish、verify_sealed | 仅受控原件和离线 HTML | result.md |
| 包校验和扫描 | validate_create_skill.py --require-change-records，新增行扫描 | 候选范围见回执 | skill.log、scan.json |

## Safety And Privacy

隔离合成样本，无真实业务、网络、设备、凭据或外部模型。未安装或发布。

## Risks And Follow-up

长期不归还的 SDK 无法证明资源释放。真实运管 Web 轮、模型出口和独立复审另验。

Refs: #117 / #140，checks/140/receipt-W10/result.md。
