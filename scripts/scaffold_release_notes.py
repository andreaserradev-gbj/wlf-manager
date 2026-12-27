#!/usr/bin/env python3
"""Scaffold a player-first local release entry in CHANGELOG.md from commits since the last tag."""

from __future__ import annotations

import datetime
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
VERSION_PATH = REPO_ROOT / "VERSION"
LOCAL_START = "<!-- LOCAL-RELEASES-START -->"
LOCAL_END = "<!-- LOCAL-RELEASES-END -->"


def run_git(args: list[str]) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    version = args[0] if args else VERSION_PATH.read_text(encoding="utf-8").strip()
    subtitle = args[1].strip() if len(args) > 1 else ""
    tag = version if version.startswith("v") else f"v{version}"
    today = datetime.date.today().isoformat()

    existing = CHANGELOG_PATH.read_text(encoding="utf-8")
    if f"## {tag} - " in existing:
        print(f"Entry for {tag} already exists in CHANGELOG.md")
        return

    prev_tag = run_git(["describe", "--tags", "--abbrev=0"])
    log_range = f"{prev_tag}..HEAD" if prev_tag else "HEAD"
    raw_commits = run_git(["log", log_range, "--pretty=format:%s"])
    commits = [line.strip() for line in raw_commits.splitlines() if line.strip()]
    tech_bullets = "\n".join(f"- {c}" for c in commits) if commits else "- Describe technical changes here."

    heading = f"## {tag} - {today} — {subtitle}" if subtitle else f"## {tag} - {today} — Short Release Title"
    entry = (
        f"{heading}\n\n"
        "One-sentence summary of what this release improves for WLF players.\n\n"
        "### Highlights\n\n"
        "- **Feature or fix title** — Concise, player-facing impact (keep code names in Technical details below).\n\n"
        "<details>\n"
        "<summary>Technical details</summary>\n\n"
        f"{tech_bullets}\n\n"
        "</details>"
    )
    start = existing.find(LOCAL_START)
    end = existing.find(LOCAL_END)
    if start == -1 or end == -1 or end < start:
        sys.exit("Missing local changelog markers in CHANGELOG.md.")

    before = existing[: start + len(LOCAL_START)]
    local_body = existing[start + len(LOCAL_START) : end].strip()
    after = existing[end:]
    next_local_body = f"{entry}\n\n{local_body}" if local_body else entry
    CHANGELOG_PATH.write_text(f"{before}\n\n{next_local_body}\n\n{after}", encoding="utf-8")
    print(f"Scaffolded {tag} entry in CHANGELOG.md")


if __name__ == "__main__":
    main()
