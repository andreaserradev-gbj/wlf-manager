# WLF Manager

A read-only career companion, interactive HTML dashboard generator, and AI agent skill for **World League Football** (Steam AppID `5484940`).

**[Launch the Web App (No Install Required) → https://andreaserradev-gbj.github.io/wlf-manager/](https://andreaserradev-gbj.github.io/wlf-manager/)**

Turn your local `.wlf` save (or live in-game Electron `IndexedDB` snapshot) into a sleek single-file **Season Command Center** in seconds — directly in your browser or locally with Python 3 (zero dependencies) — or pair it with your favorite AI coding agent or web LLM for deep tactical, growth, financial, and transfer advice.

> **100% Read-Only & Spoiler-Free by Default**
> - Never writes to or modifies `career.wlf`, `IndexedDB`, or any game folder.
> - Respects fog-of-war (`attributeMasking`) by default — hidden potential and unscouted free agents are excluded unless you explicitly pass `--spoilers`.
> - *Unofficial, fan-made companion tool. Not affiliated with or endorsed by Atero Games or ALP Interactive.*

<p align="center">
  <img src="docs/screenshots/overview.png" alt="WLF Manager HTML Command Center — KPI strip and interactive action checklist" width="100%">
</p>

---

## Screenshots

<details open>
<summary><strong>Tactics &amp; Starting XI Pitch</strong> — flags out-of-position starters, footedness mismatches, and fatigued players</summary>
<br>
<p align="center">
  <img src="docs/screenshots/tactics-pitch.png" alt="Starting XI tactical pitch with OOP and fatigue alerts" width="100%">
</p>
</details>

<details open>
<summary><strong>Filterable &amp; Sortable Squad Table</strong> — filter by Expiring, High POT Gap, Unhappy/Listed, or U21</summary>
<br>
<p align="center">
  <img src="docs/screenshots/squad-table.png" alt="Filterable first-team squad table with contract and focus badges" width="100%">
</p>
</details>

*(Screenshots generated from an anonymized demo club.)*

---

## What You Get

- **One-Command Interactive HTML Dashboard (`--html`):** Dark-mode single-file Command Center featuring:
  - Club KPI strip (standing, cash, wage ratio, XI average OVR, expiring contracts, alert count)
  - Interactive action checklist persisted in browser `localStorage`
  - League table snapshot, recent results with xG, and upcoming fixtures / pre-season schedule
  - Visual **Starting XI pitch** highlighting out-of-position starters and fatigued players
  - Sortable, searchable, filterable **Full Squad** table (`All`, `Expiring`, `High POT Gap`, `Unhappy / Listed`, `U21`)
  - Growth & development flags (capped focus slots, starved prospects, bench streaks) + Youth/Reserves
  - Economy & stadium audit (cash buffer, wage-to-revenue %, stadium fill, sponsor traps)
  - Market depth audit, priority renewals, sell candidates, and an interactive **Market Scanner** spanning all scouting lists (`shortlist`, `watchLists`, `scouting.known`) and open markets (`transfer_listed`, `free_agent`, `bosman`, `loan`, `release_clause`, `open_market` standouts) with fog-of-war-safe scout observation pinning
- **AI Agent Skill (`wlf-season-planner`):** Works natively with Claude Code, Codex, Cursor, and Antigravity for **Mid-Season Pulse**, **Pre-Season Setup**, and **Next 5 Clicks** workflows.
- **Web LLM Support:** Upload your compact ~50 KB `local/digest.json` to ChatGPT, Claude, or Gemini using [prompts/web-llm-prompt.md](prompts/web-llm-prompt.md).
- **Starter Training Plans:** Generic JSON presets in [presets/training-plans/](presets/training-plans/) ready to import via WLF's in-game **Training → Import** dialog.

---

## Quick Start

### 1. Zero-Install Web App (Recommended — No Python Required)

Open **[WLF Manager Web App](https://andreaserradev-gbj.github.io/wlf-manager/)** directly in any modern browser (Chrome/Edge 103+, Firefox 113+, Safari 16.4+):

- Drag and drop your local `career.wlf`, live Electron `IndexedDB` blob, plain `.json` save, or pre-extracted `digest.json` — or click **Try Demo Save**.
- Runs **100% locally in your browser** (zero server uploads, zero external CDNs, strictly read-only and spoiler-free).
- Includes one-click **Download `digest.json`** (with optional manager-name & path redaction) to upload straight to ChatGPT, Claude, or Gemini with [prompts/web-llm-prompt.md](prompts/web-llm-prompt.md).

### 2. Local CLI HTML Dashboard (Auto-Detects Your Save)

Requires **Python 3.10+** (standard library only — no `pip install` needed).

```bash
git clone https://github.com/andreaserradev-gbj/wlf-manager.git
cd wlf-manager

# macOS / Linux
python3 wlf.py --html --open

# Windows (PowerShell / Command Prompt)
py -3 wlf.py --html --open
```

This auto-detects your newest career save (preferring the live `IndexedDB` snapshot if newer than `cloud/career.wlf`), writes the interactive HTML dashboard to `local/reports/<club>-<season>-dashboard.html`, and opens it in your browser.

Want a fast terminal summary or full market scan instead?

```bash
python3 wlf.py --summary
python3 wlf.py --scan-market --market-role RB --market-max-age 26
```

Want to point to a specific save file?

```bash
python3 wlf.py --save "/path/to/career.wlf" --html --open
```

### 3. Use with an AI Coding Agent (Claude Code, Codex, Cursor, Antigravity)

**Option A — Open your agent inside the cloned folder:**
The repo includes `AGENTS.md`, `CLAUDE.md`, and `.agents/skills/wlf-season-planner/SKILL.md`, so opening your agent here loads the skill automatically. Try asking:
- *"Give me my next 5 clicks"*
- *"Run a mid-season pulse check on my save"*
- *"Build a full pre-season setup plan"*

**Option B — Install just the skill into another workspace:**
```bash
npx skills add andreaserradev-gbj/wlf-manager
```
*(When running outside this repo, add `local/` to that workspace's `.gitignore` or pass custom `--out` / `--html` paths.)*

### 4. Use with ChatGPT / Claude.ai / Gemini (Web)

Generate `digest.json` via the [Web App](https://andreaserradev-gbj.github.io/wlf-manager/) (**Download `digest.json`**) or via CLI:

```bash
python3 wlf.py --out local/digest.json
```
Upload `digest.json` and paste a prompt from [prompts/web-llm-prompt.md](prompts/web-llm-prompt.md).

---

## OS Support

| Platform | Default Save Path Auto-Detected | Status |
| :--- | :--- | :--- |
| **Linux (Steam Proton)** | `~/.local/share/Steam/.../compatdata/5484940/.../World League Football/` (plus `~/.steam` and Flatpak Steam) | Tested |
| **Linux (Native)** | `~/.config/World League Football/` | Best-effort |
| **Windows** *(official game OS)* | `%APPDATA%\World League Football\` | Implemented, untested — PRs/feedback welcome! |
| **macOS** *(official game OS)* | `~/Library/Application Support/World League Football/` | Implemented, untested — PRs/feedback welcome! |

If auto-detection misses a custom Steam library path, pass `--save <path-to-career.wlf>`.

---

## CLI Options

```text
python3 wlf.py [options]

  --save PATH          Path to career.wlf or IndexedDB blob (auto-detected if omitted)
  --out PATH           Write compact JSON digest to PATH
  --html [PATH]        Generate single-file HTML dashboard (defaults to local/reports/<club>-<season>-dashboard.html)
  --open               Open generated HTML dashboard in your default browser (implies --html)
  --summary            Print a concise Markdown pulse check to stdout
  --spoilers           Include unscouted free agents, opponent OVR, and hidden intake potential
  --redact             Mask local OS file paths and manager name in digest and console output
  --max-free-agents N  Max free agents to include (default: 25)
```

You can also render an HTML dashboard directly from an existing digest file:

```bash
python3 .agents/skills/wlf-season-planner/scripts/render_dashboard.py local/digest.json --out local/reports/dashboard.html
```

---

## Repo Layout & Your Personal Data

```text
wlf-manager/
├── wlf.py                                       # Convenience CLI entrypoint
├── AGENTS.md / CLAUDE.md                        # Repo-level agent instructions
├── .agents/skills/wlf-season-planner/
│   ├── SKILL.md                                 # Portable open-standard Agent Skill
│   ├── references/
│   │   └── game-mechanics.md                    # Community-editable WLF mechanics guide
│   └── scripts/
│       ├── assets/
│       │   ├── dashboard.css                    # Canonical dark-mode dashboard styles (CLI + Web)
│       │   └── dashboard.js                     # Canonical re-entrant dashboard renderer (CLI + Web)
│       ├── extract_wlf.py                       # Read-only .wlf + IndexedDB extractor
│       └── render_dashboard.py                  # Zero-dependency single-file HTML builder
├── web/                                         # Zero-install client-side GitHub Pages web app
│   ├── index.html                               # Drag-and-drop shell & dashboard mount point
│   ├── app.css                                  # Web shell styles
│   ├── app.js                                   # Dropzone, demo loader, redaction & digest export
│   └── wlf-extractor.js                         # Client-side save decoder & 1:1 digest extractor
├── scripts/
│   └── build_pages.py                           # Static site assembler (_site/) & local preview server
├── presets/training-plans/                      # Starter WLF training JSON presets
├── prompts/web-llm-prompt.md                    # Copy-paste prompts for web LLMs
├── docs/screenshots/                            # README demo screenshots (anonymized)
├── tests/
│   ├── test_mvp.py                              # Python extractor & offline HTML unit tests
│   └── test_web.py                              # Node Python-vs-JS parity & static build tests
├── _site/                                       # GITIGNORED — built static site for GitHub Pages
└── local/                                       # GITIGNORED — all your personal files live here
    ├── digest.json
    ├── reports/                                 # Generated HTML dashboards
    └── training-plans/                          # Your custom training plans
```

Everything inside `local/` is gitignored so your personal career reports, digests, and custom plans never conflict with updates or leak into commits.

---

## Development & Tests

```bash
# Run Python unit tests, Node JS syntax checks, Python-vs-JS parity, and static build tests
python3 -m unittest discover -s tests -v

# Build and locally preview the GitHub Pages web app at http://127.0.0.1:8000/
python3 scripts/build_pages.py --serve --port 8000
```

If a World League Football game update changes the save schema or game mechanics, please open an issue with a redacted digest (`python3 wlf.py --out local/digest.json --redact`) or submit a PR to update [game-mechanics.md](.agents/skills/wlf-season-planner/references/game-mechanics.md) or the scripts!

## License

[MIT](LICENSE)
