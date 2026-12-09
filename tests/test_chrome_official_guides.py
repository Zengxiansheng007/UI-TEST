import re
from pathlib import Path


REFERENCE = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "explore-chrome"
    / "references"
    / "official-guides.md"
)
EXPECTED_GUIDES = {
    "chrome-devtools",
    "troubleshooting",
    "chrome-devtools-cli",
    "a11y-debugging",
    "cookie-debugging",
    "debug-optimize-lcp",
    "inspect-in-devtools",
    "memory-leak-debugging",
}
UPSTREAM = "https://github.com/ChromeDevTools/chrome-devtools-mcp"


def test_reference_exposes_all_eight_guides_at_one_immutable_plugin_source():
    reference = REFERENCE.read_text(encoding="utf-8")
    pins = re.findall(
        rf"^\| `([a-z0-9-]+)` \| [^|\n]+ \| \[(?:[^\]]+)\]"
        rf"\({re.escape(UPSTREAM)}/blob/([0-9a-f]{{40}})/skills/"
        rf"([a-z0-9-]+)/SKILL\.md\) \|$",
        reference,
        re.MULTILINE,
    )
    assert len(pins) == len(EXPECTED_GUIDES)
    assert {name for name, _, _ in pins} == EXPECTED_GUIDES
    assert all(name == source_name for name, _, source_name in pins)

    commits = {commit for _, commit, _ in pins}
    assert len(commits) == 1
    (commit,) = commits
    assert f"{UPSTREAM}/blob/{commit}/.codex-plugin/plugin.json" in reference
    assert re.search(r"`chrome-devtools-mcp@\d+\.\d+\.\d+`", reference)
