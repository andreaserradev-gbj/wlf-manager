#!/usr/bin/env python3
"""Sync the GITHUB-RELEASES section of CHANGELOG.md from published GitHub Releases."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
GITHUB_START = "<!-- GITHUB-RELEASES-START -->"
GITHUB_END = "<!-- GITHUB-RELEASES-END -->"
REPO_SLUG = "andreaserradev-gbj/wlf-manager"


def format_release(rel: dict) -> str:
    published = (rel.get("published_at") or "")[:10]
    tag = rel.get("tag_name") or ""
    name = (rel.get("name") or tag).strip()
    if tag and name.startswith(tag) and len(name) > len(tag):
        suffix = name[len(tag) :].strip()
        heading = f"## {tag} - {published} {suffix}"
    else:
        heading = f"## {name} - {published}"
    body = (rel.get("body") or "_No release notes._").strip() or "_No release notes._"
    return f"{heading}\n\n{body}"


def main() -> None:
    proc = subprocess.run(
        ["gh", "api", f"repos/{REPO_SLUG}/releases?per_page=100"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    releases = json.loads(proc.stdout)
    generated = "\n\n".join(format_release(r) for r in releases)

    current = CHANGELOG_PATH.read_text(encoding="utf-8")
    start = current.find(GITHUB_START)
    end = current.find(GITHUB_END)
    if start == -1 or end == -1 or end < start:
        sys.exit(f"Missing changelog markers: {GITHUB_START} / {GITHUB_END}")

    before = current[: start + len(GITHUB_START)]
    after = current[end:]
    body = f"\n\n{generated}\n\n" if generated else "\n\n"
    updated = f"{before}{body}{after}"
    if updated != current:
        CHANGELOG_PATH.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
