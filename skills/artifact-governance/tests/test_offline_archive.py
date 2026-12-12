"""Exercise approval, archiving and independent verification of a daily report."""
import base64
import hashlib
import html
import json
from pathlib import Path
from urllib.parse import quote

import pytest


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf8")


@pytest.fixture
def daily(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "ui-test"))
    from scripts.ui_test_core.artifact_layout import ProjectLayout
    from scripts.ui_test_core.execution_version import bind_exploration
    from scripts.ui_test_core.retention_preview import publish_preview
    from scripts.ui_test_core.stage_archive import approve, archive, verify_archive

    root = tmp_path / "project"
    root.mkdir()
    sid = "daily"
    run = ProjectLayout(root).reserve_run("midscene", sid)
    plan = bind_exploration(root, dict(node_id="plan", selected_plan={"read": True}))
    photo = run / "图 #1 %.png"
    photo.write_bytes(base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRqkAAAAASUVORK5CYII="))
    url = "./../../" + quote(photo.relative_to(root).as_posix())
    report = root / "report/消息/daily.html"
    report.parent.mkdir(parents=True)
    key = dict(case_id="A", branch_id="main", attempt_ref="1")
    identity = dict(stage="midscene", run_id=sid)
    obs = run / "observations.json"
    ref = obs.relative_to(root).as_posix()
    body = '<html><body>daily<section id="case-1"><header><h2>A</h2><strong>observed</strong></header>'
    steps, images = [], []
    for n, step in enumerate(("open", "read"), 1):
        sha = hashlib.sha256(photo.read_bytes()).hexdigest()
        anchor = f"case-1-step-{n}-image-1"
        steps.append(dict(step_id=step, images=[dict(path=photo.name, sha256=sha)]))
        meta = dict(**key, step_id=step, sha256=sha)
        images.append(dict(**meta, run_id=sid, href=url, anchor=anchor))
        encoded = html.escape(json.dumps(dict(**meta, path=url)))
        body += (f'<div id="{anchor}"><button data-image-metadata="{encoded}" data-image-path="{url}">'
                 f'<img src="{url}"></button></div>')
    images.append(dict(**key, run_id=sid, step_id="gap", anchor="case-1-step-3-image-1",
                       href=None, missing_reason="现场取图超时"))
    body += '<div id="case-1-step-3-image-1"><div class="ui-image-missing">现场取图超时</div></div>'
    report.write_text(body + "</section></body></html>", "utf8")
    case = dict(**key, status="observed")
    write(obs, dict(**identity, cases=[dict(**case, steps=steps)]))
    write(run / "execution-summary.json", dict(**identity, cases=[case]))
    write(run / "evidence-index.json", dict(**identity, images=images, cases=[dict(**key, source=obs.name)]))
    attempt = dict(attempt_ref="1", status="observed", version=plan["version"], binding=plan,
                   execution_ref=ref, evidence_ref=ref)
    write(run / "stage.json", dict(stage_id=sid, stage_type="midscene", status="observed",
          started_at=None, ended_at="2020-01-01T00:00:00Z", report_ref=report.relative_to(root).as_posix(),
          cases=[dict(case_id="A", branch_id="main", status="observed", attempts=[attempt])]))
    write(root / "governance-settings.json", dict(retention_days=0, recent_per_branch=0,
                                                  archive_destination=str(tmp_path / "media")))

    def package(after_approval=None):
        approval = approve(root, publish_preview(root).stem, [sid])
        if after_approval:
            after_approval()
        return json.loads(archive(root, approval.stem).read_bytes())["stages"][sid]

    return root, photo, report, package, verify_archive


def test_offline_module_report_resolves_shared_steps_and_original_gap(daily):
    root, photo, report, package, verify = daily
    result = package()
    assert result["status"] == "verified", result["reasons"]
    folder = Path(result["archive_dir"])
    root.rename(root.with_name("offline"))
    manifest = verify(folder)
    image = manifest["files"][photo.relative_to(root).as_posix()]
    assert {u["step_id"] for u in image["consumers"] if "step_id" in u} == {"open", "read"}
    view = (folder / "index.html").read_text("utf8")
    assert view.count(f'src="{image["archived_ref"]}"') == 2
    assert "现场取图超时" in view
    assert manifest["report_ref"] == report.relative_to(root).as_posix()


@pytest.mark.parametrize("scenario", ["replaced", "bad-index", "wrong-thumb"])
def test_daily_archive_identifies_unreleasable_step(daily, scenario):
    root, photo, report, package, verify = daily
    portable = root / "report/portable.html"
    portable.write_text('<img src="data:image/png;base64,' + base64.b64encode(photo.read_bytes()).decode() + '">')
    if scenario == "bad-index":
        path = photo.parent / "evidence-index.json"
        data = json.loads(path.read_bytes())
        data["images"][0]["sha256"] = "a" * 64
        write(path, data)
    if scenario == "wrong-thumb":
        other = photo.with_name("other.png")
        other.write_bytes(photo.read_bytes())
        report.write_text(report.read_text("utf8").replace(
            quote(photo.name) + '"></button>', 'other.png"></button>', 1), "utf8")
    result = package(lambda: photo.write_bytes(b"x" * photo.stat().st_size)) if scenario == "replaced" else package()
    assert result["status"] == "blocked" and result["release_paths"] == []
    message = json.dumps(result["reasons"], ensure_ascii=False)
    assert photo.name in message and "open" in message and "daily" in message, message
    assert portable.is_file() and report.is_file()
