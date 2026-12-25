# Web LLM Prompt (ChatGPT / Claude.ai / Gemini)

If you don't use a coding agent, run:

```bash
python3 wlf.py --out local/digest.json
```

Then upload `local/digest.json` (and optionally `.agents/skills/wlf-season-planner/references/game-mechanics.md` so the AI uses real WLF mechanics instead of Football Manager guesses) to ChatGPT, Claude, or Gemini and paste one of the prompts below.

---

## Prompt 1 — Mid-Season Pulse

> You are my assistant manager for **World League Football**. Attached is my read-only career save digest (`digest.json`). Give me a concise, numbers-backed club audit covering:
> 1. **Standings & Form:** league position vs board target, xG vs actual goals, upcoming schedule traps.
> 2. **Tactics & Starting XI:** fix every item in `tactics.tacticalFlags` (out-of-position starters, footedness mismatches, fatigued starters `< 82%`) with concrete swaps.
> 3. **Player Growth & Focuses:** fix capped players holding focus slots, starved prospects (`age <= 22`, high `potGap`, low minutes), and bench streaks.
> 4. **Economy & Stadium:** review `finances.economyFlags`, wage-to-revenue ratio, ticket pricing vs attendance fill, and long sponsor traps.
> 5. **Contracts & Market:** prioritize `renewalPriorities`, list who to sell from `marketAudit.sellCandidates`, and match `freeAgentHighlights` to `marketAudit.marketNeeds`.
>
> End with my **Next 5 Clicks** in exact `Screen → Action` format.

---

## Prompt 2 — Next 5 Clicks (Quick Turnaround)

> Using the attached World League Football `digest.json`, give me **only** a ranked numbered list of the **5 highest-impact actions** I should click right now (unspent manager skill points, urgent renewals, tactical/fatigue fixes, capped focuses, economy traps, or market moves). Include exact player names, numbers, and `Screen → Button → Value`.
