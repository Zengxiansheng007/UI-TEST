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
        for check in (*triggers, "监测", "写入", "Playwright", "登记", "授权", "缺口"):
            assert check in section, (owner, path, anchor, check)
        for fragment in re.findall(r"\]\(#([^)]+)\)", section):
            assert fragment in destinations, (owner, path, fragment)
