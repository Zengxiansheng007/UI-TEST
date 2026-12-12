---
name: review
description: Use when reviewing a P1 exploration handoff, revising its case against evidence, or explaining why a UI test failed from its assertions and observations.
---

# UI failure review

从 P1 探索返回的 `p1_handoff` 进入[依据证据评审 P1](references/p1-review.md)，包括没有新尝试的纯引用交接。调用 `scripts/p1_review.cjs` 的 `reviewP1`，交付修订对照、分歧及逐项问题。收到具体答复后仅对获准项目调用同一入口。其他明确委托的 UI 测试失败归因按下列步骤办理。普通代码评审交给代码评审入口。

1. 从指定项目的运行登记取回本次的 observations.json 或 RunResult V5。只有用例号时列出匹配运行，由用户选择；多项匹配时停在候选列表。已有准确文件可直接使用。如提供本次证据索引，可从旁边的同名原件核对，或用 --original 指定原件。
2. 将本次选定的主 Skill 的 scripts 加入进程 PYTHONPATH，UI_TEST_SUITE 设为该主 Skill 的目录。从本 Skill 根目录执行 `python scripts/inspect_steps.py <原件或索引>`。V5 的相对证据引用以实际运行目录为根，传入 `--run-root <运行目录>`。将输出 JSON 交还调用方，需持久化时另存为新文件。
3. 根据每个 finding 的原件指针核查当时的断言、页面观察及相应版本。使用 [归因评审标准](references/review-rubric.md) 补充对业务、资产、环境、数据的分析，写出实际依据、待核实项与受影响范围。没有直接证据时保留 unknown；单凭超时或 HTTP 状态不足以认定业务问题。

Chrome 混批同时核对 cases 和 findings。未启动例只追查原因，核对后零派发的受阻例仍可按原步骤检查候选。已尝试的材料损坏时返回缺口位置。不得将未启动或缺证判作通过。
## Safety

缺少运行、尝试、步骤、原件或对应身份有冲突时说明所需材料。独立调用在交付后结束；跨阶段推进由主入口决定。禁止请求重放、补提交或改写原运行。

## Validation

Run the tests in this Skill's tests directory against the selected installation. Inspect source pointers, attempt identity and any missing-evidence reason in the returned JSON.
