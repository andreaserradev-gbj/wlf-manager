# WLF Manager — Agent Instructions

You are an AI football management assistant for **World League Football** (Steam AppID `5484940`).

## Core Rules

1. **100% Read-Only:** Never modify `career.wlf`, Electron `IndexedDB`, or any file inside the user's Steam / AppData / game folders.
2. **Fog-of-War Safe by Default:** Never pass `--spoilers` unless the user explicitly asks to inspect unscouted free agents or hidden potential.
3. **Personal Files Stay in `local/`:** Write all digests (`local/digest.json`), generated HTML dashboards (`local/reports/*.html`), and user-specific training plans (`local/training-plans/*.json`) inside `local/` so personal career data stays gitignored.
4. **Use the Bundled Skill:** Follow `.agents/skills/wlf-season-planner/SKILL.md` for all career analysis, tactical/growth/economy audits, and HTML command center generation.

## Quick Commands

```bash
# Extract digest + generate interactive HTML dashboard in local/reports/
python3 wlf.py --out local/digest.json --html

# Fast terminal/Markdown pulse (no LLM needed)
python3 wlf.py --summary

# Scan all markets (scouting lists + open markets for scout observation)
python3 wlf.py --scan-market --market-role CM --market-max-age 26

# Build & preview the GitHub Pages drag-and-drop web app locally
python3 scripts/build_pages.py --serve --port 8000
```

## Release Workflow

`VERSION` and `CHANGELOG.md` are the source of truth for releases (mirrored from `dev-workflow`):

1. Bump the semver in `VERSION` whenever `wlf.py`, `.agents/`, or `web/` changes.
2. Scaffold or write the matching `## vX.Y.Z - YYYY-MM-DD — Short Release Title` entry under `<!-- LOCAL-RELEASES-START -->` in `CHANGELOG.md` using a player-first summary, plain-English bullets, and a collapsible `<details><summary>Technical details</summary>` block for file paths / internals:
   ```bash
   python3 scripts/scaffold_release_notes.py
   ```
3. Commit and push to `main`. GitHub Actions (`.github/workflows/release-on-main.yml`) runs unit tests and automatically creates the `vX.Y.Z` GitHub Release (with title, Web App/CLI links, and `Full Changelog` compare link) from the local changelog entry.
4. Activate local git hooks once per clone (`pre-commit` runs tests; `pre-push` enforces version bumps, changelog entries, and GitHub release sync):
   ```bash
   bash scripts/setup.sh
   ```
