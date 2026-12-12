"""Controlled MCP samples. No live browser, requests or page content outside the approved rows."""
import hashlib
import json

import pytest
from scripts.ui_test_core.suite import selected_suite


def test_reconstruct_row_order_only_from_attributed_snapshots(tmp_path):
    report = selected_suite().load_package("execution-report")
    output = tmp_path / "batch"
    output.mkdir()
    url = "http://localhost/records"
    rows = [["Q-2", "已审"], ["Q-1", "已审"]]
    query = dict(step_id="find", action="查找", operation="click", status="passed",
                 locator=dict(strategy="query", pageId=2, uid="1_2", snapshot_receipt_ref="mcp-6"),
                 action_receipt_ref="mcp-7", subactions=[])
    for i, op in enumerate(["fill", "check", "click", "wait"], 1):
        child = dict(operation=op, actor="playwright", tool="readback", parent_step_id="find",
                     sequence=i, target="Q", dispatched=False)
        if i == 1:
            child.update(locator=dict(snapshot_receipt_ref="mcp-4", pageId=2, uid="1_1"),
                         action_receipt_ref="mcp-5")
        if i == 4:
            child["readback"] = {"actual": {"rows": rows}}
        query["subactions"].append(child)
    action = dict(step_id="publish", from_step="find", action="发布", status="passed",
                  locator=dict(pageId=2, uid="1_62", identity=rows[0], snapshot_receipt_ref="mcp-10"), action_receipt_ref="mcp-11",
                  target_evidence=dict(target=dict(strategy="row", name="发布", scope="已审"),
                                       attempts=[dict(rows=rows)]))
    read = dict(step_id="notice", operation="read", status="passed", action="回读", action_tool="take_snapshot")
    case = dict(run_id="batch", case_id="Q", branch_id="primary", attempt_ref="1", status="observed",
                browser_binding=dict(pageId=2, targetId="synthetic-records", url=url), steps=[query, action, read])
    batch = dict(stage="explore-chrome", run_id="batch", cases=[case])
    original = json.dumps(batch)

    def snapshot(ids):
        text = f'uid=1_0 RootWebArea "Title" url="{url}"\n  uid=1_3 region "已审"\n'
        for uid, action_uid, item in zip(("1_60", "1_64"), ("1_62", "1_66"), ids):
            text += f'    uid={uid} row "Q-{item} 已审"\n      uid={action_uid} button "发布"\n'
        return text + '  uid=1_90 row "PRIVATE-MARKER"'

    calls = [dict(ref="mcp-" + str(i), name=op, error=False, args=dict(pageId=2)) for i, op in
             [(4, "take_snapshot"), (5, "fill"), (6, "take_snapshot"), (7, "click"),
              (10, "take_snapshot"), (11, "click")]]
    for index, uid in [(1, "1_1"), (3, "1_2"), (5, "1_62")]:
        calls[index]["args"]["uid"] = uid
    for i in (0, 2, 4):
        calls[i]["text"] = snapshot([1, 2] if i < 4 else [2, 1])

    def render(label):
        cases = report.observation_cases(batch, output)
        result = report.publish_stage_report("explore-chrome", "batch", cases, tmp_path / label)
        assert original == json.dumps(batch)
        return (tmp_path / label / "report.html").read_text("utf8")

    assert "缺少可核对的查询前后快照" in render("missing")
    path = output / "mcp-calls.json"
    path.write_text(json.dumps(calls), "utf8")
    html = render("normal")
    assert "查询前行序" in html and "查询后行序" in html
    assert "1_60 · Q-1 已审" in html and "1_60 · Q-2 已审" in html
    assert "只读观察" in html and "PRIVATE-MARKER" not in html and "mcp-calls.json" not in html
    delivery = report.deliver_observations(selected_suite(), batch, output, require_product=False)
    index = json.loads((output / "step-evidence.json").read_bytes())
    group = index["steps"][0]["row_order"]
    assert group["stage"] == "explore-chrome" and group["pageId"] == 2
    assert [snap["source_step_id"] for snap in group["snapshots"]] == ["find", "find", "publish"]
    for snap, pos in zip(group["snapshots"], [0, 2, 4], strict=True):
        text = calls[pos]["text"]
        assert snap["ref"] == calls[pos]["ref"]
        assert snap["snapshot_sha256"] == hashlib.sha256(text.encode()).hexdigest()
        assert snap["rows"] == [line for line in text.splitlines() if ' row "Q-' in line]
        assert snap["excerpt_sha256"] == hashlib.sha256("\n".join(snap["rows"]).encode()).hexdigest()
    assert group["snapshots"][0]["rows"][0].strip() == 'uid=1_60 row "Q-1 已审"'
    assert group["snapshots"][2]["rows"][0].strip() == 'uid=1_60 row "Q-2 已审"'
    assert all("row_order" not in x for x in index["steps"][1:])
    assert "PRIVATE-MARKER" not in json.dumps(index)
    assert "row_order" not in (output / "observations.json").read_text("utf8")
    assert "row_order" in (output / "report.html").read_text("utf8")
    assert delivery["step_evidence"] == str(output / "step-evidence.json")
    reviewer = selected_suite().load_package("review")
    assert reviewer.review_file(output / "step-evidence.json")["findings"] == []
    group["snapshots"][0]["rows"].reverse()
    changed = output / "forged.json"
    changed.write_text(json.dumps(index), "utf8")
    with pytest.raises(ValueError, match="E_REVIEW_ORIGINAL_MISMATCH"):
        reviewer.review_file(changed)
    calls[2]["args"]["pageId"] = 4
    path.write_text(json.dumps(calls), "utf8")
    assert "缺少可核对的查询前后快照" in render("mismatch")
