"""Controlled contract doubles. Only the host can attest a real independent review."""
from pathlib import Path
import json

import pytest

from test_business_review import publish, opinion
from test_appearance_review import fixture_opinion
from test_decisions import reply


def packets(tmp_path, *, formal=False):
    if formal:
        from ui_test_core.artifact_layout import ProjectLayout
        from ui_test_core.catalog_delivery import catalog_delivery
        from ui_test_core.suite import selected_suite
        root = tmp_path / "project"
        root.mkdir()
        folder = ProjectLayout(root).reserve_run("playwright", "r")
        stamp = "2026-12-13T10:00:00Z"
        step = dict(step_id="s1", action="查阅对象 X", expected_result="X 已发送", status="passed",
                    page_result=dict(actual="X 已受理", status="passed"), images=[])
        cases = [dict(case_id="C", branch_id="main", attempt_ref="1", run_id="r", status="passed",
                      start_module="综合", steps=[step])]
        engine = selected_suite().load_package("execution-report")
        delivery = engine.publish_stage_report("playwright", "r", cases, folder, started_at=stamp)
        catalog_delivery(root, "r", "playwright", cases, delivery, started_at=stamp, ended_at=stamp, status="passed")
        delivery = engine.review_delivery(folder / "stage.json")
    else:
        engine, delivery = publish(tmp_path)
    stage = Path(delivery["stage_record"])
    engine.request_review(stage, ["business", "appearance"])
    a, b = tmp_path / "appearance", tmp_path / "business"
    task = engine.prepare_appearance_review(delivery, a)
    first = engine.prepare_business_review(delivery, b)
    seal = engine.seal_business_review(delivery, b, opinion(first["version"]), reviewer="blind")
    return engine, delivery, stage, fixture_opinion(json.loads(Path(task["input"]).read_bytes())), opinion(
        first["version"], seal=seal["seal"])


def test_unavailable_recovery_exact_version_and_issues(tmp_path):
    engine, delivery, stage, look, verdict = packets(tmp_path)
    page = Path(delivery["report_html"])
    original = page.read_bytes()
    state = engine.review_status(stage)
    assert state["pending"] == ["business", "appearance"] and not state["qualified"]
    assert "0/1" in original.decode()
    engine.review_unavailable(stage, "business", reason="缺可用独立上下文")
    assert "业务判定不可用" in page.read_text("utf8")
    state = engine.receive_review(stage, "appearance", tmp_path / "appearance", look,
                                  context="format", dispatch="host-A")
    assert not state["qualified"] and state["pending"] == ["business"]
    assert "报告格式已通过" in page.read_text("utf8")
    with pytest.raises(ValueError, match="INDEPENDENT"):
        engine.receive_review(stage, "business", tmp_path / "business", verdict,
                              context="blind", dispatch="host-A")
    state = engine.receive_review(stage, "business", tmp_path / "business", verdict,
                                  context="blind", dispatch="host-B")
    assert state["version"] == delivery["review_version"] and not state["qualified"]
    assert not state["pending"] and state["verified_passed"] == 0
    document = page.read_text("utf8")
    assert "业务判定发现问题" in document and "疑似误通过" in document
    assert "完整意见" in document and 'href="#case-1-step-1"' in document
    assert original in [p.read_bytes() for p in stage.parent.glob("review-*.snapshot")]
    assert state == engine.review_status(stage)
    assert engine.receive_review(stage, "business", tmp_path / "business", verdict,
                                 context="blind", dispatch="host-B") == state
    assert document == page.read_text("utf8")


def test_correction_is_new_material_and_keeps_prior_opinions(tmp_path):
    engine, delivery, stage, look, verdict = packets(tmp_path)
    engine.receive_review(stage, "appearance", tmp_path / "appearance", look,
                          context="format", dispatch="host-A")
    prior = engine.receive_review(stage, "business", tmp_path / "business", verdict,
                                  context="blind", dispatch="host-B")
    answer = reply(prior, "defect")
    state = engine.decide_review(stage, answer)
    assert state["pending"] == ["business", "appearance"] and not state["qualified"]
    assert state["version"] != prior["version"] and state["history"] == [answer]
    assert state == engine.decide_review(stage, answer)
    assert state["occurrence_count"] < prior["occurrence_count"]
    with pytest.raises(ValueError, match="VERSION"):
        engine.receive_review(stage, "appearance", tmp_path / "appearance", look,
                              context="new", dispatch="host-C")
    document = Path(delivery["report_html"]).read_text("utf8")
    assert prior["version"] in document and "用户答复" in document


def test_false_failure_requires_explicit_user_correction_and_is_not_a_new_execution(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    case = sample(1, verdict=None)
    case.update(status="failed", final_passed=False)
    step = case["steps"][0]
    step.update(status="failed", expected_result="拒绝", page_result={"status": "failed", "actual": "已拒绝"})
    delivery = deliver(suite, tmp_path / "source", [case], "midscene")
    stage = Path(delivery["stage_record"])
    engine.request_review(stage, ["business"])
    prior = Path(delivery["observations"]).read_bytes()
    folder = tmp_path / "business"
    version = engine.prepare_business_review(delivery, folder)["version"]
    first = opinion(version)
    for row in first["cases"] + first["steps"]:
        row.update(verdict="passed", basis="预期拒绝，实际已拒绝")
    seal = engine.seal_business_review(delivery, folder, first, reviewer="blind")
    response = opinion(version, seal=seal["seal"])
    for row in response["cases"] + response["steps"]:
        row.update(difference="false_fail")
    current = engine.receive_review(stage, "business", folder, response, context="blind", dispatch="host-B")
    assert current["effective_passed"] == 0
    deferred = engine.decide_review(stage, reply(current, "defer"))
    assert deferred["occurrence_count"] == 1
    yes = reply(deferred, "confirm_pass", ref="2")
    passed = engine.decide_review(stage, yes)
    assert passed["effective_passed"] == 1 and passed["verified_passed"] == 0
    assert passed["occurrence_count"] == 0 and len(passed["history"]) == 2
    failed = engine.decide_review(stage, reply(passed, "confirm_fail", ref="3", revise=True))
    assert failed["effective_passed"] == 0 and failed == engine.decide_review(stage, yes)
    assert Path(delivery["observations"]).read_bytes() == prior


def test_missing_page_prevents_double_success_even_after_both_receipts(tmp_path):
    engine, delivery, stage, look, _ = packets(tmp_path)
    directory = tmp_path / "partial"
    engine.prepare_appearance_review(delivery, directory)
    partial = json.loads(json.dumps(look))
    partial["checks"][0]["result"] = "unseen"
    state = engine.receive_review(stage, "appearance", directory, partial, context="a", dispatch="a")
    assert state["states"]["appearance"] == "incomplete"
    assert not state["qualified"] and "appearance" in state["pending"]
    state = engine.receive_review(stage, "appearance", tmp_path / "appearance", look, context="b", dispatch="b")
    assert not state["qualified"]
    directory = tmp_path / "fresh"
    version = engine.prepare_business_review(delivery, directory)["version"]
    first = opinion(version)
    for row in first["cases"] + first["steps"]:
        row.update(verdict="passed")
    seal = engine.seal_business_review(delivery, directory, first, reviewer="c")
    response = opinion(version, seal=seal["seal"])
    for row in response["cases"] + response["steps"]:
        row.update(difference="agree")
    state = engine.receive_review(stage, "business", directory, response, context="c", dispatch="c")
    assert not state["qualified"] and not state["pending"] and state["page_quality"]["missing_cases"] == 1
    assert state == engine.review_status(stage)
    assert engine.review_delivery(stage)["review_version"] == version
    assert "双检未通过" in Path(delivery["report_html"]).read_text("utf8")


def test_t09_answer_preserves_the_old_review_and_same_stage_reissue(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    review = suite.load_package("review")
    cases = [sample(1), sample(2), sample(3, verdict="failed"), sample(4, verdict=None, unknown=True)]
    delivery = deliver(suite, tmp_path / "source", cases, "midscene")
    stage = Path(delivery["stage_record"])
    page = Path(delivery["report_html"])
    original = Path(delivery["observations"])
    version = delivery["review_version"]
    engine.request_review(stage, ["business", "appearance"])
    engine.review_unavailable(stage, "business", reason="宿主暂时不可用")
    before = page.read_bytes()
    batch = json.loads(original.read_bytes())
    engine.deliver_observations(suite, batch, stage.parent, archived=True)
    assert before == page.read_bytes()
    scope = review.review_anomalies(page)
    answer = reply(scope, "unrelated", members=["E1"])
    revised = review.decide_anomalies(page, answer)
    state = engine.review_status(stage)
    assert state["version"] == revised["review_version"] != version
    assert state["pending"] == ["business", "appearance"] and state["effective_passed"] == 1
    assert "宿主暂时不可用" in page.read_text("utf8")
    assert revised["summary"]["unknown_writes"] == 1 and revised["occurrence_count"] == 1
    assert review.decide_anomalies(page, answer) == revised


def test_pending_extras_do_not_force_a_false_failure_or_leak_into_first_read(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    suite = selected_suite()
    engine = suite.load_package("execution-report")
    case = sample(1)
    case.update(status="observed")
    step = case["steps"][0]
    step["page_result"]["actual"] = "已通过"
    step["findings"].extend(sample(2)["steps"][0]["findings"])
    delivery = deliver(suite, tmp_path / "source", [case], "midscene")
    folder = tmp_path / "review"
    packet = engine.prepare_business_review(delivery, folder)
    facts = Path(packet["blind"]).read_text("utf8")
    assert not any(key in facts for key in ("pending", "final_passed", "sidebar", "E1", "E2"))
    first = opinion(packet["version"])
    for row in first["cases"] + first["steps"]:
        row.update(verdict="passed", basis="回读符合原预期")
    release = engine.seal_business_review(delivery, folder, first, reviewer="blind")
    original = json.loads(Path(release["compare"]).read_bytes())["original"][0]
    assert not original["final_passed"] and original["business_status"] == "passed"
    assert [m["occurrence_id"] for m in original["pending_findings"]] == ["E1", "E2"]
    assert all(m["anchor"] == "case-1-step-1" and m["source"] == "sidebar" for m in original["pending_findings"])
    second = opinion(packet["version"], seal=release["seal"])
    for row in second["cases"] + second["steps"]:
        row["difference"] = "agree"
    wrong = dict(second, cases=[dict(second["cases"][0], difference="false_fail")])
    with pytest.raises(ValueError, match="CONTRADICTION"):
        engine.complete_business_review(delivery, folder, wrong, reviewer="blind")
    engine.request_review(delivery["stage_record"], ["business"])
    state = engine.receive_review(delivery["stage_record"], "business", folder, second, context="blind", dispatch="test")
    assert state["effective_passed"] == state["verified_passed"] == state["occurrence_count"] == 0
    assert suite.load_package("review").review_anomalies(delivery["stage_record"])["occurrence_count"] == 2


def test_midscene_attempts_link_the_generated_index_separately_from_execution(tmp_path):
    import re
    from urllib.parse import unquote
    _, delivery = publish(tmp_path)
    page = Path(delivery["report_html"])
    html = page.read_text("utf8").split('id="agent"')[1]
    for label, key in (("执行原件", "observations"), ("证据索引", "evidence_index")):
        ref, = re.findall(r'<a href="([^"]+)">' + label + '</a>', html)
        assert (page.parent / unquote(ref)).resolve() == Path(delivery[key])


def registered_repair(tmp_path):
    import hashlib
    from ui_test_core.artifact_layout import ProjectLayout
    from ui_test_core.suite import selected_suite
    from test_repair_review import in_place
    suite = selected_suite()
    engine, _, _, _ = in_place(tmp_path, "narrow")
    project = tmp_path / "project"
    project.mkdir()
    folder = ProjectLayout(project).reserve_run("midscene", "r")
    (folder / "images").mkdir(exist_ok=True)
    batch = json.loads((tmp_path / "r/observations.json").read_bytes())
    for image in batch["cases"][0]["steps"][0]["images"]:
        source = Path(image["path"])
        image["path"] = "images/" + source.name
        output = folder / image["path"]
        output.write_bytes(source.read_bytes())
        output.with_suffix(".json").write_text(json.dumps(image), "utf8")
    raw = json.dumps(batch, sort_keys=True).encode()
    (folder / ".midscene-projection.sha256").write_bytes(hashlib.sha256(raw).hexdigest().encode())
    delivery = engine.deliver_observations(suite, batch, folder)
    return engine, delivery


def test_coverage_separates_rejected_history_from_the_actually_viewed_replacement(tmp_path):
    engine, delivery = registered_repair(tmp_path)
    engine.request_review(delivery["stage_record"], ["business", "appearance"])
    folder = tmp_path / "reader"
    packet = engine.prepare_appearance_review(delivery, folder)
    task = json.loads(Path(packet["input"]).read_bytes())
    response = fixture_opinion(task)
    old, new = response["images"]
    old.update(original=dict(head="深绿上缘", tail="细窄底边"), viewer=None, comparison="unseen",
               repair_anchor=new["anchor"])
    marks = dict(head="顶部标题", tail="单据尾部")
    new.update(original=marks, viewer=marks, comparison="same")
    state = engine.receive_review(delivery["stage_record"], "appearance", folder, response,
                                  context="double", dispatch="controlled")
    assert state["results"]["appearance"]["reviewed_rejected"] == [old["anchor"]]
    assert state["results"]["appearance"]["coverage"]["images"] == 1
    text = Path(delivery["report_html"]).read_text("utf8")
    assert "图片 1/1" in text and "历史补拍关联 1" in text and "被拒原图 1" in text
    assert state["version"] == delivery["review_version"] and not state["qualified"]
    directory = tmp_path / "fresh"
    version = engine.prepare_business_review(delivery, directory)["version"]
    first = opinion(version)
    for row in first["cases"] + first["steps"]:
        row.update(verdict="passed", evidence=["case-1-step-1/images"])
    seal = engine.seal_business_review(delivery, directory, first, reviewer="other")
    response = opinion(version, seal=seal["seal"])
    for row in response["cases"] + response["steps"]:
        row.update(difference="agree")
    final = engine.receive_review(delivery["stage_record"], "business", directory, response,
                                  context="other", dispatch="separate")
    assert final["qualified"] and not final["pending"] and final["version"] == version
    assert final == engine.review_status(delivery["stage_record"])
    assert "双检合格" in Path(delivery["report_html"]).read_text("utf8")


def test_step_keeps_assertion_and_displays_only_the_recorded_page_readback(tmp_path):
    from test_decisions import deliver, sample
    from ui_test_core.suite import selected_suite
    from html import unescape
    facts = ["单据甲，已受理，收件人状态：未送达。", "单据乙，过期拒用，当前余额 80 元。",
             "单据丙，发票金额 42.00 元。", None, False, 0, "", "<em>文本 & 内容</em>", {"debug": "原始内部对象"}]
    cases = []
    for n, actual in enumerate(facts):
        case = sample(n + 1, verdict=None)
        outcome = "failed" if n == 1 else "passed"
        step = case["steps"][0]
        step.update(status=outcome, operation="read" if n > 1 else "click",
                    actual_result="执行器断言：" + outcome, expected_result="原预期")
        step["page_result"] = {"status": outcome, "diagnostic": "内部上下文"}
        if actual is not None:
            step["page_result"]["actual"] = actual
        if n == 1:
            case.update(status="failed", final_passed=False)
        cases.append(case)
    suite = selected_suite()
    delivery = deliver(suite, tmp_path / "source", cases, "midscene")
    rebuilt = suite.load_package("execution-report").rebuild(delivery["observations"], None, tmp_path / "copy")
    for report in (delivery, rebuilt):
        document = Path(report["report_html"]).read_text("utf8")
        for n, actual in enumerate(facts):
            row = document.split(f'<li id="case-{n + 1}-step-1">', 1)[1].split("</li>", 1)[0]
            assert ("执行器断言：failed" if n == 1 else "执行器断言：passed") in row
            assert "内部上下文" not in row and "原始内部对象" not in row and "<em>" not in row
            if actual is None or isinstance(actual, dict):
                assert "页面回读" not in row
            else:
                expected = actual if isinstance(actual, str) and actual else json.dumps(actual)
                assert f"<dt>页面回读</dt><dd>{expected}</dd>" in unescape(row)
    cases[0]["steps"][0]["page_result"]["actual"] = {"password": "redacted-test-value"}
    with pytest.raises(ValueError, match="SENSITIVE"):
        deliver(suite, tmp_path / "blocked", cases, "midscene")


@pytest.mark.parametrize("route", ["midscene", "explore-chrome"])
def test_review_pair_binds_daily_objects_and_original_images(tmp_path, route):
    from test_portable_report import published
    project = tmp_path / "source"
    project.mkdir()
    engine, folder, daily = published(project, route, missing=True)
    stage = folder / "stage.json"
    portable = tmp_path / "copy.html"
    engine.export_portable(stage, portable)
    before = [p.read_bytes() for p in (daily, stage, portable)]
    delivery = engine.review_delivery(stage)
    blind = engine.prepare_business_review(delivery, tmp_path / "blind")
    facts = json.loads(Path(blind["blind"]).read_bytes())
    first, second = facts["steps"]
    assert first["images"][0]["object_ref"] == "A"
    assert first["images"][-1]["available"] is False
    assert second["images"][0]["object_ref"] == "A"
    assert "status" not in first and "original" not in facts
    packet = engine.prepare_portable_review(portable, tmp_path / "format", stage_record=stage)
    assert packet["daily_version"] == blind["version"]
    assert packet["version"] != blind["version"]
    assert [p.read_bytes() for p in (daily, stage, portable)] == before


@pytest.mark.parametrize("defect", ["image", "owner", "gap"])
def test_portable_pair_localizes_misbound_pictures_even_with_new_digest(tmp_path, defect):
    import re
    from test_portable_report import published
    project = tmp_path / "source"
    project.mkdir()
    engine, folder, _ = published(project, missing=True)
    stage = folder / "stage.json"
    portable = tmp_path / "copy.html"
    engine.export_portable(stage, portable)
    text = portable.read_text("utf8")
    anchor = "case-1-step-1-image-" + ("5" if defect == "gap" else "1")
    if defect == "gap":
        text = text.replace("capture-timeout", "other-gap")
    elif defect == "owner":
        text = text.replace("case-1-step-1-image-1", "case-2-step-1-image-1", 1)
    else:
        start = text.index('id="' + anchor + '"')
        match = re.search('src="(data:image/[^"]+)"', text[start:])
        text = text[:start] + text[start:].replace(match[1], "data:image/gif;base64,QUJD", 1)
    resealed = tmp_path / "damaged.html"
    resealed.write_text(reseal_fixture(text), encoding="utf8", newline="\n")
    with pytest.raises(ValueError, match="case-1-step-1"):
        engine.prepare_portable_review(resealed, tmp_path / "blocked", stage_record=stage)
    assert not (tmp_path / "blocked").exists()


def reseal_fixture(text):
    """A portable digest alone cannot authenticate the generating stage."""
    import hashlib
    import re
    stripped = re.sub(r"<!--portable-version:[0-9a-f]{64}-->", "", text)
    body = re.sub(r"<!--portable-review-->.*?<!--/portable-review-->", "", stripped, flags=re.S)
    return stripped + "<!--portable-version:" + hashlib.sha256(body.encode()).hexdigest() + "-->"


@pytest.mark.parametrize("field", ["identity", "feedback"])
def test_portable_pair_checks_step_text_even_when_index_is_unchanged(tmp_path, field):
    from test_business_review import publish
    original = "发起人 林嘉〔07〕 · 审核人 林嘉〔08〕 · 接收人 胡**"
    feedback = "已受理" * 200 + "核对原文末尾"
    engine, delivery = publish(tmp_path, page_result=dict(actual=original),
                               actual_result=original + feedback,
                               feedback=dict(events=[dict(text=feedback, visible=True, at_ms=9)]))
    portable = tmp_path / "copy.html"
    stage = Path(delivery["stage_record"])
    engine.export_portable(stage, portable)
    text = portable.read_text("utf8")
    start = text.index('id="case-1-step-1"')
    changed = text[:start] + text[start:].replace(original if field == "identity" else feedback, "***", 1)
    assert text != changed
    broken = tmp_path / "changed.html"
    broken.write_text(reseal_fixture(changed), encoding="utf8", newline="\n")
    with pytest.raises(ValueError, match="case-1-step-1"):
        engine.prepare_portable_review(broken, tmp_path / "blocked", stage_record=stage)
    assert not (tmp_path / "blocked").exists()


@pytest.mark.parametrize("formal", [True, False])
def test_status_only_deferral_preserves_opinions_but_not_clearance(tmp_path, formal):
    engine, delivery, stage, look, verdict = packets(tmp_path, formal=formal)
    engine.receive_review(stage, "appearance", tmp_path / "appearance", look,
                          context="format", dispatch="host-A")
    prior = engine.receive_review(stage, "business", tmp_path / "business", verdict,
                                  context="blind", dispatch="host-B")
    page = Path(delivery["report_html"])
    before = page.read_bytes()
    answer = reply(prior, "defer")
    paused = engine.decide_review(stage, answer)
    assert paused["version"] == prior["version"] == engine.review_delivery(stage)["review_version"]
    assert paused["results"] == prior["results"] and paused["states"] == prior["states"]
    assert paused["states"] == {"business": "issues", "appearance": "checked"}
    assert not paused["qualified"] and not paused["pending"] and not paused["invalidated"]
    assert paused["occurrence_count"] == prior["occurrence_count"] > 0 and paused["history"] == [answer]
    assert paused["revision"] == 1 and paused["effective_passed"] == prior["effective_passed"]
    assert before in [p.read_bytes() for p in stage.parent.glob("review-*.snapshot")]
    assert "暂缓" in page.read_text("utf8")
    after = page.read_bytes()
    assert paused == engine.review_status(stage) == engine.decide_review(stage, answer)
    assert after == page.read_bytes()
    with pytest.raises(ValueError, match="BINDING"):
        engine.decide_review(stage, reply(prior, "defect", ref="old"))
    ruling = engine.decide_review(stage, reply(paused, "defect", ref="next"))
    assert ruling["version"] != paused["version"] and ruling["pending"] == ["business", "appearance"]


def test_legacy_defer_is_read_only_and_binds_actual_material(tmp_path, monkeypatch):
    engine, delivery, stage, look, verdict = packets(tmp_path, formal=True)
    engine.receive_review(stage, "appearance", tmp_path / "appearance", look,
                          context="format", dispatch="host-A")
    prior = engine.receive_review(stage, "business", tmp_path / "business", verdict,
                                  context="blind", dispatch="host-B")
    panel = engine.review_panel

    def legacy(document, log):
        body = panel.STAMP.sub("", panel.strip_progress(document))
        stamp = panel.digest(panel.encoded(log["history"]))
        return body.replace("</main>", f"<!--decisions:{stamp}--></main>", 1)

    answer = reply(prior, "defer")
    with monkeypatch.context() as old:
        old.setattr(panel, "bind_decisions", legacy)
        engine.decide_review(stage, answer)
    page = Path(delivery["report_html"])
    saved = {path: path.read_bytes() for path in (page, stage)}
    assert panel.STAMP.search(saved[page].decode())
    state = engine.review_status(stage)
    assert state["version"] == prior["version"] == engine.review_delivery(stage)["review_version"]
    assert state["results"] == prior["results"] and state["history"] == [answer]
    assert not state["qualified"] and not state["pending"] and state["groups"]
    assert saved == {path: path.read_bytes() for path in saved}
    source = saved[page].decode()
    index = json.loads(Path(delivery["evidence_index"]).read_bytes())
    summary = json.loads(Path(delivery["execution_summary"]).read_bytes())
    wrong = panel.STAMP.sub("<!--decisions:" + "a" * 64 + "-->", source)
    assert panel.review_version(wrong, index, summary) != prior["version"]
    assert panel.review_version(source + "changed", index, summary) != prior["version"]
    assert panel.review_version(source, dict(index, images=[{"sha256": "changed"}]), summary) != prior["version"]
    assert panel.review_version(source, index, dict(summary, cases=[])) != prior["version"]
    reopened = engine.decide_review(stage, reply(state, "defer", ref="revised", revise=True))
    assert reopened["version"] != state["version"] and reopened["pending"] == ["business", "appearance"]
    assert not reopened["qualified"] and reopened["groups"]
