# Changelog

All notable changes to this project will be documented in this file.

<!-- LOCAL-RELEASES-START -->

## v0.10.0 - 2026-12-28 — Season Performance Diagnostics & Dark Workbench Landing Page

Adds automatic xG vs. shot-stopping audits, home/away and opponent-tier splits, formation-churn tracking, and year-round tactical contradiction alerts to both the CLI and web dashboards, and brings the browser web app's landing page into the dark tactical workbench theme.

### Added

- **xG & Shot-Stopping Audit (`seasonDiagnostics`)** — Compares actual league rank against xGD, xGF, and xGA ranks, tracks team save rate vs. league average, breaks down GA vs. xGA and save % per goalkeeper (clickable to inspect in the right pane), and counts blown leads, won-xG non-wins, and late goals conceded (`75'+`).
- **Home/Away, Opponent-Tier Splits & Streak Tracker** — Surfaces Home vs. Away PPG and xG swings alongside Top/Mid/Bottom-third opponent records, longest win/unbeaten/winless streaks, and average possession directly in the Pulse workspace.
- **Formation Stability & PPG-by-Shape Table** — Counts mid-season formation switches from match history and ranks every formation used by PPG, GF (xGF), and GA (xGA) in the Tactics workspace, flagging excessive shape churn.
- **Year-Round Tactical Contradiction Alerts** — Automatically flags high defensive lines paired with low/mid pressing, high lines with both fullbacks on attack, and style-identity vs. tempo/build-up clashes (such as `PRESS` with slow positional play) in both pre-season and mid-season saves.

### Changed

- **Unified Dark Tactical Workbench Landing Page** — Restyled the browser web app's dropzone, header, capability grid, OS save-path helper, and utility bar (`web/app.css` & `web/index.html`) using the exact dark slate and emerald design tokens from `dashboard.css`.

<details>
<summary>Technical details</summary>

- Added `analyze_season_performance` / `analyzeSeasonPerformance`, `seasonDiagnostics` digest section, `defencePlan`/`width` tactical fields, and slider-contradiction checks (`tac:high-line-mid-press`, `tac:high-line-attack-fbs`, `tac:style-slider-clash`) in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored 1:1 in `web/wlf-extractor.js`.
- Added the Pulse `xG & Shot-Stopping Audit`, `Splits & Streaks`, and Tactics `Formation Stability` views in `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` and `dashboard.css`, plus Season Performance Diagnostics output in `--summary`.
- Rewrote `web/app.css` and refined `web/index.html` to reuse `dashboard.css` dark workbench variables seamlessly across landing and open-dashboard states.
- Added unit and Python↔JS parity tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

## v0.9.0 - 2026-12-28 — Command Rail + Split Inspector Dark UI Remake

Replaces the single-page vertical scroll dashboard with a dark tactical desktop workbench featuring a fixed left Command Rail, 6 focused workspaces, and a master-detail right Inspector pane.

### Changed

- **Command Rail Navigation (`Pulse`, `Tactics`, `Squad`, `Dev & Loans`, `Market`, `Club`)** — Organizes every diagnostic domain into 6 dedicated URL-synced views (`?view=...`) with exception-only badge counts, a persistent To-Scout queue shortcut, and keyboard shortcuts (`1`–`6` to switch views, `/` to search, `Esc` to reset inspector).
- **Master-Detail Split Inspector Pane** — Clicking any starter on the tactical pitch, squad player, recent match result, youth prospect, loanee, or Market Scanner target opens a full dossier on the right without modals or 11-column horizontal scrolling.
- **Unified Market & Action Deep-Links** — Merges Positional Depth Audit (as clickable role filters), Shortlist Tracker, and the 8-channel Market Scanner into one Market view; Action Dispatch items now jump straight to their destination view with relevant filters pre-applied.
- **Dark Tactical Workbench Theme** — Styled both standalone `--html` dashboards and the browser web app's sticky utility bar (`body.has-dashboard`) in matching dark slate surfaces with emerald/amber/rose/sky semantic cues.

<details>
<summary>Technical details</summary>

- Rewrote `.agents/skills/wlf-season-planner/scripts/assets/dashboard.css` and `dashboard.js` with the 3-pane Command Rail + Workspace + Inspector architecture, exact digest field bindings (`slotX`/`slotY`, `playerName`, `isNaturalFit`, `setPieceAudit`, `xG`, `mentoring`, `loans`), match post-mortem inspector, and responsive drawer breakpoints (`<= 1200px` and `<= 880px`).
- Updated `web/app.css` so the sticky `.utility-bar` switches seamlessly to dark styling when `body.has-dashboard` is active while preserving the landing page theme.

</details>

## v0.8.0 - 2026-12-28 — All-Market Player Scanner & Scout Observation Queue

Adds a fog-of-war-safe Market Scanner across every player market — both your scouting lists/known pool and open markets ready to put under scout observation — to the CLI, JSON digest, interactive HTML dashboard, and drag-and-drop web app.

### Added

- **All-Market Player Scanner (`marketScanner`)** — Scans all clubs and free agents across 8 market channels: Shortlist & Watchlists, Scouted / Known Pool (`scouting.known` & assignment highlights), Transfer Listed & Distressed (`transferRequest` / `unsettled`), Free Agents, Expiring / Bosman (excluding `preContract`), Loan Market (`isLoanListed` plus young low-minute prospects at higher-reputation clubs), Affordable Release Clauses, and Open-Market Standouts.
- **Strict Fog-of-War Open-Market Observation** — Keeps unscouted players' hidden `rating`, `potential`, `value`, and `wageYearly` masked by default and ranks open-market candidates strictly on public metadata (`reputation`, match `averageRating`, minutes, goals/assists, international caps, contract expiry, club reputation, and positional need fit) so you can identify players to send scouts to without spoilers.
- **Interactive Dashboard Market Scanner & Observation Queue (`#sec-scanner`)** — Filter by market channel, knowledge scope (`All`, `Scouted only`, `Needs scouting`, `To Scout` queue), squad positional needs, position group, or text search; pin open-market targets to a persistent `localStorage` observation queue with one-click clipboard export.
- **CLI Market Scan Mode (`--scan-market`)** — Print a structured Markdown market report right in the terminal with `--market-role`, `--market-max-age`, and `--market-limit` filters, plus a Market Scanner summary block in `--summary`.

<details>
<summary>Technical details</summary>

- Added `scan_markets`, `neededSlots` in `analyze_market`, `format_market_scan_report`, and CLI flags `--scan-market`, `--market-role`, `--market-max-age`, and `--market-limit` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py`, mirrored 1:1 in `web/wlf-extractor.js`.
- Added the full-width `#sec-scanner` interactive Market Scanner ledger, pinned `localStorage` observation queue, clipboard export, and scoped table sort listeners in `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` and `dashboard.css`.
- Updated `.agents/skills/wlf-season-planner/SKILL.md`, `.agents/skills/wlf-season-planner/references/game-mechanics.md`, `AGENTS.md`, and `README.md`, and added Python + Node parity and fog-of-war non-leakage tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

## v0.7.0 - 2026-12-28 — Cash-Flow Burn Rate, Sell-On Radar, Club Climate & Manager Crew

Adds true weekly cash-flow burn & runway tracking, sell-on clause radar, granular commercial & project audits, supporter/federation sanctions alerts, and manager backroom crew & course tracking to both the CLI and web app.

### Added

- **Weekly cash-flow burn rate & runway (`finances.cashFlow`)** — Computes real weekly income/expense/net burn and weeks of cash runway from `weekInProgress`/`lastFinancialSummary` plus 6-month `cashBook` history, flagging tight runways (`< 26` weeks) and expiring parachute payment cliffs (`parachuteSeasons <= 1`).
- **Sell-on clause radar (`finances.sellOns`)** — Tracks both incoming sell-on windfalls on former players and outgoing percentage cuts owed to previous clubs on current squad players, displayed in a dedicated dashboard table.
- **Commercial slots, expiring sponsors & active works (`finances.sponsorAudit`, `finances.projects`)** — Audits `extraSponsors`, `standDeals`, `stadiumNameDeal`, `kitMaker`, and `activeSponsor` for open slots or final-year expiries, and surfaces active facility/stadium construction projects including temporarily closed seats.
- **Club climate & federation sanctions (`clubClimate`)** — Tracks `supporters` anger/winless streaks and `federation` reports, fines, closed stands/doors, and `crowdPending` hearings with dedicated Action Dispatch warnings.
- **Manager crew seats, courses & academy deep (`manager.crew`, `manager.courses`, `youth.academyDeep`)** — Flags unspent backroom crew seats, idle manager study/licence slots, and surfaces academy school level, specialists, and satellite partner counts.

<details>
<summary>Technical details</summary>

- Extended `analyze_economy` / `analyzeEconomy` and added `analyze_club_climate` / `analyzeClubClimate`, `manager.crew`, `manager.courses`, `manager.personal`, and `youth.academyDeep` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored 1:1 in `web/wlf-extractor.js`.
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` and `dashboard.css` with weekly cash flow, active works, supporter anger, Active Sell-On Clauses table, and `.cat-club` Action Dispatch styling.
- Updated `.agents/skills/wlf-season-planner/references/game-mechanics.md` and `SKILL.md`, and added Python + Node parity tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

## v0.6.0 - 2026-12-28 — Loan Army Tracker, Fog-of-War Shortlist Hub & Promise Governance

Adds loaned-out/loaned-in tracking with recall alerts, a fog-of-war-safe shortlist & scouting hub, role/media promise governance, release-clause poaching checks, and youth mentoring audits to both the CLI and web app.

### Added

- **Loan Army tracker (`loans`)** — Scans all clubs for players loaned out from your club (tracking apps, minutes, rating growth, and recall eligibility) alongside loaned-in players, flagging starved recallable loanees (`< 180` mins) and key loaned-in starters returning at season end.
- **Fog-of-war-safe Shortlist Tracker (`scouting.shortlistResolved`)** — Resolves `shortlist` and `watchLists` IDs against `scouting.known`, surfacing club, role, OVR, value, Bosman expiry badges, and `agentTalks` quotes for scouted targets while masking unscouted attributes.
- **Idle scouting alert** — Counts active vs finished `scouting.assignments` and alerts when all scout missions have completed and scouts are sitting idle.
- **Role promises, release clauses, adaptation & youth mentoring** — Flags underused `STARTER`/`KEY` `contractClauses.rolePromise` players, release clauses close to market value (`<= 1.25x`), active media/board promises (`contacts.promises`), adapting signings (`settled < 80%`), and unused U21 youth mentoring (`youthPlan`).

### Fixed

- **Normalized `scouting.negotiations` parity** — Normalizes dict-backed schema-63 `negotiations` to a list across both Python and JS extractors.

<details>
<summary>Technical details</summary>

- Added `analyze_loans` / `analyzeLoans`, shortlist/watchlist resolution, `agentTalks` summary, idle assignment detection, release-clause/role-promise/mentoring checks, and `manager.activePromises` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored 1:1 in `web/wlf-extractor.js`.
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` with Loan Army, Shortlist Tracker, and `Clause`/`Adapting` squad indicators.
- Updated `.agents/skills/wlf-season-planner/references/game-mechanics.md` and `SKILL.md`, and added Python + Node parity tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

## v0.5.0 - 2026-12-28 — Matchday Dossier, Net Loan Wages & Training Load Audits

Fixes schema-63 transfer budget and loan-wage accounting while adding pre-match dossiers, unavailable/yellow-card starter checks, set-piece taker audits, playoff/continental fixtures, and training-load alerts across both the CLI and web app.

### Added

- **Pre-match dossier (`nextMatchPreview`)** — Surfaces weather, pitch wear, derby flags (`rivals`), referee strictness (`referees`), and fixture turnaround congestion on the next match, with automatic alerts for strict referees under aggressive tackling, heavy pitch wear under short build-up, and `<= 3`-day fixture turnarounds.
- **Matchday availability & discipline alerts** — Flags injured or suspended starters in the Starting XI (with red `INJ`/`SUSP` pitch markers) and tracks starters sitting on 4+ yellow cards.
- **Set-piece taker & Plan B familiarity audits** — Compares assigned corner, free-kick, and penalty takers against starter `abilityProfile.values`, flags takers omitted from the XI or outclassed by 12+ points, and flags Plan B formations below 60% familiarity.
- **Playoff & continental fixtures** — Includes `divisionPlayoffs.fixtures` (`(Playoff)`) and distinguishes continental cup ties (`(Cont.)`) from domestic cups in recent results and upcoming fixtures.
- **Automated training focus & load alerts** — Flags neglected `training.focus` groups (`< 35%`), elevated `facilities.training.risk` (`>= 1.15x`), and `RECOVERY` templates left active when starters are rested with no imminent match.

### Fixed

- **Net loan wage bill & loan expiry accuracy** — Subtracts `loanParentPays` on loaned-in players and adds parent-paid wages on loaned-out players so `wageBillYearly` matches WLF's actual weekly payroll; excludes loaned-in players from `expiringContracts` (showing `loanEnd` instead).
- **Schema-63 `transferBudget` display** — Resolves `{ window, own }` transfer budget objects so the dashboard KPI strip renders the real transfer budget instead of `—`.

<details>
<summary>Technical details</summary>

- Updated `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored every change 1:1 in `web/wlf-extractor.js` (`_resolve_transfer_budget`, `_days_between`, `_iter_extra_fixtures`, `_player_injured_weeks`, `_player_suspended_matches`, `nextMatchPreview`, `disciplineRisks`, `setPieceAudit`, `trainingAudit`, and net loan wage calculation).
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` and `dashboard.css` with `INJ`/`SUSP` pitch badges, the `.match-dossier` strip, `(Cont.)`/`(Playoff)` tags, and loan wage/expiry display in the Squad Ledger.
- Updated `.agents/skills/wlf-season-planner/references/game-mechanics.md` and `SKILL.md`, and added Python + Node parity tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

## v0.4.0 - 2026-12-28 — Cup Fixtures, Match Post-Mortems & Tactical Diagnostics

Brings cup matches, compact match post-mortems, schema-63 tactical pitch coordinates, and five new tactical checks to both the CLI and drag-and-drop web app.

### Added

- **Cup matches in recent results & upcoming fixtures** — Both played and upcoming domestic cup ties now appear alongside league fixtures (tagged with competition and cup stage without affecting league standings).
- **Compact match post-mortem stats** — Recent results now capture formations (`shapes`), possession/shots/corners (`stats`), halftime splits (`firstHalf`), goal minutes, and best/worst user player ratings (with hover tooltips on the dashboard).
- **Five new tactical detectors** — Flags crossed in-possession vs out-of-possession flanks (`outSlots`), style-fit mismatches against a stronger Plan B, unhappy/low-morale starters in the XI, healthy club captains omitted from the matchday squad, and stale opposition instructions targeting an older opponent.
- **Snappy & `wlfJson` IndexedDB decoding** — Pure stdlib/vanilla-JS Snappy decompression and `wlfJson` support for live Electron IndexedDB blobs, while cleanly skipping/rejecting incremental `careerBook` delta checkpoints.

### Fixed

- **Custom tactical pitch coordinates on schema 63 saves** — Maps WLF's `width`/`depth` slot fields (with `x`/`y` fallback) so the tactical pitch plots your actual shape instead of hardcoded defaults, and adds `AM`/`AMC` fallback coordinates.
- **Duplicate Linux Steam save candidates** — Deduplicates symlinked Steam paths (`~/.local/share/Steam` vs `~/.steam/steam`) during auto-discovery.

<details>
<summary>Technical details</summary>

- Added `_snappy_decompress`, `_read_leb128`, `_is_standalone_career`, `_iter_cup_fixtures`, `_build_recent_result_row`, and `_resolve_slot_coords` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored every change 1:1 in `web/wlf-extractor.js`.
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` to display `(Cup)` tags, post-mortem hover tooltips, and `AM`/`AMC` default pitch coordinates.
- Added unit tests and Node parity tests in `tests/test_mvp.py` and `tests/test_web.py` covering Snappy `wlfJson` blobs, `careerBook` delta rejection, symlink deduplication, cup fixtures, post-mortem fields, schema-63 coordinates, and all five new tactical flags.

</details>

## v0.3.1 - 2026-12-27 — Smarter Ticket, Skill & Formation Checks

Fixes three false-positive warnings discovered during live career play so your Action Dispatch stays focused on real decisions.

### Fixed

- **Manager ability 10-slot cap** — Stops flagging "unspent manager ability points" once you hit WLF's `10/10` ability limit.
- **League-aware ticket pricing** — Stops suggesting ticket hikes when you have `0` sellouts or are already priced above league peers, and instead flags overpriced tickets to check against WLF's live per-match revenue preview.
- **`4-2-3-1` attacking midfielder depth** — Recognizes natural `AMC`/`CAM`/`TRQ` players in the `AM` slot instead of reporting `0` natural depth.

<details>
<summary>Technical details</summary>

- Clamped `manager.skills.freePoints` against `MAX_MANAGER_SKILLS = 10` in Python (`extract_wlf.py`) and JS (`web/wlf-extractor.js`).
- Computed same-league peer median `ticketPrice` and gated high-fill prompts on `sellouts >= 3` or `avgFillPct >= 96%`.
- Added `AM` and `AMC` keys to `SLOT_TO_ROLES`, updated `.agents/skills/wlf-season-planner/references/game-mechanics.md`, and added unit + Node parity tests.

</details>

## v0.3.0 - 2026-12-26

### Changed

- **Redesigned web app & standalone HTML dashboard (`web/`, `.agents/skills/wlf-season-planner/scripts/assets/`):** Replaced the dark card-heavy layout with a **Matchday Broadsheet + Broadcast Scoreboard** hybrid — combining a high-contrast obsidian/gold broadcast scoreboard header (rank, club banner, XI average) with warm archival paper ruled ledgers, an above-the-fold split opening spread (forest-green mown-turf tactical pitch plate beside the Action Dispatch checklist), and clean full-bleed broadsheet tables.
- **Deslopped UI copy, badges & controls:** Removed redundant section sublabels, duplicate facts, middle-dot separators, all-caps table headers, nested borders, and default-state metadata badges; restricted badges strictly to actionable exceptions (`Expiring`, `Unhappy`, `Listed`, `Inj`, thin depth, active flags, and `Spoilers enabled`).
- **Improved landing page & mobile layout:** Brought the hero, studio dropzone, and OS save-path finder above the fold on 14-inch laptops, reordered the dropzone ahead of capabilities on mobile (`<= 960px`), fixed full save-path wrapping without horizontal scrollbar clutter, and removed font-weight shift on tab/filter selection.

### Added

- **Collapsible long lists & URL-synced state:** Added `Show more` / `Show fewer` pagination caps to the Action Dispatch (8), First-Team Squad Ledger (12), Growth & Youth (8), and Market/Renewals (6) tables, plus URL query persistence for squad filters, search, sort (`?filter=`, `?q=`, `?sort=`, `?dir=`), OS path selection (`?os=`), demo mode (`?demo=1`), and section scroll-spy.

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

## v0.9.0 - 2026-12-28 — Command Rail + Split Inspector Dark UI Remake

Replaces the single-page vertical scroll dashboard with a dark tactical desktop workbench featuring a fixed left Command Rail, 6 focused workspaces, and a master-detail right Inspector pane.

### Changed

- **Command Rail Navigation (`Pulse`, `Tactics`, `Squad`, `Dev & Loans`, `Market`, `Club`)** — Organizes every diagnostic domain into 6 dedicated URL-synced views (`?view=...`) with exception-only badge counts, a persistent To-Scout queue shortcut, and keyboard shortcuts (`1`–`6` to switch views, `/` to search, `Esc` to reset inspector).
- **Master-Detail Split Inspector Pane** — Clicking any starter on the tactical pitch, squad player, recent match result, youth prospect, loanee, or Market Scanner target opens a full dossier on the right without modals or 11-column horizontal scrolling.
- **Unified Market & Action Deep-Links** — Merges Positional Depth Audit (as clickable role filters), Shortlist Tracker, and the 8-channel Market Scanner into one Market view; Action Dispatch items now jump straight to their destination view with relevant filters pre-applied.
- **Dark Tactical Workbench Theme** — Styled both standalone `--html` dashboards and the browser web app's sticky utility bar (`body.has-dashboard`) in matching dark slate surfaces with emerald/amber/rose/sky semantic cues.

<details>
<summary>Technical details</summary>

- Rewrote `.agents/skills/wlf-season-planner/scripts/assets/dashboard.css` and `dashboard.js` with the 3-pane Command Rail + Workspace + Inspector architecture, exact digest field bindings (`slotX`/`slotY`, `playerName`, `isNaturalFit`, `setPieceAudit`, `xG`, `mentoring`, `loans`), match post-mortem inspector, and responsive drawer breakpoints (`<= 1200px` and `<= 880px`).
- Updated `web/app.css` so the sticky `.utility-bar` switches seamlessly to dark styling when `body.has-dashboard` is active while preserving the landing page theme.

</details>

---
**Try it:** [Web App (Drag & Drop)](https://andreaserradev-gbj.github.io/wlf-manager/) · **CLI:** `python3 wlf.py --out local/digest.json --html` · **Full Changelog:** [`v0.8.0...v0.9.0`](https://github.com/andreaserradev-gbj/wlf-manager/compare/v0.8.0...v0.9.0)

## v0.8.0 - 2026-12-28 — All-Market Player Scanner & Scout Observation Queue

Adds a fog-of-war-safe Market Scanner across every player market — both your scouting lists/known pool and open markets ready to put under scout observation — to the CLI, JSON digest, interactive HTML dashboard, and drag-and-drop web app.

### Added

- **All-Market Player Scanner (`marketScanner`)** — Scans all clubs and free agents across 8 market channels: Shortlist & Watchlists, Scouted / Known Pool (`scouting.known` & assignment highlights), Transfer Listed & Distressed (`transferRequest` / `unsettled`), Free Agents, Expiring / Bosman (excluding `preContract`), Loan Market (`isLoanListed` plus young low-minute prospects at higher-reputation clubs), Affordable Release Clauses, and Open-Market Standouts.
- **Strict Fog-of-War Open-Market Observation** — Keeps unscouted players' hidden `rating`, `potential`, `value`, and `wageYearly` masked by default and ranks open-market candidates strictly on public metadata (`reputation`, match `averageRating`, minutes, goals/assists, international caps, contract expiry, club reputation, and positional need fit) so you can identify players to send scouts to without spoilers.
- **Interactive Dashboard Market Scanner & Observation Queue (`#sec-scanner`)** — Filter by market channel, knowledge scope (`All`, `Scouted only`, `Needs scouting`, `To Scout` queue), squad positional needs, position group, or text search; pin open-market targets to a persistent `localStorage` observation queue with one-click clipboard export.
- **CLI Market Scan Mode (`--scan-market`)** — Print a structured Markdown market report right in the terminal with `--market-role`, `--market-max-age`, and `--market-limit` filters, plus a Market Scanner summary block in `--summary`.

<details>
<summary>Technical details</summary>

- Added `scan_markets`, `neededSlots` in `analyze_market`, `format_market_scan_report`, and CLI flags `--scan-market`, `--market-role`, `--market-max-age`, and `--market-limit` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py`, mirrored 1:1 in `web/wlf-extractor.js`.
- Added the full-width `#sec-scanner` interactive Market Scanner ledger, pinned `localStorage` observation queue, clipboard export, and scoped table sort listeners in `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` and `dashboard.css`.
- Updated `.agents/skills/wlf-season-planner/SKILL.md`, `.agents/skills/wlf-season-planner/references/game-mechanics.md`, `AGENTS.md`, and `README.md`, and added Python + Node parity and fog-of-war non-leakage tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

---
**Try it:** [Web App (Drag & Drop)](https://andreaserradev-gbj.github.io/wlf-manager/) · **CLI:** `python3 wlf.py --out local/digest.json --html` · **Full Changelog:** [`v0.7.0...v0.8.0`](https://github.com/andreaserradev-gbj/wlf-manager/compare/v0.7.0...v0.8.0)

## v0.7.0 - 2026-12-28 — Cash-Flow Burn Rate, Sell-On Radar, Club Climate & Manager Crew

Adds true weekly cash-flow burn & runway tracking, sell-on clause radar, granular commercial & project audits, supporter/federation sanctions alerts, and manager backroom crew & course tracking to both the CLI and web app.

### Added

- **Weekly cash-flow burn rate & runway (`finances.cashFlow`)** — Computes real weekly income/expense/net burn and weeks of cash runway from `weekInProgress`/`lastFinancialSummary` plus 6-month `cashBook` history, flagging tight runways (`< 26` weeks) and expiring parachute payment cliffs (`parachuteSeasons <= 1`).
- **Sell-on clause radar (`finances.sellOns`)** — Tracks both incoming sell-on windfalls on former players and outgoing percentage cuts owed to previous clubs on current squad players, displayed in a dedicated dashboard table.
- **Commercial slots, expiring sponsors & active works (`finances.sponsorAudit`, `finances.projects`)** — Audits `extraSponsors`, `standDeals`, `stadiumNameDeal`, `kitMaker`, and `activeSponsor` for open slots or final-year expiries, and surfaces active facility/stadium construction projects including temporarily closed seats.
- **Club climate & federation sanctions (`clubClimate`)** — Tracks `supporters` anger/winless streaks and `federation` reports, fines, closed stands/doors, and `crowdPending` hearings with dedicated Action Dispatch warnings.
- **Manager crew seats, courses & academy deep (`manager.crew`, `manager.courses`, `youth.academyDeep`)** — Flags unspent backroom crew seats, idle manager study/licence slots, and surfaces academy school level, specialists, and satellite partner counts.

<details>
<summary>Technical details</summary>

- Extended `analyze_economy` / `analyzeEconomy` and added `analyze_club_climate` / `analyzeClubClimate`, `manager.crew`, `manager.courses`, `manager.personal`, and `youth.academyDeep` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored 1:1 in `web/wlf-extractor.js`.
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` and `dashboard.css` with weekly cash flow, active works, supporter anger, Active Sell-On Clauses table, and `.cat-club` Action Dispatch styling.
- Updated `.agents/skills/wlf-season-planner/references/game-mechanics.md` and `SKILL.md`, and added Python + Node parity tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

---
**Try it:** [Web App (Drag & Drop)](https://andreaserradev-gbj.github.io/wlf-manager/) · **CLI:** `python3 wlf.py --out local/digest.json --html` · **Full Changelog:** [`v0.6.0...v0.7.0`](https://github.com/andreaserradev-gbj/wlf-manager/compare/v0.6.0...v0.7.0)

## v0.6.0 - 2026-12-28 — Loan Army Tracker, Fog-of-War Shortlist Hub & Promise Governance

Adds loaned-out/loaned-in tracking with recall alerts, a fog-of-war-safe shortlist & scouting hub, role/media promise governance, release-clause poaching checks, and youth mentoring audits to both the CLI and web app.

### Added

- **Loan Army tracker (`loans`)** — Scans all clubs for players loaned out from your club (tracking apps, minutes, rating growth, and recall eligibility) alongside loaned-in players, flagging starved recallable loanees (`< 180` mins) and key loaned-in starters returning at season end.
- **Fog-of-war-safe Shortlist Tracker (`scouting.shortlistResolved`)** — Resolves `shortlist` and `watchLists` IDs against `scouting.known`, surfacing club, role, OVR, value, Bosman expiry badges, and `agentTalks` quotes for scouted targets while masking unscouted attributes.
- **Idle scouting alert** — Counts active vs finished `scouting.assignments` and alerts when all scout missions have completed and scouts are sitting idle.
- **Role promises, release clauses, adaptation & youth mentoring** — Flags underused `STARTER`/`KEY` `contractClauses.rolePromise` players, release clauses close to market value (`<= 1.25x`), active media/board promises (`contacts.promises`), adapting signings (`settled < 80%`), and unused U21 youth mentoring (`youthPlan`).

### Fixed

- **Normalized `scouting.negotiations` parity** — Normalizes dict-backed schema-63 `negotiations` to a list across both Python and JS extractors.

<details>
<summary>Technical details</summary>

- Added `analyze_loans` / `analyzeLoans`, shortlist/watchlist resolution, `agentTalks` summary, idle assignment detection, release-clause/role-promise/mentoring checks, and `manager.activePromises` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored 1:1 in `web/wlf-extractor.js`.
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` with Loan Army, Shortlist Tracker, and `Clause`/`Adapting` squad indicators.
- Updated `.agents/skills/wlf-season-planner/references/game-mechanics.md` and `SKILL.md`, and added Python + Node parity tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

---
**Try it:** [Web App (Drag & Drop)](https://andreaserradev-gbj.github.io/wlf-manager/) · **CLI:** `python3 wlf.py --out local/digest.json --html` · **Full Changelog:** [`v0.5.0...v0.6.0`](https://github.com/andreaserradev-gbj/wlf-manager/compare/v0.5.0...v0.6.0)

## v0.5.0 - 2026-12-28 — Matchday Dossier, Net Loan Wages & Training Load Audits

Fixes schema-63 transfer budget and loan-wage accounting while adding pre-match dossiers, unavailable/yellow-card starter checks, set-piece taker audits, playoff/continental fixtures, and training-load alerts across both the CLI and web app.

### Added

- **Pre-match dossier (`nextMatchPreview`)** — Surfaces weather, pitch wear, derby flags (`rivals`), referee strictness (`referees`), and fixture turnaround congestion on the next match, with automatic alerts for strict referees under aggressive tackling, heavy pitch wear under short build-up, and `<= 3`-day fixture turnarounds.
- **Matchday availability & discipline alerts** — Flags injured or suspended starters in the Starting XI (with red `INJ`/`SUSP` pitch markers) and tracks starters sitting on 4+ yellow cards.
- **Set-piece taker & Plan B familiarity audits** — Compares assigned corner, free-kick, and penalty takers against starter `abilityProfile.values`, flags takers omitted from the XI or outclassed by 12+ points, and flags Plan B formations below 60% familiarity.
- **Playoff & continental fixtures** — Includes `divisionPlayoffs.fixtures` (`(Playoff)`) and distinguishes continental cup ties (`(Cont.)`) from domestic cups in recent results and upcoming fixtures.
- **Automated training focus & load alerts** — Flags neglected `training.focus` groups (`< 35%`), elevated `facilities.training.risk` (`>= 1.15x`), and `RECOVERY` templates left active when starters are rested with no imminent match.

### Fixed

- **Net loan wage bill & loan expiry accuracy** — Subtracts `loanParentPays` on loaned-in players and adds parent-paid wages on loaned-out players so `wageBillYearly` matches WLF's actual weekly payroll; excludes loaned-in players from `expiringContracts` (showing `loanEnd` instead).
- **Schema-63 `transferBudget` display** — Resolves `{ window, own }` transfer budget objects so the dashboard KPI strip renders the real transfer budget instead of `—`.

<details>
<summary>Technical details</summary>

- Updated `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored every change 1:1 in `web/wlf-extractor.js` (`_resolve_transfer_budget`, `_days_between`, `_iter_extra_fixtures`, `_player_injured_weeks`, `_player_suspended_matches`, `nextMatchPreview`, `disciplineRisks`, `setPieceAudit`, `trainingAudit`, and net loan wage calculation).
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` and `dashboard.css` with `INJ`/`SUSP` pitch badges, the `.match-dossier` strip, `(Cont.)`/`(Playoff)` tags, and loan wage/expiry display in the Squad Ledger.
- Updated `.agents/skills/wlf-season-planner/references/game-mechanics.md` and `SKILL.md`, and added Python + Node parity tests in `tests/test_mvp.py` and `tests/test_web.py`.

</details>

---
**Try it:** [Web App (Drag & Drop)](https://andreaserradev-gbj.github.io/wlf-manager/) · **CLI:** `python3 wlf.py --out local/digest.json --html` · **Full Changelog:** [`v0.4.0...v0.5.0`](https://github.com/andreaserradev-gbj/wlf-manager/compare/v0.4.0...v0.5.0)

## v0.4.0 - 2026-12-28 — Cup Fixtures, Match Post-Mortems & Tactical Diagnostics

Brings cup matches, compact match post-mortems, schema-63 tactical pitch coordinates, and five new tactical checks to both the CLI and drag-and-drop web app.

### Added

- **Cup matches in recent results & upcoming fixtures** — Both played and upcoming domestic cup ties now appear alongside league fixtures (tagged with competition and cup stage without affecting league standings).
- **Compact match post-mortem stats** — Recent results now capture formations (`shapes`), possession/shots/corners (`stats`), halftime splits (`firstHalf`), goal minutes, and best/worst user player ratings (with hover tooltips on the dashboard).
- **Five new tactical detectors** — Flags crossed in-possession vs out-of-possession flanks (`outSlots`), style-fit mismatches against a stronger Plan B, unhappy/low-morale starters in the XI, healthy club captains omitted from the matchday squad, and stale opposition instructions targeting an older opponent.
- **Snappy & `wlfJson` IndexedDB decoding** — Pure stdlib/vanilla-JS Snappy decompression and `wlfJson` support for live Electron IndexedDB blobs, while cleanly skipping/rejecting incremental `careerBook` delta checkpoints.

### Fixed

- **Custom tactical pitch coordinates on schema 63 saves** — Maps WLF's `width`/`depth` slot fields (with `x`/`y` fallback) so the tactical pitch plots your actual shape instead of hardcoded defaults, and adds `AM`/`AMC` fallback coordinates.
- **Duplicate Linux Steam save candidates** — Deduplicates symlinked Steam paths (`~/.local/share/Steam` vs `~/.steam/steam`) during auto-discovery.

<details>
<summary>Technical details</summary>

- Added `_snappy_decompress`, `_read_leb128`, `_is_standalone_career`, `_iter_cup_fixtures`, `_build_recent_result_row`, and `_resolve_slot_coords` in `.agents/skills/wlf-season-planner/scripts/extract_wlf.py` and mirrored every change 1:1 in `web/wlf-extractor.js`.
- Updated `.agents/skills/wlf-season-planner/scripts/assets/dashboard.js` to display `(Cup)` tags, post-mortem hover tooltips, and `AM`/`AMC` default pitch coordinates.
- Added unit tests and Node parity tests in `tests/test_mvp.py` and `tests/test_web.py` covering Snappy `wlfJson` blobs, `careerBook` delta rejection, symlink deduplication, cup fixtures, post-mortem fields, schema-63 coordinates, and all five new tactical flags.

</details>

---
**Try it:** [Web App (Drag & Drop)](https://andreaserradev-gbj.github.io/wlf-manager/) · **CLI:** `python3 wlf.py --out local/digest.json --html` · **Full Changelog:** [`v0.3.1...v0.4.0`](https://github.com/andreaserradev-gbj/wlf-manager/compare/v0.3.1...v0.4.0)

## v0.3.1 - 2026-12-27 — Smarter Ticket, Skill & Formation Checks

Fixes three false-positive warnings discovered during live career play so your Action Dispatch stays focused on real decisions.

### Fixed

- **Manager ability 10-slot cap** — Stops flagging "unspent manager ability points" once you hit WLF's `10/10` ability limit.
- **League-aware ticket pricing** — Stops suggesting ticket hikes when you have `0` sellouts or are already priced above league peers, and instead flags overpriced tickets to check against WLF's live per-match revenue preview.
- **`4-2-3-1` attacking midfielder depth** — Recognizes natural `AMC`/`CAM`/`TRQ` players in the `AM` slot instead of reporting `0` natural depth.

<details>
<summary>Technical details</summary>

- Clamped `manager.skills.freePoints` against `MAX_MANAGER_SKILLS = 10` in Python (`extract_wlf.py`) and JS (`web/wlf-extractor.js`).
- Computed same-league peer median `ticketPrice` and gated high-fill prompts on `sellouts >= 3` or `avgFillPct >= 96%`.
- Added `AM` and `AMC` keys to `SLOT_TO_ROLES`, updated `.agents/skills/wlf-season-planner/references/game-mechanics.md`, and added unit + Node parity tests.

</details>

---
**Try it:** [Web App (Drag & Drop)](https://andreaserradev-gbj.github.io/wlf-manager/) · **CLI:** `python3 wlf.py --out local/digest.json --html` · **Full Changelog:** [`v0.3.0...v0.3.1`](https://github.com/andreaserradev-gbj/wlf-manager/compare/v0.3.0...v0.3.1)

## v0.3.0 - 2026-12-26

### Changed

- **Redesigned web app & standalone HTML dashboard (`web/`, `.agents/skills/wlf-season-planner/scripts/assets/`):** Replaced the dark card-heavy layout with a **Matchday Broadsheet + Broadcast Scoreboard** hybrid — combining a high-contrast obsidian/gold broadcast scoreboard header (rank, club banner, XI average) with warm archival paper ruled ledgers, an above-the-fold split opening spread (forest-green mown-turf tactical pitch plate beside the Action Dispatch checklist), and clean full-bleed broadsheet tables.
- **Deslopped UI copy, badges & controls:** Removed redundant section sublabels, duplicate facts, middle-dot separators, all-caps table headers, nested borders, and default-state metadata badges; restricted badges strictly to actionable exceptions (`Expiring`, `Unhappy`, `Listed`, `Inj`, thin depth, active flags, and `Spoilers enabled`).
- **Improved landing page & mobile layout:** Brought the hero, studio dropzone, and OS save-path finder above the fold on 14-inch laptops, reordered the dropzone ahead of capabilities on mobile (`<= 960px`), fixed full save-path wrapping without horizontal scrollbar clutter, and removed font-weight shift on tab/filter selection.

### Added

- **Collapsible long lists & URL-synced state:** Added `Show more` / `Show fewer` pagination caps to the Action Dispatch (8), First-Team Squad Ledger (12), Growth & Youth (8), and Market/Renewals (6) tables, plus URL query persistence for squad filters, search, sort (`?filter=`, `?q=`, `?sort=`, `?dir=`), OS path selection (`?os=`), demo mode (`?demo=1`), and section scroll-spy.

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
