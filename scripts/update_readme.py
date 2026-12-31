#!/usr/bin/env python3
"""Fills the two generated parts of README.md from files that exist: the acceptance result and the media.

    python3 scripts/update_readme.py           rewrite README.md
    python3 scripts/update_readme.py --check   fail if README.md claims anything else
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
REPORT = "reports/acceptance.md"
MEDIA = {
    "docs/media/result.svg": "![Result of every test in the last committed run]({})",
    "docs/media/executions-unfixed.png": "![n8n after the official tools only: the call is not in the list]({})",
    "docs/media/executions-new.png": "![n8n after the repaired move: the call is in the list]({})",
    "docs/media/recording-unfixed.webm": "[Recording: one call after the official tools only]({})",
    "docs/media/recording-new.webm": "[Recording: the same call after the repaired move]({})",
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


def media() -> str:
    there = [text.format(path) for path, text in MEDIA.items() if (ROOT / path).exists()]
    return "\n\n".join(there) or "*No pictures yet.* A real run produces them: [docs/media/README.md](docs/media/README.md)."


def main() -> int:
    old = README.read_text()
    # The table row cannot sit between comment lines without breaking the table, so it is found by its first cell.
    new, rows = re.subn(r"^\| Automated suite, .*$", lambda _: acceptance(), old, flags=re.M)
    new, places = re.subn(r"(<!-- media:start -->\n).*?(\n<!-- media:end -->)", lambda m: m[1] + media() + m[2], new, flags=re.S)
    if (rows, places) != (1, 1):
        raise SystemExit("README.md: the row of the automated suite or the media markers are missing")
    if "--check" in sys.argv:
        if new != old:
            print("README.md does not match the reports; run python3 scripts/update_readme.py")
            return 1
        print("README.md matches the reports")
        return 0
    README.write_text(new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
