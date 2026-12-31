#!/usr/bin/env python3
"""Draws docs/media/result.svg from reports/acceptance.json. Without a finished run there is no picture."""

from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLOURS = {"passed": "#14804a", "failed": "#b42318", "not run": "#667085"}


def draw(run: dict) -> str:
    rows = []
    for i, t in enumerate(run["tests"]):
        y = 96 + i * 34
        rows.append(f'<text x="24" y="{y}" font-weight="700" fill="{COLOURS[t["result"]]}">{t["result"]}</text>'
                    f'<text x="104" y="{y}" fill="#1d2939">{escape(t["name"])}</text>')
    height = 96 + len(run["tests"]) * 34
    title = f'{run["passed"]} of {run["total"]} tests passed, {run["started"][:10]}'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" font-family="sans-serif" font-size="16">'
            f'<rect width="760" height="{height}" rx="8" fill="#f4f8fc"/>'
            f'<text x="24" y="44" font-size="24" font-weight="700" fill="#1d2939">{escape(title)}</text>'
            f'{"".join(rows)}</svg>\n')


def main() -> int:
    data = ROOT / "reports/acceptance.json"
    if not data.exists():
        print("reports/acceptance.json is missing: run bash demo.sh first")
        return 1
    (ROOT / "docs/media/result.svg").write_text(draw(json.loads(data.read_text())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
