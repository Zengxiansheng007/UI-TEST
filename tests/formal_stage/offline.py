"""Open links from actual receipts in offline Chrome and check full-size pixels."""
import base64
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit
from urllib.request import url2pathname

from playwright.sync_api import sync_playwright


def load(path):
    return json.loads(path.read_bytes())


def image_bytes(url):
    if url.startswith("data:image/png;base64,"):
        return base64.b64decode(url.split(",", 1)[1], validate=True)
    ref = urlsplit(url)
    assert ref.scheme == "file" and not ref.netloc
    return Path(url2pathname(ref.path)).read_bytes()


def read(browser, link, expected, destination, name):
    assert link.startswith("file:///")
    page = browser.new_page(offline=True, viewport=dict(width=1280, height=810))
    page.set_default_timeout(5000)
    network = []
    page.on("request", lambda req: network.append(req.url) if req.url.startswith(("https:", "http:")) else None)
    page.goto(link)
    page.wait_for_selector("#case-1 header")
    assert "failed · 失败" in page.locator("#case-1 header").inner_text()
    assert "not_executed · 未执行" in page.locator("#case-2 header").inner_text()
    ordinary = page.locator("#case-1-step-1-image-1 img")
    assert not ordinary.is_visible()
    for details in page.locator("details").all():
        details.evaluate("d=>d.open=true")
    text = page.locator("body").inner_text()
    for value in ("林青", "沈星", "13****02", "消息 168 · 本地任务", "已受理 沈星 168",
                  "顾月", "已送达", "E_FORMAL_BUDGET_NODE"):
        assert value in text, (name, value)
    checked = []
    for anchor, row in expected.items():
        img = page.locator("#" + anchor + " img")
        assert img.count() == 1
        dims = img.evaluate("async i=>{await i.decode();return [i.naturalWidth,i.naturalHeight]}")
        assert dims[0] == 740 and dims[1] > 420
        url = img.evaluate("i=>i.src")
        if name == "portable":
            assert url.startswith("data:image/")
        assert hashlib.sha256(image_bytes(url)).hexdigest() == row["hash"]
        checked.append(dict(anchor=anchor, point=row["point"], pixels=dims, sha256=row["hash"]))
    ordinary.click()
    dialog = page.locator("dialog[open]")
    dialog.wait_for()
    dialog.locator('[data-viewer-action="actual"]').click()
    dialog.locator('[data-viewer-action="in"]').click()
    page.wait_for_function("()=>document.querySelector('dialog[open] img').getBoundingClientRect().width>740")
    page.keyboard.press("Escape")
    dialog.wait_for(state="hidden")
    assert ordinary.evaluate("i=>i.closest('button')===document.activeElement")
    assert not network
    page.screenshot(path=str(destination / (name + ".png")))
    page.close()
    return dict(link=link, inspected=checked, zoom_and_focus=True, network_requests=0)


if __name__ == "__main__":
    verified, rebuilt, restored, output = [Path(arg).resolve() for arg in sys.argv[1:]]
    output.mkdir(parents=True, exist_ok=False)
    original = load(verified)
    edition = load(restored)
    links = dict(daily=original["daily"], rebuilt=load(rebuilt)["report_url"],
                 portable=edition["report"], recovered=edition["shortcut"])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            for name, url in links.items():
                receipt = read(browser, url, original["images"], output, name)
                (output / (name + ".json")).write_text(json.dumps(receipt, indent=2), encoding="utf8")
                print(name, "checked six original captures, terminal failure and unexecuted node.")
        finally:
            browser.close()
