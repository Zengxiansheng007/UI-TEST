"""Check the public catalog and the linked entry in each selected package."""
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest


MAIN = Path(__file__).resolve().parents[1]


def launch(*args):
    return json.loads(subprocess.check_output([
        sys.executable, "-X", "utf8", "-B", str(MAIN / "scripts/ui_test_suite.py"),
        "--suite", str(MAIN), *args,
    ], timeout=30))


@pytest.mark.parametrize("owner", ["ui-test", "explore", "explore-chrome"])
def test_special_exploration_paths_in_selected_installation(owner):
    entry, = [row for row in launch("catalog")["entries"] if row["name"] == owner]
    if owner != "ui-test":
        actor = "Codex" if owner == "explore-chrome" else "Midscene"
        assert actor in entry["description"] and "原生" in entry["description"], owner
        assert "按需" in entry["description"] and "Playwright" in entry["description"], owner
    package = Path(launch("resolve", owner)["skill"])
    skill = (package / "SKILL.md").read_text(encoding="utf8")
    triggers = ("动态目标", "交互式", "关联用例")
    for trigger in triggers:
        assert trigger in entry["description"], (owner, trigger)
    links = re.findall(r"\[([^\]]+)\]\((references/[^)]+\.md)#([a-z-]+)\)", skill)
    routes = [(path, anchor) for label, path, anchor in links if all(t in label for t in triggers)]
    assert routes, owner
    for path, anchor in routes:
        reference = (package / path).read_text(encoding="utf8")
        sections = re.split(r"^#{2,4} (.+)$", reference, flags=re.MULTILINE)
        destinations = {re.sub(r"[,、]", "", heading.lower()).replace(" ", "-"): body
                        for heading, body in zip(sections[1::2], sections[2::2])}
        section = destinations[anchor]
        for check in (*triggers, "监测", "写入", "Playwright", "页面绑定", "原生", "按需", "登记", "授权", "缺口"):
            assert check in section, (owner, path, anchor, check)
        for fragment in re.findall(r"\]\(#([^)]+)\)", section):
            assert fragment in destinations, (owner, path, fragment)


def test_documented_modules_load_from_selected_owners():
    """Exercise imports only. Reading the guide must never reserve or run a case."""
    references = {
        "ui-test": "selected-workflow.md",
        "explore": "exploration-delivery.md",
        "explore-chrome": "p0-runtime.md",
    }
    modules = {
        "explore/scripts/exploration_stage.cjs": ("runExplorationStage",),
        "ui-test/scripts/chrome_batch.cjs": ("runChromeBatch", "inspectChromeBatch"),
        "explore-chrome/scripts/chrome_step.cjs": ("runChromeCase",),
        "explore-chrome/scripts/chrome_page.cjs": ("bindChromePage",),
        "explore/scripts/step_observation.cjs": ("observeStep",),
        "ui-test/scripts/observer/step_observation.cjs": ("observeStep",),
    }
    roots = {name: Path(launch("resolve", name)["skill"]) for name in references}
    for location, functions in modules.items():
        owner, relative = location.split("/", 1)
        exports = json.loads(subprocess.check_output([
            "node", "-e",
            "const mod = require(process.argv[1]); console.log(JSON.stringify("
            "Object.keys(mod).filter(k => typeof mod[k] === 'function')))",
            str(roots[owner] / relative),
        ], timeout=30))
        assert set(functions) <= set(exports), location
        guide = "explore" if "runExplorationStage" in functions else "explore-chrome"
        for name in (guide, "ui-test"):
            text = (roots[name] / "references" / references[name]).read_text(encoding="utf8")
            section = re.split(r"^#{2,4} ", text.split("Special exploration paths", 1)[1],
                               maxsplit=1, flags=re.MULTILINE)[0]
            assert location in section, (name, location)
            for function in functions:
                assert function in section, (name, function)
            for term in ("完整名称", "只读", "提交后", "封存计划", "write_guard.object.text"):
                assert term in section, (name, term)
