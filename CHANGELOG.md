# Changelog

All notable changes to this project will be documented in this file.

<!-- LOCAL-RELEASES-START -->

## v0.1.1 - 2026-12-25

### Added

- **Automated release pipeline (`dev-workflow` style):** Added `VERSION`, `CHANGELOG.md` (local + GitHub synced sections), Python release helper scripts (`scripts/scaffold_release_notes.py`, `scripts/extract_release_notes.py`, `scripts/sync_changelog.py`), `.githooks/` (`pre-commit` + `pre-push` version & changelog enforcement), and `.github/workflows/release-on-main.yml` for automatic GitHub Releases on `main`.

### Fixed

- **Windows unit-test JS syntax check (`WinError 206`):** Passed rendered dashboard JavaScript to `node` via `stdin` instead of `argv` in `tests/test_mvp.py`, avoiding Windows' 32 KB command-line limit.

## v0.1.0 - 2026-12-25

### Added

- **Read-only WLF save extractor (`wlf.py` / `extract_wlf.py`):** Auto-detects `.wlf` cloud saves and live Electron `IndexedDB` snapshots across Linux (Proton + native), Windows, and macOS (best-effort), respecting fog-of-war by default.
- **Standalone interactive HTML Command Center (`render_dashboard.py`):** Single-file dark-mode dashboard with KPI strip, `localStorage`-persisted action checklist, league standings & xG results, visual Starting XI pitch, sortable/filterable squad table, growth & youth pipeline, economy & stadium audit, and market/renewals/free-agent tables.
- **Portable Agent Skill (`wlf-season-planner`):** Open-standard `SKILL.md`, community-editable `references/game-mechanics.md`, Web LLM prompt templates, starter training plans, and 3-OS GitHub Actions CI.

<!-- LOCAL-RELEASES-END -->

<!-- GITHUB-RELEASES-START -->

<!-- GITHUB-RELEASES-END -->
