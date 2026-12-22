"""Fresh, controlled observations. No reviewer result here is an independent opinion."""
import hashlib
import json
from pathlib import Path

import pytest

from test_appearance_review import fixture_opinion
from test_daily_images import GIF
from ui_test_core.suite import selected_suite


def in_place(tmp_path, mode="valid"):
    import base64
    engine = selected_suite().load_package("execution-report")
    source = tmp_path / "r"
    folder = source / "images"
    folder.mkdir(parents=True)
    owner = dict(stage="midscene", run_id="r", case_id="C", branch_id="b", attempt_ref="one", step_id="s")
    common = dict(owner, object_ref="A", point="query", full_page=True, moment_ref="query",
                  document_time_origin=7, support="direct")
    first = dict(common, request_id="11d334c8-3eac-45af-bb80-6c77faff12e5", missing_reason="empty",
                 requested_at="2026-12-13T12:00:00Z", onsite=dict(decision="retake", reason="empty",
                 at="2026-12-13T12:00:01Z", repair="restored", repaired_at="2026-12-13T12:00:02Z"))
    second = dict(common, request_id="27ef3c20-b2b4-4d98-85a3-c04eae09dc7e",
                  captured_at="2026-12-13T12:00:03Z", original_origin=7,
                  repair_of=first["request_id"], visual_review=dict(context="A", at="2026-12-13T12:00:04Z"))
    if mode == "neighbor":
        second["repair_of"] = "another"
    elif mode == "other-document":
        second["document_time_origin"] = 8
    elif mode == "different-observation":
        first["observation"], second["observation"] = "草稿", "已发布"
    elif mode == "changed-state":
        first["state_ref"], second["state_ref"] = "v1", "v2"
    elif mode == "receipt":
        first["point"] = second["point"] = "receipt"
    elif mode == "no-repair":
        second.pop("repair_of")

    def store(image, cid):
        raw = base64.b64decode(GIF.split(",")[1])
        path = folder / (cid + ".gif")
        if mode == "narrow":
            import struct
            import zlib
            def chunk(name, data):
                return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
            w, h = (2, 39) if image is first else (400, 600)
            raw = (bytes.fromhex("89504e470d0a1a0a") +
                   chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                   chunk(b"IDAT", zlib.compress(b"".join(bytes([0]) + bytes([n % 255, 87, 96]) * w
                                                         for n in range(h)))) + chunk(b"IEND", b""))
            path = path.with_suffix(".png")
            image.update(width=w, height=h)
        path.write_bytes(raw)
        image.update(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), capture_id=cid)
        path.with_suffix(".json").write_text(json.dumps(image), "utf8")

    if mode == "narrow":
        first["missing_reason"] = first["onsite"]["reason"] = "整页过窄，无法核对"
    if mode in ("narrow", "rejected"):
        store(first, "cf7accd0-924a-470f-ba08-3137b292c247")
    store(second, "b162990e-b829-41f9-9d62-649660d98713")
    second["onsite"] = dict(decision="verified")
    step = dict(step_id="s", action="read", status="passed", images=[first, second])
    if mode == "original-time":
        step["evidence_required"] = "original-page"
    case = dict(run_id="r", case_id="C", branch_id="b", attempt_ref="one", status="observed", steps=[step])
    batch = dict(stage="midscene", run_id="r", cases=[case])
    if mode != "unsealed":
        (source / ".midscene-projection.sha256").write_bytes(hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest().encode())
    (source / "observations.json").write_text(json.dumps(batch), "utf8")
    delivery = engine.rebuild(source / "observations.json", None, tmp_path / "out")
    fmt = engine.prepare_appearance_review(delivery, tmp_path / "fmt")
    biz = engine.prepare_business_review(delivery, tmp_path / "biz")
    return engine, delivery, json.loads(Path(fmt["input"]).read_bytes()), json.loads(Path(biz["blind"]).read_bytes())


def test_two_readers_keep_the_failure_and_require_an_explicit_repair_link(tmp_path):
    engine, delivery, task, blind = in_place(tmp_path)
    first, retake = task["images"]
    assert not first["href"] and first["history"]["repair_anchor"] == retake["anchor"]
    assert blind["steps"][0]["images"][0]["history"] == first["history"]
    assert blind["steps"][0]["images"][1]["anchor"] == retake["anchor"]
    opinion = fixture_opinion(task)
    old, new = opinion["images"]
    landmarks = dict(head="title text", tail="final row")
    new.update(original=landmarks, viewer=landmarks, comparison="same")
    submit = lambda: engine.complete_appearance_review(delivery, tmp_path / "fmt", opinion, reviewer="double")
    with pytest.raises(ValueError, match="REPAIR"):
        submit()
    old.update(repair_anchor="neighbor")
    with pytest.raises(ValueError, match="REPAIR"):
        submit()
    old.update(repair_anchor=retake["anchor"])
    result = submit()
    assert result["state"] == "checked" and result["coverage"]["images"] == 1
    assert result["reviewed_repairs"] == [first["anchor"]]


@pytest.mark.parametrize("mode", ["neighbor", "other-document", "changed-state", "different-observation",
                                  "receipt", "no-repair", "unsealed", "rejected", "original-time"])
def test_unresolved_and_rejected_originals_are_not_reclassified(tmp_path, mode):
    engine, delivery, task, blind = in_place(tmp_path, mode)
    first = task["images"][0]
    assert not first.get("history") and not blind["steps"][0]["images"][0].get("history")
    if mode == "rejected":
        assert Path(first["rejected_original"]).is_file()
        assert blind["steps"][0]["images"][0]["rejected_file"]
    with pytest.raises(ValueError, match="MISSING"):
        engine.complete_appearance_review(delivery, tmp_path / "fmt", fixture_opinion(task), reviewer="double")


def test_historical_link_never_exempts_the_replacement_from_visual_review(tmp_path):
    engine, delivery, task, blind = in_place(tmp_path)
    answer = fixture_opinion(task)
    first, replacement = answer["images"]
    first.update(repair_anchor=replacement["anchor"])
    result = engine.complete_appearance_review(delivery, tmp_path / "fmt", answer, reviewer="double")
    assert result["state"] == "incomplete" and result["gaps"] == [replacement["anchor"]]
    assert result["coverage"]["images"] == 0


def test_an_index_annotation_cannot_turn_a_neighbor_into_a_repair(tmp_path):
    from importlib import import_module
    engine, delivery, task, blind = in_place(tmp_path, "neighbor")
    version = import_module(engine.__name__ + ".business_review").review_version
    path = Path(delivery["evidence_index"])
    index = json.loads(path.read_bytes())
    first, other = index["images"]
    first.update(history={"repair_anchor": other["anchor"]})
    other.update(repair_of=first["request_id"])
    path.write_text(json.dumps(index), "utf8")
    delivery["review_version"] = version(Path(delivery["report_html"]).read_bytes().decode(), index,
                                          json.loads(Path(delivery["execution_summary"]).read_bytes()))
    packet = engine.prepare_appearance_review(delivery, tmp_path / "new")
    assert "history" not in json.loads(Path(packet["input"]).read_bytes())["images"][0]


@pytest.mark.parametrize("kind", ["confirmed", "unseen", "source"])
def test_narrow_original_requires_real_inspection_and_a_separately_checked_onsite_repair(tmp_path, kind):
    engine, delivery, task, blind = in_place(tmp_path, "narrow")
    first, replacement = task["images"]
    assert Path(first["rejected_original"]).is_file() and not first["href"]
    assert first["history"]["repair_anchor"] == replacement["anchor"]
    assert "file" not in blind["steps"][0]["images"][0]
    answer = fixture_opinion(task)
    old, current = answer["images"]
    old.update(repair_anchor=replacement["anchor"], viewer=None, comparison="unseen")
    submit = lambda: engine.complete_appearance_review(delivery, tmp_path / "fmt", answer, reviewer="double")
    with pytest.raises(ValueError, match="REPAIR"):
        submit()
    old.update(original=dict(head="窄条上缘深绿", tail="底部只余细线"))
    old.pop("repair_anchor")
    with pytest.raises(ValueError, match="REPAIR"):
        submit()
    old.update(repair_anchor=replacement["anchor"])
    if kind != "unseen":
        marks = dict(head="任务标题", tail="详情页尾")
        current.update(original=marks, viewer=marks, comparison="same", result="ok" if kind == "confirmed" else "source")
    result = submit()
    assert result["state"] == {"confirmed": "checked", "unseen": "incomplete", "source": "issues"}[kind]
    assert result["reviewed_rejected"] == [old["anchor"]]
    assert result["coverage"]["images"] == int(kind != "unseen")


def test_unreadable_projection_keeps_the_gap_in_both_reviews(tmp_path, monkeypatch):
    read = Path.read_bytes

    def unavailable(path):
        if path.name == ".midscene-projection.sha256":
            raise PermissionError("unavailable")
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", unavailable)
    _, _, task, blind = in_place(tmp_path)
    assert not task["images"][0].get("history")
    assert not blind["steps"][0]["images"][0].get("history")
