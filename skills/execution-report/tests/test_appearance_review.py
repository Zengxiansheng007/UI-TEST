"""Presentation checks consume a real delivery. Opinions here are controlled doubles."""
import json
from pathlib import Path

import pytest

from test_business_review import publish


def test_same_version_delivered_to_separate_readers(tmp_path):
    engine, delivery = publish(tmp_path)
    prior = {key: Path(delivery[key]).read_bytes() for key in
             ("report_html", "evidence_index", "execution_summary", "observations")}
    business = engine.prepare_business_review(delivery, tmp_path / "business")
    packet = engine.prepare_appearance_review(delivery, tmp_path / "appearance")
    task = json.loads(Path(packet["input"]).read_bytes())
    assert task["version"] == business["version"] == delivery["review_version"]
    assert task["report_html"] == delivery["report_html"]
    assert task["evidence_index"] == delivery["evidence_index"]
    assert task["cases"][0]["attempt_ref"] == "1"
    assert task["steps"][0]["anchor"] == "case-1-step-1"
    assert all(Path(delivery[k]).read_bytes() == raw for k, raw in prior.items())
    Path(delivery["report_html"]).write_bytes(prior["report_html"] + b" ")
    with pytest.raises(ValueError, match="VERSION"):
        engine.prepare_appearance_review(delivery, tmp_path / "other")


def fixture_opinion(task):
    def row(anchor):
        return dict(anchor=anchor, result="ok", basis="合成替身，仅检查契约")
    return dict(version=task["version"],
                checks=[row(k) for k in ("structure", "counts", "order", "attempts", "filter",
                                          "viewer", "focus", "index")],
                **{k: [row(item["anchor"]) for item in task[k]] for k in ("cases", "steps", "images")})


def test_missing_coverage_is_visible_and_opinions_cannot_be_overwritten(tmp_path):
    engine, delivery = publish(tmp_path)
    folder = tmp_path / "review"
    packet = engine.prepare_appearance_review(delivery, folder)
    task = json.loads(Path(packet["input"]).read_bytes())
    first = fixture_opinion(task)

    def submit(answer):
        return engine.complete_appearance_review(delivery, folder, answer, reviewer="offline-double")

    with pytest.raises(ValueError, match="OPINION"):
        submit(dict(first, version="older"))
    with pytest.raises(ValueError, match="COVERAGE"):
        submit(dict(first, checks=list(reversed(first["checks"]))))
    with pytest.raises(ValueError, match="COVERAGE"):
        submit(dict(first, steps=first["steps"] * 2))
    first["steps"][0].update(result="source", basis="应有整页未取得")
    first["checks"][5].update(result="unseen", basis="无图，未实际查看")
    result = submit(first)
    assert result["opinion"] == first
    assert result["state"] == "issues"
    assert result["coverage"]["checks"] == 7 and result["coverage"]["steps"] == 1
    assert result["gaps"] == ["viewer", "case-1-step-1"]
    assert result["action"] == "collection"
    assert result == submit(first)
    with pytest.raises(ValueError, match="CONFLICT"):
        submit(fixture_opinion(task))
    assert json.loads((folder / "appearance.json").read_bytes()) == result



def test_only_a_regenerated_same_source_can_be_rechecked(tmp_path):
    engine, delivery = publish(tmp_path)
    first = tmp_path / "first"
    source_html = Path(delivery["report_html"])
    before = source_html.read_bytes()
    packet = engine.prepare_appearance_review(delivery, first)
    opinion = fixture_opinion(json.loads(Path(packet["input"]).read_bytes()))
    opinion["checks"][-1].update(result="display", basis="索引跳转至错误位置")
    engine.complete_appearance_review(delivery, first, opinion, reviewer="double")
    sealed = (first / "appearance.json").read_bytes()
    retry = engine.prepare_appearance_recheck(delivery, first, tmp_path / "recheck")
    assert retry["version"] != delivery["review_version"]
    assert source_html.read_bytes() == before
    assert sealed == (first / "appearance.json").read_bytes()
    target = Path(retry["input"]).parent
    with pytest.raises(ValueError, match="OPINION"):
        engine.complete_appearance_review(retry["delivery"], target, opinion, reviewer="double")
    updated = fixture_opinion(json.loads(Path(retry["input"]).read_bytes()))
    result = engine.complete_appearance_review(retry["delivery"], target, updated, reviewer="double")
    assert result["previous"]["version"] == delivery["review_version"]
    assert result["state"] == "checked"
    assert (first / "appearance.json").read_bytes() == sealed


def test_collection_fault_does_not_create_a_new_report(tmp_path):
    engine, delivery = publish(tmp_path)
    first = tmp_path / "first"
    packet = engine.prepare_appearance_review(delivery, first)
    opinion = fixture_opinion(json.loads(Path(packet["input"]).read_bytes()))
    opinion["steps"][0].update(result="source", basis="源图无法定位对象")
    engine.complete_appearance_review(delivery, first, opinion, reviewer="double")
    with pytest.raises(ValueError, match="COLLECTION"):
        engine.prepare_appearance_recheck(delivery, first, tmp_path / "recheck")
    assert not (tmp_path / "recheck").exists()


def test_recheck_cannot_lose_first_review_binding(tmp_path):
    engine, delivery = publish(tmp_path)
    first = tmp_path / "initial"
    packet = engine.prepare_appearance_review(delivery, first)
    opinion = fixture_opinion(json.loads(Path(packet["input"]).read_bytes()))
    opinion["checks"][1].update(result="display", basis="总数不一致")
    engine.complete_appearance_review(delivery, first, opinion, reviewer="double")
    retry = engine.prepare_appearance_recheck(delivery, first, tmp_path / "updated")
    target = Path(retry["input"]).parent
    updated = fixture_opinion(json.loads(Path(retry["input"]).read_bytes()))
    (target / "previous.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="PREVIOUS"):
        engine.complete_appearance_review(retry["delivery"], target, updated, reviewer="double")
    assert not (target / "appearance.json").exists()


def test_missing_original_cannot_be_checked_or_display_only(tmp_path):
    from ui_test_core.suite import selected_suite
    engine = selected_suite().load_package("execution-report")
    step = dict(step_id="Q", action="查看条目", status="passed",
                images=[dict(point="query", full_page=True, missing_reason="采集未完成")])
    case = dict(case_id="X", branch_id="branch", attempt_ref="2", run_id="run",
                status="observed", steps=[step])
    delivery = engine.publish_stage_report("midscene", "run", [case], tmp_path / "source")
    folder = tmp_path / "review"
    task = engine.prepare_appearance_review(delivery, folder)
    opinion = fixture_opinion(json.loads(Path(task["input"]).read_bytes()))
    for kind in ("ok", "display"):
        opinion["images"][0]["result"] = kind
        with pytest.raises(ValueError, match="MISSING"):
            engine.complete_appearance_review(delivery, folder, opinion, reviewer="double")
    opinion["images"][0]["result"] = "unseen"
    result = engine.complete_appearance_review(delivery, folder, opinion, reviewer="double")
    assert result["state"] == "incomplete"
    assert result["coverage"]["images"] == 0
    assert result["gaps"] == ["case-1-step-1-image-1"]


def visual_delivery(tmp_path, stage="midscene"):
    from ui_test_core.suite import selected_suite
    from test_daily_images import DIGEST, GIF

    engine = selected_suite().load_package("execution-report")
    image = dict(point="query", data_uri=GIF, sha256=DIGEST)
    step = dict(step_id="P", status="passed", action="查单据", images=[image])
    case = dict(case_id="N", run_id="run", branch_id="b", attempt_ref="2", status="passed", steps=[step])
    delivery = engine.publish_stage_report(stage, "run", [case], tmp_path / "report")
    directory = tmp_path / "handoff"
    packet = engine.prepare_appearance_review(delivery, directory)
    task = json.loads(Path(packet["input"]).read_bytes())
    return engine, delivery, directory, task


def test_file_only_or_scroll_metrics_cannot_certify_rendered_content(tmp_path):
    engine, delivery, folder, task = visual_delivery(tmp_path)
    answer = fixture_opinion(task)
    answer["images"][0]["basis"] = "原文件有底部，缩放 125%，滚动到底部"
    result = engine.complete_appearance_review(delivery, folder, answer, reviewer="double")
    assert result["state"] == "incomplete" and result["action"] == "review"
    assert result["coverage"]["images"] == 0
    assert result["gaps"] == ["case-1-step-1-image-1"]
    assert result["opinion"] == answer
    assert result["unseen"] == result["gaps"]


@pytest.mark.parametrize("stage", ["midscene", "explore-chrome", "playwright"])
def test_rendered_landmarks_and_source_are_separate_same_version_facts(tmp_path, stage):
    engine, delivery, folder, task = visual_delivery(tmp_path, stage)
    assert task["review_protocol"] == "appearance-v2"
    assert all(word in task["instructions"] for word in ("放大", "原图", "head", "tail", "viewer", "comparison"))
    assert delivery["review_version"] == task["version"]
    answer = fixture_opinion(task)
    image = answer["images"][0]
    original = dict(head="单据标题", tail="确认记录")
    image.update(original=original, viewer=dict(head="单据标题", tail="全黑区域"), comparison="different")
    with pytest.raises(ValueError, match="COMPARISON"):
        engine.complete_appearance_review(delivery, folder, answer, reviewer="double")
    image.update(result="display", basis="实际弹窗中未见确认记录，底部为纯黑")
    result = engine.complete_appearance_review(delivery, folder, answer, reviewer="double")
    assert result["issues"] == [image["anchor"]] and not result["gaps"]
    assert result["action"] == "regenerate" and result["coverage"]["images"] == 1
    assert result["opinion"] == answer
    assert result["version"] == delivery["review_version"]
    assert result["review_protocol"] == task["review_protocol"]

@pytest.mark.parametrize("tail, comparison, state", [
    ("确认记录", "same", "checked"), (None, "same", "incomplete"),
    ("", "same", "incomplete"), ("确认记录", "unseen", "incomplete"),
    ("1200×865", "same", "incomplete"), ("a" * 64, "same", "incomplete"),
    ("滚动上限为 877 像素", "same", "incomplete"), ("未查看", "same", "incomplete"),
])
def test_visual_coverage_needs_both_views_and_a_comparison(tmp_path, tail, comparison, state):
    engine, delivery, folder, task = visual_delivery(tmp_path)
    answer = fixture_opinion(task)
    answer["images"][0].update(original=dict(head="单据标题", tail="确认记录"),
                               viewer=dict(head="单据标题", tail=tail), comparison=comparison)
    result = engine.complete_appearance_review(delivery, folder, answer, reviewer="double")
    assert result["state"] == state
    assert result["coverage"]["images"] == int(state == "checked")
    assert bool(result["unseen"]) == (state == "incomplete")


def test_incomplete_source_remains_a_collection_issue(tmp_path):
    engine, delivery, folder, task = visual_delivery(tmp_path)
    answer = fixture_opinion(task)
    image = answer["images"][0]
    image.update(result="source", basis="无法确认原图归属", original=None, viewer=None, comparison="unseen")
    result = engine.complete_appearance_review(delivery, folder, answer, reviewer="double")
    assert result["action"] == "collection" and result["state"] == "issues"
    assert result["unseen"] == result["gaps"] == result["issues"] == [image["anchor"]]
    assert result["coverage"]["images"] == 0


def test_legacy_packet_is_not_retroactively_certified(tmp_path):
    engine, delivery, folder, task = visual_delivery(tmp_path)
    task.pop("instructions")
    task.pop("review_protocol")
    (folder / "appearance-input.json").write_text(json.dumps(task), encoding="utf8")
    with pytest.raises(ValueError, match="INPUT"):
        engine.complete_appearance_review(delivery, folder, fixture_opinion(task), reviewer="double")
    assert not (folder / "appearance.json").exists()


@pytest.mark.parametrize("fault", [None, "prompt", "unknown", "seal", "facts", "source"])
def test_recheck_uses_sealed_v2_guidance_and_fresh_delivery_facts(tmp_path, fault):
    """Reproduce the original wire format with a synthetic, complete reviewer response."""
    from hashlib import sha256

    def encoded(data):
        return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2).encode()

    engine, delivery = publish(tmp_path)
    folder = tmp_path / "first"
    packet = engine.prepare_appearance_review(delivery, folder)
    path = Path(packet["input"])
    task = json.loads(path.read_bytes())
    current = task["instructions"]
    legacy = current.split("\n\n核对同对象多次写入时，")[0]
    assert sha256(legacy.encode()).hexdigest() == "ddc036e4aede5b59d1470a9a93fa94f6448888b8d2a17a8568aa25db211958ef"
    task["instructions"] = legacy
    if fault == "unknown":
        task["instructions"] += "?"
    if fault == "facts":
        task["steps"][0]["anchor"] = "wrong-step"
    opinion = fixture_opinion(task)
    opinion["checks"][-1].update(result="display", basis="索引跳转至错误位置")
    initial = dict(review_protocol="appearance-v2", version=task["version"], reviewer="double",
                   input_sha256=sha256(encoded(task)).hexdigest(), opinion=opinion,
                   coverage={k: len(v) for k, v in opinion.items() if k != "version"},
                   issues=["index"], action="regenerate", gaps=[], unseen=[], state="issues")
    if fault == "prompt":
        task["instructions"] = "错" + legacy[1:]
    if fault == "seal":
        initial["input_sha256"] = "0" * 64
    path.write_bytes(encoded(task))
    prior = folder / "appearance.json"
    prior.write_bytes(encoded(initial))
    if fault == "source":
        observations = Path(delivery["observations"])
        data = json.loads(observations.read_bytes())
        data["cases"][0]["steps"][0]["action"] = "New action"
        observations.write_bytes(encoded(data))
    before = {p: p.read_bytes() for p in (path, prior, Path(delivery["report_html"]))}
    target = tmp_path / "recheck"
    if fault:
        with pytest.raises(ValueError, match="SOURCE|VERSION" if fault == "source" else "E_APPEARANCE_INPUT"):
            engine.prepare_appearance_recheck(delivery, folder, target)
        assert not (target / "review" / "appearance-input.json").exists()
    else:
        retry = engine.prepare_appearance_recheck(delivery, folder, target)
        new = json.loads(Path(retry["input"]).read_bytes())
        assert new["instructions"] == current and new["version"] != initial["version"]
        assert retry["previous"]["sha256"] == sha256(before[prior]).hexdigest()
        result = engine.complete_appearance_review(retry["delivery"], target / "review",
                                                   fixture_opinion(new), reviewer="new-double")
        assert result["previous"] == retry["previous"] and result["state"] == "checked"
    assert {p: p.read_bytes() for p in before} == before
