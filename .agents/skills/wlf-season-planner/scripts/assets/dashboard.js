(function (globalScope) {
  "use strict";

  const ROLE_CLASS_MAP = { GK: "r-gk", DEF: "r-def", MID: "r-mid", ATT: "r-att" };
  const SOURCE_LABEL_MAP = {
    "indexeddb-live": "Live IndexedDB",
    "cloud": "Cloud .wlf",
    "json": "JSON Save",
    "gzip-json": "Gzip JSON",
    "browser-file": "Browser File",
    "digest-json": "Digest JSON",
  };
  const TAG_CAT_MAP = {
    Manager: "cat-emerald",
    Tactics: "cat-emerald",
    Growth: "cat-blue",
    Economy: "cat-gold",
    Contract: "cat-gold",
    Market: "cat-gold",
  };

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function clubInitials(name) {
    const raw = String(name || "WLF");
    const words = raw.replace(/-/g, " ").split(/\s+/).filter(Boolean);
    if (words.length >= 2) {
      return (words[0][0] + words[1][0]).toUpperCase();
    }
    return raw.slice(0, 3).toUpperCase();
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

  function buildShellHtml(clubName, initials, metaSource, metaSaved, footerNote) {
    return `
<div class="container">
  <header class="hero">
    <div class="club-id">
      <div class="crest">${esc(initials)}</div>
      <div class="club-meta">
        <div class="club-title-row">
          <span class="club-status-dot" aria-hidden="true"></span>
          <h1 data-el="hero-title">${esc(clubName)}</h1>
        </div>
        <div class="subtitle" data-el="hero-sub"></div>
      </div>
    </div>
    <div class="hero-pills" data-el="hero-pills"></div>
  </header>

  <nav class="section-nav" data-el="section-nav" aria-label="Dashboard sections">
    <a href="#sec-actions" class="active">Action Checklist</a>
    <a href="#sec-season">Standings &amp; Form</a>
    <a href="#sec-tactics">Tactics &amp; XI</a>
    <a href="#sec-squad">Full Squad</a>
    <a href="#sec-growth">Growth &amp; Youth</a>
    <a href="#sec-economy">Economy &amp; Stadium</a>
    <a href="#sec-market">Market &amp; Renewals</a>
  </nav>

  <div class="kpi-grid" data-el="kpi-grid"></div>

  <section id="sec-actions">
    <div class="sec-head">
      <div><h2>Priority Action Checklist</h2><p>Auto-generated from live save flags — progress persists locally in your browser.</p></div>
    </div>
    <div class="card card-flush">
      <div class="checklist-header">
        <div class="progress-wrap">
          <span class="progress-label" data-el="check-progress-lbl">0 of 0 complete</span>
          <div class="progress-bar"><div class="progress-fill" data-el="check-progress-fill"></div></div>
        </div>
        <button class="btn" type="button" data-el="reset-checks">Reset Checklist</button>
      </div>
      <div data-el="checklist-body"></div>
    </div>
  </section>

  <section id="sec-season">
    <div class="sec-head">
      <div><h2>Standings, Form &amp; Schedule</h2><p>League table snapshot, recent results with xG, and upcoming fixtures.</p></div>
    </div>
    <div class="grid-2" data-el="season-grid"></div>
  </section>

  <section id="sec-tactics">
    <div class="sec-head">
      <div><h2>Tactics &amp; Starting XI</h2><p>Current formation, positional fit, fatigue alerts, and tactical instructions.</p></div>
    </div>
    <div class="pitch-layout">
      <div class="card">
        <h3 data-el="pitch-title">Starting XI</h3>
        <div class="pitch" data-el="pitch">
          <svg class="pitch-svg" viewBox="0 0 800 510" preserveAspectRatio="none" aria-hidden="true">
            <rect class="pitch-line" x="18" y="18" width="764" height="474" rx="4"/>
            <line class="pitch-line" x1="18" y1="255" x2="782" y2="255"/>
            <circle class="pitch-line" cx="400" cy="255" r="56"/>
            <circle cx="400" cy="255" r="3" fill="#1c3527"/>
            <rect class="pitch-line" x="210" y="18" width="380" height="86"/>
            <rect class="pitch-line" x="305" y="18" width="190" height="36"/>
            <rect class="pitch-line" x="210" y="406" width="380" height="86"/>
            <rect class="pitch-line" x="305" y="456" width="190" height="36"/>
          </svg>
        </div>
      </div>
      <div class="card" data-el="tactics-side"></div>
    </div>
  </section>

  <section id="sec-squad">
    <div class="sec-head">
      <div><h2>First-Team Squad</h2><p>Filter by contract status, upside, or transfer status. Click column headers to sort.</p></div>
    </div>
    <div class="filter-bar" data-el="squad-filters">
      <div class="filter-chips">
        <button class="btn active" type="button" data-filter="all">All</button>
        <button class="btn" type="button" data-filter="expiring">Expiring</button>
        <button class="btn" type="button" data-filter="highpot">High POT Gap (&ge;5)</button>
        <button class="btn" type="button" data-filter="sell">Unhappy / Listed</button>
        <button class="btn" type="button" data-filter="youth">U21 (&le;21)</button>
      </div>
      <div class="search-wrap">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <input class="search-input" data-el="squad-search" type="search" placeholder="Search player or role..." />
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th class="sortable" data-sort="name">Player <span class="sort-ind"></span></th>
            <th class="sortable" data-sort="role">Role <span class="sort-ind"></span></th>
            <th class="sortable" data-sort="age">Age <span class="sort-ind"></span></th>
            <th class="sortable sorted" data-sort="rating">OVR <span class="sort-ind">▼</span></th>
            <th class="sortable" data-sort="potential">POT <span class="sort-ind"></span></th>
            <th class="sortable" data-sort="energy">Energy <span class="sort-ind"></span></th>
            <th class="sortable" data-sort="morale">Morale <span class="sort-ind"></span></th>
            <th class="sortable" data-sort="wageYearly">Wage / yr <span class="sort-ind"></span></th>
            <th class="sortable" data-sort="value">Value <span class="sort-ind"></span></th>
            <th class="sortable" data-sort="contractEnd">Contract <span class="sort-ind"></span></th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody data-el="squad-tbody"></tbody>
      </table>
    </div>
  </section>

  <section id="sec-growth">
    <div class="sec-head">
      <div><h2>Growth, Focuses &amp; Youth Pipeline</h2><p>Individual development flags, biggest potential gaps, and top youth/reserve prospects.</p></div>
    </div>
    <div class="grid-2" data-el="growth-grid"></div>
  </section>

  <section id="sec-economy">
    <div class="sec-head">
      <div><h2>Economy, Sponsors &amp; Stadium</h2><p>Cash buffer, wage ratio, attendance fill, payables, and sponsor lock checks.</p></div>
    </div>
    <div class="grid-2" data-el="economy-grid"></div>
  </section>

  <section id="sec-market">
    <div class="sec-head">
      <div><h2>Market, Renewals &amp; Scouted Free Agents</h2><p>Positional depth audit, priority renewals, offload candidates, and scouted free agents.</p></div>
    </div>
    <div class="grid-2" data-el="market-grid"></div>
  </section>

  <footer>
    <span>Generated by <strong>WLF Manager</strong> (read-only companion for World League Football)${footerNote ? " &middot; " + esc(footerNote) : ""}</span>
    <span data-el="footer-meta">Source: ${esc(metaSource)} &middot; Saved: ${esc(metaSaved)}</span>
  </footer>
</div>`;
  }

  function renderWlfDashboard(digest, rootEl, options) {
    if (!rootEl) return;
    const DIGEST = digest || {};
    const opts = options || {};
    const club = DIGEST.club || {};
    const meta = DIGEST.meta || {};
    const finances = DIGEST.finances || {};
    const tactics = DIGEST.tactics || {};
    const manager = DIGEST.manager || {};
    const growth = DIGEST.growthAndDev || {};
    const market = DIGEST.marketAudit || {};
    const standings = DIGEST.leagueStandings || {};
    const xiAvg = Number(market.xiAvgRating || 65);
    const totalRounds = club.leagueTotalRounds || club.totalRounds;
    const clubName = club.name || "World League Football Club";
    const sourceKind = meta.sourceKind || "cloud";

    rootEl.innerHTML = buildShellHtml(
      clubName,
      clubInitials(clubName),
      sourceKind || "unknown",
      meta.savedAt || "n/a",
      opts.footerNote || ""
    );

    const $ = (sel) => rootEl.querySelector(sel);
    const $$ = (sel) => rootEl.querySelectorAll(sel);

    // Active section nav link toggle on click
    $$('[data-el="section-nav"] a').forEach((link) => {
      link.addEventListener("click", () => {
        $$('[data-el="section-nav"] a').forEach((a) => a.classList.remove("active"));
        link.classList.add("active");
      });
    });

    // 1. Hero
    $('[data-el="hero-sub"]').textContent = [
      club.leagueName || club.leagueId || "League",
      club.calendarDate ? `Date: ${club.calendarDate}` : null,
      club.currentRound ? `Round ${club.currentRound}/${totalRounds || "?"}` : null,
      manager.name ? `Manager: ${manager.name}` : null,
    ].filter(Boolean).join(" · ");

    const heroPills = [];
    const targetTxt = club.boardTarget || (club.boardExpectedRank ? `Expected #${club.boardExpectedRank}` : null);
    if (targetTxt) heroPills.push(`<span class="mission-pill">Target: <strong>${esc(targetTxt)}</strong></span>`);
    heroPills.push(badge(
      meta.spoilersIncluded ? "Spoilers ON" : "Spoiler-Free",
      meta.spoilersIncluded ? "b-amber" : "b-green"
    ));
    heroPills.push(badge(SOURCE_LABEL_MAP[sourceKind] || sourceKind, "b-blue"));
    $('[data-el="hero-pills"]').innerHTML = heroPills.join("");

    // 2. KPI Strip (3x2 telemetry grid)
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
        cls: finances.highWageRatio ? "warn" : "good",
      },
      {
        label: "Squad Strength",
        val: `${xiAvg} XI Avg`,
        sub: `${(DIGEST.squadSummary || {}).count || 0} players · Avg age ${(DIGEST.squadSummary || {}).avgAge || "?"}`,
        cls: "good",
      },
      {
        label: "Expiring Contracts",
        val: String((DIGEST.renewalPriorities || []).length),
        sub: `${(DIGEST.squadSummary || {}).unhappyCount || 0} unhappy · ${(DIGEST.squadSummary || {}).injuredCount || 0} injured`,
        cls: (DIGEST.renewalPriorities || []).length >= 3 ? "warn" : "good",
      },
      {
        label: "Active Alerts",
        val: String(allFlagsCount),
        sub: `${(tactics.tacticalFlags || []).length} tac · ${(growth.flags || []).length} dev · ${(finances.economyFlags || []).length} econ`,
        cls: allFlagsCount >= 6 ? "alert" : (allFlagsCount > 0 ? "warn" : "good"),
      },
    ];
    $('[data-el="kpi-grid"]').innerHTML = kpis.map(k => `
      <div class="kpi-card ${k.cls}">
        <div>
          <div class="kpi-head">
            <span class="kpi-tri" aria-hidden="true"></span>
            <span class="kpi-label">${esc(k.label)}</span>
          </div>
          <div class="kpi-val">${esc(k.val)}</div>
        </div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </div>
    `).join("");

    // 3. Action Checklist (stable content-addressed IDs, localStorage persisted per club+season)
    const actionItems = DIGEST.actionItems || [];
    const storageKey = `wlf_checks_${club.id || "club"}_${club.seasonYear || "s"}`;
    let savedChecks = {};
    try { savedChecks = JSON.parse(localStorage.getItem(storageKey) || "{}"); } catch (_) {}

    function renderChecklist() {
      const body = $('[data-el="checklist-body"]');
      if (!actionItems.length) {
        body.innerHTML = '<p class="empty-state" style="padding:18px 20px">No urgent alerts flagged right now — club looks clean!</p>';
        $('[data-el="check-progress-lbl"]').textContent = "0 of 0 complete";
        $('[data-el="check-progress-fill"]').style.width = "100%";
        return;
      }
      let doneCount = 0;
      body.innerHTML = actionItems.map(item => {
        const checked = !!savedChecks[item.id];
        if (checked) doneCount++;
        const catCls = TAG_CAT_MAP[item.tag] || "cat-muted";
        return `
          <label class="check-item ${checked ? "done" : ""}" data-id="${esc(item.id)}">
            <input type="checkbox" ${checked ? "checked" : ""} />
            <div class="check-content">
              <div class="check-title">
                <span class="cat-tag ${catCls}">${esc(item.tag)}</span>
                <span class="check-title-text">${esc(item.title)}</span>
              </div>
              <div class="check-desc">${esc(item.desc)}</div>
            </div>
          </label>
        `;
      }).join("");
      const pct = Math.round((doneCount / actionItems.length) * 100);
      $('[data-el="check-progress-fill"]').style.width = pct + "%";
      $('[data-el="check-progress-lbl"]').textContent = `${doneCount} of ${actionItems.length} complete`;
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
    $('[data-el="reset-checks"]').addEventListener("click", () => {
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
      ` : '<p class="empty-state">No league matches played yet this season.</p>';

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
      ` : '<p class="empty-state">No recent results recorded.</p>';

      const upItems = upcoming.map(u => `<li><strong>${esc(u.date)}</strong> · ${u.home ? "Home" : "Away"} vs <strong>${esc(u.opponent)}</strong></li>`);
      const frItems = friendlies.slice(0, 5).map(f => {
        const info = f.opponentAvgOVR != null ? `avg OVR ${f.opponentAvgOVR}` : (f.opponentRep != null ? `rep ${Math.round(f.opponentRep)}` : "friendly");
        return `<li><strong>${esc(f.date)}</strong> · Friendly (${f.home ? "H" : "A"}) vs <strong>${esc(f.opponent)}</strong> (${esc(info)})</li>`;
      });

      $('[data-el="season-grid"]').innerHTML = `
        <div class="card"><h3>League Table Snapshot ${badge(club.leagueName || "", "b-muted")}</h3>${tableHtml}</div>
        <div class="card">
          <h3>Recent Results</h3>
          ${resHtml}
          <div class="inst-divider"></div>
          <h3>Upcoming Fixtures &amp; Pre-Season</h3>
          ${(upItems.length || frItems.length) ? `<ul class="clean">${upItems.join("")}${frItems.join("")}</ul>` : '<p class="empty-state">No upcoming fixtures scheduled.</p>'}
        </div>
      `;
    })();

    // 5. Tactical Pitch & Side Panel
    (function renderTactics() {
      $('[data-el="pitch-title"]').innerHTML = `Starting XI &mdash; ${esc(tactics.formation || "Lineup")} ${badge(`XI Avg ${xiAvg}`, "b-green")}`;
      const lineup = tactics.lineup || [];
      const pitch = $('[data-el="pitch"]');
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
      $('[data-el="tactics-side"]').innerHTML = `
        <h3>System &amp; Instructions</h3>
        <ul class="clean">
          ${styleItems.map(([k, v]) => `<li><strong>${esc(k)}:</strong> ${esc(v)}</li>`).join("") || "<li>No tactical instructions recorded.</li>"}
        </ul>
        <div class="inst-divider"></div>
        <h3>Tactical Flags ${badge(String(tacFlags.length), tacFlags.length ? "b-amber" : "b-green")}</h3>
        ${tacFlags.length ? `<ul class="clean flags-list">${tacFlags.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state">All starters are natural fits with healthy energy.</p>'}
        <div class="inst-divider"></div>
        <h3>Bench (${bench.length})</h3>
        <p style="font-size:12.5px;color:var(--text-muted)">${esc(bench.join(", ") || "None listed")}</p>
      `;
    })();

    // 6. Sortable & Filterable Squad Table
    const expiringSet = new Set((DIGEST.expiringContracts || []).map(p => p.id || p.name));
    let currentFilter = "all";
    let currentSearch = "";
    let sortKey = "rating";
    let sortDir = -1;

    function updateSortHeaders() {
      $$("th.sortable").forEach((th) => {
        const isSorted = th.dataset.sort === sortKey;
        th.classList.toggle("sorted", isSorted);
        const ind = th.querySelector(".sort-ind");
        if (ind) ind.textContent = isSorted ? (sortDir === -1 ? "▼" : "▲") : "";
      });
    }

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

      updateSortHeaders();

      const tbody = $('[data-el="squad-tbody"]');
      tbody.innerHTML = rows.map(p => {
        const tags = [];
        if (expiringSet.has(p.id || p.name)) tags.push(badge("Expiring", "b-amber"));
        if (p.unsettled || p.transferRequest) tags.push(badge("Unhappy", "b-red"));
        if (p.isTransferListed) tags.push(badge("Listed", "b-red"));
        if (p.injuredWeeks > 0) tags.push(badge(`Inj ${p.injuredWeeks}w`, "b-red"));
        if (p.individualGoal) tags.push(badge(`Focus: ${p.individualGoal.group || "active"}`, "b-purple"));
        const rowCls = p.isUnhappyOrListed ? "row-sell" : ((p.potential || 0) - (p.rating || 0) >= 8 ? "row-gold" : "");
        const energyTxt = p.energy != null ? `${p.energy}%` : "—";
        const energyCls = p.energy != null && p.energy < 82 ? "energy-low" : "";
        return `
          <tr class="${rowCls}">
            <td><strong>${esc(p.name)}</strong>${p.foot ? ` <span style="color:var(--text-dim);font-size:11px">(${esc(p.foot)})</span>` : ""}</td>
            <td><span class="role-pill ${roleClass(p.roleGroup)}">${esc(p.role)}</span></td>
            <td>${esc(p.age)}</td>
            <td><span class="ovr-box ${ovrClass(p.rating, xiAvg)}">${esc(p.rating != null ? p.rating : "—")}</span></td>
            <td>${esc(p.potential != null ? p.potential : "—")}</td>
            <td class="${energyCls}">${esc(energyTxt)}</td>
            <td>${esc(p.morale)}</td>
            <td>${fmtMoney(p.wageYearly)}</td>
            <td>${fmtMoney(p.value)}</td>
            <td>${esc(p.contractEnd || "—")}</td>
            <td>${tags.join(" ") || "—"}</td>
          </tr>
        `;
      }).join("") || '<tr><td colspan="11" class="empty-state" style="text-align:center">No players match the current filter.</td></tr>';
    }
    renderSquad();

    $$('[data-el="squad-filters"] .btn').forEach(btn => {
      btn.addEventListener("click", () => {
        $$('[data-el="squad-filters"] .btn').forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentFilter = btn.dataset.filter;
        renderSquad();
      });
    });
    $('[data-el="squad-search"]').addEventListener("input", (e) => {
      currentSearch = e.target.value.trim().toLowerCase();
      renderSquad();
    });
    $$("th.sortable").forEach(th => {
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

      $('[data-el="growth-grid"]').innerHTML = `
        <div class="card">
          <h3>Development Alerts ${badge(`${growth.activeFocusCount || 0} focuses active`, "b-purple")}</h3>
          ${devFlags.length ? `<ul class="clean flags-list" style="margin-bottom:14px">${devFlags.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state">No development flags triggered.</p>'}
          <div class="inst-divider"></div>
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
      $('[data-el="economy-grid"]').innerHTML = `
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
          ${econFlags.length ? `<ul class="clean flags-list">${econFlags.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state">Finances, wage ratio, and stadium pricing look healthy.</p>'}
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

      $('[data-el="market-grid"]').innerHTML = `
        <div class="card">
          <h3>Positional Depth Audit ${badge(`${depth.length} roles`, "b-muted")}</h3>
          ${needs.length ? `<ul class="clean flags-list" style="margin-bottom:14px">${needs.map(n => `<li>${esc(n)}</li>`).join("")}</ul>` : '<p class="empty-state">No major positional holes flagged.</p>'}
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
  }

  if (typeof globalScope !== "undefined") {
    globalScope.renderWlfDashboard = renderWlfDashboard;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      renderWlfDashboard,
      clubInitials,
      fmtMoney,
      esc,
      SOURCE_LABEL_MAP,
    };
  }
})(typeof window !== "undefined" ? window : globalThis);
