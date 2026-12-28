# World League Football — Game Mechanics Reference

Concise, community-maintained reference for **World League Football** (Steam AppID `5484940`). Grounded in the WLF save schema and official docs (`thisiswlf.com` / `worldleaguefootball.wiki`).

> **Important — Not Football Manager:** Do not invent Football Manager roles (e.g., *Mezzala*, *Raumdeuter*, *Segundo Volante*), FM-specific menus, or FM attribute scales. Stick to the WLF mechanics and fields below, and rely on exact numbers from `local/digest.json`.

---

## 1. Tactics & Familiarity

- **Tactical levers:** `formation`, `mentality`, `aggression`, `buildUp`, `attackPlan`, `defencePlan`, `tempo`, `line`, `pressing`, `width`, `setPieces`, `momentPlans`, and saved multi-shape `plans` (Plan A / Plan B).
- **Player roles in saves:** `GK`, `DL`/`LB`, `DC`/`CB`, `DR`/`RB`, `WBL`, `WBR`, `DM`, `MC`/`CM`, `ML`, `MR`, `AM`/`AMC`, `AML`/`LW`, `AMR`/`RW`, `ST` (localized saves may also store Italian codes such as `POR`, `TS`, `TD`, `CC`, `CS`, `CD`, `TRQ`, `AS`, `AD`, `ATT`).
- **Wide role footedness:** Wide slots (`LW`/`RW`) with `insideForward` generally want an inverted foot (right-footed on `LW`, left-footed on `RW`) unless `weakFoot >= 4`; `touchline` wingers want their natural foot on the flank.
- **Three pillars of Tactical Familiarity:**
  1. **Style Fit (`styleFit`):** Largest share of fluidity — tracks your squad's fit to your primary style (e.g., `PRESS`, `POSSESSION`) and Plan B (`planBStyle` / `planBFit`).
  2. **Formation & Pattern Familiarity (`F:<formation>`, `P:*`, `M:*`):** Builds via training and matches. Shifting to a neighboring shape (e.g., `4-3-3` ↔ `4-2-3-1`) retains much more fluidity than a full structural overhaul. Keeping a trained Plan B lets you switch mid-season without tanking fluidity.
  3. **Set-Piece Familiarity (`S:cornerFor:*`, `S:cornerAgainst:*`, `S:freeKickFor:*`, `S:freeKickAgainst:*`):** Preparation for attacking and defensive corners/free kicks.
- **Match load, fatigue & availability:** High pressing, aggressive tackling, and high tempo drain player `energy` fast. Rotate starters below `82%` energy before congested fixture runs (`<= 3` days between matches), and check for injured (`injury.weeksRemaining`), suspended (`suspendedMatches` / `discipline[comp].matchesLeft`), or 4+-yellow-card starters before kick-off.
- **Pre-match conditions & set pieces:** Upcoming fixtures carry `weather`, `pitch` wear (worn turf `>= 55%` hurts `SHORT` build-up), `rivals` derby context, and `refereeId` (strict referees `>= 0.75` punish `HARD`/`AGGRESSIVE` tackling). Audit assigned `cornerTakerId`, `freeKickTakerId`, and `penaltyTakerId` against starter `abilityProfile.values` (`crossing`, `freeKick`, `penalty`).

---

## 2. Training & Player Development

- **Six focus groups (`training.focus`, `0.0–1.0`):** `endurance`, `strength`, `speed`, `passing`, `finishing`, `crossing`. Watch for neglected groups (`< 0.35`) while others are maxed (`>= 0.70`), elevated training load injury risk (`facilities.training.risk >= 1.15`), and `RECOVERY` templates left active when starters are rested (`>= 88%` energy) with no imminent match.
- **Weekly training plan sessions (`wlf-training` JSON format):**
  - 7 days × 3 slots (`days`), plus contextual templates (`build`, `pre`, `post`, `match`).
  - Valid session IDs: `strength`, `endurance`, `speed`, `passing`, `finishing`, `crossing`, `pressing`, `smallSided`, `matchPrep`, `activation`, `recovery`, `rest`.
- **Pre-season camp & friendlies:** Booking a pre-season camp (`training.camp`) builds fitness protection (`guard`) into the opening months. Avoid scheduling friendlies within 4 days of the first competitive match.
- **Individual Focus (`individualGoal` / `goal`):** Up to **5** active focus slots. Reassign slots held by capped players (`potGap <= 1`) to younger players with large `potGap`.
- **Playing time, promises & mentoring:** High-upside youngsters (`age <= 22`, `potGap >= 8`) need real minutes (start in favourable fixtures, move to reserves, or loan — and check `loans.loanedOut` for starved recallable loanees). Long `benchStreak` (`>= 4`) or underused `contractClauses.rolePromise` (`STARTER`/`KEY`) players erode morale and risk `ROLE_PROMISE_BROKEN`. Pair U21 prospects with experienced mentors via `youthPlan`, and monitor new signings with `settled < 80%`.

---

## 3. Youth, Academy & Reserves

- **Four youth layers:**
  1. **Youth Intake (`academy.intake.boys`):** Trial intake prospects; under fog-of-war (`attributeMasking: FULL`), potential is shown as a `potentialBand` before signing.
  2. **Signed Academy (`academy.boys`):** Named club youth developing inside the academy.
  3. **Reserve Squad (`reserveSquad`) & U19 (`academySquad`):** Larger developmental pools (in saves, entries may store `id` + birth year `born` without a display name).
- **Adaptation bonus:** Academy graduates adapt to club tactical familiarity faster than external signings.
- **Satellite academies:** Clubs can found satellite academies abroad on the world map to develop low-wage prospects in high-talent regions.

---

## 4. Scouting, Transfers & Contracts

- **Fog-of-war (`attributeMasking`):** Unscouted players have masked attributes (`scouting.known`). Send scouts to uncover true ratings, weaknesses, and wage demands before bidding, and watch `scouting.activeAssignmentsCount` so scouts don't sit idle once assignments finish.
- **All-market scanning (`marketScanner`):** Scans both scouting lists/known pool (`shortlist`, `watchLists`, `scouting.known`, and `scouting.assignments` highlights/scanned players) and open markets (`transfer_listed` / distressed `transferRequest` / `unsettled`, `free_agent`, `bosman` expiring without `preContract`, `loan` listed + young low-minute prospects at higher-rep clubs, affordable `release_clause`, and `open_market` high-form standouts). Under fog-of-war, unscouted open-market targets are ranked strictly on public metadata (`reputation`, `averageRating`, minutes, goals/assists, international `caps`, contract expiry, and squad positional need fit) so they can be put under scout observation without spoiling hidden OVR/POT.
- **Shortlists, loans & release clauses:** Track scouted shortlist targets (`scouting.shortlistResolved`) for Bosman expiry deals and `agentTalks` quotes, plan ahead for key loaned-in starters nearing `loanEnd`, and renegotiate low `releaseClause.fee` contracts (`<= 1.25x` market value) before rivals trigger them.
- **Medical checks:** Run medical checks before finalizing transfers to catch hidden injury risks or negotiate a lower fee.
- **Contract renewals:** Renew high-`potGap` core players well before their final 6 months (Bosman free-transfer risk). Offload unhappy, transfer-listed, or high-wage surplus depth (including 3rd+ first-team GKs).
- **Deadline Day:** Moves hour-by-hour; complete primary signings early so late medicals or permits don't collapse deals.

---

## 5. Economy, Facilities & Sponsors

- **Five club facilities (`facilities.levels`):** `TRAINING`, `COACHING`, `MEDICAL`, `SCOUTING`, `ACADEMY`. The save tracks per-season impact (`injuryDays`, `youngGrowth`, `decline`, `energy`).
- **Financial guardrails & cash flow:**
  - Keep annual wages healthy relative to estimated revenue (flag above `~55%`).
  - Maintain a cash buffer of at least **8 weeks of wages** before paying upfront transfer fees, and track weekly net burn (`finances.cashFlow.runwayWeeks < 26` warns of tight runway) plus `parachuteWeekly` cliffs when `parachuteSeasons <= 1`.
  - Account for scheduled transfer instalments (`payables`), weekly `bankLoan` repayments, active facility/stadium construction (`finances.projects`, including temporarily closed seats), and `finances.sellOns` (incoming windfalls on former players vs outgoing cuts owed on current players).
  - Audit `extraSponsors` (`back`, `sleeve`, `shorts`, `training`, `travel`), `standDeals`, `stadiumNameDeal`, and `kitMaker` for empty slots or deals in their final year (`years <= 1`).
- **Club climate & federation sanctions:** Track `clubClimate.supporters` (`anger >= 75%`, `winless >= 5`) and `clubClimate.federation` (`reports >= 3`, fines, `closedStand`/`closedDoors`, and `crowdPending` hearings).
- **Stadium & pricing:** WLF has steep local ticket-price elasticity tied to the league's baseline price. Compare `ticketPrice` against same-league peers and `lastSeasonAttendance.sellouts` (not just `avgFillPct`):
  - Only raise prices when actually capacity-constrained (`sellouts >= 3` or `avgFillPct >= 96%`), and **always verify** against the live per-match revenue preview (`Stadium → Pricing`).
  - If `ticketPrice` is already `> 10%` above the league peer median with `0` sellouts, **lowering** closer to peers often increases total matchday gate income dramatically.
  - Check for empty `stadiumSponsors` naming/stand slots.
- **Sponsor traps:** Watch `autoSponsors` and `BOARD_SPONSORS` inbox offers — avoid locking 5–10 year deals right before promotion or a major reputation jump.

---

## 6. Manager Progression

- **Ability points (`manager.skills`):** Earned from starting points, coaching licences (`LICENCE_C`, `LICENCE_B`, `LICENCE_A`, youth/keeper courses), meeting board targets (`TARGET_MET`), and trophies (`TITLE`).
- **10-ability cap & skill tree branches:** Active manager abilities are capped at **10** (`10/10` in-game) across the skill tree branches (`A`, `B`, `C`, `D`, `F`). Once 10 abilities are taken, additional earned points do not grant extra spendable slots (`freePoints = 0`). Before the cap, check `manager.skills.freePoints` so earned points don't sit idle.
- **Backroom crew & courses:** Track `manager.crew.freeCrewPoints` (`sum(earned) - sum(seats)`) so earned specialist seats (`FITNESS`, `ANALYSIS`, `ACADEMY`, `SET_PIECES`) don't sit unallocated, and check `manager.courses.running` so coaching licences and specialist courses stay active until complete.

---

*Spot an outdated rule or a new mechanic after a WLF patch? Pull requests to improve this file are welcome!*
