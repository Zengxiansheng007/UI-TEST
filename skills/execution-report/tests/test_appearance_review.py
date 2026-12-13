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
