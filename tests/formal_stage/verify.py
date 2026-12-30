"""Read only sealed formal material. Export a separate edition. No application URL."""
import sys, json, hashlib, sqlite3
from pathlib import Path
from urllib.parse import unquote
from contextlib import closing
from scripts.ui_test_core.suite import selected_suite
from scripts.ui_test_core.finalization_transaction import FinalizationTransaction


def load(path):
    return json.loads(path.read_bytes())


def verify(base, out):
    out.mkdir(parents=True, exist_ok=False)
    summary, = (base/"运行").rglob("execution-summary.json")
    daily, = base.glob("report/*/*.html")
    record = summary.with_name("stage.json")
    if (base/"outer.log").exists():
        assert daily.as_uri() in (base/"outer.log").read_text(encoding="utf8")
    else:
        assert (base/load(record)["report_ref"]).resolve() == daily.resolve()
    print(daily.as_uri())
    case, skipped = load(summary)["cases"]
    root = base/"evidence/runs"/case["run_id"]
    sealed = FinalizationTransaction(root).read_committed(immutable_snapshot=True)
    result = sealed["run_result"]
    assert skipped["node_id"] == "test_task.py::test_unlisted"
    assert skipped["status"] == "not_executed" and skipped["reason"] == "E_FORMAL_BUDGET_NODE"
    assert not skipped.get("attempt_ref") and not skipped.get("run_result_hash")
    assert result["node_id"] == case["node_id"] == "test_task.py::test_original"
    for key in ("attempt_ref","session_id","run_result_hash","case_id","run_id","branch_id"):
        assert result[key] == case[key], key
    assert result["pytest_phase_status"]["call"] == case["status"] == result["overall_status"] == "failed"
    assert result["submit_count"] == 1 and result["write_state"] == "write_succeeded_verified"
    ctx = load(base/"evidence"/result["execution_context_ref"])
    assert ctx["approved"] and ctx["execution_channel"]=="single-process"
    steps = result["step_results"]
    assert [s["status"] for s in steps] == ["passed","passed","passed","failed"]
    images = [row for s in steps for row in s["images"]]
    assert [row["point"] for row in images] == ["ordinary","pre_submit","receipt","final","author","failure"]
    assert images[4]["revealed"] and images[4]["reason"]
    index = load(summary.with_name("evidence-index.json"))["images"]
    truth = load(base/"truth.json")
    assert len(index)==6 and len(truth)==6
    checked = {}
    for image, expected in zip(images,truth,strict=True):
        item, = [r for r in index if r["capture_id"] == image["capture_id"]]
        for key in ("attempt_ref","run_id","case_id","step_id","point"):
            assert image[key]==item[key],key
        assert item["node_id"]==result["node_id"]
        assert image["observation"] == expected["text"] and image["point"]==expected["point"]
        assert image["height"]==expected["expectedHeight"]>420
        source=root/image["path"]
        assert image["path"] in sealed["evidence_index"]["evidence_refs"]
        assert image["sha256"]==expected["sha256"]==item["sha256"]==hashlib.sha256(source.read_bytes()).hexdigest()
        assert source.read_bytes()==(daily.parent/unquote(item["href"])).read_bytes()
        checked[item["anchor"]]=dict(original=str(source),point=image["point"],hash=item["sha256"])
    print("V5",case,"submit_count",result["submit_count"],"steps",len(steps),"originals",checked)
    (out/"verified.json").write_text(json.dumps(dict(case=case, skipped=skipped, images=checked,
        daily=daily.as_uri(), v5=result, stage=str(record)), ensure_ascii=False, indent=2), encoding="utf8")

    with closing(sqlite3.connect((base/"runs.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("SELECT stage_status, case_id, status, attempt_ref FROM run_attempts ORDER BY case_id").fetchall()
        assert rows == [("failed","CASE-STAGES","failed",result["attempt_ref"]),
                        ("failed","CASE-UNLISTED","not_executed",None)], rows
    reports = selected_suite().load_package("execution-report")
    initial = reports.review_delivery(record)
    status = reports.review_status(record)
    assert set(status["requested"]) == {"business","appearance"}
    assert not status["qualified"] and status["pending"]
    assert reports.review_status(record) == status
    def save(name, payload):
        (out/name).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf8")
    save("initial.json", dict(delivery=initial, review=status, catalog=rows))
    rebuilt = reports.rebuild_batch(base/"task.json", "stage50", out/"rebuilt")
    save("rebuild-delivery.json", rebuilt)
    assert rebuilt["review_version"] != initial["review_version"]
    assert load(Path(rebuilt["execution_summary"]))["cases"] == load(summary)["cases"]
    assert "双检未完成" in Path(rebuilt["report_html"]).read_text("utf8")
    assert reports.review_status(record) == status
    print("Verified serial formal failure and unexecuted node. Two editions await independent reviews.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
