# CR-20261212-102 - 未启动例与核对后零派发

| Field | Value |
|---|---|
| Status | applied |
| Target Skill | explore-chrome |
| Change Type | fixed |
| Scope | scripts-and-validation, downstream-and-handoff, references-and-assets, safety-and-governance |
| Source | UI-TEST #114 T02 · REQ-005、007、008 · N11、N12、N18 |
| Baseline | c4596b3b999816f4b59fe31736a405693eabd9e4 |
| Author | Codex |
| Related Records | 同一工单涉及 explore-chrome、execution-report、evidence、review、run-catalog、ui-test |

## Summary

按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。

## Context And Problem

原发布把未启动的计划记成受阻尝试，定位失败时未保留候选。

## Sections Changed

| File | Section | Change Summary |
|---|---|---|
| references/p0-runtime.md | 未启动例与核对后零派发 | 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。 |
| scripts/chrome_page.cjs | 未启动例与核对后零派发 | 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。 |
| scripts/chrome_step.cjs | 未启动例与核对后零派发 | 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。 |
| scripts/publish.py | 未启动例与核对后零派发 | 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。 |
| tests/chrome_step.test.cjs | 未启动例与核对后零派发 | 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。 |
| tests/test_chrome_receipts.py | 未启动例与核对后零派发 | 按有无真实步骤和派发回执分别记录。保存候选和受阻原因，拒绝与空步骤冲突的尝试痕迹。 |

## Decision And Alternatives

使用原始步骤、批准顺序和停止原因判断尝试。禁止用补造的占位步骤绕过缺证。旧的有原因、无绑定且停于首步的空记录只读解释，不改写原件。

## Detailed Change

集成评审修复基线为 659c77d。发布拒绝缺少核对依据的占位行，保留已核实的空候选、能力缺口和零派发回执。

保留计划归属和原因。未启动计零次尝试。已核对但未派发计一次尝试，业务动作计零。同批其他失败可按原始步骤指针复核。派发数不表示网络请求数或有效写入数。

## Impact Analysis

仅涉及 Chrome 探索的记录与读取，不新增批准或改变默认路线。正式执行来源仅引用真实尝试。旧索引仍核对原件摘要和已存在的数据。

## Validation Evidence

| Check | Command or Method | Result | Evidence |
|---|---|---|---|
| 故障复现 | 受控混批先写失败测试 | reproduced | 未启动被记作受阻，空尝试可掩盖已派发记录 |
| 正常交付与反例 | pytest 各受影响子入口测试，使用所选主套件路径 | 33 passed | skills/explore-chrome/tests/test_chrome_receipts.py 等 |
| 受控适配 | node --test chrome_step.test.cjs chrome_page.test.cjs | 16 passed | 候选、明确拒绝派发、失联及同页保护 |
| 主入口回归 | pytest test_exploration_route.py、test_dual_exploration_catalog.py、test_run_catalog.py | 15 passed | 主入口、阶段来源、查回 |
| 占位行与阶段来源复查 | pytest test_chrome_receipts.py、test_stage_origins.py、review/tests、evidence/tests | 28 passed | 含重复覆盖，不与前两组累加 |
| 结构检查 | validate_create_skill.py --require-change-records | 六包 P0/P1/P2 均为 0 | 仅本地候选检查 |
| 集成评审回归 | pytest test_chrome_progress.py、test_chrome_receipts.py、test_dual_exploration_catalog.py | 42 passed | 受控停点、重发比对、缺证拒收及六种旧件重建，含既有回归 |
| 能力缺口 | node --test skills/explore-chrome/tests/chrome_step.test.cjs | 10 passed | 受控宿主缺少工具，未派发 |
| 空值复查 | pytest test_chrome_receipts.py -k "placeholder or documented" | 5 passed | 明确空列表、空值、缺项及能力缺口，含重复覆盖 |

## Safety And Privacy

使用隔离合成材料，不访问真实业务。证据与复核返回身份和原件指针，未经许可不复制页面正文。新增文本扫描凭据、私钥、外部链接和本机用户路径，命中 0 项。

## Risks And Follow-up

本票测试为离线受控样本。由集成开发对话另行使用真实 Chrome MCP 和同页 Playwright 核对。未新增执行权限、全局安装或发布，后续历史查询仍按对应工单验收。
