"""Stage-level quality is independent of the original business verdict."""
import base64
import hashlib
import json
from pathlib import Path

import pytest


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome"])
def test_ten_verified_cases_one_missing_picture(stage, tmp_path):
    from scripts.ui_test_core.stage_delivery import report_engine
    _, engine = report_engine()
    bitmap = tmp_path / "accepted.gif"  # Fixture for previously reviewed page captures
    bitmap.write_bytes(base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="))
    cases = []
    for n in range(10):
        owner = dict(case_id=f"item-{n}", branch_id="main", run_id="r", attempt_ref="one")
        img = dict(owner, step_id="check", object_ref=f"T{n}", point="query", full_page=True)
        if n == 9:
            img.update(missing_reason="disk full")
        else:
            img.update(path=str(bitmap), capture_id=str(n), captured_at="2026-12-13T10:30:00Z",
                       sha256=hashlib.sha256(bitmap.read_bytes()).hexdigest())
        step = dict(step_id="check", action="read", status="passed", page_result={"actual": f"T{n}"},
                    images=[img])
        cases.append(dict(owner, progress="complete", attempt_progress="complete", status="observed",
                          final_passed=True, steps=[step]))
    report = engine.publish_stage_report(stage, "r", cases, tmp_path)
    html = Path(report["report_html"]).read_text(encoding="utf8")
    assert "业务通过 10 · 截图待补 1 例 · 报告质量未通过" in html
    quality = json.loads(Path(report["execution_summary"]).read_bytes())["page_quality"]
    assert quality["missing_cases"] == 1 and quality["missing_steps"] == 1
    assert quality["business_passed"] == 10 and quality["status"] == "incomplete"


def test_rebuild_will_not_admit_a_revisit_for_an_unrelated_request(tmp_path):
    from scripts.ui_test_core.suite import selected_suite
    owner = selected_suite().load_package("execution-report")
    folder = tmp_path / "r"
    folder.mkdir()
    source = folder / "observations.json"
    row = dict(case_id="c", branch_id="branch", attempt_ref="one", status="observed",
               run_id="r", steps=[dict(step_id="check", action="read", images=[])])
    source.write_text(json.dumps(dict(stage="midscene", run_id="r", cases=[row])))
    (folder / "revisit-other.json").write_text("{}")
    with pytest.raises(ValueError, match="REVISIT"):
        owner.rebuild(source, None, tmp_path / "rebuilt")
