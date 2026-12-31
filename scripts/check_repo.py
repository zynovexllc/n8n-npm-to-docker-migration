#!/usr/bin/env python3
"""Repository hygiene: no secrets, no real addresses, pinned versions, working links, consistent demo data."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = {".md", ".py", ".mjs", ".json", ".yml", ".sh", ".sql", "", ".txt"}
FORBIDDEN = {
    "email address outside example.com": r"[\w.+-]+@(?!example\.com\b|users\.noreply\.github\.com\b)[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY",
    "API key or token": r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_\w{20,}|github_pat_\w+|xox[abprs]-[\w-]+|AIza[\w-]{30,}|AKIA[0-9A-Z]{16})",
    "UUID (task or run id)": r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    "private network address": r"\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b",
    "home directory": r"/home/(?!node\b)\w+",
}
problems: list[str] = []


def files() -> list[Path]:
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True)
    if listed.returncode == 0 and listed.stdout:
        return [ROOT / f for f in listed.stdout.splitlines() if (ROOT / f).is_file()]
    return [f for f in ROOT.rglob("*") if f.is_file() and not {".git", "__pycache__", "work"} & set(f.relative_to(ROOT).parts)]


def main() -> int:
    for f in files():
        if f.suffix not in TEXT:
            continue
        name, text = f.relative_to(ROOT), f.read_text()
        for label, pattern in FORBIDDEN.items():
            problems.extend(f"{name}: {label}: {m[0]}" for m in re.finditer(pattern, text))
        if f.name in ("compose.yml", "Dockerfile"):
            for image in re.findall(r"^(?:x-[\w-]+: &[\w-]+|FROM|[ \t]+image:)[ \t]+([^*\s]+)$", text, re.M):
                if not re.search(r":[\w.-]+@sha256:[0-9a-f]{64}$", image):
                    problems.append(f"{name}: image without version and digest: {image}")
        if f.suffix == ".md":
            for target in re.findall(r"\]\(([^)#\s]+)[^)]*\)", text):
                if not target.startswith("http") and not (f.parent / target).exists():
                    problems.append(f"{name}: broken link: {target}")

    old = re.search(r"n8n@(\S+)", (ROOT / "demo/old/Dockerfile").read_text())[1]
    new = re.search(r"&n8n-2 n8nio/n8n:([\d.]+)@", (ROOT / "compose.yml").read_text())[1]
    if old != new:
        problems.append(f"the first move must keep the version: npm {old}, Docker {new}")

    credentials = {c["id"]: c["type"] for c in json.loads((ROOT / "demo/credentials.json").read_text())}
    used = set()
    for path in sorted((ROOT / "demo/workflows").glob("*.json")):
        w = json.loads(path.read_text())
        names = {n["name"] for n in w["nodes"]}
        if w["id"] != path.stem:
            problems.append(f"{path.name}: file name and workflow id differ")
        for source, out in w["connections"].items():
            for t in (t for branch in out["main"] for t in branch):
                if source not in names or t["node"] not in names:
                    problems.append(f"{path.name}: connection to a missing node: {source} -> {t['node']}")
        for n in w["nodes"]:
            for kind, ref in n.get("credentials", {}).items():
                used.add(ref["id"])
                if credentials.get(ref["id"]) != kind:
                    problems.append(f"{path.name}: {n['name']} uses an unknown credential {ref['id']}")
    if used != set(credentials):
        problems.append(f"credentials that no workflow uses: {set(credentials) - used}")

    print("\n".join(problems) or "repository checks passed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
