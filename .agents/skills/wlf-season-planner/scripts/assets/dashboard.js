(function (globalScope) {
  "use strict";

  const ROLE_CLASS_MAP = { GK: "r-gk", DEF: "r-def", MID: "r-mid", ATT: "r-att" };
  const SOURCE_LABEL_MAP = {
    "indexeddb-live": "Live IndexedDB",
    "cloud": "Cloud .wlf",
    "json": "JSON save",
    "gzip-json": "Gzip JSON",
    "browser-file": "Browser file",
    "digest-json": "Digest JSON",
  };
  const TAG_CAT_MAP = {
    Manager: "cat-manager",
    Tactics: "cat-tactics",
    Growth: "cat-growth",
    Economy: "cat-economy",
    Club: "cat-club",
    Contract: "cat-contract",
    Market: "cat-market",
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
    return "";
  }

  function roleClass(roleGroup) {
    return ROLE_CLASS_MAP[roleGroup] || "r-mid";
  }

  function badge(text, cls, title) {
    const titleAttr = title ? ` title="${esc(title)}"` : "";
    return `<span class="badge ${cls}"${titleAttr}>${esc(text)}</span>`;
  }

  function readUrlState() {
    try {
      const params = new URLSearchParams(window.location.search);
      return {
        filter: params.get("filter") || "all",
        q: params.get("q") || "",
        sort: params.get("sort") || "rating",
        dir: params.get("dir") === "asc" ? 1 : -1,
      };
    } catch (_) {
      return { filter: "all", q: "", sort: "rating", dir: -1 };
    }
  }

  function writeUrlState(state) {
    try {
      const url = new URL(window.location.href);
      if (state.filter && state.filter !== "all") url.searchParams.set("filter", state.filter);
      else url.searchParams.delete("filter");
      if (state.q) url.searchParams.set("q", state.q);
      else url.searchParams.delete("q");
      if (state.sort && state.sort !== "rating") url.searchParams.set("sort", state.sort);
      else url.searchParams.delete("sort");
      if (state.dir === 1) url.searchParams.set("dir", "asc");
      else url.searchParams.delete("dir");
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (_) {}
  }

  function buildShellHtml(clubName, initials, metaSource, metaSaved, footerNote) {
    const sourceText = SOURCE_LABEL_MAP[metaSource] || metaSource;
    return `
<div class="container">
  <header class="scoreboard">
    <div class="sb-rank" data-el="sb-rank"></div>
    <div class="sb-club">
      <div class="sb-club-top">
        <div class="sb-crest" aria-hidden="true">${esc(initials)}</div>
        <h1 data-el="hero-title">${esc(clubName)}</h1>
      </div>
      <div class="sb-meta" data-el="hero-sub"></div>
    </div>
    <div class="sb-xi" data-el="sb-xi"></div>
  </header>

  <div class="ledger-strip" data-el="kpi-grid"></div>

  <nav class="section-nav" data-el="section-nav" aria-label="Dashboard sections">
    <a href="#sec-tactics" class="active">Tactics &amp; Dispatch</a>
    <a href="#sec-season">Standings &amp; Form</a>
    <a href="#sec-squad">Squad Ledger</a>
    <a href="#sec-growth">Growth &amp; Youth</a>
    <a href="#sec-economy">Economy &amp; Stadium</a>
    <a href="#sec-market">Market &amp; Renewals</a>
  </nav>

  <section id="sec-tactics" class="spread-opening">
    <div>
      <div class="col-head">
        <h2 data-el="pitch-title">Starting XI</h2>
        <span class="card-meta" data-el="pitch-meta"></span>
      </div>
      <div class="pitch-plate">
        <div class="pitch" data-el="pitch">
          <svg class="pitch-svg" viewBox="0 0 800 510" preserveAspectRatio="none" aria-hidden="true">
            <rect class="pitch-stripe" x="0" y="0" width="800" height="51"/>
            <rect class="pitch-stripe" x="0" y="102" width="800" height="51"/>
            <rect class="pitch-stripe" x="0" y="204" width="800" height="51"/>
            <rect class="pitch-stripe" x="0" y="306" width="800" height="51"/>
            <rect class="pitch-stripe" x="0" y="408" width="800" height="51"/>
            <rect class="pitch-line" x="18" y="18" width="764" height="474"/>
            <line class="pitch-line" x1="18" y1="255" x2="782" y2="255"/>
            <circle class="pitch-line" cx="400" cy="255" r="56"/>
            <circle cx="400" cy="255" r="3" fill="rgba(245, 242, 235, 0.45)"/>
            <rect class="pitch-line" x="210" y="18" width="380" height="86"/>
            <rect class="pitch-line" x="305" y="18" width="190" height="36"/>
            <path class="pitch-line" d="M 332 104 A 68 38 0 0 0 468 104"/>
            <circle cx="400" cy="76" r="2.6" fill="rgba(245, 242, 235, 0.4)"/>
            <rect class="pitch-line" x="210" y="406" width="380" height="86"/>
            <rect class="pitch-line" x="305" y="456" width="190" height="36"/>
            <path class="pitch-line" d="M 332 406 A 68 38 0 0 1 468 406"/>
            <circle cx="400" cy="434" r="2.6" fill="rgba(245, 242, 235, 0.4)"/>
          </svg>
        </div>
        <div class="plate-caption" data-el="pitch-caption"></div>
      </div>
      <div class="tactics-notes" data-el="tactics-side"></div>
    </div>

    <div id="sec-actions">
      <div class="col-head">
        <h2>Action Dispatch</h2>
        <span class="card-meta" data-el="check-progress-lbl">0 of 0 resolved</span>
      </div>
      <div class="dispatch-bar">
        <div class="progress-wrap">
          <div class="progress-bar"><div class="progress-fill" data-el="check-progress-fill"></div></div>
        </div>
        <button class="btn" type="button" data-el="reset-checks" title="Clear saved progress for this club and season">Reset checklist</button>
      </div>
      <div data-el="checklist-body"></div>
    </div>
  </section>

  <section id="sec-season">
    <div class="sec-head">
      <h2>Standings &amp; Form</h2>
    </div>
    <div class="grid-2" data-el="season-grid"></div>
  </section>

  <section id="sec-squad">
    <div class="sec-head">
      <h2>First-Team Squad Ledger</h2>
      <span class="sec-note" data-el="squad-count-note"></span>
    </div>
    <div class="filter-bar" data-el="squad-filters">
      <div class="filter-chips">
        <button class="btn active" type="button" data-filter="all">All</button>
        <button class="btn" type="button" data-filter="expiring">Expiring</button>
        <button class="btn" type="button" data-filter="highpot" title="Players with potential at least 5 points above current OVR">High upside (+5)</button>
        <button class="btn" type="button" data-filter="sell">Unhappy or listed</button>
        <button class="btn" type="button" data-filter="youth">U21</button>
      </div>
      <div class="search-wrap">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <input class="search-input" data-el="squad-search" type="search" placeholder="Search player or role..." aria-label="Search squad by player or role" />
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
      <div data-el="squad-more"></div>
    </div>
  </section>

  <section id="sec-growth">
    <div class="sec-head">
      <h2>Growth &amp; Youth</h2>
    </div>
    <div class="grid-2" data-el="growth-grid"></div>
  </section>

  <section id="sec-economy">
    <div class="sec-head">
      <h2>Economy &amp; Stadium</h2>
    </div>
    <div class="grid-2" data-el="economy-grid"></div>
  </section>

  <section id="sec-market">
    <div class="sec-head">
      <h2>Market &amp; Renewals</h2>
    </div>
    <div class="grid-2" data-el="market-grid"></div>
  </section>

  <footer>
    <span>WLF Manager (read-only companion for World League Football)${footerNote ? " — " + esc(footerNote) : ""}</span>
    <span class="footer-meta" data-el="footer-meta">
      <span>Source: ${esc(sourceText)}</span>
      <span>Saved: ${esc(metaSaved)}</span>
    </span>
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
    const userRow = standings.userRow;

    rootEl.innerHTML = buildShellHtml(
      clubName,
      clubInitials(clubName),
      sourceKind || "unknown",
      meta.savedAt || "n/a",
      opts.footerNote || ""
    );

    const $ = (sel) => rootEl.querySelector(sel);
    const $$ = (sel) => rootEl.querySelectorAll(sel);

    // Section nav active state + scroll spy
    const navLinks = Array.from($$('[data-el="section-nav"] a'));
    function setActiveNav(hash) {
      navLinks.forEach((a) => {
        a.classList.toggle("active", a.getAttribute("href") === hash);
      });
    }
    navLinks.forEach((link) => {
      link.addEventListener("click", () => setActiveNav(link.getAttribute("href")));
    });
    if (window.location.hash && navLinks.some((a) => a.getAttribute("href") === window.location.hash)) {
      setActiveNav(window.location.hash);
    }
    if (typeof IntersectionObserver !== "undefined") {
      const sections = Array.from($$("section[id]"));
      const observer = new IntersectionObserver(
        (entries) => {
          const visible = entries.filter((e) => e.isIntersecting);
          if (visible.length) setActiveNav("#" + visible[0].target.id);
        },
        { rootMargin: "-20% 0px -65% 0px", threshold: 0 }
      );
      sections.forEach((sec) => observer.observe(sec));
    }

    // 1. Scoreboard Header (Dir 3)
    const rankNum = userRow ? `#${userRow.rank}` : "PRE";
    const rankSub = userRow
      ? `${userRow.PTS} PTS / ${userRow.GD >= 0 ? "+" + userRow.GD : userRow.GD} GD`
      : "PRE-SEASON";
    $('[data-el="sb-rank"]').innerHTML = `
      <span class="sb-rank-num">${esc(rankNum)}</span>
      <span class="sb-rank-sub">${esc(rankSub)}</span>
    `;

    const targetTxt = club.boardTarget || (club.boardExpectedRank ? `Expected #${club.boardExpectedRank}` : null);
    const metaSpans = [
      `<span><strong>${esc(club.leagueName || club.leagueId || "League")}</strong></span>`,
      club.calendarDate ? `<span>${esc(club.calendarDate)}</span>` : null,
      club.currentRound ? `<span>Round <strong>${esc(club.currentRound)} / ${esc(totalRounds || "?")}</strong></span>` : null,
      manager.name ? `<span>Manager <strong>${esc(manager.name)}</strong></span>` : null,
      targetTxt ? `<span class="sb-target">Target <strong>${esc(targetTxt)}</strong></span>` : null,
      meta.spoilersIncluded ? badge("Spoilers enabled", "b-amber", "Includes unscouted free agents and hidden youth potential") : null,
    ].filter(Boolean);
    $('[data-el="hero-sub"]').innerHTML = metaSpans.join("");

    $('[data-el="sb-xi"]').innerHTML = `
      <span class="sb-xi-num">${esc(xiAvg)}</span>
      <span class="sb-xi-label">XI AVG ${esc(tactics.formation || "LINEUP")}</span>
    `;

    // 2. Broadsheet Ruled Ledger Strip (5 non-duplicated metrics)
    const tacCount = (tactics.tacticalFlags || []).length;
    const devCount = (growth.flags || []).length;
    const econCount = (finances.economyFlags || []).length;
    const allFlagsCount = tacCount + devCount + econCount;
    const expiringCount = (DIGEST.renewalPriorities || []).length;
    const squadCount = (DIGEST.squadSummary || {}).count || 0;
    const squadAvgAge = (DIGEST.squadSummary || {}).avgAge || "?";

    const ledgerCells = [
      {
        label: "Cash balance",
        val: fmtMoney(finances.cash),
        sub: finances.transferBudget != null
          ? `Transfer budget ${fmtMoney(finances.transferBudget)}`
          : `Bank loan ${fmtMoney(finances.bankLoan || 0)}`,
        cls: finances.lowCashBuffer ? "alert" : "",
      },
      {
        label: "Annual wages",
        val: fmtMoney(finances.wageBillYearly),
        sub: finances.wageToRevenuePct != null
          ? `${finances.wageToRevenuePct}% of est. revenue`
          : `${squadCount} first-team players`,
        cls: finances.highWageRatio ? "warn" : "",
      },
      {
        label: "Squad profile",
        val: `${squadCount} players`,
        sub: userRow
          ? `${userRow.W}W-${userRow.D}D-${userRow.L}L, avg age ${squadAvgAge}`
          : `Average age ${squadAvgAge}`,
        cls: "",
      },
      {
        label: "Expiring contracts",
        val: String(expiringCount),
        sub: `${(DIGEST.squadSummary || {}).unhappyCount || 0} unhappy, ${(DIGEST.squadSummary || {}).injuredCount || 0} injured`,
        cls: expiringCount >= 3 ? "warn" : "",
      },
      {
        label: "Active alerts",
        val: String(allFlagsCount),
        sub: `${tacCount} tactics, ${devCount} growth, ${econCount} economy`,
        cls: allFlagsCount >= 6 ? "alert" : (allFlagsCount > 0 ? "warn" : ""),
      },
    ];
    $('[data-el="kpi-grid"]').innerHTML = ledgerCells.map((k) => `
      <div class="ledger-cell ${k.cls}">
        <span class="ledger-k">${esc(k.label)}</span>
        <span class="ledger-v">${esc(k.val)}</span>
        <span class="ledger-s" title="${esc(k.sub)}">${esc(k.sub)}</span>
      </div>
    `).join("");

    // 3. Tactical Pitch Plate & Side Notes (Opening Spread Left)
    (function renderTactics() {
      $('[data-el="pitch-title"]').textContent = `Starting XI — ${tactics.formation || "Lineup"}`;
      $('[data-el="pitch-meta"]').textContent = `XI Average ${xiAvg}`;
      const lineup = tactics.lineup || [];
      const pitch = $('[data-el="pitch"]');
      const defaultCoords = {
        GK: [50, 88],
        LB: [14, 70], LWB: [13, 62], CB: [50, 70], RB: [86, 70], RWB: [87, 62],
        DM: [50, 57], LM: [15, 45], CM: [50, 52], RM: [85, 45],
        AM: [50, 35], AMC: [50, 35], CAM: [50, 35], LW: [16, 29], RW: [84, 29], ST: [50, 12],
      };
      const slotCounts = {};
      lineup.forEach((p) => { const s = p.slot || "CM"; slotCounts[s] = (slotCounts[s] || 0) + 1; });
      const slotSeen = {};

      lineup.forEach((p) => {
        const s = p.slot || "CM";
        const idx = slotSeen[s] || 0;
        slotSeen[s] = idx + 1;
        const total = slotCounts[s] || 1;
        let x, y;
        if (typeof p.slotX === "number" && typeof p.slotY === "number") {
          x = p.slotX <= 1 ? p.slotX * 100 : p.slotX;
          y = p.slotY <= 1 ? p.slotY * 100 : p.slotY;
          x = Math.max(10, Math.min(90, x));
          y = Math.max(11, Math.min(87, y));
        } else {
          const base = defaultCoords[s] || [50, 50];
          y = base[1];
          if (total === 1) {
            x = base[0];
          } else {
            const span = total === 2 ? 28 : 48;
            x = 50 - span / 2 + (span / (total - 1)) * idx;
          }
        }
        const classes = ["p-token"];
        if (p.isUnavailable) classes.push("out");
        else if (!p.isNaturalFit) classes.push("oop");
        else if ((p.rating || 0) >= xiAvg + 5) classes.push("elite");
        if (p.isFatigued && !p.isUnavailable) classes.push("tired");
        const el = document.createElement("div");
        el.className = classes.join(" ");
        el.style.left = x + "%";
        el.style.top = y + "%";

        const subSpans = [`<span>${esc(p.slot || p.naturalRole || "?")}</span>`];
        if (p.isUnavailable) {
          subSpans.push(`<span title="Unavailable for next match">${p.injuredWeeks > 0 ? "INJ" : "SUSP"}</span>`);
        } else {
          if (p.energy != null && p.energy < 85) subSpans.push(`<span>${esc(p.energy)}%</span>`);
          if (!p.isNaturalFit) subSpans.push(`<span title="Out of natural position (${esc(p.naturalRole || "?")})">OOP</span>`);
        }

        const tooltipParts = [p.playerName];
        if (p.naturalRole) tooltipParts.push(`Natural ${p.naturalRole}`);
        if (p.slotInstruction) tooltipParts.push(p.slotInstruction);
        if (p.injuredWeeks > 0) tooltipParts.push(`Injured ${p.injuredWeeks}w`);
        if (p.suspendedMatches > 0) tooltipParts.push(`Suspended ${p.suspendedMatches}m`);
        if (p.energy != null) tooltipParts.push(`Energy ${p.energy}%`);

        el.title = tooltipParts.join(" — ");
        el.innerHTML = `
          <div class="p-dot">${esc(p.rating != null ? p.rating : "?")}</div>
          <div class="p-name">${esc(p.playerName)}</div>
          <div class="p-sub">${subSpans.join("")}</div>
        `;
        pitch.appendChild(el);
      });

      const sysBits = [tactics.mentality, tactics.tempo ? `${tactics.tempo} tempo` : null, tactics.pressing ? `${tactics.pressing} press` : null].filter(Boolean);
      const capParts = [];
      if (sysBits.length) capParts.push(`<span>System: <strong>${esc(sysBits.join(", "))}</strong></span>`);
      if (tactics.captain) capParts.push(`<span>Captain: <strong>${esc(tactics.captain)}</strong></span>`);
      const bench = tactics.bench || [];
      if (bench.length) capParts.push(`<span>Bench: <strong>${esc(bench.join(", "))}</strong></span>`);
      $('[data-el="pitch-caption"]').innerHTML = capParts.join("");

      const tacFlags = tactics.tacticalFlags || [];
      const extraInstructions = [
        ["Build-up / Attack", [tactics.buildUp, tactics.attackPlan].filter(Boolean).join(" / ")],
        ["Line / Aggression", [tactics.line, tactics.aggression].filter(Boolean).join(" / ")],
      ].filter((pair) => pair[1]);

      const notesHost = $('[data-el="tactics-side"]');
      if (!tacFlags.length && !extraInstructions.length) {
        notesHost.style.display = "none";
      } else {
        notesHost.innerHTML = `
          ${extraInstructions.length ? `<div style="margin-bottom:12px;font-size:12.5px;color:var(--muted)">${extraInstructions.map(([k, v]) => `<span style="margin-right:16px">${esc(k)}: <strong style="color:var(--ink)">${esc(v)}</strong></span>`).join("")}</div>` : ""}
          <div class="tactics-notes-head">
            <span>Tactical Flags</span>
            ${tacFlags.length ? badge(String(tacFlags.length), "b-amber") : '<span class="card-meta">None</span>'}
          </div>
          ${tacFlags.length ? `<ul class="flag-list">${tacFlags.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state" style="padding:4px 0">All starters are natural fits with healthy energy.</p>'}
        `;
      }
    })();

    // 4. Action Dispatch Checklist (Opening Spread Right, capped at 8)
    const actionItems = DIGEST.actionItems || [];
    const storageKey = `wlf_checks_${club.id || "club"}_${club.seasonYear || "s"}`;
    let savedChecks = {};
    let showAllActions = false;
    const CHECKLIST_LIMIT = 8;
    try { savedChecks = JSON.parse(localStorage.getItem(storageKey) || "{}"); } catch (_) {}

    function renderChecklist() {
      const body = $('[data-el="checklist-body"]');
      if (!actionItems.length) {
        body.innerHTML = '<p class="empty-state">No urgent alerts flagged right now.</p>';
        $('[data-el="check-progress-lbl"]').textContent = "0 of 0 resolved";
        $('[data-el="check-progress-fill"]').style.width = "100%";
        return;
      }
      let doneCount = 0;
      actionItems.forEach((item) => { if (savedChecks[item.id]) doneCount++; });
      const visible = showAllActions ? actionItems : actionItems.slice(0, CHECKLIST_LIMIT);
      const hiddenCount = actionItems.length - visible.length;

      const itemsHtml = visible.map((item) => {
        const checked = !!savedChecks[item.id];
        const catCls = TAG_CAT_MAP[item.tag] || "";
        return `
          <label class="check-item ${checked ? "done" : ""}" data-id="${esc(item.id)}">
            <input type="checkbox" ${checked ? "checked" : ""} />
            <div class="check-content">
              <div class="check-title">
                <span class="check-cat ${catCls}">${esc(item.tag)}</span>
                <span class="check-title-text">${esc(item.title)}</span>
              </div>
              <div class="check-desc">${esc(item.desc)}</div>
            </div>
          </label>
        `;
      }).join("");

      const toggleHtml = actionItems.length > CHECKLIST_LIMIT
        ? `<button type="button" class="btn-link" data-el="toggle-actions">${
            showAllActions ? "Show fewer actions" : `Show ${hiddenCount} more action${hiddenCount === 1 ? "" : "s"}`
          }</button>`
        : "";

      body.innerHTML = itemsHtml + toggleHtml;
      const pct = Math.round((doneCount / actionItems.length) * 100);
      $('[data-el="check-progress-fill"]').style.width = pct + "%";
      $('[data-el="check-progress-lbl"]').textContent = `${doneCount} of ${actionItems.length} resolved`;

      body.querySelectorAll(".check-item input").forEach((cb) => {
        cb.addEventListener("change", (e) => {
          const id = e.target.closest(".check-item").dataset.id;
          savedChecks[id] = e.target.checked;
          try { localStorage.setItem(storageKey, JSON.stringify(savedChecks)); } catch (_) {}
          renderChecklist();
        });
      });

      const toggleBtn = body.querySelector('[data-el="toggle-actions"]');
      if (toggleBtn) {
        toggleBtn.addEventListener("click", () => {
          showAllActions = !showAllActions;
          renderChecklist();
        });
      }
    }
    renderChecklist();
    $('[data-el="reset-checks"]').addEventListener("click", () => {
      savedChecks = {};
      try { localStorage.removeItem(storageKey); } catch (_) {}
      renderChecklist();
    });

    // 5. Standings, Recent Results & Upcoming Fixtures
    (function renderSeason() {
      const topRows = (standings.tableTop || []).slice();
      if (userRow && !topRows.some((r) => r.teamId === userRow.teamId)) topRows.push(userRow);
      const tableHtml = topRows.length ? `
        <div class="ledger-box"><table>
          <thead><tr><th>#</th><th>Club</th><th>P</th><th>W</th><th>D</th><th>L</th><th>GD</th><th>PTS</th></tr></thead>
          <tbody>
            ${topRows.map((r) => `
              <tr class="${r.teamId === club.id ? "row-user" : ""}">
                <td>${r.rank}</td>
                <td><strong>${esc(r.team)}</strong></td>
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
        <div class="ledger-box"><table>
          <thead><tr><th>Date</th><th>H/A</th><th>Opponent</th><th>Score</th><th>xG</th><th>MoM</th></tr></thead>
          <tbody>
            ${recent.slice(0, 8).map((r) => {
              const cls = r.result === "W" ? "t-good" : (r.result === "D" ? "t-amber" : "t-red");
              const compTagMap = { cup: "(Cup)", continental: "(Cont.)", playoff: "(Playoff)" };
              const cupLabel = compTagMap[r.competitionType]
                ? ` <span class="t-muted" style="font-size:11px">${compTagMap[r.competitionType]}</span>`
                : "";
              const tipParts = [];
              if (r.shapes && (r.shapes.us || r.shapes.opp)) tipParts.push(`Shapes ${r.shapes.us || "?"} vs ${r.shapes.opp || "?"}`);
              if (r.stats) tipParts.push(`Poss ${r.stats.possession ?? "?"}% · Shots ${r.stats.shots ?? "?"} (${r.stats.shotsOnTarget ?? "?"}) vs ${r.stats.oppShots ?? "?"} (${r.stats.oppShotsOnTarget ?? "?"})`);
              if (r.firstHalf) tipParts.push(`HT ${r.firstHalf.score} (xG ${r.firstHalf.xG})`);
              if (r.userRatings && r.userRatings.best && r.userRatings.worst) {
                tipParts.push(`Best ${r.userRatings.best.name} ${r.userRatings.best.rating} · Worst ${r.userRatings.worst.name} ${r.userRatings.worst.rating}`);
              }
              const rowTip = tipParts.length ? ` title="${esc(tipParts.join(" · "))}"` : "";
              return `<tr${rowTip}>
                <td>${esc(r.date)}</td>
                <td>${r.home ? "H" : "A"}</td>
                <td><strong>${esc(r.opponent)}</strong>${cupLabel}</td>
                <td class="${cls}"><strong>${esc(r.result)} ${esc(r.score)}</strong></td>
                <td>${esc(r.xG || "—")}</td>
                <td>${esc(r.manOfMatch || "—")}</td>
              </tr>`;
            }).join("")}
          </tbody>
        </table></div>
      ` : '<p class="empty-state">No recent results recorded.</p>';

      const compPrefixMap = { cup: "Cup vs ", continental: "Cont. vs ", playoff: "Playoff vs " };
      const upItems = upcoming.map((u) => `
        <li>
          <span class="fixture-date">${esc(u.date)}</span>
          <span class="fixture-ha">${u.home ? "Home" : "Away"}</span>
          <span>${compPrefixMap[u.competitionType] || "vs "}<strong>${esc(u.opponent)}</strong></span>
        </li>
      `);
      const frItems = friendlies.slice(0, 5).map((f) => {
        const info = f.opponentAvgOVR != null
          ? `avg OVR ${f.opponentAvgOVR}`
          : (f.opponentRep != null ? `rep ${Math.round(f.opponentRep)}` : "friendly");
        return `
          <li>
            <span class="fixture-date">${esc(f.date)}</span>
            <span class="fixture-ha">${f.home ? "Home" : "Away"}</span>
            <span>Friendly vs <strong>${esc(f.opponent)}</strong> <span class="t-muted">(${esc(info)})</span></span>
          </li>
        `;
      });

      const preview = DIGEST.nextMatchPreview;
      let dossierHtml = "";
      if (preview) {
        const bits = [];
        if (preview.isDerby) bits.push(badge("Derby", "b-amber"));
        if (preview.behindClosedDoors) bits.push(badge("Closed doors", "b-red"));
        if (preview.weather) {
          bits.push(`<span>Weather: <strong>${esc(preview.weather)}${preview.temp != null ? ` ${esc(preview.temp)}°C` : ""}</strong></span>`);
        }
        if (preview.pitchWear != null) {
          bits.push(`<span>Pitch wear: <strong>${Math.round(preview.pitchWear * 100)}%</strong></span>`);
        }
        if (preview.referee && preview.referee.name) {
          const strictTxt = preview.referee.strictness != null ? ` (${Math.round(preview.referee.strictness * 100)}% strict)` : "";
          bits.push(`<span>Ref: <strong>${esc(preview.referee.name)}</strong>${esc(strictTxt)}</span>`);
        }
        if (preview.daysToFollowing != null && preview.daysToFollowing <= 3) {
          bits.push(badge(`${preview.daysToFollowing}d turnaround`, "b-amber"));
        }
        if (bits.length) {
          dossierHtml = `<div class="match-dossier">${bits.join("")}</div>`;
        }
      }

      const hasFixtures = upItems.length || frItems.length;

      $('[data-el="season-grid"]').innerHTML = `
        <div>
          <div class="col-head sub">
            <h3>League Table</h3>
            <span class="card-meta">${esc(club.leagueName || "")}</span>
          </div>
          ${tableHtml}
        </div>
        <div>
          <div class="col-head sub"><h3>Recent Results</h3></div>
          ${resHtml}
          ${hasFixtures ? `
            <div class="sub-band">Upcoming Fixtures</div>
            ${dossierHtml}
            <ul class="fixture-list">${upItems.join("")}${frItems.join("")}</ul>
          ` : ""}
        </div>
      `;
    })();

    // 6. Sortable & Filterable Squad Ledger (URL-synced, capped at 12)
    const expiringSet = new Set((DIGEST.expiringContracts || []).map((p) => p.id || p.name));
    const urlState = readUrlState();
    const validFilters = new Set(["all", "expiring", "highpot", "sell", "youth"]);
    const validSorts = new Set(["name", "role", "age", "rating", "potential", "energy", "morale", "wageYearly", "value", "contractEnd"]);
    let currentFilter = validFilters.has(urlState.filter) ? urlState.filter : "all";
    let currentSearch = urlState.q || "";
    let sortKey = validSorts.has(urlState.sort) ? urlState.sort : "rating";
    let sortDir = urlState.dir;
    let showAllSquad = false;
    const SQUAD_LIMIT = 12;

    const searchInput = $('[data-el="squad-search"]');
    searchInput.value = currentSearch;
    $$('[data-el="squad-filters"] .btn').forEach((b) => {
      b.classList.toggle("active", b.dataset.filter === currentFilter);
    });

    function updateSortHeaders() {
      $$("th.sortable").forEach((th) => {
        const isSorted = th.dataset.sort === sortKey;
        th.classList.toggle("sorted", isSorted);
        const ind = th.querySelector(".sort-ind");
        if (ind) ind.textContent = isSorted ? (sortDir === -1 ? "▼" : "▲") : "";
      });
    }

    function renderSquad() {
      const searchLower = currentSearch.trim().toLowerCase();
      const allSquad = DIGEST.squad || [];
      const rows = allSquad.filter((p) => {
        const isExp = expiringSet.has(p.id || p.name);
        const gap = (p.potential || 0) - (p.rating || 0);
        if (currentFilter === "expiring" && !isExp) return false;
        if (currentFilter === "highpot" && gap < 5) return false;
        if (currentFilter === "sell" && !p.isUnhappyOrListed) return false;
        if (currentFilter === "youth" && (p.age == null || p.age > 21)) return false;
        if (searchLower) {
          const hay = `${p.name} ${p.role} ${(p.altRoles || []).join(" ")}`.toLowerCase();
          if (!hay.includes(searchLower)) return false;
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
      $('[data-el="squad-count-note"]').textContent = `${rows.length} of ${allSquad.length} players`;

      const shouldCap = !showAllSquad && currentFilter === "all" && !searchLower && rows.length > SQUAD_LIMIT;
      const visibleRows = shouldCap ? rows.slice(0, SQUAD_LIMIT) : rows;

      const tbody = $('[data-el="squad-tbody"]');
      tbody.innerHTML = visibleRows.map((p) => {
        const statusParts = [];
        if (expiringSet.has(p.id || p.name)) statusParts.push(badge("Expiring", "b-amber"));
        if (p.unsettled || p.transferRequest) statusParts.push(badge("Unhappy", "b-red"));
        if (p.isTransferListed) statusParts.push(badge("Listed", "b-red"));
        if (p.injuredWeeks > 0) statusParts.push(badge(`Inj ${p.injuredWeeks}w`, "b-red"));
        if (p.suspendedMatches > 0) statusParts.push(badge(`Susp ${p.suspendedMatches}m`, "b-red"));
        if (!p.isLoan && p.releaseClauseFee && p.value && p.releaseClauseFee <= p.value * 1.25) {
          statusParts.push(badge("Clause", "b-amber", `Release clause ${fmtMoney(p.releaseClauseFee)}`));
        }
        if (p.isLoan) statusParts.push(`<span class="t-muted" style="font-size:12px">Loan</span>`);
        if (p.settled != null && p.settled < 80) {
          statusParts.push(`<span class="t-muted" style="font-size:12px">Adapting ${esc(p.settled)}%</span>`);
        }
        if (p.individualGoal) {
          statusParts.push(`<span class="t-muted" style="font-size:12px">Focus: ${esc(p.individualGoal.group || "active")}</span>`);
        }
        const energyTxt = p.energy != null ? `${p.energy}%` : "—";
        const energyCls = p.energy != null && p.energy < 82 ? "energy-low" : "";
        const wageShown = p.isLoan && p.clubWageYearly != null ? p.clubWageYearly : p.wageYearly;
        const contractShown = p.isLoan && p.loanEnd ? `${p.loanEnd} (loan)` : (p.contractEnd || "—");
        return `
          <tr>
            <td><strong>${esc(p.name)}</strong>${p.foot ? ` <span class="t-dim" style="font-size:11.5px">${esc(p.foot)}</span>` : ""}</td>
            <td><span class="role-txt ${roleClass(p.roleGroup)}">${esc(p.role)}</span></td>
            <td>${esc(p.age)}</td>
            <td><span class="ovr-num ${ovrClass(p.rating, xiAvg)}">${esc(p.rating != null ? p.rating : "—")}</span></td>
            <td>${esc(p.potential != null ? p.potential : "—")}</td>
            <td class="${energyCls}">${esc(energyTxt)}</td>
            <td>${esc(p.morale)}</td>
            <td>${fmtMoney(wageShown)}</td>
            <td>${fmtMoney(p.value)}</td>
            <td>${esc(contractShown)}</td>
            <td>${statusParts.join(" ") || '<span class="t-dim">—</span>'}</td>
          </tr>
        `;
      }).join("") || '<tr><td colspan="11" class="empty-state" style="text-align:center">No players match the current filter.</td></tr>';

      const moreHost = $('[data-el="squad-more"]');
      if (currentFilter === "all" && !searchLower && rows.length > SQUAD_LIMIT) {
        moreHost.innerHTML = `<button type="button" class="btn-link" data-el="toggle-squad">${
          showAllSquad ? "Show fewer players" : `Show all ${rows.length} players`
        }</button>`;
        moreHost.querySelector('[data-el="toggle-squad"]').addEventListener("click", () => {
          showAllSquad = !showAllSquad;
          renderSquad();
        });
      } else {
        moreHost.innerHTML = "";
      }
    }
    renderSquad();

    $$('[data-el="squad-filters"] .btn').forEach((btn) => {
      btn.addEventListener("click", () => {
        $$('[data-el="squad-filters"] .btn').forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        currentFilter = btn.dataset.filter;
        writeUrlState({ filter: currentFilter, q: currentSearch, sort: sortKey, dir: sortDir });
        renderSquad();
      });
    });
    searchInput.addEventListener("input", (e) => {
      currentSearch = e.target.value;
      writeUrlState({ filter: currentFilter, q: currentSearch.trim(), sort: sortKey, dir: sortDir });
      renderSquad();
    });
    $$("th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (sortKey === key) sortDir *= -1;
        else { sortKey = key; sortDir = (key === "name" || key === "role" || key === "contractEnd") ? 1 : -1; }
        writeUrlState({ filter: currentFilter, q: currentSearch.trim(), sort: sortKey, dir: sortDir });
        renderSquad();
      });
    });

    function bindExpandableTable(hostEl, rows, limit, renderRow, emptyText) {
      let expanded = false;
      function draw() {
        if (!rows.length) {
          hostEl.innerHTML = `<p class="empty-state">${esc(emptyText)}</p>`;
          return;
        }
        const visible = expanded ? rows : rows.slice(0, limit);
        const hiddenCount = rows.length - visible.length;
        const tbodyEl = hostEl.querySelector("tbody");
        if (tbodyEl) tbodyEl.innerHTML = visible.map(renderRow).join("");
        const toggleWrap = hostEl.querySelector('[data-el="more-slot"]');
        if (toggleWrap) {
          if (rows.length > limit) {
            toggleWrap.innerHTML = `<button type="button" class="btn-link">${
              expanded ? "Show fewer" : `Show ${hiddenCount} more`
            }</button>`;
            toggleWrap.querySelector("button").addEventListener("click", () => {
              expanded = !expanded;
              draw();
            });
          } else {
            toggleWrap.innerHTML = "";
          }
        }
      }
      draw();
    }

    // 7. Growth & Youth
    (function renderGrowth() {
      const devFlags = growth.flags || [];
      const topDev = (growth.players || []).filter((p) => (p.potGap || 0) >= 3);
      const youth = DIGEST.youth || {};
      const loans = DIGEST.loans || {};
      const loanedOut = loans.loanedOut || [];
      const loanedIn = loans.loanedIn || [];
      const loanRows = []
        .concat(loanedOut.map((l) => ({ ...l, dir: "Out", club: l.toTeam })))
        .concat(loanedIn.map((l) => ({ ...l, dir: "In", club: l.fromTeam || "Parent" })));
      const youthRows = []
        .concat((youth.intakeBoys || []).map((y) => ({ ...y, src: "Intake" })))
        .concat((youth.academyBoys || []).map((y) => ({ ...y, src: "Academy" })))
        .concat((youth.topReserveProspects || []).map((y) => ({ ...y, src: "Reserve" })))
        .concat((youth.topAcademyProspects || []).map((y) => ({ ...y, src: "U19" })));

      const grid = $('[data-el="growth-grid"]');
      grid.innerHTML = `
        <div>
          <div class="col-head sub">
            <h3>Development Alerts &amp; Upside</h3>
            <span class="card-meta">${growth.activeFocusCount || 0} active focus${(growth.activeFocusCount || 0) === 1 ? "" : "es"}</span>
          </div>
          <div class="ledger-box">
            ${devFlags.length ? `<div class="flag-inline"><ul class="flag-list">${devFlags.map((f) => `<li>${esc(f)}</li>`).join("")}</ul></div>` : ""}
            <div data-el="dev-table-host">
              ${topDev.length ? `
                <div class="table-scroll"><table>
                  <thead><tr><th>Player</th><th>Age</th><th>OVR / POT</th><th>Gap</th><th>Mins</th><th>Focus</th></tr></thead>
                  <tbody></tbody>
                </table></div>
                <div data-el="more-slot"></div>
              ` : '<p class="empty-state">No high-gap players found.</p>'}
            </div>
          </div>
        </div>
        <div>
          <div class="col-head sub"><h3>Youth Intake &amp; Reserves</h3></div>
          <div class="ledger-box" data-el="youth-table-host">
            ${youthRows.length ? `
              <div class="table-scroll"><table>
                <thead><tr><th>Prospect</th><th>Pool</th><th>Role</th><th>Age</th><th>OVR</th><th>POT</th></tr></thead>
                <tbody></tbody>
              </table></div>
              <div data-el="more-slot"></div>
            ` : '<p class="empty-state">No youth or reserve prospects listed.</p>'}
          </div>
        </div>
        ${loanRows.length ? `
          <div style="grid-column: 1 / -1">
            <div class="col-head sub">
              <h3>Loan Army</h3>
              <span class="card-meta">${loanedOut.length} out, ${loanedIn.length} in</span>
            </div>
            <div class="ledger-box" data-el="loans-table-host">
              ${(loans.flags || []).length ? `<div class="flag-inline"><ul class="flag-list">${(loans.flags || []).map((f) => `<li>${esc(f)}</li>`).join("")}</ul></div>` : ""}
              <div class="table-scroll"><table>
                <thead><tr><th>Player</th><th>Dir</th><th>Club</th><th>Role</th><th>Age</th><th>OVR</th><th>Mins</th><th>Ends</th></tr></thead>
                <tbody></tbody>
              </table></div>
              <div data-el="more-slot"></div>
            </div>
          </div>
        ` : ""}
      `;

      if (topDev.length) {
        bindExpandableTable(
          grid.querySelector('[data-el="dev-table-host"]'),
          topDev,
          8,
          (p) => `<tr>
            <td><strong>${esc(p.name)}</strong></td>
            <td>${esc(p.age)}</td>
            <td>${esc(p.rating)} / ${esc(p.potential)}</td>
            <td class="${p.isHighUpside ? "t-gold" : "t-good"}"><strong>+${esc(p.potGap)}</strong></td>
            <td>${esc(p.seasonMinutes)}</td>
            <td>${p.goal ? esc(p.goal.group || "Active") : '<span class="t-dim">—</span>'}</td>
          </tr>`,
          "No high-gap players found."
        );
      }

      if (youthRows.length) {
        bindExpandableTable(
          grid.querySelector('[data-el="youth-table-host"]'),
          youthRows,
          8,
          (y) => `<tr>
            <td><strong>${esc(y.name)}</strong></td>
            <td class="t-muted">${esc(y.src)}</td>
            <td><span class="role-txt ${roleClass(y.roleGroup)}">${esc(y.role)}</span></td>
            <td>${esc(y.age != null ? y.age : "—")}</td>
            <td>${esc(y.rating != null ? y.rating : "—")}</td>
            <td>${esc(y.potential != null ? y.potential : "Masked")}</td>
          </tr>`,
          "No youth or reserve prospects listed."
        );
      }

      if (loanRows.length) {
        bindExpandableTable(
          grid.querySelector('[data-el="loans-table-host"]'),
          loanRows,
          8,
          (l) => {
            const recallBadge = l.dir === "Out" && l.loanRecall && (l.mins || 0) < 180
              ? " " + badge("Recall?", "b-amber")
              : "";
            const deltaTxt = l.ratingDelta ? ` (${l.ratingDelta > 0 ? "+" : ""}${l.ratingDelta})` : "";
            return `<tr>
              <td><strong>${esc(l.name)}</strong>${recallBadge}</td>
              <td class="t-muted">${esc(l.dir)}</td>
              <td>${esc(l.club || "—")}</td>
              <td><span class="role-txt ${roleClass(l.roleGroup)}">${esc(l.role)}</span></td>
              <td>${esc(l.age != null ? l.age : "—")}</td>
              <td>${esc(l.rating != null ? l.rating : "—")}${esc(deltaTxt)}</td>
              <td>${esc(l.mins || 0)}</td>
              <td>${esc(l.loanEnd || "—")}</td>
            </tr>`;
          },
          "No active loans."
        );
      }
    })();

    // 8. Economy & Stadium
    (function renderEconomy() {
      const att = finances.lastSeasonAttendance || {};
      const econFlags = finances.economyFlags || [];
      const climate = DIGEST.clubClimate || {};
      const climateFlags = climate.flags || [];
      const allEconFlags = econFlags.concat(climateFlags);
      const sponsorName = finances.activeSponsor
        ? (finances.activeSponsor.name || finances.activeSponsor.sponsor || JSON.stringify(finances.activeSponsor))
        : "None";
      const attSeasonTxt = att.season ? ` (${att.season})` : "";
      const rows = [
        ["Est. annual revenue", fmtMoney(finances.estAnnualRevenue)],
        ["Bank loan", fmtMoney(finances.bankLoan || 0)],
        ["Instalments owed", fmtMoney(finances.owedTotal || 0)],
        ["Stadium", `${finances.stadiumName || "Stadium"} (${(finances.stadiumCapacity || 0).toLocaleString("en-US")} seats)`],
        [`Average fill${attSeasonTxt}`, att.avgFillPct != null ? `${att.avgFillPct}%` : "n/a"],
        ["Ticket price", finances.ticketPrice != null ? `${finances.ticketPrice} €` : "—"],
        ["Main sponsor", sponsorName],
      ];
      if (finances.cashFlow) {
        const cf = finances.cashFlow;
        const netTxt = `${cf.weeklyNet >= 0 ? "+" : ""}${fmtMoney(cf.weeklyNet)} / wk`;
        const runwayTxt = cf.runwayWeeks != null ? ` (~${cf.runwayWeeks}w runway)` : "";
        rows.push(["Weekly cash flow", netTxt + runwayTxt]);
      }
      const projects = finances.projects || {};
      const projParts = [];
      if (projects.facility) {
        projParts.push(`${projects.facility.kind} L${projects.facility.level || "?"} (ready ${projects.facility.ready || "?"})`);
      }
      if (projects.stadium) {
        projParts.push(`${projects.stadium.kind} +${(projects.stadium.seats || 0).toLocaleString("en-US")} seats (ready ${projects.stadium.ready || "?"})`);
      }
      if (projParts.length) {
        rows.push(["Active works", projParts.join("; ")]);
      }
      if (climate.supporters && climate.supporters.anger != null) {
        rows.push(["Supporter anger", `${Math.round(climate.supporters.anger)}%${climate.supporters.form ? ` (form ${climate.supporters.form})` : ""}`]);
      }

      const sellOns = finances.sellOns || {};
      const sellOnRows = []
        .concat((sellOns.incoming || []).map((s) => ({
          name: s.playerName,
          dir: "Windfall",
          club: s.club,
          pct: `${s.sharePct}%`,
          est: fmtMoney(s.estWindfall),
        })))
        .concat((sellOns.outgoing || []).map((s) => ({
          name: s.playerName,
          dir: "Cut owed",
          club: s.holderClub,
          pct: `${s.sharePct}%`,
          est: fmtMoney(s.value),
        })));

      $('[data-el="economy-grid"]').innerHTML = `
        <div>
          <div class="col-head sub"><h3>Stadium &amp; Revenue</h3></div>
          <dl class="kv-list">
            ${rows.map(([k, v]) => `<div class="kv-row"><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}
          </dl>
        </div>
        <div>
          <div class="col-head sub">
            <h3>Economy &amp; Club Flags</h3>
            ${allEconFlags.length ? badge(String(allEconFlags.length), "b-red") : '<span class="card-meta">None</span>'}
          </div>
          <div class="flag-box">
            ${allEconFlags.length
              ? `<ul class="flag-list">${allEconFlags.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>`
              : '<p class="empty-state">Finances, wage ratio, and stadium pricing look healthy.</p>'}
          </div>
        </div>
        ${sellOnRows.length ? `
          <div style="grid-column: 1 / -1">
            <div class="col-head sub">
              <h3>Active Sell-On Clauses</h3>
              <span class="card-meta">${sellOnRows.length} clause${sellOnRows.length === 1 ? "" : "s"}</span>
            </div>
            <div class="ledger-box">
              <div class="table-scroll"><table>
                <thead><tr><th>Player</th><th>Type</th><th>Counterparty</th><th>Share</th><th>Est. / Value</th></tr></thead>
                <tbody>
                  ${sellOnRows.slice(0, 10).map((r) => `<tr>
                    <td><strong>${esc(r.name)}</strong></td>
                    <td class="${r.dir === "Windfall" ? "t-good" : "t-amber"}">${esc(r.dir)}</td>
                    <td>${esc(r.club || "—")}</td>
                    <td>${esc(r.pct)}</td>
                    <td>${esc(r.est)}</td>
                  </tr>`).join("")}
                </tbody>
              </table></div>
            </div>
          </div>
        ` : ""}
      `;
    })();

    // 9. Market, Positional Depth, Priority Renewals, Sell Candidates & Free Agents
    (function renderMarket() {
      const depth = market.roleDepth || [];
      const needs = market.marketNeeds || [];
      const renewals = DIGEST.renewalPriorities || [];
      const sells = market.sellCandidates || [];
      const freeAgents = DIGEST.freeAgentHighlights || [];
      const scouting = DIGEST.scouting || {};
      const shortlist = scouting.shortlistResolved || [];

      const grid = $('[data-el="market-grid"]');
      grid.innerHTML = `
        <div>
          <div class="col-head sub"><h3>Positional Depth Audit</h3></div>
          <div class="ledger-box">
            ${needs.length ? `<div class="flag-inline"><ul class="flag-list">${needs.map((n) => `<li>${esc(n)}</li>`).join("")}</ul></div>` : ""}
            <div class="table-scroll"><table>
              <thead><tr><th>Role</th><th>Depth</th><th>Starter</th><th>Best OVR</th><th>2nd OVR</th></tr></thead>
              <tbody>
                ${depth.map((d) => `<tr>
                  <td><span class="role-txt ${roleClass(d.roleGroup)}">${esc(d.role)}</span></td>
                  <td>${d.count < 2 ? badge(String(d.count), "b-amber", "Thin depth at this position") : esc(d.count)}</td>
                  <td><strong>${esc(d.bestName)}</strong></td>
                  <td><span class="ovr-num ${ovrClass(d.best, xiAvg)}">${esc(d.best != null ? d.best : "—")}</span></td>
                  <td>${esc(d.second != null ? d.second : "—")}</td>
                </tr>`).join("") || '<tr><td colspan="5" class="empty-state">No squad depth data.</td></tr>'}
              </tbody>
            </table></div>
          </div>
        </div>

        <div>
          <div class="col-head sub">
            <h3>Priority Contract Renewals</h3>
            ${renewals.length ? badge(`${renewals.length} expiring`, "b-amber") : '<span class="card-meta">None</span>'}
          </div>
          <div class="ledger-box" data-el="renewals-host">
            ${renewals.length ? `
              <div class="table-scroll"><table>
                <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR / POT</th><th>Wage / yr</th><th>Ends</th></tr></thead>
                <tbody></tbody>
              </table></div>
              <div data-el="more-slot"></div>
            ` : '<p class="empty-state">No contracts expiring within 12 months.</p>'}
          </div>
        </div>

        <div>
          <div class="col-head sub">
            <h3>Sell / Offload Candidates</h3>
            ${sells.length ? badge(`${sells.length} flagged`, "b-red") : '<span class="card-meta">None</span>'}
          </div>
          <div class="ledger-box" data-el="sells-host">
            ${sells.length ? `
              <div class="table-scroll"><table>
                <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR</th><th>Wage / yr</th><th>Reason</th></tr></thead>
                <tbody></tbody>
              </table></div>
              <div data-el="more-slot"></div>
            ` : '<p class="empty-state">No surplus or unhappy players flagged.</p>'}
          </div>
        </div>

        <div>
          <div class="col-head sub">
            <h3>Scouted Free Agents</h3>
            <span class="card-meta">${freeAgents.length} scouted</span>
          </div>
          <div class="ledger-box" data-el="fa-host">
            ${freeAgents.length ? `
              <div class="table-scroll"><table>
                <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR</th><th>POT</th><th>Est. wage</th></tr></thead>
                <tbody></tbody>
              </table></div>
              <div data-el="more-slot"></div>
            ` : '<p class="empty-state">No scouted free agents available. Unscouted players remain hidden.</p>'}
          </div>
        </div>

        ${shortlist.length ? `
          <div style="grid-column: 1 / -1">
            <div class="col-head sub">
              <h3>Shortlist Tracker</h3>
              <span class="card-meta">${shortlist.filter((s) => s.scouted).length} of ${shortlist.length} scouted</span>
            </div>
            <div class="ledger-box" data-el="shortlist-host">
              <div class="table-scroll"><table>
                <thead><tr><th>Player</th><th>Club</th><th>Role</th><th>Age</th><th>OVR</th><th>Value</th><th>Contract</th></tr></thead>
                <tbody></tbody>
              </table></div>
              <div data-el="more-slot"></div>
            </div>
          </div>
        ` : ""}
      `;

      if (renewals.length) {
        bindExpandableTable(
          grid.querySelector('[data-el="renewals-host"]'),
          renewals,
          6,
          (r) => `<tr>
            <td><strong>${esc(r.name)}</strong></td>
            <td><span class="role-txt ${roleClass(r.roleGroup)}">${esc(r.role)}</span></td>
            <td>${esc(r.age)}</td>
            <td>${esc(r.rating)} / ${esc(r.potential)}</td>
            <td>${fmtMoney(r.wageYearly)}</td>
            <td>${esc(r.contractEnd || "—")}</td>
          </tr>`,
          "No contracts expiring within 12 months."
        );
      }

      if (sells.length) {
        bindExpandableTable(
          grid.querySelector('[data-el="sells-host"]'),
          sells,
          6,
          (s) => `<tr>
            <td><strong>${esc(s.name)}</strong></td>
            <td><span class="role-txt ${roleClass(s.roleGroup)}">${esc(s.role)}</span></td>
            <td>${esc(s.age)}</td>
            <td>${esc(s.rating)}</td>
            <td>${fmtMoney(s.wageYearly)}</td>
            <td>${esc(s.reason)}</td>
          </tr>`,
          "No surplus or unhappy players flagged."
        );
      }

      if (freeAgents.length) {
        bindExpandableTable(
          grid.querySelector('[data-el="fa-host"]'),
          freeAgents,
          8,
          (f) => `<tr>
            <td><strong>${esc(f.name)}</strong></td>
            <td><span class="role-txt ${roleClass(f.roleGroup)}">${esc(f.role)}</span></td>
            <td>${esc(f.age)}</td>
            <td>${esc(f.rating != null ? f.rating : "—")}</td>
            <td>${esc(f.potential != null ? f.potential : "—")}</td>
            <td>${fmtMoney(f.wageYearly)}</td>
          </tr>`,
          "No scouted free agents available."
        );
      }

      if (shortlist.length) {
        bindExpandableTable(
          grid.querySelector('[data-el="shortlist-host"]'),
          shortlist,
          8,
          (s) => {
            const expBadge = s.scouted && s.isExpiring ? " " + badge("Bosman", "b-amber") : "";
            const unscoutedTag = !s.scouted ? ' <span class="t-dim" style="font-size:11.5px">(unscouted)</span>' : "";
            return `<tr>
              <td><strong>${esc(s.name)}</strong>${expBadge}${unscoutedTag}</td>
              <td>${esc(s.club || "—")}</td>
              <td><span class="role-txt ${roleClass(s.roleGroup)}">${esc(s.role)}</span></td>
              <td>${esc(s.age != null ? s.age : "—")}</td>
              <td>${esc(s.rating != null ? s.rating : "—")}</td>
              <td>${s.value != null ? fmtMoney(s.value) : "—"}</td>
              <td>${esc(s.contractEnd || "—")}</td>
            </tr>`;
          },
          "No shortlisted targets."
        );
      }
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
