"""T03: unsealed display projections cannot assert automatic monitoring."""
import json
from pathlib import Path

import pytest

from test_monitoring import chrome, monitored


@pytest.mark.parametrize("mode", ["direct", "historical"])
def test_unverified_projection_is_not_standard(tmp_path, mode):
    from ui_test_core.suite import selected_suite
    reporter = selected_suite().load_package("execution-report")
    plan, receipt = monitored()
    batch = chrome["build_batch"](tmp_path, plan, "approved", receipt)
    batch["observation_version"] = 1
    output = tmp_path / batch["run_id"]
    output.mkdir()
    if mode == "historical":
        source = output / "observations.json"
        raw = json.dumps(batch).encode()
        source.write_bytes(raw)
        delivery = reporter.rebuild(source, None, tmp_path / "copy")
        assert source.read_bytes() == raw
    else:
        delivery = reporter.deliver_observations(selected_suite(), batch, output, require_product=False)
        material = json.loads(Path(delivery["observations"]).read_bytes())
        assert material["cases"][0]["steps"][0]["monitoring"]["source"] != "standard"
    report = Path(delivery["report_html"]).read_text(encoding="utf8")
    assert "标准步骤回执" not in report
    assert "来源冲突" in report and "未监测 3" in report
    assert "Expected title" in report
