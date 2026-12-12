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

## Validation

Run the entry regressions in tests/test_governance_entry.py, tests/test_report_retention.py and tests/test_offline_archive.py. For stage ownership, integrity checks and resumable jobs also exercise the suite's inventory, preview, archive, release and history regressions.
