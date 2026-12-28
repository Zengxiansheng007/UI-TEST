"""#198. Read the actual delivery and its relocated copy, using only offline receipts."""
from pathlib import Path
import runpy
import shutil

import pytest

from ui_test_core.suite import selected_suite

actors = runpy.run_path(str(Path(__file__).with_name("test_task_actor.py")))
load = actors["load"]


@pytest.mark.parametrize("route,other", [("chrome", "midscene"), ("midscene", "chrome")])
def test_task_delivery_retains_stop_and_external_writes_after_relocation(tmp_path, monkeypatch, route, other):
    project = tmp_path / "project"
    project.mkdir()
    folder, _, _, _ = actors["prepare"](project, monkeypatch, route, other)
    record = load(folder / "stage.json")
    daily = project / record["report_ref"]
    original = daily.read_text("utf8")
    assert original.index('id="segment-results"') < original.index('id="acceptance"')
    assert 'id="task-progress"' in original and "单次连续完成 · 否" in original
    assert "累计写入 · 0 次" in original
    sealed = (folder / "observations.json").read_bytes()
    clone = tmp_path / "copy"
    shutil.copytree(project, clone)
    folder = clone / folder.relative_to(project)
    stage = folder / "stage.json"
    reports = selected_suite().load_package("execution-report")
    reports.rebuild_daily(stage)
    doc = (clone / record["report_ref"]).read_text("utf8")
    assert "累计写入 · 6 次" in doc and "他方代办" in doc
    assert "单次连续完成 · 否" in doc and "E_TEST_STOP" in doc
    assert 'id="task-writes"' in doc and 'id="task-sources"' in doc
    progress = load(folder / "execution-summary.json")["task_progress"]
    assert len(progress["writes"]) == 6 and not progress["independent"]
    assert progress["segments"][1]["external"] is True
    assert (folder / "observations.json").read_bytes() == sealed
    assert daily.read_text("utf8") == original
    from ui_test_core.workflow import owned
    catalog = selected_suite().load_package("run-catalog")
    lookup = owned(selected_suite(), "run-catalog", "lookup").lookup
    for _ in range(2):
        catalog.refresh_catalog(clone)
        result = lookup(clone, stage="owner", read_only=True)
        assert result["matches"][0]["task_progress"] == progress
    portable = tmp_path / "offline.html"
    reports.export_portable(stage, portable)
    offline = portable.read_text("utf8")
    assert "累计写入 · 6 次" in offline and "他方代办" in offline
    assert "interactive-" in offline and 'href="../' not in offline
