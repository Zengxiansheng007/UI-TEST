"""Run the reviewed, offline Web samples from this checkout. Print only a JSON summary."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "skills/ui-test"
# Per file. The enclosing job has a separate deadline for the complete selection.
FILE_TIMEOUT_SECONDS = 2400


def environment():
    env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "PATHEXT", "TEMP", "TMP", "TMPDIR")
           if key in os.environ}
    paths = [SUITE, SUITE / "scripts", SUITE / "tests"]
    paths.extend(sorted((ROOT / "skills").glob("*/tests")))
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               UI_TEST_SUITE=str(SUITE), PYTHONPATH=os.pathsep.join(map(str, paths)))
    return env


def run(group, file):
    row = dict(group=group, file=file, timeout_seconds=FILE_TIMEOUT_SECONDS, exit=None,
               passed=0, successes=[], failures=[], skipped=[])
    with TemporaryDirectory() as tmp:
        report = Path(tmp) / "tests.xml"
        if file.endswith(".test.cjs"):
            command = ["node", "--test", "--test-concurrency=1", "--test-reporter=junit",
                       f"--test-reporter-destination={report}", file]
        elif file.endswith(".py"):
            command = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider",
                       "--import-mode=importlib", f"--junitxml={report}", file]
        else:
            return dict(row, error="unsupported file")
        try:
            result = subprocess.run(command, cwd=ROOT, env=environment(), timeout=FILE_TIMEOUT_SECONDS,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            row["exit"] = result.returncode
            cases = ElementTree.parse(report).findall(".//testcase")
        except (OSError, subprocess.TimeoutExpired, ElementTree.ParseError) as exc:
            return dict(row, error=type(exc).__name__)

    for case in cases:
        name = case.get("name", "?").replace(str(ROOT), ".")
        if case.find("skipped") is not None:
            row["skipped"].append(name)
        elif case.find("failure") is not None or case.find("error") is not None:
            row["failures"].append(name)
        else:
            row["passed"] += 1
            row["successes"].append(name)
    if not cases or (result.returncode and not row["failures"]):
        row["error"] = "no cases or runner failed"
    return row


def main():
    manifest_bytes = Path(__file__).with_name("isolated.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    rows = [run(group, file) for group, files in manifest.items() for file in files]
    passed = sum(row["passed"] for row in rows)
    failed = sum(len(row["failures"]) + int("error" in row) for row in rows)
    skipped = sum(len(row["skipped"]) for row in rows)
    summary = dict(scope="isolated", manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
                   results=rows, passed=passed, failed=failed, skipped=skipped,
                   not_run=["tests outside isolated.json", "live Midscene and Chrome MCP",
                            "customer workflows", "independent report review",
                            "fresh desktop conversations and physical device changes",
                            "browser pixel comparisons and live provider traffic"])
    print(json.dumps(summary, indent=2))
    return int(bool(failed or skipped or not passed))


if __name__ == "__main__":
    sys.exit(main())
