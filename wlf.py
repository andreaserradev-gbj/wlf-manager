#!/usr/bin/env python3
"""Root CLI convenience entrypoint for WLF Manager.

Delegates directly to the self-contained skill script so both repo users
(`python3 wlf.py --html --open`) and skill installs (`npx skills add`) share
one implementation.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent / ".agents/skills/wlf-season-planner/scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from extract_wlf import main  # noqa: E402

if __name__ == "__main__":
    main()
