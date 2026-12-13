"""Exercise the public command on disposable synthetic tests, including a real failure."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_isolated_status_and_recovery(tmp_path):
    folder = tmp_path / "clean copy" / "tests"
    folder.mkdir(parents=True)
    runner = folder / "run_isolated.py"
    shutil.copyfile(Path(__file__).with_name(runner.name), runner)
    manifest = {"node-example": ["tests/sample.test.cjs"], "python-example": ["tests/test_sample.py"]}
    (folder / "isolated.json").write_text(json.dumps(manifest), encoding="utf8")
    node = folder / "sample.test.cjs"
    py = folder / "test_sample.py"
    node.write_text("require('node:test')('node fixture', () => {});", encoding="utf8")
    py.write_text("def test_positive(): assert True", encoding="utf8")

    def check(expected):
        proc = subprocess.run([sys.executable, str(runner)], cwd=tmp_path, capture_output=True,
                              env=dict(os.environ, PYTEST_ADDOPTS="-k impossible"),
                              timeout=120, encoding="utf8")
        assert proc.returncode == expected, proc
        assert "do not print" not in (proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    green = check(0)
    assert green["passed"] == 2
    assert green["not_run"] and green["scope"] == "isolated"
    node.write_text("require('node:test')('node failure', () => {throw Error('do not print')});",
                    encoding="utf8")
    py.write_text("def test_counterexample(): assert False, 'do not print'", encoding="utf8")
    red = check(1)
    assert red["failed"] == 2
    assert red["results"][0]["failures"] == ["node failure"]
    assert red["results"][1]["failures"] == ["test_counterexample"]
    node.write_text("require('node:test')('node fixture', () => {});", encoding="utf8")
    py.write_text("def test_positive(): assert True", encoding="utf8")
    assert check(0) == green
