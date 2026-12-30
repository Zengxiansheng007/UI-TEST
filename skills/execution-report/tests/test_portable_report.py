"""Read the selected registered report without repeating its stage."""
import base64
import hashlib
import json
from pathlib import Path
import re

import pytest

from scripts.ui_test_core.artifact_layout import ProjectLayout
from scripts.ui_test_core.catalog_delivery import catalog_delivery
from scripts.ui_test_core.suite import selected_suite

GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")


def published(root, stage="midscene", missing=False, auxiliary=False, lost=False):
    engine = selected_suite().load_package("execution-report")
    folder = ProjectLayout(root).reserve_run(stage, "R108")
    images = []
    for i, point in enumerate(("ordinary", "receipt", "receipt", "final")):
        source = folder / f"样本 #{i}.gif"
        pixels = GIF + bytes([i])
        source.write_bytes(pixels)
        images.append(dict(path=source.name, sha256=hashlib.sha256(pixels).hexdigest(),
                           point=point, object_ref="A", state_ref="accepted", preferred=i == 2))
    if auxiliary:
        images[0].update(point="locator", full_page=False, role="ordinary", support="context")
    if lost:
        images.append(dict(point="failure", path="lost.gif", sha256=hashlib.sha256(GIF).hexdigest()))
    if missing:
        images.append(dict(point="failure", missing_reason="capture-timeout"))
    case = dict(run_id="R108", case_id="A", branch_id="main", attempt_ref="1",
                status="failed", steps=[dict(step_id="S01", action="办理", status="failed", images=images)])
    cases = [case, dict(case, attempt_ref="2", status="passed",
                        steps=[dict(step_id="S02", status="passed", images=[images[3]])])]
    stamp = "2026-12-12T00:00:00Z"
    delivery = engine.publish_stage_report(stage, "R108", cases, folder, started_at=stamp)
    catalog_delivery(root, "R108", stage, cases, delivery, started_at=stamp, ended_at=stamp, status="passed")
    return engine, folder, Path(delivery["report_html"])


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
@pytest.mark.parametrize("lost", [False, True])
def test_keep_auxiliary_limit(tmp_path, stage, lost):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, daily = published(project, stage, missing=True, auxiliary=True)
    original = daily.read_bytes()
    if lost:
        (folder / "样本 #0.gif").rename(folder / "lost.gif")
    target = tmp_path / "copy.html"
    engine.export_portable(folder / "stage.json", target)
    data = engine.inspect_portable(target)
    assert data["missing"] == 1 + int(lost)
    row, = [item for item in data["images"] if item["point"] == "locator"]
    prefix = f'<div id="{row["anchor"]}"><p class="evidence-limit">辅助画面，不能证明本步结果。</p>'
    doc = target.read_text("utf8")
    assert original == daily.read_bytes() and prefix in original.decode()
    assert doc.count(prefix) == 1 and "capture-timeout" in doc
    if lost:
        assert prefix + '<p class="ui-image-missing">' in doc
        assert not row["href"] and "导出时原图丢失" in row["export_issue"]
    else:
        assert prefix + '<div class="ui-image-evidence">' in doc
        assert row["href"] == "#" + row["anchor"]
        assert row["sha256"] == hashlib.sha256(GIF + bytes([0])).hexdigest()


@pytest.mark.parametrize("change", ["step_id", "sha256", "href", "unknown-markup"])
def test_auxiliary_is_bound(tmp_path, change):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, daily = published(project, auxiliary=True)
    rows = json.loads((folder / "evidence-index.json").read_bytes())["images"]
    doc = daily.read_text("utf8")
    if change == "unknown-markup":
        doc = doc.replace("辅助画面，不能证明本步结果。", "未经识别的文字")
    else:
        row, = [item for item in rows if item["point"] == "locator"]
        row[change] = "other"
    with pytest.raises(ValueError, match="E_STAGE_PORTABLE_INDEX"):
        engine.portable_report.portable_document(doc, daily, folder, rows)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome", "playwright"])
def test_export_one_html_keeps_daily_index_and_registration_unchanged(tmp_path, stage):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, daily = published(project, stage)
    assert list((project / "report").rglob("*.html")) == [daily]
    assert "data:image/" not in daily.read_text("utf8")
    before = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    target = tmp_path / "审阅.html"
    for _ in range(2):
        result = engine.export_portable(folder / "stage.json", target)
        assert result["report_url"] == target.as_uri() and result["missing"] == 0
    assert set(tmp_path.iterdir()) == {project, target}
    assert before == {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    doc = target.read_text("utf8")
    assert 'content="portable"' in doc and '证据不全' not in doc
    assert '2 次尝试' in doc and 'failed · 失败' in doc and 'passed' in doc
    assert not re.search(r'<a href="(?!#)', doc)
    sources = re.findall(r'<img [^>]*src="data:image/gif;base64,([^"]+)"', doc)
    assert len(sources) == 5
    assert set(map(base64.b64decode, sources)) == {GIF + bytes([i]) for i in range(4)}
    assert doc.count('<figure ') == 3 and doc.count('<details class="ordinary-images">') == 1
    assert doc.split('<details class="sources">')[1].count('<img class="ui-image-thumb" ') == 1



def test_partial_delivery_distinguishes_capture_loss_and_substitution(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, daily = published(project, missing=True)
    original = daily.read_bytes()
    (folder / "样本 #0.gif").rename(folder / "unavailable.gif")
    wrong = GIF + b"wrong"
    (folder / "样本 #1.gif").write_bytes(wrong)
    target = tmp_path / "partial.html"
    result = engine.export_portable(folder / "stage.json", target)
    doc = target.read_text("utf8")
    assert result["missing"] == 3 and "证据不全" in doc
    for point, reason in [("ordinary", "导出时原图丢失"), ("receipt", "导出时原图内容不符"),
                          ("failure", "执行时缺图")]:
        assert f"S01 · {point} · {reason}" in doc
    assert "capture-timeout" in doc and "failed · 失败" in doc and "2 次尝试" in doc
    assert base64.b64encode(wrong).decode() not in doc
    assert len(re.findall(r'<img [^>]*src="data:image/gif;', doc)) == 3
    assert daily.read_bytes() == original


def test_export_never_overwrites_sources_or_follows_a_changed_index(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, daily = published(project)
    stage = folder / "stage.json"
    target = tmp_path / "review.html"
    with pytest.raises(ValueError, match="E_STAGE_PORTABLE_OUTPUT"):
        engine.export_portable(stage, daily)
    target.write_bytes(b"unrelated")
    with pytest.raises(ValueError, match="E_STAGE_PORTABLE_COLLISION"):
        engine.export_portable(stage, target)
    assert target.read_bytes() == b"unrelated"
    index = folder / "evidence-index.json"
    data = json.loads(index.read_bytes())
    data["images"][0]["sha256"] = data["images"][1]["sha256"]
    index.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError, match="E_STAGE_PORTABLE_INDEX"):
        engine.export_portable(stage, tmp_path / "index.html")
    assert not (tmp_path / "index.html").exists()
    daily.write_bytes(daily.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="E_STAGE_REPORT_DIGEST"):
        engine.export_portable(stage, tmp_path / "changed.html")
    assert not (tmp_path / "changed.html").exists()


@pytest.mark.parametrize("field", ["case_id", "branch_id", "attempt_ref", "step_id"])
@pytest.mark.parametrize("position", [0, 4])
def test_portable_refuses_changed_ownership_even_when_image_is_missing(tmp_path, field, position):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, _ = published(project, missing=True)
    index = folder / "evidence-index.json"
    data = json.loads(index.read_bytes())
    data["images"][position][field] = "other"
    index.write_text(json.dumps(data), encoding="utf8")
    (folder / "样本 #0.gif").rename(folder / "elsewhere.gif")
    target = tmp_path / "untrusted.html"
    with pytest.raises(ValueError, match="E_STAGE_PORTABLE_INDEX"):
        engine.export_portable(folder / "stage.json", target)
    assert not target.exists()


def test_unavailable_archived_original_is_distinct_from_a_capture_gap(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    engine, folder, _ = published(project, missing=True, lost=True)
    result = engine.export_portable(folder / "stage.json", tmp_path / "losses.html")
    data = engine.inspect_portable(result["report_html"])
    assert result["missing"] == 2
    assert {row["export_issue"] for row in data["images"] if "export_issue" in row} == {
        "归档原图遗失或无法读取 · image-unavailable", "执行时缺图 · capture-timeout"}
