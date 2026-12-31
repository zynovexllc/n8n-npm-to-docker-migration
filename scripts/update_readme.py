#!/usr/bin/env python3
"""Fills the generated parts of README.md and docs/media/README.md from files that exist: the acceptance result, the media,
and which run made the media (docs/media/source.json).

    python3 scripts/update_readme.py           rewrite both files
    python3 scripts/update_readme.py --check   fail if they claim anything else
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
MEDIA_README = ROOT / "docs/media/README.md"
REPORT = "reports/acceptance.md"
MEDIA = {
    "docs/media/result.svg": "![Result of every test in the last committed run]({})",
    "docs/media/recording-unfixed.gif": "![Official tools only: the old data is there, but a new request is answered with an error and not saved]({})",
    "docs/media/recording-unfixed.webm": "[Full recording, official tools only (WebM)]({})",
    "docs/media/recording-new.gif": "![Repaired move: the same request succeeds and is saved]({})",
    "docs/media/recording-new.webm": "[Full recording, repaired move (WebM)]({})",
    "docs/media/executions-unfixed.png": "![n8n after the official tools only: the call is not in the list]({})",
    "docs/media/executions-new.png": "![n8n after the repaired move: the call is in the list]({})",
}


def acceptance() -> str:
    data = ROOT / "reports/acceptance.json"
    label = "Automated suite, this repository"
    if not data.exists():
        return f"| {label} | **Not run yet.** [{REPORT}]({REPORT}) is a placeholder until the first run |"
    run = json.loads(data.read_text())
    if not run["started"] or not run["old"]:
        return f"| {label} | **Last run did not finish**, see [{REPORT}]({REPORT}) |"
    return (f"| {label} | [{run['passed']} of {run['total']} tests passed]({REPORT}). "
            f"n8n {run['old']['n8n']} to {run['upgradedTo'] or 'no upgrade'}, {run['started'][:10]} |")


def source(up: str) -> str:
    """One line for each run that made the pictures. Stops if a file is not the one that was recorded."""
    record = ROOT / "docs/media/source.json"
    known = json.loads(record.read_text()) if record.exists() else {}
    runs: dict[str, list[str]] = {}
    for path in MEDIA:
        name = Path(path).name
        if name == "result.svg" or not (ROOT / path).exists():
            continue
        entry = known.get(name)
        if not entry or entry["sha256"] != hashlib.sha256((ROOT / path).read_bytes()).hexdigest():
            raise SystemExit(f"{path}: docs/media/source.json does not say which run made this file")
        if entry["made"] == "containers":
            how = "in containers by `bash demo.sh media`" + (f", commit {entry['commit']}" if entry["commit"] else "")
        else:
            how = f"with a real n8n and a real PostgreSQL, but **without Docker**: [the run]({up}reports/native-run.md)"
        runs.setdefault(f"made on {entry['date']} {how}", []).append(f"`{name}`")
    return "\n".join(f"- {', '.join(names)}: {how}" for how, names in runs.items())


def media() -> str:
    there = [text.format(path) for path, text in MEDIA.items() if (ROOT / path).exists()]
    if made := source(""):
        there.append(f"Where they come from:\n\n{made}")
    return "\n\n".join(there) or "*No pictures yet.* A real run produces them: [docs/media/README.md](docs/media/README.md)."


def main() -> int:
    old = README.read_text()
    # The table row cannot sit between comment lines without breaking the table, so it is found by its first cell.
    new, rows = re.subn(r"^\| Automated suite, .*$", lambda _: acceptance(), old, flags=re.M)
    new, places = re.subn(r"(<!-- media:start -->\n).*?(\n<!-- media:end -->)", lambda m: m[1] + media() + m[2], new, flags=re.S)
    if (rows, places) != (1, 1):
        raise SystemExit("README.md: the row of the automated suite or the media markers are missing")
    old_media = MEDIA_README.read_text()
    text = source("../../") or "There are no screenshots or recordings yet."
    new_media, places = re.subn(r"(<!-- source:start -->\n).*?(\n<!-- source:end -->)", lambda m: m[1] + text + m[2], old_media, flags=re.S)
    if places != 1:
        raise SystemExit("docs/media/README.md: the source markers are missing")
    if "--check" in sys.argv:
        if (new, new_media) != (old, old_media):
            print("README.md or docs/media/README.md does not match the files; run python3 scripts/update_readme.py")
            return 1
        print("README.md and docs/media/README.md match the files")
        return 0
    README.write_text(new)
    MEDIA_README.write_text(new_media)
    return 0


if __name__ == "__main__":
    sys.exit(main())
