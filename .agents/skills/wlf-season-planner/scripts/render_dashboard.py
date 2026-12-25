#!/usr/bin/env python3
"""Render a self-contained dark-mode HTML Command Center from a WLF JSON digest.

Zero external dependencies (Python 3 stdlib only). Reads and inlines canonical
assets (`assets/dashboard.css` and `assets/dashboard.js`) into a standalone
offline HTML file with an interactive tactical pitch, sortable/filterable squad
table, and localStorage-persisted action checklist.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<style>
__CSS__
</style>
</head>
<body>
<div id="dashboard-root"></div>
<script>
const DIGEST = __DIGEST_JSON__;
__JS__
window.renderWlfDashboard(DIGEST, document.getElementById("dashboard-root"));
</script>
</body>
</html>
"""


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _club_initials(name: str) -> str:
    words = [w for w in (name or "WLF").replace("-", " ").split() if w]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (name or "WLF")[:3].upper()


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")


def _load_asset(filename: str) -> str:
    return (ASSETS_DIR / filename).read_text(encoding="utf-8")


def render_html(digest: dict[str, Any]) -> str:
    """Build a complete single-file HTML dashboard string from an extracted WLF digest."""
    club = digest.get("club") or {}
    club_name = club.get("name") or "World League Football Club"
    season_year = club.get("seasonYear")
    season_label = f"Season {season_year}" if season_year else ""
    title = f"{club_name} — {season_label} WLF Command Center".replace("  ", " ").strip()

    replacements = {
        "__TITLE__": _esc(title),
        "__CSS__": _load_asset("dashboard.css"),
        "__DIGEST_JSON__": _safe_json_for_script(digest),
        "__JS__": _load_asset("dashboard.js"),
    }
    output = HTML_TEMPLATE
    for token, value in replacements.items():
        output = output.replace(token, value)
    return output


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Render an HTML Command Center from a WLF JSON digest.")
    parser.add_argument("digest", help="Path to JSON digest produced by extract_wlf.py.")
    parser.add_argument("--out", required=True, help="Output HTML file path.")
    args = parser.parse_args(argv)

    digest_data = json.loads(Path(args.digest).expanduser().read_text(encoding="utf-8"))
    out_path = Path(args.out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_text = render_html(digest_data)
    out_path.write_text(html_text, encoding="utf-8")
    print(f"Wrote HTML dashboard ({len(html_text):,} bytes) to {out_path}")


if __name__ == "__main__":
    main()
