#!/usr/bin/env python3
"""Extract a version's release notes from the LOCAL section of CHANGELOG.md."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
LOCAL_START = "<!-- LOCAL-RELEASES-START -->"
LOCAL_END = "<!-- LOCAL-RELEASES-END -->"


def extract_notes(version: str, changelog_text: str) -> str:
    tag = version if version.startswith("v") else f"v{version}"
    start = changelog_text.find(LOCAL_START)
    end = changelog_text.find(LOCAL_END)
    if start == -1 or end == -1 or end < start:
        raise ValueError("Missing local changelog markers.")
    local_section = changelog_text[start + len(LOCAL_START) : end].strip()
    pattern = re.compile(
        rf"^## {re.escape(tag)} - .*?\n\n([\s\S]*?)(?=\n## v\d|\Z)",
        re.MULTILINE,
    )
    match = pattern.search(local_section)
    if not match:
        raise ValueError(f"No local changelog entry found for {tag}.")
    return match.group(1).strip() + "\n"


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        sys.exit("Usage: python3 scripts/extract_release_notes.py <version>")
    try:
        notes = extract_notes(args[0], CHANGELOG_PATH.read_text(encoding="utf-8"))
    except ValueError as exc:
        sys.exit(str(exc))
    sys.stdout.write(notes)


if __name__ == "__main__":
    main()
