#!/usr/bin/env python3
"""One screenshot and one recording of the n8n editor after a move: the same call, and the list of executions.

    capture.py unfixed    the move with the official tools only
    capture.py new        the repaired move

Files are kept only if n8n really did what they are meant to show.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

from playwright.sync_api import APIRequestContext, Page, sync_playwright

N8N, OUT = "http://localhost:5678", Path("/out")
WORKFLOW = "demoEnquiry00001"
ENQUIRY = {"name": "Priya Nair", "email": "priya.nair@example.com"}
EXPECTED = {"unfixed": (500, 0), "new": (200, 1)}  # HTTP status, executions added to the list
# A throwaway owner for a database that is deleted afterwards.
OWNER = {"email": "owner@example.com", "firstName": "Demo", "lastName": "Owner", "password": "Throwaway-pass-1"}
SIZE = {"width": 1600, "height": 900}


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


def executions(api: APIRequestContext) -> set[str]:
    r = api.get(f"{N8N}/rest/executions", params={"filter": json.dumps({"workflowId": WORKFLOW}), "limit": "20"})
    if not r.ok:
        raise RuntimeError(f"list of executions: HTTP {r.status}")
    return {str(x["id"]) for x in r.json()["data"]["results"]}


def open_list(page: Page) -> None:
    page.goto(f"{N8N}/workflow/{WORKFLOW}/executions", wait_until="load")
    page.wait_for_selector('[data-test-id^="execution-details-"]', timeout=60_000)
    page.wait_for_timeout(3000)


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
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport=SIZE, record_video_dir="/tmp/video", record_video_size=SIZE)
        ctx.request.post(f"{N8N}/rest/owner/setup", data=OWNER)  # refused once an owner exists; then just sign in
        login = ctx.request.post(f"{N8N}/rest/login", data={"emailOrLdapLoginId": OWNER["email"], "password": OWNER["password"]})
        if not login.ok:
            raise RuntimeError(f"sign-in: HTTP {login.status} {login.text()[:200]}")
        page = ctx.new_page()
        open_list(page)
        before = executions(ctx.request)
        status, answer = call()
        page.set_content(f"<pre style='font-size:26px;padding:60px;white-space:pre-wrap'>POST /webhook/demo-enquiry\n{escape(json.dumps(ENQUIRY))}"
                         f"\n\nHTTP {status}\n{escape(answer[:600])}</pre>")
        page.wait_for_timeout(5000)
        open_list(page)
        added = len(executions(ctx.request) - before)
        shot = Path("/tmp/shot.png")
        page.screenshot(path=str(shot))
        page.wait_for_timeout(4000)
        video = page.video.path()
        ctx.close()
        browser.close()
    if (status, added) != expected:
        raise RuntimeError(f"{name}: HTTP {status}, {added} executions added; expected {expected}. Nothing kept.")
    shutil.copy(shot, OUT / f"executions-{name}.png")
    shutil.copy(video, OUT / f"recording-{name}.webm")
    note_source([f"executions-{name}.png", f"recording-{name}.webm"])
    print(f"{name}: HTTP {status}, {added} executions added; wrote executions-{name}.png and recording-{name}.webm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
