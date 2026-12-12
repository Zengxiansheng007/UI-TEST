"""Offline governance checks over real CLI receipts and controlled report references."""
import html
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote


SKILLS = Path(__file__).resolve().parents[2]


def command(project, action, *args, owner="artifact-governance"):
    env = dict(os.environ, UI_TEST_SUITE=str(SKILLS / "ui-test"), PYTHONIOENCODING="utf8")
    receipt = subprocess.run(
        [sys.executable, "-B", str(SKILLS / owner / "scripts/project_governance.py"),
         action, str(project), *args], env=env, capture_output=True, encoding="utf8", timeout=45,
    )
    assert receipt.returncode == 0, receipt.stderr
    page = Path(receipt.stdout.strip())
    assert page.is_file()
    return json.loads(page.with_suffix(".json").read_bytes())


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")


def test_daily_report_and_index_share_encoded_image_across_steps_and_stages(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SKILLS / "ui-test"))
    from scripts.ui_test_core.artifact_layout import ProjectLayout

    image = tmp_path / "临时/审核 #1 %.png"
    image.parent.mkdir()
    image.write_bytes(b"synthetic original")
    href = "../../" + quote(image.relative_to(tmp_path).as_posix())
    for sid, route in [("explore", "explore-chrome"), ("formal", "playwright")]:
        run = ProjectLayout(tmp_path).reserve_run(route, sid)
        report = tmp_path / "report/业务" / (sid + ".html")
        report.parent.mkdir(parents=True, exist_ok=True)
        meta = dict(case_id="A", branch_id="main", attempt_ref="1")
        step = dict(**meta, step_id="review", path=href)
        report.write_text(f'<button data-image-metadata="{html.escape(json.dumps(step))}"></button>',
                          encoding="utf8")
        write(run / "stage.json", dict(stage_id=sid, stage_type=route, status="passed",
              ended_at="2024-01-01T00:00:00Z", started_at=None, report_ref=report.relative_to(tmp_path).as_posix(),
              cases=[dict(case_id="A", branch_id="main", status="passed",
                          attempts=[dict(attempt_ref="1", status="passed", version="v1")])]))
        write(run / "evidence-index.json", dict(stage=route, run_id=sid,
              images=[dict(**meta, step_id="index-only", href=href)]))
    write(tmp_path / "governance-settings.json",
          dict(recent_per_branch=0, protected_stages={"formal": "人工保护"}))

    data = command(tmp_path, "preview")
    assert not data["issues"]
    row = data["files"]["临时/审核 #1 %.png"]
    assert {(user["stage_id"], user["step_id"]) for user in row["consumers"]} == {
        (sid, step) for sid in ("explore", "formal") for step in ("review", "index-only")
    }
    assert row["required_stages"] == ["explore", "formal"]
    assert row["path"] in data["stages"]["explore"]["keep_files"]
    assert data["stages"]["explore"]["decision"] == "candidate"
    assert data["stages"]["formal"]["decision"] == "retain"
    assert image.read_bytes() == b"synthetic original"


def test_index_mismatch_or_invalid_entry_protects_stage_without_hiding_valid_consumers(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SKILLS / "ui-test"))
    from scripts.ui_test_core.artifact_layout import ProjectLayout

    for sid, index in [
        ("mismatch", dict(stage="playwright", run_id="another", images=[dict(href="./other.png")])),
        ("invalid", dict(stage="playwright", run_id="invalid", images=[
            None, dict(href="./good.png", step_id="original"), dict(href="https://example.invalid/no.png"),
        ])),
    ]:
        run = ProjectLayout(tmp_path).reserve_run("playwright", sid)
        (run / "report.html").write_text("synthetic", encoding="utf8")
        (run / "good.png").write_bytes(b"fixture")
        write(run / "stage.json", dict(stage_id=sid, stage_type="playwright", status="failed",
              ended_at="2024-01-01T00:00:00Z", cases=[], report_ref=(run / "report.html").relative_to(tmp_path).as_posix()))
        write(run / "evidence-index.json", index)
    data = command(tmp_path, "preview")
    assert all(data["stages"][sid]["decision"] == "review" for sid in ("mismatch", "invalid"))
    assert not any(row.get("path", "").endswith("other.png") for row in data["issues"])
    assert any(c.get("step_id") == "original" for item in data["files"].values() for c in item["consumers"])
    assert any(i.get("reason") == "图片引用不在本地项目" for i in data["issues"])
