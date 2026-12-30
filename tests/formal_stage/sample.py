"""Opt-in offline fixture. Dispatch only after a fresh output directory is reserved."""
import hashlib
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from ui_test_core.artifact_layout import dispatch_task_ref


def write_runner(source, target):
    # The sealed Windows runner used CRLF. Keep tracked fixtures LF and materialize
    # those exact bytes in the temporary pytest project on every platform.
    target.write_text(source.read_text(encoding="utf8"), encoding="utf8", newline="\r\n")


def run(cases):
    cases.mkdir(parents=True, exist_ok=False)
    d = Path(__file__).parent
    r = Path.cwd()
    suite = (r / "skills/ui-test").resolve()
    if Path(os.environ["UI_TEST_SUITE"]).resolve() != suite or sys.flags.optimize:
        raise ValueError("Select this checkout and enable Python assertions")
    entry="skills/playwright-run/scripts/run.py"
    fixture=r/"skills/ui-test/assets/fixtures/specified-runner"
    for approved in [False,True]:
        project=cases/("yes" if approved else "no")
        project.mkdir(parents=True)
        for file in ("project.json","conftest.py"):
            (project/file).write_bytes((fixture/file).read_bytes().replace(
               b'root / "snapshot.json"',b'root / "reports/resolved-test-data.json"').replace(
               b'Path(os.environ["CONTROLLED_UI_EVIDENCE"])',b'Path(__file__).parent / "evidence"'))
        config=json.loads((project/"project.json").read_bytes())
        config["stage_write_policies"]=[dict(case_id="CASE-STAGES",branch_id="main",phase_ids=["save"])]
        (project/"project.json").write_text(json.dumps(config))
        write_runner(d / "staged_case.py", project / "test_task.py")
        node="test_task.py::test_original"
        task=project/"task.json"
        budget=project/"budget.json"
        budget.write_text(json.dumps(dict(schema_version="ui-test.formal-write-budget.v1", batch="stage50",
              task_ref=dispatch_task_ref(task), nodes=[dict(node=node,case_id="CASE-STAGES",branch_id="main",phases={"save":1})])))
        cmd=[sys.executable,"-B","-X","utf8",str(r/entry),"--task-ref",str(task),"--batch-ref","stage50","--node",node,"--node","test_task.py::test_unlisted"]
        if approved:
            cmd.extend(["--","--ui-r2-approved","--ui-write-budget",str(budget),
                        "--ui-write-budget-sha256",hashlib.sha256(budget.read_bytes()).hexdigest()])
        else:
            (project/"exploration-permit.json").write_text(json.dumps({"route":"midscene","decision":"approved"}))

        env=dict(os.environ,LOCAL_PROBE_ONLY="probe."+secrets.token_hex(18))
        proc=subprocess.run(cmd,cwd=project,env=env,capture_output=True,timeout=350)
        data=proc.stdout+proc.stderr
        secret=env['LOCAL_PROBE_ONLY'].encode()
        assert secret not in data
        (project/'invocation.txt').write_text(json.dumps(cmd),encoding='utf8')
        (project/'outer.log').write_bytes(data)
        for f in project.rglob('*'):
            if f.is_file(): assert secret not in f.read_bytes()
        assert proc.returncode==(1 if approved else 2),proc.returncode
        assert (project/'entered.txt').exists()==approved and (project/'receipt.txt').exists()==approved
        print('formal',approved,proc.returncode,'ephemeral sentinel absent')
        if not approved:
            assert b"E_CODEX_EXPLICIT_R2_APPROVAL_REQUIRED" in data
        if approved:
            assert (project/'receipt.txt').read_text(encoding='utf8')=='已受理 沈星 168'
            batch=json.loads(task.read_bytes())["batches"]["stage50"]
            assert batch["mode"]=="serial" and batch["status"]=="failed"
            first,second=batch["runs"]
            assert first["disposition"]=="failed" and first["pytest_exit"]==1
            assert second["disposition"]=="not_executed" and not (project/"unlisted.entered").exists()
            assert second["node_result"]["missing_reason"]=="E_FORMAL_BUDGET_NODE"
            assert not second["node_result"].get("attempt_ref")
            print("saved once, final assertion failed, unlisted node never entered")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
