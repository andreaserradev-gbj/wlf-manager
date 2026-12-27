#!/usr/bin/env python3
"""Extract and format a version's release notes from the LOCAL section of CHANGELOG.md."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
LOCAL_START = "<!-- LOCAL-RELEASES-START -->"
LOCAL_END = "<!-- LOCAL-RELEASES-END -->"
REPO_SLUG = "andreaserradev-gbj/wlf-manager"
PAGES_URL = "https://andreaserradev-gbj.github.io/wlf-manager/"

_ENTRY_HEADING_RE = re.compile(
    r"^## (v\d+\.\d+\.\d+) - (\d{4}-\d{2}-\d{2})(?:\s+[—–-]\s+(.+?))?\s*$",
    re.MULTILINE,
)


def _normalize_tag(version: str) -> str:
    return version if version.startswith("v") else f"v{version}"


def _get_local_section(changelog_text: str) -> str:
    start = changelog_text.find(LOCAL_START)
    end = changelog_text.find(LOCAL_END)
    if start == -1 or end == -1 or end < start:
        raise ValueError("Missing local changelog markers.")
    return changelog_text[start + len(LOCAL_START) : end].strip()


def _parse_local_entries(changelog_text: str) -> list[dict[str, str]]:
    local_section = _get_local_section(changelog_text)
    matches = list(_ENTRY_HEADING_RE.finditer(local_section))
    entries: list[dict[str, str]] = []
    for idx, m in enumerate(matches):
        body_start = m.end()
        body_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(local_section)
        entries.append({
            "tag": m.group(1),
            "date": m.group(2),
            "subtitle": (m.group(3) or "").strip(),
            "body": local_section[body_start:body_end].strip(),
        })
    return entries


def extract_title(version: str, changelog_text: str) -> str:
    tag = _normalize_tag(version)
    for entry in _parse_local_entries(changelog_text):
        if entry["tag"] == tag:
            return f"{tag} — {entry['subtitle']}" if entry["subtitle"] else tag
    raise ValueError(f"No local changelog entry found for {tag}.")


def find_previous_tag(version: str, changelog_text: str) -> str | None:
    tag = _normalize_tag(version)
    entries = _parse_local_entries(changelog_text)
    for idx, entry in enumerate(entries):
        if entry["tag"] == tag:
            return entries[idx + 1]["tag"] if idx + 1 < len(entries) else None
    raise ValueError(f"No local changelog entry found for {tag}.")


def extract_notes(version: str, changelog_text: str) -> str:
    tag = _normalize_tag(version)
    for entry in _parse_local_entries(changelog_text):
        if entry["tag"] == tag:
            if not entry["body"]:
                raise ValueError(f"Empty local changelog entry for {tag}.")
            return entry["body"] + "\n"
    raise ValueError(f"No local changelog entry found for {tag}.")


def format_github_notes(
    version: str,
    changelog_text: str,
    *,
    repo_slug: str = REPO_SLUG,
    pages_url: str = PAGES_URL,
) -> str:
    tag = _normalize_tag(version)
    body = extract_notes(tag, changelog_text).rstrip()
    prev_tag = find_previous_tag(tag, changelog_text)
    parts = [
        f"**Try it:** [Web App (Drag & Drop)]({pages_url})",
        "**CLI:** `python3 wlf.py --out local/digest.json --html`",
    ]
    if prev_tag:
        compare_url = f"https://github.com/{repo_slug}/compare/{prev_tag}...{tag}"
        parts.append(f"**Full Changelog:** [`{prev_tag}...{tag}`]({compare_url})")
    footer = "\n\n---\n" + " · ".join(parts) + "\n"
    if "**Full Changelog:**" in body or f"({pages_url})" in body:
        return body + "\n"
    return body + footer


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Extract release notes or title from CHANGELOG.md.")
    parser.add_argument("version", help="Semver version (e.g. 0.3.1 or v0.3.1)")
    parser.add_argument(
        "--github",
        action="store_true",
        help="Format notes for GitHub Releases with Web App, CLI, and compare links.",
    )
    parser.add_argument(
        "--title",
        action="store_true",
        help="Print the formatted release title (including optional subtitle).",
    )
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    changelog_text = CHANGELOG_PATH.read_text(encoding="utf-8")
    try:
        if args.title:
            sys.stdout.write(extract_title(args.version, changelog_text) + "\n")
        elif args.github:
            sys.stdout.write(format_github_notes(args.version, changelog_text))
        else:
            sys.stdout.write(extract_notes(args.version, changelog_text))
    except ValueError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
