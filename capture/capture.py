#!/usr/bin/env python3
"""One screenshot and one captioned recording of the n8n editor after a move: the old data, one call, the list of executions.

    capture.py unfixed    the move with the official tools only
    capture.py new        the repaired move

A recording is a series of real browser screenshots with captions and coloured frames added (film.py). Every caption is
added only after n8n has confirmed what it says, and no picture is taken while one of n8n's own pop-ups is open
or anything covers a line of the list, the status or a node of the workflow.
If anything differs, the run fails and writes nothing.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from html import escape
from math import ceil
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import APIRequestContext, Locator, Page, sync_playwright

from film import GREEN, RED, Mark, Scene, Shot, write_gif, write_webm

N8N, OUT, BASELINE = "http://localhost:5678", Path("/out"), Path("/baseline.json")
WORKFLOW = "demoEnquiry00001"
ENQUIRY = {"name": "Priya Nair", "email": "priya.nair@example.com"}
EXPECTED = {"unfixed": (500, 0), "new": (200, 1)}  # HTTP status, executions added to the list
# A throwaway owner for a database that is deleted afterwards.
OWNER = {"email": "owner@example.com", "firstName": "Demo", "lastName": "Owner", "password": "Throwaway-pass-1"}
PICTURE, FILM = {"width": 1600, "height": 900}, {"width": 1280, "height": 720}
# What n8n opens by itself: the "Production Checklist" and other pop-overs, error messages in the corner, dialogs, banners.
POPUPS = ('[data-test-id="suggested-actions-close"], [data-test-id="suggested-action-item"], [data-reka-popper-content-wrapper], '
          '.el-notification, .el-message, .el-overlay, [role="dialog"], '
          '[data-test-id="notification-permission-banner"], [data-test-id="nps-survey-modal"]')
CLOSE = ('[data-test-id="suggested-actions-close"], .el-notification__closeBtn, .el-dialog__headerbtn, '
         '[data-test-id="notification-banner-dismiss"], [role="dialog"] button[aria-label="Close"]')
ROW = '[data-test-id^="execution-details-"]'
# Marks what lies over this element, so that HIDE can take it out of the picture. Whether it draws anything there is not guessed
# from its style: covered() compares the picture with and without it.
# Every 10 pixels, goes down through all that lies there until it meets the element. Only what is inside the element may be on top,
# whatever container the rest is in. If a container of the element is on top, that is its ::before or ::after; at the rim that is
# normal (n8n fades the top of the list), further in it counts.
MARK = r"""n => {
    const all = new CSSStyleSheet();  // the browser leaves out what lets the mouse through, so nothing may do that for a moment
    all.replaceSync('*, *::before, *::after { pointer-events: auto !important }');
    document.adoptedStyleSheets.push(all);
    const over = new Set();
    try {
        const b = n.getBoundingClientRect(), steps = size => Math.max(4, Math.ceil(size / 10)), nx = steps(b.width), ny = steps(b.height);
        for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
            const x = (i + 0.5) / nx, y = (j + 0.5) / ny, inside = Math.min(x, y, 1 - x, 1 - y) > 0.2;
            const stack = document.elementsFromPoint(b.x + b.width * x, b.y + b.height * y), at = stack.findIndex(e => n.contains(e));
            if (!stack.length) return { problem: 'is outside the picture' };
            if (at < 0 && inside) return { problem: 'is not visible' };
            for (const e of stack.slice(0, Math.max(at, 0))) if (inside || !e.contains(n)) over.add(e);
        }
    } finally { document.adoptedStyleSheets = document.adoptedStyleSheets.filter(s => s !== all); }
    return { over: [...over].map(e => {
        e.setAttribute(e.contains(n) ? 'data-over-parts' : 'data-over', '');
        return '<' + e.tagName.toLowerCase() + ' class="' + (e.getAttribute('class') || '') + '">';
    }) };
}"""
UNMARK = "() => document.querySelectorAll('[data-over], [data-over-parts]').forEach(e => { e.removeAttribute('data-over'); e.removeAttribute('data-over-parts') })"
HIDE = ("[data-over], [data-over]::before, [data-over]::after, [data-over-parts]::before, [data-over-parts]::after "
        "{ visibility: hidden !important; transition: none !important }")
FAINT, FEW = 16, 25  # a pixel counts if a colour differs by more than 16 of 255; fewer than 25 such pixels are ignored
RIM = 4  # the outermost pixels are not compared, so that a thin frame around the item does not count


def call() -> tuple[int, str]:
    """A 404 means that n8n has not registered the webhook yet. It starts nothing, so asking again is harmless."""
    request = urllib.request.Request(f"{N8N}/webhook/demo-enquiry", json.dumps(ENQUIRY).encode(), {"Content-Type": "application/json"})
    for _ in range(60):
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                return e.code, e.read().decode()
        time.sleep(1)
    return 404, ""


def ask(api: APIRequestContext, path: str, **params: str):
    r = api.get(f"{N8N}/rest/{path}", params=params)
    if not r.ok:
        raise RuntimeError(f"{path}: HTTP {r.status} {r.text()[:200]}")
    return r.json()["data"]


def executions(api: APIRequestContext) -> dict[str, str]:
    """Id and status of the latest executions of the workflow in the picture, newest first."""
    results = ask(api, "executions", filter=json.dumps({"workflowId": WORKFLOW}), limit="50")["results"]
    return {str(x["id"]): x["status"] for x in results}


def old_data(api: APIRequestContext) -> str:
    """Compares the ids n8n lists now with those of the old system. Returns what the caption may say."""
    listed: dict[str, set[str]] = {kind: {str(x["id"]) for x in ask(api, kind)} for kind in ("workflows", "credentials")}
    listed["executions"], cursor = set(), None
    while True:
        page = ask(api, "executions", limit="100", **({"cursor": cursor} if cursor else {}))
        listed["executions"] |= {str(x["id"]) for x in page["results"]}
        cursor = page.get("nextCursor")
        if not cursor:
            break
    baseline = json.loads(BASELINE.read_text())
    for kind, ids in listed.items():
        if not baseline[kind] or (missing := set(baseline[kind]) - ids):
            raise RuntimeError(f"{kind}: {len(missing) if baseline[kind] else 'all'} of the old ones are not in the new n8n")
    n = {kind: len(baseline[kind]) for kind in listed}
    return f"All {n['workflows']} workflows, {n['credentials']} logins and {n['executions']} old runs are there"


def changed(page: Page, item: Locator, one: bytes, other: bytes) -> bool:
    """Does the item look different in the two pictures?"""
    box, size = item.bounding_box(), page.viewport_size
    area = (max(0, int(box["x"]) + RIM), max(0, int(box["y"]) + RIM),
            min(size["width"], ceil(box["x"] + box["width"]) - RIM), min(size["height"], ceil(box["y"] + box["height"]) - RIM))
    a, b = (Image.open(io.BytesIO(png)).convert("RGB").crop(area) for png in (one, other))
    red, green, blue = ImageChops.difference(a, b).split()
    most = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    return sum(most.histogram()[FAINT + 1:]) >= FEW


def covered(page: Page, needed: list[Locator], png: bytes) -> list[str]:
    """Hides all that lies over the needed things and takes the picture again. What then looks different was covered in `png`."""
    try:
        marked = [(item, item.evaluate(MARK)) for item in needed]
        found = [f"{item} {m['problem']}" for item, m in marked if "problem" in m]
        bare = page.screenshot(style=HIDE)
        for item, m in marked:
            if "problem" not in m and changed(page, item, png, bare):
                found.append(f"{item} is covered by {' or '.join(m['over'])}" if m["over"] else f"{item} changed while the picture was taken")
        return found
    finally:
        page.evaluate(UNMARK)


def popups(page: Page) -> list[str]:
    return [f"n8n's own pop-up is open: {' '.join(p.inner_text().split())[:80]!r}" for p in page.locator(POPUPS).filter(visible=True).all()]


SHEETS = {  # ways to draw a sheet; the last one draws nothing
    "background": "background:#f0f",
    "inner shadow": "box-shadow:inset 0 0 0 5000px #f0f",
    "border": "box-sizing:border-box;border:5000px solid #f0f",
    "picture border": "border-image:linear-gradient(#f0f,#f0f) 0 fill",
    "outline": "outline:5000px solid #f0f;outline-offset:-5000px",
    "nothing": "box-sizing:border-box;border:5000px solid transparent;box-shadow:inset 0 0 0 5000px transparent",
}


def test_the_check(page: Page, needed: list[Locator]) -> None:
    """Lays sheets over each item, inside the item's own container and invisible to the mouse.

    Every sheet that draws something has to be noticed, however it is drawn; an empty one must not be."""
    for item in needed:
        for kind, style in SHEETS.items():
            sheet = item.evaluate_handle("""(n, style) => { const d = document.createElement('div');
                d.style = 'position:fixed;left:-5000px;top:-5000px;width:10000px;height:10000px;z-index:99999;pointer-events:none;' + style;
                return n.parentElement.appendChild(d) }""", style)
            try:
                problems = covered(page, [item], page.screenshot())
            finally:
                sheet.evaluate("d => d.remove()")
            if kind != "nothing" and not any(" is covered by " in p for p in problems):
                raise RuntimeError(f"the check for covered items did not notice a sheet ({kind}) over {item}. Nothing kept.")
            if kind == "nothing" and problems and not covered(page, [item], page.screenshot()):
                raise RuntimeError(f"the check for covered items took an empty sheet for a cover: {problems[0]}. Nothing kept.")


def photo(page: Page, needed: list[Locator]) -> bytes:
    """A screenshot with no pop-up just before and just after it, and nothing over the needed things. Closes n8n's pop-ups;
    fails if one stays."""
    problems: list[str] = []
    for _ in range(8):
        for button in page.locator(CLOSE).filter(visible=True).all():
            print("  closing a pop-up of n8n")
            try:
                button.click(timeout=2000)
            except Exception:  # it may close by itself; the check below decides
                pass
        page.mouse.move(page.viewport_size["width"] - 3, page.viewport_size["height"] - 3)
        try:
            problems = popups(page)
            if not problems:
                png = page.screenshot()
                problems = popups(page) + covered(page, needed, png)
                if not problems:
                    return png
        except Exception as e:  # a pop-up that vanishes while it is being read
            problems = [str(e).splitlines()[0]]
        page.wait_for_timeout(700)
    raise RuntimeError("; ".join(problems) + ". Nothing kept.")


def open_list(page: Page, selected: str, newest: str) -> list[Locator]:
    """Opens the list of executions with one of them selected. Returns what has to be visible in the picture."""
    page.goto(f"{N8N}/workflow/{WORKFLOW}/executions/{selected}", wait_until="load")
    page.get_by_test_id(f"execution-details-{newest}").wait_for(timeout=60_000)
    label, nodes = page.get_by_test_id("execution-preview-label"), page.locator('[data-test-id="execution-preview-host"] .vue-flow__node')
    label.wait_for(timeout=60_000)
    nodes.nth(3).wait_for(timeout=60_000)
    page.wait_for_timeout(3000)  # the checklist opens a moment after the page, and the list slides in
    rows = page.locator(ROW)
    if (seen := rows.first.get_attribute("data-test-id")) != f"execution-details-{newest}":
        raise RuntimeError(f"the first line of the list is {seen}, expected execution {newest}")
    listing = page.get_by_test_id("current-executions-list").bounding_box()
    end = min(listing["y"] + listing["height"], page.viewport_size["height"])
    whole = [row for row in rows.all() if (box := row.bounding_box()) and box["y"] + box["height"] <= end]  # the last line is cut off
    return [whole[0], label, *nodes.all(), *whole[1:]]


def show_call(page: Page, status: int, answer: str) -> list[Locator]:
    colour = GREEN if status == 200 else RED
    text = answer if len(answer) <= 160 else answer[:160] + " ..."
    page.goto("about:blank")
    page.set_content(f"""<body style="margin:0;padding:40px 60px;font:26px sans-serif;color:#101828;background:#f9fafb">
        <p>A visitor sends the enquiry form:</p>
        <pre style="font-size:26px;background:#fff;border:1px solid #d0d5dd;padding:20px">POST /webhook/demo-enquiry\n{escape(json.dumps(ENQUIRY))}</pre>
        <p style="margin-top:40px">n8n answers:</p>
        <div id="answer" style="background:#fff;border:1px solid #d0d5dd;padding:20px"><b style="font-size:56px;color:{colour}">HTTP {status}</b>
        <pre style="font-size:24px;white-space:pre-wrap;overflow-wrap:anywhere">{escape(text)}</pre></div>""")
    return [page.locator("#answer")]


def note_source(names: list[str]) -> None:
    """Records which run made these files. scripts/update_readme.py turns it into the text beside the pictures."""
    path = OUT / "source.json"
    source = json.loads(path.read_text()) if path.exists() else {}
    for f in names:
        source[f] = {
            "made": "containers",
            "date": time.strftime("%Y-%m-%d", time.gmtime()),
            "commit": os.environ.get("GIT_COMMIT") or None,
            "sha256": hashlib.sha256((OUT / f).read_bytes()).hexdigest(),
        }
    path.write_text(json.dumps(source, indent=2, sort_keys=True) + "\n")


def main() -> int:
    name = sys.argv[1]
    expected = EXPECTED[name]
    repaired = name == "new"
    tmp = Path(tempfile.mkdtemp())
    scenes: list[Scene] = []
    with sync_playwright() as p:
        p.selectors.set_test_id_attribute("data-test-id")  # n8n's spelling; Playwright expects data-testid
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport=FILM)
        api = ctx.request
        api.post(f"{N8N}/rest/owner/setup", data=OWNER)  # refused once an owner exists; then just sign in
        login = api.post(f"{N8N}/rest/login", data={"emailOrLdapLoginId": OWNER["email"], "password": OWNER["password"]})
        if not login.ok:
            raise RuntimeError(f"sign-in: HTTP {login.status} {login.text()[:200]}")
        page = ctx.new_page()

        def scene(caption: str, seconds: float, gif: float, needed: list[Locator], marks: Callable[[], list[Mark]] = list) -> None:
            shots, begin = [], time.monotonic()
            started = begin
            while started - begin < seconds:
                shot = Shot(photo(page, needed), 0, marks())
                page.wait_for_timeout(200)
                now = time.monotonic()
                shot.seconds, started = now - started, now
                shots.append(shot)
            scenes.append(Scene(caption, shots, gif))
            print(f"  {caption}")

        def result() -> tuple[int, int]:
            now = executions(api)
            return status, len([i for i in now if i not in before])

        before = executions(api)
        newest = next(iter(before))
        # A run that succeeded: opening a failed one makes n8n show that old error in the corner of the picture.
        good = next(i for i, s in before.items() if s == "success")

        needed = open_list(page, good, newest)
        photo(page, needed)  # closes what n8n has opened
        test_the_check(page, needed)
        scene("The same move, plus one repair step" if repaired else "n8n moved with its own standard tools only", 4, 2.5, needed)
        listing = page.get_by_test_id("current-executions-list")
        scene(old_data(api), 5, 3.5, needed, lambda: [Mark(listing.bounding_box(), GREEN)])

        status, answer = call()
        for _ in range(60 if repaired else 10):  # n8n may store the execution just after it has answered
            if result() == expected and repaired:
                break
            time.sleep(0.5)
        if result() != expected:
            raise RuntimeError(f"{name}: HTTP status and executions added are {result()}, expected {expected}. Nothing kept.")
        shown = show_call(page, status, answer)
        scene("The same request as before: this time it succeeds" if repaired else "A new request comes in: n8n answers with an error",
              5, 4, shown, lambda: [Mark(shown[0].bounding_box(), GREEN if repaired else RED)])

        after = executions(api)
        if repaired:
            newest = good = next(i for i in after if i not in before)
            if after[newest] != "success":
                raise RuntimeError(f"{name}: the new execution ended as {after[newest]}. Nothing kept.")
        needed = open_list(page, good, newest)

        def top() -> list[Mark]:
            return [Mark(needed[0].bounding_box(), GREEN if repaired else RED, "the new request" if repaired else "still an old run")]
        scene("And it was saved: it is at the top of the list" if repaired else "And it was not saved: nothing new in the list", 5, 4, needed, top)
        scene("Old data complete, new request answered and saved" if repaired else "Old data complete, but the new request is lost", 4, 3, needed, top)
        storage = ctx.storage_state()
        ctx.close()

        ctx = browser.new_context(viewport=PICTURE, storage_state=storage)
        page = ctx.new_page()
        (tmp / f"executions-{name}.png").write_bytes(photo(page, open_list(page, good, newest)))
        if (last := (status, len([i for i in executions(ctx.request) if i not in before]))) != expected:
            raise RuntimeError(f"{name}: at the end HTTP status and executions added are {last}, expected {expected}. Nothing kept.")
        ctx.close()
        browser.close()

    webm, gif = tmp / f"recording-{name}.webm", tmp / f"recording-{name}.gif"
    print(f"{webm.name}: {write_webm(scenes, webm):.1f} s, {webm.stat().st_size:,} bytes")
    print(f"{gif.name}: {write_gif(scenes, gif):.1f} s, {gif.stat().st_size:,} bytes")
    names = sorted(f.name for f in tmp.iterdir())
    for f in names:
        shutil.copyfile(tmp / f, OUT / f)
    note_source(names)
    print(f"{name}: HTTP {expected[0]}, {expected[1]} executions added, no pop-up and nothing covered in any picture; wrote {', '.join(names)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
