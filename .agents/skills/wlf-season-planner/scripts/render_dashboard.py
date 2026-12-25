#!/usr/bin/env python3
"""Render a self-contained dark-mode HTML Command Center from a WLF JSON digest.

Zero external dependencies (Python 3 stdlib only). Outputs a single HTML file
with inline CSS and vanilla JS, including an interactive tactical pitch,
sortable/filterable squad table, and localStorage-persisted action checklist.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

CSS_TEMPLATE = """
  :root {
    --bg: #0a0e13;
    --bg-elev: #111720;
    --bg-card: #151d28;
    --bg-hover: #1b2534;
    --border: #243144;
    --border-bright: #344862;
    --text: #e8eef6;
    --text-muted: #90a2b8;
    --text-dim: #61738a;
    --emerald: #19e67a;
    --emerald-dim: rgba(25, 230, 122, 0.14);
    --gold: #fbbf24;
    --gold-dim: rgba(251, 191, 36, 0.15);
    --amber: #f59e0b;
    --amber-dim: rgba(245, 158, 11, 0.15);
    --red: #f43f5e;
    --red-dim: rgba(244, 63, 94, 0.15);
    --blue: #38bdf8;
    --blue-dim: rgba(56, 189, 248, 0.15);
    --purple: #a78bfa;
    --purple-dim: rgba(167, 139, 250, 0.15);
    --radius: 12px;
    --radius-sm: 8px;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background:
      radial-gradient(circle at 10% 0%, rgba(251, 191, 36, 0.08), transparent 32%),
      radial-gradient(circle at 90% 4%, rgba(25, 230, 122, 0.09), transparent 36%),
      var(--bg);
    color: var(--text);
    line-height: 1.5;
    min-height: 100vh;
    padding-bottom: 64px;
    font-variant-numeric: tabular-nums;
  }
  .container { max-width: 1340px; margin: 0 auto; padding: 24px 20px; }

  header.hero {
    background: linear-gradient(135deg, #141d28 0%, #0f161f 58%, #16221b 100%);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 24px 28px;
    margin-bottom: 18px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 18px;
  }
  .club-id { display: flex; align-items: center; gap: 18px; }
  .crest {
    width: 64px; height: 64px; border-radius: 14px;
    background: linear-gradient(145deg, #fbbf24, #d97706);
    color: #140f04; font-weight: 900; font-size: 22px;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 8px 24px rgba(251, 191, 36, 0.25);
    flex-shrink: 0;
  }
  .club-meta h1 { font-size: 25px; font-weight: 800; letter-spacing: -0.4px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .club-meta .subtitle { color: var(--text-muted); font-size: 13.5px; margin-top: 3px; }
  .hero-pills { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .mission-pill {
    display: inline-flex; align-items: center; gap: 8px;
    background: var(--gold-dim); border: 1px solid rgba(251, 191, 36, 0.4);
    color: var(--gold); padding: 8px 14px; border-radius: 999px; font-size: 13px; font-weight: 700;
  }

  nav.section-nav {
    position: sticky; top: 10px; z-index: 40;
    display: flex; gap: 6px; flex-wrap: wrap;
    background: rgba(13, 19, 27, 0.92); backdrop-filter: blur(12px);
    border: 1px solid var(--border); border-radius: 12px; padding: 8px 10px; margin-bottom: 20px;
  }
  nav.section-nav a {
    text-decoration: none; color: var(--text-muted);
    font-size: 12.5px; font-weight: 600; padding: 7px 11px; border-radius: 8px;
    transition: all 0.15s ease;
  }
  nav.section-nav a:hover { color: var(--text); background: var(--bg-hover); }

  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 13px; margin-bottom: 26px; }
  .kpi-card {
    background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius);
    padding: 15px 17px; display: flex; flex-direction: column; gap: 4px;
  }
  .kpi-card.good { border-color: rgba(25,230,122,0.42); background: linear-gradient(180deg, rgba(25,230,122,0.07), var(--bg-card)); }
  .kpi-card.gold { border-color: rgba(251,191,36,0.42); background: linear-gradient(180deg, rgba(251,191,36,0.07), var(--bg-card)); }
  .kpi-card.warn { border-color: rgba(245,158,11,0.42); background: linear-gradient(180deg, rgba(245,158,11,0.07), var(--bg-card)); }
  .kpi-card.alert { border-color: rgba(244,63,94,0.45); background: linear-gradient(180deg, rgba(244,63,94,0.08), var(--bg-card)); }
  .kpi-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.7px; color: var(--text-muted); font-weight: 700; }
  .kpi-val { font-size: 22px; font-weight: 800; letter-spacing: -0.4px; }
  .kpi-sub { font-size: 12px; color: var(--text-muted); }

  section { margin-bottom: 30px; scroll-margin-top: 72px; }
  .sec-head {
    display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; flex-wrap: wrap;
    margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid var(--border);
  }
  .sec-head h2 { font-size: 20px; font-weight: 800; letter-spacing: -0.3px; }
  .sec-head p { font-size: 13px; color: var(--text-muted); }

  .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
  @media (max-width: 980px) { .grid-2 { grid-template-columns: 1fr; } }

  .card { background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius); padding: 18px 20px; }
  .card h3 { font-size: 15px; font-weight: 700; margin-bottom: 10px; display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }

  .badge {
    display: inline-flex; align-items: center; gap: 5px;
    font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px; white-space: nowrap;
  }
  .b-green  { background: var(--emerald-dim); color: var(--emerald); border: 1px solid rgba(25,230,122,0.32); }
  .b-gold   { background: var(--gold-dim); color: var(--gold); border: 1px solid rgba(251,191,36,0.35); }
  .b-amber  { background: var(--amber-dim); color: var(--amber); border: 1px solid rgba(245,158,11,0.32); }
  .b-red    { background: var(--red-dim); color: var(--red); border: 1px solid rgba(244,63,94,0.35); }
  .b-blue   { background: var(--blue-dim); color: var(--blue); border: 1px solid rgba(56,189,248,0.32); }
  .b-purple { background: var(--purple-dim); color: var(--purple); border: 1px solid rgba(167,139,250,0.32); }
  .b-muted  { background: rgba(143,161,183,0.12); color: var(--text-muted); border: 1px solid var(--border); }

  .ovr-box {
    display: inline-flex; align-items: center; justify-content: center; min-width: 30px;
    padding: 2px 6px; border-radius: 5px; font-weight: 800; font-size: 12px;
    background: #64748b; color: #f8fafc;
  }
  .ovr-box.elite { background: #fbbf24; color: #161104; }
  .ovr-box.hi { background: #19e67a; color: #06140d; }
  .ovr-box.mid { background: #eab308; color: #12120a; }

  .role-pill {
    display: inline-block; min-width: 38px; text-align: center;
    font-size: 11px; font-weight: 800; padding: 2px 6px; border-radius: 4px;
  }
  .r-gk  { background: #7c5c19; color: #fde68a; }
  .r-def { background: #1d4e89; color: #bae6fd; }
  .r-mid { background: #166534; color: #bbf7d0; }
  .r-att { background: #881337; color: #fecdd3; }

  .progress-wrap { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
  .progress-bar { flex: 1; height: 10px; background: var(--bg-elev); border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }
  .progress-fill { height: 100%; width: 0%; background: linear-gradient(90deg, #fbbf24, #19e67a); transition: width 0.25s ease; }

  .btn {
    background: var(--bg-elev); color: var(--text); border: 1px solid var(--border-bright);
    border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 600; cursor: pointer;
    transition: all 0.15s;
  }
  .btn:hover { background: var(--bg-hover); border-color: var(--emerald); }
  .btn.active { background: var(--emerald); color: #07140d; border-color: var(--emerald); font-weight: 800; }

  .search-input {
    background: var(--bg-elev); color: var(--text); border: 1px solid var(--border-bright);
    border-radius: 8px; padding: 6px 12px; font-size: 12.5px; min-width: 210px;
  }
  .search-input:focus { outline: none; border-color: var(--emerald); }

  .check-item {
    display: flex; align-items: flex-start; gap: 12px; padding: 10px 14px;
    border-radius: var(--radius-sm); background: var(--bg-elev); border: 1px solid var(--border);
    margin-bottom: 8px; cursor: pointer; transition: border-color 0.15s, opacity 0.15s;
  }
  .check-item:hover { border-color: var(--border-bright); }
  .check-item.done { opacity: 0.48; border-color: rgba(25,230,122,0.25); }
  .check-item.done .check-title { text-decoration: line-through; }
  .check-item input[type="checkbox"] { margin-top: 3px; width: 16px; height: 16px; accent-color: var(--emerald); cursor: pointer; flex-shrink: 0; }
  .check-title { font-size: 13.5px; font-weight: 700; color: var(--text); }
  .check-desc { font-size: 12px; color: var(--text-muted); margin-top: 2px; }

  .table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: var(--radius); background: var(--bg-card); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th {
    text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: 0.6px;
    color: var(--text-muted); background: var(--bg-elev); padding: 10px 12px;
    border-bottom: 1px solid var(--border); white-space: nowrap; user-select: none;
  }
  th.sortable { cursor: pointer; }
  th.sortable:hover { color: var(--text); }
  td { padding: 9px 12px; border-bottom: 1px solid rgba(36,49,68,0.55); vertical-align: middle; }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: rgba(255,255,255,0.02); }
  tr.row-user td { background: rgba(25,230,122,0.08); font-weight: 700; }
  tr.row-sell td { background: rgba(244,63,94,0.05); }
  tr.row-gold td { background: rgba(251,191,36,0.05); }

  .filter-bar { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }

  .pitch-layout { display: grid; grid-template-columns: 1.1fr 0.9fr; gap: 18px; align-items: start; }
  @media (max-width: 960px) { .pitch-layout { grid-template-columns: 1fr; } }
  .pitch {
    position: relative; width: 100%; aspect-ratio: 10 / 11; max-height: 540px;
    background:
      repeating-linear-gradient(0deg, rgba(255,255,255,0.025) 0px, rgba(255,255,255,0.025) 42px, transparent 42px, transparent 84px),
      linear-gradient(180deg, #0d3a23 0%, #0b301d 100%);
    border: 2px solid rgba(255,255,255,0.22); border-radius: 14px; overflow: hidden;
  }
  .pitch-line-mid { position: absolute; left: 0; right: 0; top: 50%; height: 1.5px; background: rgba(255,255,255,0.2); }
  .pitch-circle { position: absolute; left: 50%; top: 50%; width: 96px; height: 96px; transform: translate(-50%,-50%); border: 1.5px solid rgba(255,255,255,0.2); border-radius: 50%; }
  .pitch-box-top, .pitch-box-bot { position: absolute; left: 50%; transform: translateX(-50%); width: 52%; height: 15%; border: 1.5px solid rgba(255,255,255,0.2); }
  .pitch-box-top { top: 0; border-top: none; }
  .pitch-box-bot { bottom: 0; border-bottom: none; }
  .p-token { position: absolute; transform: translate(-50%,-50%); text-align: center; width: 118px; }
  .p-dot {
    width: 39px; height: 39px; margin: 0 auto 4px; border-radius: 50%;
    background: #101923; border: 2.5px solid var(--emerald); color: var(--text);
    font-weight: 800; font-size: 13px; display: flex; align-items: center; justify-content: center;
    box-shadow: 0 4px 12px rgba(0,0,0,0.45);
  }
  .p-token.elite .p-dot { border-color: var(--gold); background: #261e09; color: #fde68a; }
  .p-token.oop .p-dot { border-color: var(--amber); background: #261d0e; }
  .p-token.tired .p-dot { border-color: var(--red); }
  .p-name {
    font-size: 11px; font-weight: 800; background: rgba(11,15,20,0.9);
    padding: 2px 6px; border-radius: 5px; display: inline-block; max-width: 116px;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .p-sub { font-size: 10px; color: #bbf7d0; font-weight: 700; margin-top: 1px; }

  ul.clean { list-style: none; display: flex; flex-direction: column; gap: 8px; font-size: 13px; }
  ul.clean li { padding-left: 15px; position: relative; color: var(--text-muted); }
  ul.clean li::before { content: "▸"; position: absolute; left: 0; color: var(--emerald); font-weight: 800; }
  ul.clean li strong { color: var(--text); }

  .empty-state { color: var(--text-muted); font-size: 13px; padding: 12px 0; }
  footer { margin-top: 36px; padding-top: 16px; border-top: 1px solid var(--border); color: var(--text-dim); font-size: 12px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
"""

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<style>
__CSS__
</style>
</head>
<body>
<div class="container">
  <header class="hero">
    <div class="club-id">
      <div class="crest">__INITIALS__</div>
      <div class="club-meta">
        <h1 id="hero-title">__CLUB_NAME__</h1>
        <div class="subtitle" id="hero-sub"></div>
      </div>
    </div>
    <div class="hero-pills" id="hero-pills"></div>
  </header>

  <nav class="section-nav">
    <a href="#sec-actions">Action Checklist</a>
    <a href="#sec-season">Standings &amp; Form</a>
    <a href="#sec-tactics">Tactics &amp; XI</a>
    <a href="#sec-squad">Full Squad</a>
    <a href="#sec-growth">Growth &amp; Youth</a>
    <a href="#sec-economy">Economy &amp; Stadium</a>
    <a href="#sec-market">Market &amp; Renewals</a>
  </nav>

  <div class="kpi-grid" id="kpi-grid"></div>

  <section id="sec-actions">
    <div class="sec-head">
      <div><h2>Priority Action Checklist</h2><p>Auto-generated from live save flags — progress persists locally in your browser.</p></div>
      <button class="btn" id="reset-checks">Reset Checklist</button>
    </div>
    <div class="card">
      <div class="progress-wrap">
        <div class="progress-bar"><div class="progress-fill" id="check-progress-fill"></div></div>
        <span class="badge b-gold" id="check-progress-lbl">0 / 0</span>
      </div>
      <div id="checklist-body"></div>
    </div>
  </section>

  <section id="sec-season">
    <div class="sec-head">
      <div><h2>Standings, Form &amp; Schedule</h2><p>League table snapshot, recent results with xG, and upcoming fixtures.</p></div>
    </div>
    <div class="grid-2" id="season-grid"></div>
  </section>

  <section id="sec-tactics">
    <div class="sec-head">
      <div><h2>Tactics &amp; Starting XI</h2><p>Current formation, positional fit, fatigue alerts, and tactical instructions.</p></div>
    </div>
    <div class="pitch-layout">
      <div class="card">
        <h3 id="pitch-title">Starting XI</h3>
        <div class="pitch" id="pitch">
          <div class="pitch-line-mid"></div>
          <div class="pitch-circle"></div>
          <div class="pitch-box-top"></div>
          <div class="pitch-box-bot"></div>
        </div>
      </div>
      <div class="card" id="tactics-side"></div>
    </div>
  </section>

  <section id="sec-squad">
    <div class="sec-head">
      <div><h2>First-Team Squad</h2><p>Filter by contract status, upside, or transfer status. Click column headers to sort.</p></div>
    </div>
    <div class="filter-bar" id="squad-filters">
      <button class="btn active" data-filter="all">All</button>
      <button class="btn" data-filter="expiring">Expiring</button>
      <button class="btn" data-filter="highpot">High POT Gap (&ge;5)</button>
      <button class="btn" data-filter="sell">Unhappy / Listed</button>
      <button class="btn" data-filter="youth">U21 (&le;21)</button>
      <input class="search-input" id="squad-search" type="search" placeholder="Search player or role..." />
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th class="sortable" data-sort="name">Player</th>
            <th class="sortable" data-sort="role">Role</th>
            <th class="sortable" data-sort="age">Age</th>
            <th class="sortable" data-sort="rating">OVR</th>
            <th class="sortable" data-sort="potential">POT</th>
            <th class="sortable" data-sort="energy">Energy</th>
            <th class="sortable" data-sort="morale">Morale</th>
            <th class="sortable" data-sort="wageYearly">Wage / yr</th>
            <th class="sortable" data-sort="value">Value</th>
            <th class="sortable" data-sort="contractEnd">Contract</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody id="squad-tbody"></tbody>
      </table>
    </div>
  </section>

  <section id="sec-growth">
    <div class="sec-head">
      <div><h2>Growth, Focuses &amp; Youth Pipeline</h2><p>Individual development flags, biggest potential gaps, and top youth/reserve prospects.</p></div>
    </div>
    <div class="grid-2" id="growth-grid"></div>
  </section>

  <section id="sec-economy">
    <div class="sec-head">
      <div><h2>Economy, Sponsors &amp; Stadium</h2><p>Cash buffer, wage ratio, attendance fill, payables, and sponsor lock checks.</p></div>
    </div>
    <div class="grid-2" id="economy-grid"></div>
  </section>

  <section id="sec-market">
    <div class="sec-head">
      <div><h2>Market, Renewals &amp; Scouted Free Agents</h2><p>Positional depth audit, priority renewals, offload candidates, and scouted free agents.</p></div>
    </div>
    <div class="grid-2" id="market-grid"></div>
  </section>

  <footer>
    <span>Generated by <strong>WLF Manager</strong> (read-only companion for World League Football)</span>
    <span id="footer-meta">Source: __META_SOURCE__ &middot; Saved: __META_SAVED__</span>
  </footer>
</div>

<script>
const DIGEST = __DIGEST_JSON__;
__JS__
</script>
</body>
</html>
"""

JS_TEMPLATE = """
const ROLE_CLASS_MAP = { GK: "r-gk", DEF: "r-def", MID: "r-mid", ATT: "r-att" };
const SOURCE_LABEL_MAP = {
  "indexeddb-live": "Live IndexedDB",
  "cloud": "Cloud .wlf",
  "json": "JSON Save",
  "gzip-json": "Gzip JSON",
};
const TAG_BADGE_MAP = {
  Manager: "b-gold",
  Tactics: "b-amber",
  Growth: "b-purple",
  Economy: "b-red",
  Contract: "b-blue",
  Market: "b-green",
};

function esc(value) {
  return String(value == null ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function fmtMoney(amount) {
  if (amount == null || Number.isNaN(Number(amount))) return "—";
  const value = Number(amount);
  if (Math.abs(value) >= 1_000_000) return (value / 1_000_000).toFixed(2) + "M €";
  if (Math.abs(value) >= 10_000) return Math.round(value / 1_000) + "k €";
  return Math.round(value).toLocaleString("en-US") + " €";
}

function ovrClass(rating, xiAvg) {
  if (rating == null) return "";
  if (rating >= Math.max(78, xiAvg + 5)) return "elite";
  if (rating >= xiAvg) return "hi";
  if (rating >= xiAvg - 5) return "mid";
  return "";
}

function roleClass(roleGroup) {
  return ROLE_CLASS_MAP[roleGroup] || "r-mid";
}

function badge(text, cls) {
  return `<span class="badge ${cls}">${esc(text)}</span>`;
}

const club = DIGEST.club || {};
const finances = DIGEST.finances || {};
const tactics = DIGEST.tactics || {};
const manager = DIGEST.manager || {};
const growth = DIGEST.growthAndDev || {};
const market = DIGEST.marketAudit || {};
const standings = DIGEST.leagueStandings || {};
const xiAvg = Number(market.xiAvgRating || 65);
const totalRounds = club.leagueTotalRounds || club.totalRounds;

// 1. Hero
document.getElementById("hero-sub").textContent = [
  club.leagueName || club.leagueId || "League",
  club.calendarDate ? `Date: ${club.calendarDate}` : null,
  club.currentRound ? `Round ${club.currentRound}/${totalRounds || "?"}` : null,
  manager.name ? `Manager: ${manager.name}` : null,
].filter(Boolean).join(" · ");

const heroPills = [];
const targetTxt = club.boardTarget || (club.boardExpectedRank ? `Expected #${club.boardExpectedRank}` : null);
if (targetTxt) heroPills.push(`<span class="mission-pill">Target: ${esc(targetTxt)}</span>`);
heroPills.push(badge(
  DIGEST.meta && DIGEST.meta.spoilersIncluded ? "Spoilers ON" : "Spoiler-Free",
  DIGEST.meta && DIGEST.meta.spoilersIncluded ? "b-amber" : "b-green"
));
const sourceKind = (DIGEST.meta && DIGEST.meta.sourceKind) || "cloud";
heroPills.push(badge(SOURCE_LABEL_MAP[sourceKind] || sourceKind, "b-blue"));
document.getElementById("hero-pills").innerHTML = heroPills.join("");

// 2. KPI Strip
const allFlagsCount = (tactics.tacticalFlags || []).length + (growth.flags || []).length + (finances.economyFlags || []).length;
const userRow = standings.userRow;
const kpis = [
  {
    label: "League Standing",
    val: userRow ? `#${userRow.rank} (${userRow.PTS} pts)` : "Pre-Season",
    sub: userRow ? `${userRow.W}W-${userRow.D}D-${userRow.L}L · GD ${userRow.GD >= 0 ? "+" + userRow.GD : userRow.GD}` : (targetTxt || "No matches played"),
    cls: userRow && club.boardExpectedRank && userRow.rank <= club.boardExpectedRank ? "good" : "gold",
  },
  {
    label: "Cash Balance",
    val: fmtMoney(finances.cash),
    sub: finances.transferBudget != null ? `Transfer budget: ${fmtMoney(finances.transferBudget)}` : `Bank debt: ${fmtMoney(finances.bankLoan || 0)}`,
    cls: finances.lowCashBuffer ? "alert" : "good",
  },
  {
    label: "Annual Wages",
    val: fmtMoney(finances.wageBillYearly),
    sub: finances.wageToRevenuePct != null ? `${finances.wageToRevenuePct}% of est. revenue` : `${(DIGEST.squadSummary || {}).count || 0} first-team players`,
    cls: finances.highWageRatio ? "warn" : "",
  },
  {
    label: "Squad Strength",
    val: `${xiAvg} XI Avg`,
    sub: `${(DIGEST.squadSummary || {}).count || 0} players · Avg age ${(DIGEST.squadSummary || {}).avgAge || "?"}`,
    cls: "",
  },
  {
    label: "Expiring Contracts",
    val: String((DIGEST.renewalPriorities || []).length),
    sub: `${(DIGEST.squadSummary || {}).unhappyCount || 0} unhappy · ${(DIGEST.squadSummary || {}).injuredCount || 0} injured`,
    cls: (DIGEST.renewalPriorities || []).length >= 5 ? "warn" : "",
  },
  {
    label: "Active Alerts",
    val: String(allFlagsCount),
    sub: `${(tactics.tacticalFlags || []).length} tac · ${(growth.flags || []).length} dev · ${(finances.economyFlags || []).length} econ`,
    cls: allFlagsCount >= 6 ? "alert" : (allFlagsCount > 0 ? "warn" : "good"),
  },
];
document.getElementById("kpi-grid").innerHTML = kpis.map(k => `
  <div class="kpi-card ${k.cls}">
    <span class="kpi-label">${esc(k.label)}</span>
    <span class="kpi-val">${esc(k.val)}</span>
    <span class="kpi-sub">${esc(k.sub)}</span>
  </div>
`).join("");

// 3. Action Checklist (stable content-addressed IDs from Python, localStorage persisted)
const actionItems = DIGEST.actionItems || [];
const storageKey = `wlf_checks_${club.id || "club"}_${club.seasonYear || "s"}`;
let savedChecks = {};
try { savedChecks = JSON.parse(localStorage.getItem(storageKey) || "{}"); } catch (_) {}

function renderChecklist() {
  const body = document.getElementById("checklist-body");
  if (!actionItems.length) {
    body.innerHTML = '<p class="empty-state">No urgent alerts flagged right now — club looks clean!</p>';
    document.getElementById("check-progress-lbl").textContent = "0 / 0";
    document.getElementById("check-progress-fill").style.width = "100%";
    return;
  }
  let doneCount = 0;
  body.innerHTML = actionItems.map(item => {
    const checked = !!savedChecks[item.id];
    if (checked) doneCount++;
    const tagCls = TAG_BADGE_MAP[item.tag] || "b-muted";
    return `
      <label class="check-item ${checked ? "done" : ""}" data-id="${esc(item.id)}">
        <input type="checkbox" ${checked ? "checked" : ""} />
        <div>
          <div class="check-title">${badge(item.tag, tagCls)} ${esc(item.title)}</div>
          <div class="check-desc">${esc(item.desc)}</div>
        </div>
      </label>
    `;
  }).join("");
  const pct = Math.round((doneCount / actionItems.length) * 100);
  document.getElementById("check-progress-fill").style.width = pct + "%";
  document.getElementById("check-progress-lbl").textContent = `${doneCount} / ${actionItems.length}`;
  body.querySelectorAll(".check-item input").forEach(cb => {
    cb.addEventListener("change", (e) => {
      const id = e.target.closest(".check-item").dataset.id;
      savedChecks[id] = e.target.checked;
      try { localStorage.setItem(storageKey, JSON.stringify(savedChecks)); } catch (_) {}
      renderChecklist();
    });
  });
}
renderChecklist();
document.getElementById("reset-checks").addEventListener("click", () => {
  savedChecks = {};
  try { localStorage.removeItem(storageKey); } catch (_) {}
  renderChecklist();
});

// 4. Standings, Recent Results & Upcoming Fixtures
(function renderSeason() {
  const topRows = (standings.tableTop || []).slice();
  if (userRow && !topRows.some(r => r.teamId === userRow.teamId)) topRows.push(userRow);
  const tableHtml = topRows.length ? `
    <div class="table-wrap"><table>
      <thead><tr><th>#</th><th>Club</th><th>P</th><th>W</th><th>D</th><th>L</th><th>GD</th><th>PTS</th></tr></thead>
      <tbody>
        ${topRows.map(r => `
          <tr class="${r.teamId === club.id ? "row-user" : ""}">
            <td>${r.rank}</td>
            <td>${esc(r.team)}</td>
            <td>${r.P}</td><td>${r.W}</td><td>${r.D}</td><td>${r.L}</td>
            <td>${r.GD >= 0 ? "+" + r.GD : r.GD}</td>
            <td><strong>${r.PTS}</strong></td>
          </tr>
        `).join("")}
      </tbody>
    </table></div>
  ` : `<p class="empty-state">No league matches played yet this season.</p>`;

  const recent = DIGEST.recentResults || [];
  const upcoming = DIGEST.upcomingFixtures || [];
  const friendlies = (DIGEST.preseason && DIGEST.preseason.friendlyOffers) || [];
  const resHtml = recent.length ? `
    <div class="table-wrap"><table>
      <thead><tr><th>Date</th><th>H/A</th><th>Opponent</th><th>Score</th><th>xG</th><th>MoM</th></tr></thead>
      <tbody>
        ${recent.slice(0, 8).map(r => {
          const cls = r.result === "W" ? "b-green" : (r.result === "D" ? "b-amber" : "b-red");
          return `<tr>
            <td>${esc(r.date)}</td>
            <td>${r.home ? "H" : "A"}</td>
            <td>${esc(r.opponent)}</td>
            <td>${badge(`${r.result} ${r.score}`, cls)}</td>
            <td>${esc(r.xG || "—")}</td>
            <td>${esc(r.manOfMatch || "—")}</td>
          </tr>`;
        }).join("")}
      </tbody>
    </table></div>
  ` : `<p class="empty-state">No recent results recorded.</p>`;

  const upItems = upcoming.map(u => `<li><strong>${esc(u.date)}</strong> · ${u.home ? "Home" : "Away"} vs <strong>${esc(u.opponent)}</strong></li>`);
  const frItems = friendlies.slice(0, 5).map(f => {
    const info = f.opponentAvgOVR != null ? `avg OVR ${f.opponentAvgOVR}` : (f.opponentRep != null ? `rep ${Math.round(f.opponentRep)}` : "friendly");
    return `<li><strong>${esc(f.date)}</strong> · Friendly (${f.home ? "H" : "A"}) vs <strong>${esc(f.opponent)}</strong> (${esc(info)})</li>`;
  });

  document.getElementById("season-grid").innerHTML = `
    <div class="card"><h3>League Table Snapshot ${badge(club.leagueName || "", "b-muted")}</h3>${tableHtml}</div>
    <div class="card">
      <h3>Recent Results</h3>
      ${resHtml}
      <h3 style="margin-top:16px">Upcoming Fixtures &amp; Pre-Season</h3>
      ${(upItems.length || frItems.length) ? `<ul class="clean">${upItems.join("")}${frItems.join("")}</ul>` : '<p class="empty-state">No upcoming fixtures scheduled.</p>'}
    </div>
  `;
})();

// 5. Tactical Pitch & Side Panel
(function renderTactics() {
  document.getElementById("pitch-title").innerHTML = `Starting XI &mdash; ${esc(tactics.formation || "Lineup")} ${badge(`XI Avg ${xiAvg}`, "b-green")}`;
  const lineup = tactics.lineup || [];
  const pitch = document.getElementById("pitch");
  const defaultCoords = {
    GK: [50, 90],
    LB: [14, 72], LWB: [13, 62], CB: [50, 74], RB: [86, 72], RWB: [87, 62],
    DM: [50, 58], LM: [15, 45], CM: [50, 45], RM: [85, 45],
    CAM: [50, 31], LW: [18, 22], RW: [82, 22], ST: [50, 14],
  };
  const slotCounts = {};
  lineup.forEach(p => { const s = p.slot || "CM"; slotCounts[s] = (slotCounts[s] || 0) + 1; });
  const slotSeen = {};

  lineup.forEach(p => {
    const s = p.slot || "CM";
    const idx = slotSeen[s] || 0;
    slotSeen[s] = idx + 1;
    const total = slotCounts[s] || 1;
    let x, y;
    if (typeof p.slotX === "number" && typeof p.slotY === "number") {
      x = p.slotX <= 1 ? p.slotX * 100 : p.slotX;
      y = p.slotY <= 1 ? p.slotY * 100 : p.slotY;
      x = Math.max(10, Math.min(90, x));
      y = Math.max(10, Math.min(91, y));
    } else {
      const base = defaultCoords[s] || [50, 50];
      y = base[1];
      if (total === 1) {
        x = base[0];
      } else {
        const span = total === 2 ? 30 : 48;
        x = 50 - span / 2 + (span / (total - 1)) * idx;
      }
    }
    const classes = ["p-token"];
    if (!p.isNaturalFit) classes.push("oop");
    else if ((p.rating || 0) >= xiAvg + 5) classes.push("elite");
    if (p.isFatigued) classes.push("tired");
    const el = document.createElement("div");
    el.className = classes.join(" ");
    el.style.left = x + "%";
    el.style.top = y + "%";
    const subParts = [p.slot || p.naturalRole || "?"];
    if (p.energy != null && p.energy < 85) subParts.push(`${p.energy}%`);
    if (!p.isNaturalFit) subParts.push("OOP");
    el.innerHTML = `
      <div class="p-dot">${esc(p.rating != null ? p.rating : "?")}</div>
      <div class="p-name" title="${esc(p.playerName)} (${esc(p.slotInstruction || p.naturalRole || "")})">${esc(p.playerName)}</div>
      <div class="p-sub">${esc(subParts.join(" · "))}</div>
    `;
    pitch.appendChild(el);
  });

  const styleItems = [
    ["Formation", tactics.formation],
    ["Mentality", tactics.mentality],
    ["Tempo / Pressing", [tactics.tempo, tactics.pressing].filter(Boolean).join(" / ")],
    ["Build-Up / Attack", [tactics.buildUp, tactics.attackPlan].filter(Boolean).join(" / ")],
    ["Defensive Line / Aggression", [tactics.line, tactics.aggression].filter(Boolean).join(" / ")],
    ["Captain", tactics.captain],
  ].filter(pair => pair[1]);

  const tacFlags = tactics.tacticalFlags || [];
  const bench = tactics.bench || [];
  document.getElementById("tactics-side").innerHTML = `
    <h3>System &amp; Instructions</h3>
    <ul class="clean">
      ${styleItems.map(([k, v]) => `<li><strong>${esc(k)}:</strong> ${esc(v)}</li>`).join("") || "<li>No tactical instructions recorded.</li>"}
    </ul>
    <h3 style="margin-top:16px">Tactical Flags ${badge(String(tacFlags.length), tacFlags.length ? "b-amber" : "b-green")}</h3>
    ${tacFlags.length ? `<ul class="clean">${tacFlags.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state">All starters are natural fits with healthy energy.</p>'}
    <h3 style="margin-top:16px">Bench (${bench.length})</h3>
    <p style="font-size:12.5px;color:var(--text-muted)">${esc(bench.join(", ") || "None listed")}</p>
  `;
})();

// 6. Sortable & Filterable Squad Table
const expiringSet = new Set((DIGEST.expiringContracts || []).map(p => p.id || p.name));
let currentFilter = "all";
let currentSearch = "";
let sortKey = "rating";
let sortDir = -1;

function renderSquad() {
  const rows = (DIGEST.squad || []).filter(p => {
    const isExp = expiringSet.has(p.id || p.name);
    const gap = (p.potential || 0) - (p.rating || 0);
    if (currentFilter === "expiring" && !isExp) return false;
    if (currentFilter === "highpot" && gap < 5) return false;
    if (currentFilter === "sell" && !p.isUnhappyOrListed) return false;
    if (currentFilter === "youth" && (p.age == null || p.age > 21)) return false;
    if (currentSearch) {
      const hay = `${p.name} ${p.role} ${(p.altRoles || []).join(" ")}`.toLowerCase();
      if (!hay.includes(currentSearch)) return false;
    }
    return true;
  });

  rows.sort((a, b) => {
    const va = a[sortKey];
    const vb = b[sortKey];
    if (typeof va === "number" || typeof vb === "number") {
      return ((Number(va) || 0) - (Number(vb) || 0)) * sortDir;
    }
    return String(va || "").localeCompare(String(vb || "")) * sortDir;
  });

  const tbody = document.getElementById("squad-tbody");
  tbody.innerHTML = rows.map(p => {
    const tags = [];
    if (expiringSet.has(p.id || p.name)) tags.push(badge("Expiring", "b-amber"));
    if (p.unsettled || p.transferRequest) tags.push(badge("Unhappy", "b-red"));
    if (p.isTransferListed) tags.push(badge("Listed", "b-red"));
    if (p.injuredWeeks > 0) tags.push(badge(`Inj ${p.injuredWeeks}w`, "b-red"));
    if (p.individualGoal) tags.push(badge(`Focus: ${p.individualGoal.group || "active"}`, "b-purple"));
    const rowCls = p.isUnhappyOrListed ? "row-sell" : ((p.potential || 0) - (p.rating || 0) >= 8 ? "row-gold" : "");
    const energyTxt = p.energy != null ? `${p.energy}%` : "—";
    return `
      <tr class="${rowCls}">
        <td><strong>${esc(p.name)}</strong>${p.foot ? ` <span style="color:var(--text-dim);font-size:11px">(${esc(p.foot)})</span>` : ""}</td>
        <td><span class="role-pill ${roleClass(p.roleGroup)}">${esc(p.role)}</span></td>
        <td>${esc(p.age)}</td>
        <td><span class="ovr-box ${ovrClass(p.rating, xiAvg)}">${esc(p.rating)}</span></td>
        <td>${esc(p.potential)}</td>
        <td>${esc(energyTxt)}</td>
        <td>${esc(p.morale)}</td>
        <td>${fmtMoney(p.wageYearly)}</td>
        <td>${fmtMoney(p.value)}</td>
        <td>${esc(p.contractEnd || "—")}</td>
        <td>${tags.join(" ") || "—"}</td>
      </tr>
    `;
  }).join("") || '<tr><td colspan="11" class="empty-state">No players match the current filter.</td></tr>';
}
renderSquad();

document.querySelectorAll("#squad-filters .btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#squad-filters .btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    currentFilter = btn.dataset.filter;
    renderSquad();
  });
});
document.getElementById("squad-search").addEventListener("input", (e) => {
  currentSearch = e.target.value.trim().toLowerCase();
  renderSquad();
});
document.querySelectorAll("th.sortable").forEach(th => {
  th.addEventListener("click", () => {
    const key = th.dataset.sort;
    if (sortKey === key) sortDir *= -1;
    else { sortKey = key; sortDir = (key === "name" || key === "role" || key === "contractEnd") ? 1 : -1; }
    renderSquad();
  });
});

// 7. Growth & Youth
(function renderGrowth() {
  const devFlags = growth.flags || [];
  const topDev = (growth.players || []).filter(p => (p.potGap || 0) >= 3).slice(0, 10);
  const youth = DIGEST.youth || {};
  const youthRows = []
    .concat((youth.intakeBoys || []).map(y => ({ ...y, src: "Intake" })))
    .concat((youth.academyBoys || []).slice(0, 8).map(y => ({ ...y, src: "Academy" })))
    .concat((youth.topReserveProspects || []).slice(0, 8).map(y => ({ ...y, src: "Reserve" })))
    .concat((youth.topAcademyProspects || []).slice(0, 6).map(y => ({ ...y, src: "U19" })));

  document.getElementById("growth-grid").innerHTML = `
    <div class="card">
      <h3>Development Alerts ${badge(`${growth.activeFocusCount || 0} focuses active`, "b-purple")}</h3>
      ${devFlags.length ? `<ul class="clean" style="margin-bottom:14px">${devFlags.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state">No development flags triggered.</p>'}
      <h3>Top First-Team Growth Upside</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Player</th><th>Age</th><th>OVR/POT</th><th>Gap</th><th>Mins</th><th>Focus</th></tr></thead>
        <tbody>
          ${topDev.map(p => `<tr>
            <td><strong>${esc(p.name)}</strong></td>
            <td>${esc(p.age)}</td>
            <td>${esc(p.rating)} / ${esc(p.potential)}</td>
            <td>${badge("+" + p.potGap, p.isHighUpside ? "b-gold" : "b-green")}</td>
            <td>${esc(p.seasonMinutes)}</td>
            <td>${p.goal ? badge(p.goal.group || "Active", "b-purple") : "—"}</td>
          </tr>`).join("") || '<tr><td colspan="6" class="empty-state">No high-gap players found.</td></tr>'}
        </tbody>
      </table></div>
    </div>
    <div class="card">
      <h3>Youth Intake, Academy &amp; Reserves</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Prospect</th><th>Pool</th><th>Role</th><th>Age</th><th>OVR</th><th>POT</th></tr></thead>
        <tbody>
          ${youthRows.slice(0, 14).map(y => `<tr>
            <td><strong>${esc(y.name)}</strong></td>
            <td>${badge(y.src, y.src === "Intake" ? "b-gold" : (y.src === "Academy" ? "b-purple" : "b-blue"))}</td>
            <td><span class="role-pill ${roleClass(y.roleGroup)}">${esc(y.role)}</span></td>
            <td>${esc(y.age != null ? y.age : "—")}</td>
            <td>${esc(y.rating != null ? y.rating : "—")}</td>
            <td>${esc(y.potential != null ? y.potential : "Masked")}</td>
          </tr>`).join("") || '<tr><td colspan="6" class="empty-state">No youth or reserve prospects listed.</td></tr>'}
        </tbody>
      </table></div>
    </div>
  `;
})();

// 8. Economy & Stadium
(function renderEconomy() {
  const att = finances.lastSeasonAttendance || {};
  const econFlags = finances.economyFlags || [];
  const sponsorName = finances.activeSponsor ? (finances.activeSponsor.name || finances.activeSponsor.sponsor || JSON.stringify(finances.activeSponsor)) : "None";
  const attSeasonTxt = att.season ? ` (${att.season})` : "";
  document.getElementById("economy-grid").innerHTML = `
    <div class="card">
      <h3>Financial Snapshot</h3>
      <ul class="clean">
        <li><strong>Cash Balance:</strong> ${fmtMoney(finances.cash)}</li>
        <li><strong>Transfer Budget:</strong> ${fmtMoney(finances.transferBudget)}</li>
        <li><strong>Annual Wage Bill:</strong> ${fmtMoney(finances.wageBillYearly)} (${finances.wageToRevenuePct != null ? finances.wageToRevenuePct + "% of est. revenue" : "n/a"})</li>
        <li><strong>Est. Annual Revenue:</strong> ${fmtMoney(finances.estAnnualRevenue)}</li>
        <li><strong>Bank Loan / Payables:</strong> ${fmtMoney(finances.bankLoan || 0)} loan · ${fmtMoney(finances.owedTotal || 0)} instalments owed</li>
        <li><strong>Stadium:</strong> ${esc(finances.stadiumName || "Stadium")} (${(finances.stadiumCapacity || 0).toLocaleString("en-US")} cap · Avg fill${esc(attSeasonTxt)} ${att.avgFillPct != null ? att.avgFillPct + "%" : "n/a"} · Ticket ${esc(finances.ticketPrice != null ? finances.ticketPrice + " €" : "—")})</li>
        <li><strong>Main Sponsor:</strong> ${esc(sponsorName)}</li>
      </ul>
    </div>
    <div class="card">
      <h3>Economy Flags ${badge(String(econFlags.length), econFlags.length ? "b-red" : "b-green")}</h3>
      ${econFlags.length ? `<ul class="clean">${econFlags.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state">Finances, wage ratio, and stadium pricing look healthy.</p>'}
    </div>
  `;
})();

// 9. Market, Positional Depth, Priority Renewals, Sell Candidates & Free Agents
(function renderMarket() {
  const depth = market.roleDepth || [];
  const needs = market.marketNeeds || [];
  const renewals = DIGEST.renewalPriorities || [];
  const sells = market.sellCandidates || [];
  const freeAgents = DIGEST.freeAgentHighlights || [];

  document.getElementById("market-grid").innerHTML = `
    <div class="card">
      <h3>Positional Depth Audit ${badge(`${depth.length} roles`, "b-muted")}</h3>
      ${needs.length ? `<ul class="clean" style="margin-bottom:14px">${needs.map(n => `<li>${esc(n)}</li>`).join("")}</ul>` : '<p class="empty-state">No major positional holes flagged.</p>'}
      <div class="table-wrap"><table>
        <thead><tr><th>Role</th><th>Depth</th><th>Starter</th><th>Best OVR</th><th>2nd OVR</th></tr></thead>
        <tbody>
          ${depth.map(d => `<tr>
            <td><span class="role-pill ${roleClass(d.roleGroup)}">${esc(d.role)}</span></td>
            <td>${badge(String(d.count), d.count < 2 ? "b-amber" : "b-muted")}</td>
            <td><strong>${esc(d.bestName)}</strong></td>
            <td><span class="ovr-box ${ovrClass(d.best, xiAvg)}">${esc(d.best != null ? d.best : "—")}</span></td>
            <td>${esc(d.second != null ? d.second : "—")}</td>
          </tr>`).join("") || '<tr><td colspan="5" class="empty-state">No squad depth data.</td></tr>'}
        </tbody>
      </table></div>
    </div>

    <div class="card">
      <h3>Priority Contract Renewals ${badge(String(renewals.length), renewals.length ? "b-amber" : "b-green")}</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR/POT</th><th>Wage/yr</th><th>Ends</th></tr></thead>
        <tbody>
          ${renewals.slice(0, 10).map(r => `<tr>
            <td><strong>${esc(r.name)}</strong></td>
            <td><span class="role-pill ${roleClass(r.roleGroup)}">${esc(r.role)}</span></td>
            <td>${esc(r.age)}</td>
            <td>${esc(r.rating)} / ${esc(r.potential)}</td>
            <td>${fmtMoney(r.wageYearly)}</td>
            <td>${esc(r.contractEnd || "—")}</td>
          </tr>`).join("") || '<tr><td colspan="6" class="empty-state">No contracts expiring within 12 months.</td></tr>'}
        </tbody>
      </table></div>
    </div>

    <div class="card">
      <h3>Sell / Offload Candidates ${badge(String(sells.length), sells.length ? "b-red" : "b-green")}</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR</th><th>Wage/yr</th><th>Reason</th></tr></thead>
        <tbody>
          ${sells.slice(0, 10).map(s => `<tr class="row-sell">
            <td><strong>${esc(s.name)}</strong></td>
            <td><span class="role-pill ${roleClass(s.roleGroup)}">${esc(s.role)}</span></td>
            <td>${esc(s.age)}</td>
            <td>${esc(s.rating)}</td>
            <td>${fmtMoney(s.wageYearly)}</td>
            <td>${esc(s.reason)}</td>
          </tr>`).join("") || '<tr><td colspan="6" class="empty-state">No surplus or unhappy players flagged.</td></tr>'}
        </tbody>
      </table></div>
    </div>

    <div class="card">
      <h3>Scouted Free Agents ${badge(String(freeAgents.length), "b-blue")}</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR</th><th>POT</th><th>Est. Wage</th></tr></thead>
        <tbody>
          ${freeAgents.slice(0, 12).map(f => `<tr>
            <td><strong>${esc(f.name)}</strong></td>
            <td><span class="role-pill ${roleClass(f.roleGroup)}">${esc(f.role)}</span></td>
            <td>${esc(f.age)}</td>
            <td>${esc(f.rating != null ? f.rating : "—")}</td>
            <td>${esc(f.potential != null ? f.potential : "—")}</td>
            <td>${fmtMoney(f.wageYearly)}</td>
          </tr>`).join("") || '<tr><td colspan="6" class="empty-state">No scouted free agents in digest (spoiler-free mode hides unscouted players).</td></tr>'}
        </tbody>
      </table></div>
    </div>
  `;
})();
"""


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _club_initials(name: str) -> str:
    words = [w for w in (name or "WLF").replace("-", " ").split() if w]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (name or "WLF")[:3].upper()


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")


def render_html(digest: dict[str, Any]) -> str:
    """Build a complete single-file HTML dashboard string from an extracted WLF digest."""
    club = digest.get("club") or {}
    meta = digest.get("meta") or {}
    club_name = club.get("name") or "World League Football Club"
    season_year = club.get("seasonYear")
    season_label = f"Season {season_year}" if season_year else ""
    title = f"{club_name} — {season_label} WLF Command Center".replace("  ", " ").strip()

    replacements = {
        "__TITLE__": _esc(title),
        "__CSS__": CSS_TEMPLATE,
        "__INITIALS__": _esc(_club_initials(club_name)),
        "__CLUB_NAME__": _esc(club_name),
        "__META_SOURCE__": _esc(meta.get("sourceKind") or "unknown"),
        "__META_SAVED__": _esc(meta.get("savedAt") or "n/a"),
        "__DIGEST_JSON__": _safe_json_for_script(digest),
        "__JS__": JS_TEMPLATE,
    }
    output = HTML_TEMPLATE
    for token, value in replacements.items():
        output = output.replace(token, value)
    return output


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Render an HTML Command Center from a WLF JSON digest.")
    parser.add_argument("digest", help="Path to JSON digest produced by extract_wlf.py.")
    parser.add_argument("--out", required=True, help="Output HTML file path.")
    args = parser.parse_args(argv)

    digest_data = json.loads(Path(args.digest).expanduser().read_text(encoding="utf-8"))
    out_path = Path(args.out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_text = render_html(digest_data)
    out_path.write_text(html_text, encoding="utf-8")
    print(f"Wrote HTML dashboard ({len(html_text):,} bytes) to {out_path}")


if __name__ == "__main__":
    main()
