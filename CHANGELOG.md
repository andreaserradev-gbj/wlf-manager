# Changelog

All notable changes to this project will be documented in this file.

<!-- LOCAL-RELEASES-START -->

## v0.2.0 - 2026-12-25

### Added

- **Zero-install drag-and-drop GitHub Pages web app (`web/`):** 100% client-side, read-only, strictly spoiler-free Season Command Center supporting dropped `.wlf` (gzip), live Electron `IndexedDB` raw-deflate blobs, plain `.json` saves, pre-extracted `digest.json`, and an anonymized **Try Demo Save** mode with zero external CDNs or uploads.
- **Browser save extractor & 1:1 Python-vs-JS parity suite (`web/wlf-extractor.js`, `tests/test_web.py`):** Mirrors `extract_wlf.py` in vanilla JavaScript using native `DecompressionStream`, verified byte-for-byte / dict-for-dict against Python across all save formats and redaction modes.
- **Local `digest.json` export & OS save-path helper:** Sticky utility bar with manager-name/path redaction toggle, one-click `Blob` download of `<club>-<season>-digest.json`, Web LLM prompt link, and auto-detected Windows/macOS/Linux save-path copy tabs.
- **Static site assembler & CI-gated Pages deploy (`scripts/build_pages.py`, `.github/workflows/pages.yml`):** Assembles `_site/` (gitignored) from `web/`, canonical skill assets, and generated `demo-save.json` with `--serve` local preview; deploys automatically on `main` after passing unit and Node parity tests.

### Changed

- **Shared single-source dashboard assets:** Extracted canonical `dashboard.css` and re-entrant `window.renderWlfDashboard(digest, rootEl, options)` into `.agents/skills/wlf-season-planner/scripts/assets/` and refactored `render_dashboard.py` to inline them so CLI `--html` and the web app share one UI implementation.
- **CI & release guardrails:** Added Node.js 22 setup to `.github/workflows/test.yml` and `.github/workflows/release-on-main.yml`, and extended `.githooks/pre-push` to enforce `VERSION` + `CHANGELOG.md` updates on `web/` changes.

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

## v0.2.0 - 2026-12-25

### Added

- **Zero-install drag-and-drop GitHub Pages web app (`web/`):** 100% client-side, read-only, strictly spoiler-free Season Command Center supporting dropped `.wlf` (gzip), live Electron `IndexedDB` raw-deflate blobs, plain `.json` saves, pre-extracted `digest.json`, and an anonymized **Try Demo Save** mode with zero external CDNs or uploads.
- **Browser save extractor & 1:1 Python-vs-JS parity suite (`web/wlf-extractor.js`, `tests/test_web.py`):** Mirrors `extract_wlf.py` in vanilla JavaScript using native `DecompressionStream`, verified byte-for-byte / dict-for-dict against Python across all save formats and redaction modes.
- **Local `digest.json` export & OS save-path helper:** Sticky utility bar with manager-name/path redaction toggle, one-click `Blob` download of `<club>-<season>-digest.json`, Web LLM prompt link, and auto-detected Windows/macOS/Linux save-path copy tabs.
- **Static site assembler & CI-gated Pages deploy (`scripts/build_pages.py`, `.github/workflows/pages.yml`):** Assembles `_site/` (gitignored) from `web/`, canonical skill assets, and generated `demo-save.json` with `--serve` local preview; deploys automatically on `main` after passing unit and Node parity tests.

### Changed

- **Shared single-source dashboard assets:** Extracted canonical `dashboard.css` and re-entrant `window.renderWlfDashboard(digest, rootEl, options)` into `.agents/skills/wlf-season-planner/scripts/assets/` and refactored `render_dashboard.py` to inline them so CLI `--html` and the web app share one UI implementation.
- **CI & release guardrails:** Added Node.js 22 setup to `.github/workflows/test.yml` and `.github/workflows/release-on-main.yml`, and extended `.githooks/pre-push` to enforce `VERSION` + `CHANGELOG.md` updates on `web/` changes.

## v0.1.1 - 2026-12-25

### Added

- **Automated release pipeline (`dev-workflow` style):** Added `VERSION`, `CHANGELOG.md` (local + GitHub synced sections), Python release helper scripts (`scripts/scaffold_release_notes.py`, `scripts/extract_release_notes.py`, `scripts/sync_changelog.py`), `.githooks/` (`pre-commit` + `pre-push` version & changelog enforcement), and `.github/workflows/release-on-main.yml` for automatic GitHub Releases on `main`.

### Fixed

- **Windows unit-test JS syntax check (`WinError 206`):** Passed rendered dashboard JavaScript to `node` via `stdin` instead of `argv` in `tests/test_mvp.py`, avoiding Windows' 32 KB command-line limit.

<!-- GITHUB-RELEASES-END -->
