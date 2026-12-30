"""Run the reviewed, offline Web samples from this checkout. Print only a JSON summary."""
import hashlib
import json
import os
from pathlib import Path
import shutil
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


def candidate_identity():
    """A copied test folder or an archive has no checkout identity of its own."""
    if not (ROOT / ".git").exists():
        return None

    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT,
                                       stderr=subprocess.DEVNULL, timeout=30)

    try:
        commit, tree = git("rev-parse", "HEAD", "HEAD^{tree}").decode("ascii").split()
        return dict(commit=commit, tree=tree, clean=not git("status", "--porcelain=v1", "-uall"))
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def run(group, file, destination=None):
    # A short, per-file parent leaves room for nested attempt paths on Windows.
    with TemporaryDirectory(prefix="") as tmp:
        folder = Path(tmp)
        row = execute(group, file, folder, destination is not None)
        if destination is not None and (row["failures"] or "error" in row):
            (folder / "result.json").write_text(json.dumps(row, indent=2), encoding="utf8")
            destination.mkdir()
            for name in ("result.json", "output.log", "tests.xml"):
                if (folder / name).is_file():
                    shutil.copyfile(folder / name, destination / name)
        return row


def execute(group, file, folder, capture):
    row = dict(group=group, file=file, timeout_seconds=FILE_TIMEOUT_SECONDS, exit=None,
               passed=0, successes=[], failures=[], skipped=[])
    report = folder / "tests.xml"
    if file.endswith(".test.cjs"):
        command = ["node", "--test", "--test-concurrency=1", "--test-reporter=junit",
                   f"--test-reporter-destination={report}"]
        if capture:
            command.extend(["--test-reporter=spec", "--test-reporter-destination=stdout"])
        command.append(file)
    elif file.endswith(".py"):
        command = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider",
                   "--import-mode=importlib", f"--basetemp={folder / 'p'}", f"--junitxml={report}", file]
    else:
        return dict(row, error="unsupported file")
    try:
        with open(folder / "output.log" if capture else os.devnull, "wb") as output:
            result = subprocess.run(command, cwd=ROOT, env=environment(), timeout=FILE_TIMEOUT_SECONDS,
                                    stdout=output, stderr=subprocess.STDOUT)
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
    local = os.environ.get("UI_TEST_ISOLATED_FAILURES")
    failures = None
    if local and "CI" not in os.environ and "GITHUB_ACTIONS" not in os.environ:
        try:
            failures = Path(local).resolve()
            if failures.is_relative_to(ROOT):
                raise ValueError
            failures.mkdir(mode=0o700)
        except (OSError, ValueError, RuntimeError):
            print("Use a new local failure directory outside the checkout.", file=sys.stderr)
            return 2
    candidate = candidate_identity()
    rows = []
    for group, files in manifest.items():
        for file in files:
            destination = failures / str(len(rows) + 1) if failures else None
            rows.append(run(group, file, destination))
    passed = sum(row["passed"] for row in rows)
    failed = sum(len(row["failures"]) + int("error" in row) for row in rows)
    skipped = sum(len(row["skipped"]) for row in rows)
    after = candidate_identity()
    status = int(bool(failed or skipped or not passed or candidate != after))
    summary = dict(scope="isolated", candidate=candidate, candidate_after=after, exit=status,
                   manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
                   results=rows, passed=passed, failed=failed, skipped=skipped,
                   not_run=["tests outside isolated.json", "live Midscene and Chrome MCP",
                            "customer workflows", "independent report review",
                            "fresh desktop conversations and physical device changes",
                            "browser pixel comparisons and live provider traffic"])
    print(json.dumps(summary, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
