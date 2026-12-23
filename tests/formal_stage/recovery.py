"""Exercise the actual archive reader in a fresh disposable project copy only.

No business calls. The older specified-runner fixture seals a runner digest without
a project version binding. Only the copy is registered using that exact digest.
"""
import json
from pathlib import Path
import shutil
import sys

from ui_test_core.archive_history import restore_stage
from ui_test_core.case_contracts import canonical_hash
from ui_test_core.execution_version import bind_python
from ui_test_core.retention_preview import publish_preview
from ui_test_core.run_catalog import register_stage
from ui_test_core.stage_archive import approve, archive, verify_archive
from ui_test_core.stage_release import release
from ui_test_core.suite import selected_suite


def load(path):
    return json.loads(path.read_bytes())


def save(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf8")


def register_copy(source, out):
    root = out / "copy"
    assert not any(path.is_symlink() for path in source.rglob("*"))
    shutil.copytree(source, root)
    stage, = (root / "运行").glob("*/stage.json")
    record = load(stage)
    attempt, = record["cases"][0]["attempts"]
    result = load(root / attempt["execution_ref"])
    context = load(root / "evidence" / result["execution_context_ref"])
    assert canonical_hash(context) == result["execution_context_hash"]
    assert context["node_id"] == result["node_id"] == "test_task.py::test_original"
    assert result["overall_status"] == "failed"
    save(root / "governance-settings.json", dict(
        inventory_roots=["evidence"], original_project_root=str(source),
        retention_days=0, recent_per_branch=0, archive_destination=str(out / "media")))
    if not attempt.get("binding"):
        save(out / "unbound.json", record)
        binding = bind_python(root, root / "test_task.py", result["node_id"], [],
                              runner_digest=context["runner_digest"])
        assert (root / binding["entry"]).read_bytes() == (source / "test_task.py").read_bytes()
        attempt.update(binding=binding, version=binding["version"])
    register_stage(root, record)
    return root, stage, record


def verify_recovery(source, out):
    out.mkdir(parents=True, exist_ok=False)
    root, stage, record = register_copy(source, out)
    sid = record["stage_id"]
    engine = selected_suite().load_package("execution-report")
    portable = engine.export_portable(stage, out / "portable.html")
    assert not portable["missing"]
    save(out / "export.json", portable)
    preview = publish_preview(root)
    selected = load(preview.with_suffix(".json"))["stages"][sid]
    assert selected["decision"] == "candidate", selected["reasons"]
    approval = approve(root, preview.stem, [sid])
    item = load(archive(root, approval.stem))["stages"][sid]
    assert item["status"] == "verified", item["reasons"]
    manifest = verify_archive(Path(item["archive_dir"]))
    assert [case["status"] for case in manifest["verification"]["cases"]] == ["failed", "not_executed"]
    assert root == out / "copy" and root.resolve() == root and not root.is_relative_to(source)
    for ref in item["release_paths"]:
        assert (root / ref).resolve().is_relative_to(root)
    # Only release the generated duplicate after the actual archive verifier succeeds.
    released = load(release(root, approval.stem))["stages"][sid]
    assert released["status"] == "released", released
    restored = restore_stage(root, sid, out / "restored")
    assert restore_stage(root, sid, out / "restored") == restored
    assert verify_archive(restored.parent) == manifest
    attempt = record["cases"][0]["attempts"][0]
    for key in ("execution_ref", "evidence_ref"):
        ref = attempt[key]
        assert (source / ref).read_bytes() == (restored.parent / manifest["files"][ref]["archived_ref"]).read_bytes()
    save(out / "recovery.json", dict(stage=sid, status=manifest["verification"]["cases"],
         reader=restored.as_uri(), shortcut=(restored.parent / record["report_ref"]).as_uri(),
         report=portable["report_url"], manifest=manifest["source_ref"]))
    print("Restored the verified failed attempt and the unexecuted node from an isolated copy.")


if __name__ == "__main__":
    source, out = [Path(arg).resolve() for arg in sys.argv[1:]]
    assert not out.is_relative_to(source)
    verify_recovery(source, out)
