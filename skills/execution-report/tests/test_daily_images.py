"""Exercise verified screenshots through the public report reader."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

import pytest

MAIN = Path(__file__).resolve().parents[2] / "ui-test"
GIF = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="
PIXELS = base64.b64decode(GIF.split(",")[1])
DIGEST = hashlib.sha256(PIXELS).hexdigest()


def test_rebuild_preserves_only_relative_originals_when_source_is_retired(tmp_path):
    stage = tmp_path / "临时" / "review"
    images = stage / "images"
    images.mkdir(parents=True)
    captures = []
    for num in (1, 2):
        capture_id = f"00000000-0000-0000-0000-{num:012d}"
        source = images / f"现场 #{num}.gif"
        info = dict(stage="midscene", run_id=stage.name, case_id="A", attempt_ref="1",
                    step_id="S", capture_id=capture_id, sha256=DIGEST)
        (images / f"{capture_id}.json").write_text(json.dumps(dict(info, path=str(source))))
        if num == 1:
            source.write_bytes(PIXELS)
            captures.append(dict(info, role="ordinary", path=str(source)))
        else:
            captures.append(dict(info, role="key", data_uri=GIF))
    case = dict(run_id=stage.name, case_id="A", attempt_ref="1", status="observed",
                steps=[dict(step_id="S", images=captures)])
    original = stage / "observations.json"
    original.write_text(json.dumps(dict(stage="midscene", run_id=stage.name, cases=[case])))
    before = original.read_bytes()
    output = tmp_path / "阅读 #1"
    process = subprocess.run([sys.executable, str(MAIN / "scripts/ui_test_suite.py"), "--suite", str(MAIN),
                              "execution-report", "--observations", str(original), "--output", str(output)],
                             capture_output=True)
    assert process.returncode == 0, process.stderr
    assert original.read_bytes() == before
    stage.rename(tmp_path / "isolated")
    report = Path(json.loads(process.stdout)["report_html"])
    document = report.read_text("utf8")
    assert "data:image/" not in document and GIF.split(",")[1] not in document
    sources = re.findall(r'<img [^>]*src="([^"]+)"', document)
    assert len(sources) == 2
    for url in sources:
        assert ":" not in url and not url.startswith(("/", chr(92)))
        assert (report.parent / unquote(url)).read_bytes() == PIXELS
    index = json.loads((output / "evidence-index.json").read_bytes())
    assert [row["step_id"] for row in index["images"]] == ["S", "S"]
    assert {row["href"] for row in index["images"]} == set(sources)


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome", "playwright"])
def test_daily_reuses_verified_run_images_and_retains_each_state(stage, tmp_path):
    from scripts.ui_test_core.stage_delivery import report_engine
    _, engine = report_engine()
    from scripts.ui_test_core.artifact_layout import ProjectLayout
    target = ProjectLayout(tmp_path).run_dir(stage, "stage")
    target.mkdir(parents=True)
    source = target / "凭据 #1 %.gif"
    source.write_bytes(PIXELS)
    capture = dict(path=source.name, sha256=DIGEST, object_ref="A", observation="accepted")
    step = dict(step_id="S", status="failed", images=[
        dict(capture, point=point, caption=point) for point in
        ("pre_submit", "receipt", "final", "query", "author", "failure", "ordinary")])
    case = dict(run_id="stage", case_id="C", branch_id="B", attempt_ref="1", status="failed", steps=[step])
    delivery = engine.publish_stage_report(stage, "stage", [case], target)
    report = Path(delivery["report_html"])
    text = report.read_text("utf8")
    assert text.count("<figure ") == 6 and text.count('<details class="ordinary-images">') == 1
    index = json.loads(Path(delivery["evidence_index"]).read_bytes())
    for entry in index["images"]:
        assert (report.parent / unquote(entry["href"])).resolve() == source
        assert entry["branch_id"] == "B" and entry["attempt_ref"] == "1"
        assert entry["href"] in text and entry["href"].isascii() and "#" not in entry["href"]
    assert not (target / "review-images").exists()
    assert "data:image/" not in text
    sys.path.insert(0, str(MAIN.parent / "ui-test-execution-report/scripts"))
    from validate_execution_report_skill import validate_image_viewer
    assert not validate_image_viewer(report)
    source.rename(tmp_path / "gone.gif")
    assert validate_image_viewer(report)
    assert report.read_text("utf8") == text


def test_rejects_changed_source_or_foreign_attempt_without_replacing_a_report(tmp_path):
    from scripts.ui_test_core.stage_delivery import report_engine
    _, engine = report_engine()
    path = tmp_path / "proof.gif"
    path.write_bytes(PIXELS)
    image = dict(path=str(path), sha256=DIGEST, attempt_ref="first")
    step = dict(step_id="S", status="unknown", images=[image])
    case = dict(run_id="r", case_id="C", attempt_ref="first", status="unknown", steps=[step])
    delivery = engine.publish_stage_report("playwright", "r", [case], tmp_path)
    report = Path(delivery["report_html"])
    before = report.read_bytes()
    with pytest.raises(ValueError, match="E_STAGE_IMAGE_IDENTITY"):
        engine.publish_stage_report("playwright", "r", [dict(case, attempt_ref="next")], tmp_path)
    path.write_bytes(b"GIF89a conflicting bytes")
    with pytest.raises(ValueError, match="E_UI_IMAGE_HASH_MISMATCH"):
        engine.publish_stage_report("playwright", "r", [case], tmp_path)
    assert report.read_bytes() == before


def test_relative_capture_is_verified_against_record_location_and_view_metadata_omits_bytes(tmp_path):
    from scripts.ui_test_core.suite import selected_suite
    owner = selected_suite().load_package("execution-report")
    run = tmp_path / "r"
    folder = run / "images"
    folder.mkdir(parents=True)
    capture_id = "235f7413-ccc0-4f50-8409-6cbfa2dfc059"
    image = dict(stage="midscene", run_id="r", case_id="C", attempt_ref="a", step_id="S",
                 sha256=DIGEST, capture_id=capture_id, path="images/read.gif")
    (folder / (capture_id + ".json")).write_text(json.dumps(image))
    (run / image["path"]).write_bytes(PIXELS)
    case = dict(run_id="r", case_id="C", attempt_ref="a", status="observed",
                steps=[dict(step_id="S", images=[dict(image, metadata={"data_uri": GIF})])])
    observations = run / "observations.json"
    observations.write_text(json.dumps(dict(stage="midscene", run_id="r", cases=[case])))
    delivery = owner.rebuild(observations, None, tmp_path / "new")
    assert "data:image/" not in Path(delivery["report_html"]).read_text("utf8")
    assert json.loads(Path(delivery["evidence_index"]).read_bytes())["images"][0]["href"]


@pytest.mark.parametrize("shared", [False, True])
def test_different_writes_need_real_state_identity_to_share_a_key_image(tmp_path, shared):
    from scripts.ui_test_core.stage_delivery import report_engine
    _, engine = report_engine()
    stage = tmp_path / "r"
    folder = stage / "images"
    folder.mkdir(parents=True)
    steps = []
    for index, name in enumerate(("approve", "send"), 1):
        path = folder / (name + ".gif")
        path.write_bytes(PIXELS if index == 1 else PIXELS.replace(b"\xff\xff\xff", b"\xff\x00\x00"))
        key = f"00000000-0000-0000-0000-{index:012d}"
        image = dict(stage="midscene", run_id="r", case_id="A", step_id=name, attempt_ref="once",
                     object_ref="A7", point="receipt", moment_ref="receipt", observation="tool returned",
                     caption=name, role="key", full_page=True, capture_id=key, preferred=index == 2,
                     path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        if shared:
            image["state_ref"] = "A7-approved-version-2"
        (folder / (key + ".json")).write_text(json.dumps(image))
        steps.append(dict(step_id=name, status="passed", action=name, images=[image]))
    case = dict(case_id="A", attempt_ref="once", status="observed", run_id="r", steps=steps)
    observations = stage / "observations.json"
    observations.write_text(json.dumps(dict(stage="midscene", run_id="r", cases=[case])))
    daily = engine.publish_stage_report("midscene", "r", [case], stage)
    from scripts.ui_test_core.suite import selected_suite
    rebuilt = selected_suite().load_package("execution-report").rebuild(observations, None, tmp_path / "review")
    for delivery in (daily, rebuilt):
        html = Path(delivery["report_html"]).read_text("utf8")
        rows = json.loads(Path(delivery["evidence_index"]).read_bytes())["images"]
        assert [r["step_id"] for r in rows] == ["approve", "send"]
        assert rows[0]["sha256"] != rows[1]["sha256"]
        assert html.count("<figure ") == (1 if shared else 2)
        for i, row in enumerate(rows, 1):
            anchor = f"case-1-step-{i}-image-1"
            assert html.count(f'id="{anchor}"') == 1
            if i == 2 or not shared:
                figure = html.split(f'<figure id="{anchor}">')[1].split("</figure>")[0]
                assert row["href"] in figure
        assert ('href="#case-1-step-2-image-1">查看同一状态代表图' in html) is shared


def test_multiline_readback_and_caption_survive_without_a_spurious_case_reason(tmp_path):
    from scripts.ui_test_core.stage_delivery import report_engine
    _, engine = report_engine()
    path = tmp_path / "page.gif"
    path.write_bytes(PIXELS)
    text = "Row A\n  Row B <tag>"
    image = dict(point="receipt", caption=text, sha256=DIGEST, path=str(path))
    step = dict(step_id="S", status="passed", actual_result=text, images=[image],
                page_result=dict(actual="Before  " + text))
    case = dict(run_id="r", case_id="A", attempt_ref="once", status="passed",
                reason=None, final_passed=True, steps=[step])
    delivery = engine.publish_stage_report("midscene", "r", [case, dict(case, case_id="B", reason="A < B")], tmp_path)
    html = Path(delivery["report_html"]).read_text("utf8")
    assert "<p>None</p>" not in html and "<p>A &lt; B</p>" in html
    for element in ("dd", "figcaption"):
        assert f"<{element}>Row A\n  Row B &lt;tag&gt;</{element}>" in html
    assert "<dd>Before  Row A\n  Row B &lt;tag&gt;</dd>" in html
    assert "dd,figcaption{white-space:pre-wrap;overflow-wrap:anywhere" in html
