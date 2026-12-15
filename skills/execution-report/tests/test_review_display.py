"""Offline presentation boundaries. All synthetic replies below are contract fixtures."""
from pathlib import Path
import hashlib
import json

from test_decisions import deliver, sample
from ui_test_core.suite import selected_suite


def registered(tmp_path):
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    row = sample(1, verdict=None)
    row["steps"][0]["expected_result"] = "原始预期值"
    delivery = deliver(suite, tmp_path / "product", [row], "midscene")
    return engine, Path(delivery["stage_record"]), Path(delivery["report_html"])


def test_revision_is_outside_the_hero_and_located_at_the_exact_step(tmp_path):
    engine, stage, page = registered(tmp_path)
    for n in (1, 2):
        version = engine.review_status(stage)["version"]
        engine.rebuild_daily(stage, amendment=dict(version=version, anchor="case-1-step-1",
                             expected_result=f"更正值 {n}", basis=f"离线样本 <修订> {n}"))
    for source in (page, Path(engine.export_portable(stage, tmp_path / "copy.html")["report_html"])):
        doc = source.read_text("utf8")
        assert "复核预期修订" not in doc.split("</header>", 1)[0]
        assert 'id="expectation-history"' in doc and 'href="#case-1-step-1"' in doc
        step = doc.split('<li id="case-1-step-1"', 1)[1].split("</li>", 1)[0]
        assert "执行时预期" in step and "原始预期值" in step and "执行原判" in step
        assert "本版复核预期" in step and "更正值 2" in step and "更正值 1" not in step
        assert "离线样本 &lt;修订&gt; 2" in step and 'href="#expectation-history"' in step


def test_daily_and_export_distinguish_two_decision_histories(tmp_path):
    engine, stage, page = registered(tmp_path)
    first = page.read_text("utf8")
    assert "原异常答复 0 次" in first and "业务复判裁决 0 次" in first
    # Keep a legacy daily edition byte-for-byte unchanged while exporting it.
    legacy = first.replace("原异常答复 0 次", "用户决定 0 次").encode()
    page.write_bytes(legacy)
    record = json.loads(stage.read_bytes())
    record["report_owner"]["sha256"] = hashlib.sha256(legacy).hexdigest()
    stage.write_text(json.dumps(record), "utf8")
    packed = tmp_path / "copy.html"
    engine.export_portable(stage, packed)
    doc = packed.read_text("utf8")
    assert "用户决定 0 次" not in doc and "原异常答复 0 次" in doc
    assert "业务复判裁决 0 次" in doc and page.read_bytes() == legacy
