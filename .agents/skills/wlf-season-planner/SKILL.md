---
name: wlf-season-planner
description: Extract a World League Football (.wlf) career save read-only to build an interactive HTML season command center, run a mid-season pulse check (standings, form, tactics, growth, finances), rank the next 5 clicks, or scan all scouting lists and open markets for player targets.
---

# World League Football Season Planner

Extracts the user's local `career.wlf` save (read-only gzipped JSON or live Electron `IndexedDB` blob) into a compact digest and optional single-file HTML dashboard for three modes: **Next 5 Clicks**, **Mid-Season Pulse**, and **Pre-Season / Full HTML Setup**.

## Step 1 — Extract the save digest (and optional baseline HTML)

Run the bundled Python 3 stdlib script (defaults to **fog-of-war safe** and auto-picks the newest save between `cloud/career.wlf` and Electron's live `IndexedDB` blob; add `--spoilers` only if the user explicitly asks for unscouted free agents or hidden intake potential):

```bash
python3 "{baseDir}/scripts/extract_wlf.py" --out local/digest.json --html
```

*(On Windows, use `py -3` or `python` instead of `python3`. If auto-detection misses a custom save location, pass `--save <path-to-career.wlf>`.)*

Verify `meta.sourceKind`, `meta.savedAt`, `club.calendarDate`, and `club.currentRound`.
*Done when:* `local/digest.json` exists and matches the user's expected club and in-game date.

## Step 2 — Choose mode and audit

When giving tactical, training, youth, scouting, or economy recommendations, consult `{baseDir}/references/game-mechanics.md` so advice stays grounded in actual WLF mechanics (not Football Manager assumptions).

### Mode C: Next 5 Clicks (rapid action list)
When the user asks for quick next steps / "next 5 clicks", rank the 5 highest-impact actions from `local/digest.json` (starting from `actionItems`, unspent `manager.skills.freePoints`, expiring high-POT `renewalPriorities`, urgent `recentInboxAlerts`, critical `tactics.tacticalFlags`, `growthAndDev.flags`, `finances.economyFlags`, `marketAudit.sellCandidates`, or imminent friendlies/intake deadlines). Output only a numbered list of 5 concrete items with exact **Screen → Button → Value** instructions.
*Done when:* exactly 5 ranked, immediately executable actions are listed with numbers from the digest.

### Mode A: Mid-Season Pulse / Tactical & Growth Check (default during the season)
Deliver a tight chat report covering:
1. **Standings & Form:** `leagueStandings.userRow` vs `club.boardTarget` / `club.boardExpectedRank`, plus `recentResults` (score, xG vs actual goals, MoM, away dips), `upcomingFixtures` (league, cup, continental, playoff), and `nextMatchPreview` (weather, pitch wear, referee strictness, derby flag, turnaround congestion).
2. **Formation & Role Fixes:** inspect `tactics.tacticalFlags`, `tactics.lineup`, `tactics.disciplineRisks`, `tactics.setPieceAudit`, `tactics.familiarity`, and `tactics.styleFit`. Flag injured/suspended starters, 4+-yellow-card starters, out-of-position starters, footedness mismatches on `insideForward`/`touchline`, suboptimal set-piece takers, low-familiarity Plan B formations, strict-referee aggression traps, and fatigued starters (`energy < 82%`) before heavy fixture runs. Recommend exact swaps (`role` / `slotInstruction` / starter).
3. **Player Growth & Development Fixes:** inspect `growthAndDev.flags`, `growthAndDev.trainingAudit`, `growthAndDev.players`, and `training.focus`. Flag:
   - Capped players holding an `individualGoal` focus slot (suggest highest-`potGap` young replacements).
   - High-`potGap` prospects (`age <= 22`, `potGap >= 8`) starved of minutes (start in favourable fixtures, move to reserves, or loan).
   - Unassigned focus slots (`activeFocusCount < 5`) and neglected training groups.
   - Players on long `benchStreak`, `contractClauses.rolePromise` (`STARTER`/`KEY`) risks, unused youth mentoring (`growthAndDev.mentoring`), or starved recallable loanees (`loans.loanedOut`).
4. **Economy & Club Climate Fixes:** inspect `finances.economyFlags`, `finances.cashFlow`, `finances.sellOns`, `finances.sponsorAudit`, `finances.projects`, `finances.wageToRevenuePct`, `finances.owedTotal`, `finances.bankLoan`, `finances.lastSeasonAttendance`, `finances.autoSponsors`, `finances.stadiumSponsors`, and `clubClimate`. Flag high wage ratio (`>55%`), cash below 8-week wages, tight weekly burn runway (`< 26` weeks), parachute cliffs, due transfer instalments, under/over-priced tickets based on fill %, empty stadium/commercial sponsor slots, expiring sponsor clusters, active stadium closures, supporter anger (`>= 75%`), federation sanction risks, and unspent `manager.crew.freeCrewPoints` / idle `manager.courses`.
5. **Market & Contract Fixes:** inspect `marketAudit.marketNeeds`, `marketAudit.sellCandidates`, `marketScanner` (`candidates`, `counts`, `neededSlots`), `renewalPriorities`, `loans.loanedIn`, `scouting.shortlistResolved`, `scouting.activeAssignmentsCount`, `scouting.incomingOffers`, `freeAgentHighlights`, and `recentInboxAlerts`. Separate priority high-POT renewals (before Bosman risk), low release-clause risks, key expiring loans, idle scouts, unhappy/surplus sales, thin formation slots, ready-to-approach scouted targets (`scouted: true`), and open-market leads (`needsScouting: true` across transfer-listed, free agents, Bosman expiring, loan market, affordable release clauses, and open-league standouts) to put under scout observation. For a fast terminal market scan, run `python3 "{baseDir}/scripts/extract_wlf.py" --scan-market` (supports `--market-role` and `--market-max-age`).
*Done when:* every flag in `tactics.tacticalFlags`, `growthAndDev.flags`, `finances.economyFlags`, `marketAudit.marketNeeds`, `marketAudit.sellCandidates`, `recentInboxAlerts`, and `expiringContracts` has a concrete in-game action.

### Mode B: Pre-Season Setup / Full Dashboard (off-season, or when HTML is requested)
Audit all of the following from `local/digest.json`:
- **Season recap & target:** `seasonReview` vs `club.boardTarget` / `club.boardExpectedRank`.
- **Deadlines & inbox:** `recentInboxAlerts` (`CONTRACT_RENEWAL`, `FRIENDLY_OFFERS`, `PRESEASON_CAMP`, `BOARD_SPONSORS`, `BOARD_OBJECTIVES`, `ROLE_PROMISE_BROKEN`).
- **Manager contract & ability points:** `manager.contract` and `manager.skills` (`freePoints`, `takenNodes`).
- **Pre-season & friendlies:** `preseason.camp` and `preseason.friendlyOffers` — flag large date gaps and friendlies within 4 days of `upcomingFixtures[0].date`.
- **Squad & expiring contracts:** `squad`, `expiringContracts`, `unhappyOrListed` — separate core high-POT renewals, capped veterans, unhappy/listed sales, and depth gaps by role.
- **Tactics, training & player growth:** run the Mode A tactical + growth checks across the full roster.
- **Youth & reserves:** `youth.intakeBoys`, `youth.academyBoys`, `youth.topReserveProspects`.
- **Finances, sponsors & stadium:** `finances` — flag multi-year sponsor locks before promotion/growth.
- **Market targets:** `marketScanner` (both scouted lists/known pool and open-market scout observation leads across transfer-listed, free agents, Bosman, loans, release clauses, and open-league standouts), `scouting.incomingOffers`, `scouting.assignments`, and `freeAgentHighlights` matching actual squad holes.
*Done when:* every decision area above has concrete numbers and explicit keep/renew/sell/promote/adjust actions.

## Step 3 — Graphical HTML Dashboard

`--html` in Step 1 already generates a complete single-file dark-mode interactive dashboard at `local/reports/<club-slug>-<season>-dashboard.html` (KPI strip, `localStorage` action checklist, standings/form, tactical pitch, sortable/filterable squad table, growth/youth, economy, and market).

If the user asks for bespoke pre-season narrative commentary, Plan A vs Plan B pitch toggles, or a custom transfer budget simulator, extend or write a tailored single-file HTML report under `local/reports/<club-slug>-<season>-setup.html` and validate any embedded `<script>` syntax before finishing.

## Step 4 — Report concisely

Link the generated HTML dashboard when created, and lead with the top 4–5 highest-leverage decisions with exact figures. Flag if `meta.savedAt` predates the user's latest in-game progress.

## Guardrails

- **Read-only guarantee:** Never write to or alter `career.wlf`, `IndexedDB`, or anything inside the game's AppData / Steam folder.
- **Fog-of-war respect:** Keep default runs spoiler-free (`attributeMasking: FULL`). Only pass `--spoilers` when the user explicitly requests hidden/unscouted data.
- **Keep user data local:** Write all generated digests, HTML reports, and custom training plans inside `local/` (gitignored in this repo; if installed into another workspace via `npx skills add`, ensure `local/` is gitignored there or pass custom `--out` / `--html` paths).
