"""Synthetic snapshots, through the actual offline projection and report registration."""
import json
import subprocess
from pathlib import Path

import pytest

import test_interactive_publish as samples
from test_native_interactive import plan_data


def approved(root, executor):
    items = plan_data(root, executor)
    case = items[0]["cases"][0]
    check = dict(id="seen", target="Name", area="Result", source="codex-snapshot", expected="Item")
    case["steps"][0]["result_checks"] = [check]
    case["original_case"]["steps"][0]["result_checks"] = [check.copy()]
    return items


def observed(folder, row, step, verdict):
    suite = Path(__file__).resolve().parents[2]
    script = """
const {assertions}=require(process.argv[1]);
const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const {verdict}=input;
const observed=verdict==='mismatch'?'Other':'Item';
input.after={ref:'after.json',text:'uid=1_2 textbox "Name" value='+JSON.stringify(observed)};
input.reviewSnapshot=async()=>({snapshot:'after.json',pageId:13,step:input.step.step_id,
 id:'seen',uids:verdict==='insufficient'?[]:['1_2'],basis:'Current visible name',verdict,observed});
assertions(input).then(result=>console.log(JSON.stringify(result)));
"""
    request = dict(project=str(folder.parents[1]), output=str(folder), step=step, binding=row["binding"],
                   identity=dict(case_id=row["case_id"], run_id=row["run_id"], branch_id=row["branch_id"],
                                 attempt_id=row["attempt_ref"]), actionRef="after.json", verdict=verdict,
                   host=dict(source="chrome-devtools-mcp", version="fixture"))
    child = subprocess.run(["node", "-e", script, str(suite/"explore-chrome/scripts/semantic.cjs")],
                           input=json.dumps(request), text=True, capture_output=True, check=True)
    return json.loads(child.stdout)


@pytest.mark.parametrize("verdict,status", [("confirmed", "passed"), ("mismatch", "mismatch"),
                                             ("insufficient", "unreadable"), ("before", None)])
def test_snapshot_report(tmp_path, monkeypatch, verdict, status):
    monkeypatch.setattr(samples, "example", approved)
    items, folder = (samples.complete(tmp_path, "chrome", unknown=True) if verdict == "before"
                     else samples.sample(tmp_path))
    row = samples.load(folder / "interactive-01.json")
    step = items[0]["cases"][0]["steps"][0]
    read = observed(folder, row, step, "confirmed" if status is None else verdict)
    row["native_readback"] = dict(verification_actor="codex", action_receipt_ref=None,
                                  results=read["results"], native_trace=read["native_trace"])
    row["checks"][0].update(actor="codex", kind="native", label="Name", expected="Item",
                            actual=read["results"][0].get("actual"), passed=status in (None, "passed"))
    samples.replace_row(folder, 1, row)
    if verdict == "before":
        write = samples.load(folder / "interactive-02.json")
        write["checks"] = [item for item in write["checks"] if item["phase"] == "before"]
        assert write["checks"]
        samples.replace_row(folder, 2, write)
    result = samples.execute(tmp_path, items)
    assert "explore" in result.get("deliveries", {}), json.dumps(result, ensure_ascii=False)[:1400]
    report = Path(result["deliveries"]["explore"]["report"])
    assert report.is_file() and report.read_text(encoding="utf8")
    records = samples.load(folder / "observations.json")["cases"][0]["steps"]
    first = records[0]
    assert first["verification_actor"] == "codex"
    assert (folder/"step-evidence.json").is_file()
    assert first["native_trace"]["execution_ref"] == "after.json"
    if status != "unreadable":
        assert first["results"][0]["assertion"]["basis"] == "Current visible name"
        evidence = first["results"][0]["evidence"]
        assert (tmp_path/evidence["file"]).is_file()
    assert first["results"][0]["status"] == (status or "passed")
    if verdict == "before":
        assert records[1]["status"] == "unknown"
        assert "page_result" not in records[1]
    elif verdict == "mismatch":
        assert first["status"] == "failed"
    elif verdict == "insufficient":
        assert first["status"] != "passed"

def test_read_material_requires_the_same_snapshot_and_original_record():
    from ui_test_core.suite import selected_suite
    source = selected_suite().load_package("evidence")
    trace = dict(tool="take_snapshot", pageId=7, native_version=2,
                 execution_ref="after", action_receipt_ref="after", snapshot_sha256="a"*64)
    step = dict(operation="read", observation_actor="chrome-devtools-mcp", verification_actor="codex",
                native_trace=trace, source_record=dict(file="read.json", sha256="b"*64),
                subactions=[], dispatch_count=0)
    binding = dict(pageId=7)
    assert source._interactive_snapshot(step, binding)
    assert not source._interactive_snapshot(dict(step, source_record=None), binding)
    for patch in (dict(pageId=1), dict(execution_ref="prior"), dict(snapshot_sha256=None)):
        assert not source._interactive_snapshot(dict(step, native_trace=dict(trace, **patch)), binding)
