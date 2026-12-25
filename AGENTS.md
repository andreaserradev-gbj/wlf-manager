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
```
