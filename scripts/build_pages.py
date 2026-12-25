#!/usr/bin/env python3
"""Assemble the static GitHub Pages site (`_site/`) for WLF Manager.

Zero external dependencies (Python 3 stdlib only). Copies `web/*` and canonical
dashboard assets from `.agents/skills/wlf-season-planner/scripts/assets/`,
generates `demo-save.json` from `tests/test_mvp.py::make_sample_save()`, and
writes `.nojekyll`.

Usage:
  python3 scripts/build_pages.py --out _site
  python3 scripts/build_pages.py --serve --port 8000
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import shutil
import socketserver
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = REPO_ROOT / "web"
CANONICAL_ASSETS_DIR = REPO_ROOT / ".agents/skills/wlf-season-planner/scripts/assets"
CANONICAL_ASSET_FILES = ("dashboard.css", "dashboard.js")


def _load_demo_save() -> dict:
    tests_dir = str(REPO_ROOT / "tests")
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    from test_mvp import make_sample_save

    return make_sample_save()


def build_site(out_dir: Path) -> Path:
    """Build the complete static site into `out_dir`."""
    out_dir = out_dir.resolve()
    if out_dir == REPO_ROOT or out_dir == Path("/"):
        raise ValueError(f"Refusing to build into unsafe directory: {out_dir}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Copy web shell files
    for src in sorted(WEB_DIR.rglob("*")):
        rel = src.relative_to(WEB_DIR)
        dst = out_dir / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # 2. Copy canonical dashboard assets from the self-contained Agent Skill
    assets_out = out_dir / "assets"
    assets_out.mkdir(parents=True, exist_ok=True)
    for filename in CANONICAL_ASSET_FILES:
        src = CANONICAL_ASSETS_DIR / filename
        if not src.is_file():
            raise FileNotFoundError(f"Canonical dashboard asset missing: {src}")
        shutil.copy2(src, assets_out / filename)

    # 3. Generate anonymized demo save from tests/test_mvp.py::make_sample_save()
    demo_payload = json.dumps(_load_demo_save(), ensure_ascii=False, indent=2)
    (out_dir / "demo-save.json").write_text(demo_payload + "\n", encoding="utf-8")

    # 4. Disable Jekyll processing on GitHub Pages
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    return out_dir


def serve_site(out_dir: Path, port: int) -> None:
    """Serve `out_dir` locally on 127.0.0.1:<port>."""
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out_dir))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Serving WLF Manager web app from {out_dir} at http://127.0.0.1:{port}/")
        print("Press Ctrl+C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped local preview server.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Assemble (and optionally serve) the WLF Manager GitHub Pages site.")
    parser.add_argument("--out", default="_site", help="Output directory for assembled static site (default: _site).")
    parser.add_argument("--serve", action="store_true", help="Start a local HTTP preview server after building.")
    parser.add_argument("--port", type=int, default=8000, help="Port for --serve (default: 8000).")
    args = parser.parse_args(argv)

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = REPO_ROOT / out_path
    built = build_site(out_path)
    print(f"Built WLF Manager static site in {built}")
    if args.serve:
        serve_site(built, args.port)


if __name__ == "__main__":
    main()
