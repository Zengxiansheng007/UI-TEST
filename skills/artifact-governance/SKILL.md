---
name: artifact-governance
description: Use when a UI-Test project needs artifact inventory, retention preview, approval-scoped archiving and release, archive verification or isolated historical restoration.
---

# Govern UI-Test project artifacts

Select the UI-Test installation and resolve artifact-governance. Run the selected owner's scripts/project_governance.py with the project path and one requested operation. With separately installed capabilities set UI_TEST_SUITE to the selected main Skill directory. Use --help for command arguments. Return each operation's receipt or blocked reasons to its caller.

## Safety and operating rules

1. Use inventory to identify stage originals, version bindings and consumers. Run-catalog supplies historical run identity and the actual bound version. Assets supplies current effective revisions and declarations. Inspect shared references, unresolved links and active protection before proposing release.
2. Use preview to produce the dated review list. It makes no archive or release decision. Use approve only with explicit approval for the exact preview, stages, destination and release list. Schedule changes require permission for the specific Windows task.
   Inspect the review list in 治理/清单. By default, retain 30 days from a reliable end and the latest three explorations (Midscene and Chrome combined) and three formal executions per participating case branch. Retries, module links and single-file exports add no runs. Keep the whole stage when any branch requires it. Check shared images by stage, attempt and step in the daily report and evidence index before considering a candidate.
3. Run archive with the approval ID. Read each stage result and open verify-archive on its sealed directory. Inspect file hashes and the report, historical version, evidence and case links. Check the module report against the stage's own summary and evidence index. Use the offline index.html and related.html (when present) to inspect original-sized images and follow the mappings in manifest.json. Distinguish recorded capture gaps from missing or changed files. Report each affected stage, path and step. Preserve the working files when verification fails, even with a portable HTML. Inventory remains available without archive media.
4. Only on authorization to release the same approved paths, run release. It rechecks current protection, consumers, verified archives and the per-file journal. Report retained paths and reasons.
5. Use restore with the stage ID and an independent destination outside project and archive. Open the recovered index, the historical script and report. For a module report, follow each original report/<module>/*.html entry inside the restored directory to that same index, including any former pending entry. Never republish originals into the working paths. Resolve conflicts by choosing a fresh restore directory. Compare the project catalog and archived_runs while media is offline, then confirm stage, case and attempt counts after restoration. Query assets separately for the currently effective revision.

## Chrome 归档复核

从已批准的隔离盘点核对本批观察、计划、步骤证据、原图与缺因。已复核时须另核对答复日志、阶段记录和执行摘要。若工作路径变化，只能在已核对的隔离副本中以治理设置 original_project_root 映射原项目根，按同一运行目录和摘要查证。不得重写观察、使用便携报告替代原件，或放宽活动批次的读取范围。

通过 verify-archive 核对 manifest.json 的 verification.review 与恢复后的 index.html。通过恢复目录里的模块入口或 index.html 阅读。objects 中的原始 HTML 供下载核对，原样保留的相对引用仅适用于原目录。按归档时点查看原判组数、发生次数、历次答复和有效结论，按步骤核实原图或缺因。报告不授予业务操作、补探或追加答复权限。材料缺失、冲突或旧版本未记录时，列出可证范围及受影响的依据，不能断言没有异常。对外转述前脱敏。

## 同一阶段的补拍与复核历史

两条探索路线的已登记报告按同一阶段盘点。核对步骤证据、原观察、历史答复、旧报告与旧索引快照。补拍需要原请求、同批投影、指针、采集回执和原图。若补拍尚未同步到日常报告，保留全部工作文件，交所选 execution-report 按当前原件重建后重新预演。原时点缺图仍须保留。仅查看历史不补做业务或追认校验结论。

验证归档包时，核对 verification.evidence_history 和已有的 verification.review。新包从介质内的对象独立复核，不读取原盘路径。历史包未记录时只说明已有可证范围。原授权、批准范围和恢复目录约束不变。

## Validation

Run the entry regressions in tests/test_governance_entry.py, tests/test_report_retention.py, tests/test_offline_archive.py and tests/test_archive_review.py. For stage ownership, integrity checks and resumable jobs also exercise the suite's inventory, preview, archive, release and history regressions.

### 隔离归档内核对两路探索原计划

归档前核对两路交互探索的已登记计划。缺少当时计划时保留工作副本并查明缺口。核对每次尝试的计划摘要、入口和身份，恢复只读已核实的归档原件。历史缺项不推断为已执行，不转移执行或写入权限。
