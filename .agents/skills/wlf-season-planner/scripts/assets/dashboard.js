(function (globalScope) {
  "use strict";

  const SOURCE_LABEL_MAP = {
    cloud: "cloud/career.wlf",
    "indexeddb-live": "IndexedDB live snapshot",
    "browser-file": "Local save file",
    "digest-json": "Pre-extracted digest.json",
  };

  const CAT_CLASS_MAP = {
    Tactics: "cat-tactics",
    Growth: "cat-growth",
    Economy: "cat-economy",
    Club: "cat-club",
    Contract: "cat-contract",
    Market: "cat-market",
    Manager: "cat-manager",
  };

  const TAG_TO_VIEW = {
    Tactics: "tactics",
    Growth: "dev",
    Contract: "squad",
    Market: "market",
    Economy: "club",
    Club: "club",
    Manager: "club",
  };

  const MARKET_PILL = {
    shortlist: ["Shortlist", "b-green"],
    scouted: ["Scouted", "b-green"],
    transfer_listed: ["Listed", "b-amber"],
    free_agent: ["Free Agent", "b-blue"],
    bosman: ["Bosman", "b-amber"],
    loan: ["Loan", "b-blue"],
    release_clause: ["Clause", "b-slate"],
    open_market: ["Open Lead", "b-blue"],
  };

  const SOURCE_KNOW_LABEL = {
    report: "Scout report",
    mission: "Scout mission",
    met: "Match obs.",
    known: "Known",
  };

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function clubInitials(name) {
    const words = String(name || "WLF").replace(/-/g, " ").split(/\s+/).filter(Boolean);
    if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
    return String(name || "WLF").slice(0, 3).toUpperCase();
  }

  function fmtMoney(n) {
    if (n == null || Number.isNaN(Number(n))) return "—";
    const num = Number(n);
    const sign = num < 0 ? "-" : "";
    const abs = Math.abs(num);
    if (abs >= 1e6) return `${sign}${(abs / 1e6).toFixed(2)}M €`;
    if (abs >= 1e3) return `${sign}${Math.round(abs).toLocaleString("en-US")} €`;
    return `${sign}${Math.round(abs)} €`;
  }

  function fmtPot(pot) {
    if (Array.isArray(pot) && pot.length === 2) return `${pot[0]}–${pot[1]}`;
    if (pot != null && pot !== "") return String(pot);
    return "";
  }

  function badge(text, cls, title) {
    return `<span class="badge ${cls}"${title ? ` title="${esc(title)}"` : ""}>${esc(text)}</span>`;
  }

  function roleClass(group) {
    return { GK: "r-gk", DEF: "r-def", MID: "r-mid", ATT: "r-att" }[group] || "r-mid";
  }

  function ovrClass(val, xiAvg) {
    if (val == null) return "";
    if (val >= xiAvg + 5) return "elite";
    if (val >= xiAvg) return "hi";
    return "";
  }

  function readUrlState() {
    try {
      const p = new URLSearchParams(window.location.search);
      return {
        view: p.get("view") || "pulse",
        filter: p.get("filter") || "all",
        q: p.get("q") || "",
        sort: p.get("sort") || "rating",
        dir: p.get("dir") === "asc" ? 1 : -1,
      };
    } catch (_) {
      return { view: "pulse", filter: "all", q: "", sort: "rating", dir: -1 };
    }
  }

  function writeUrlState(state) {
    try {
      const url = new URL(window.location.href);
      if (state.view && state.view !== "pulse") url.searchParams.set("view", state.view);
      else url.searchParams.delete("view");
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

  function navIcon(key) {
    const icons = {
      pulse: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
      tactics: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="12" y1="4" x2="12" y2="20"/><circle cx="12" cy="12" r="3"/></svg>',
      squad: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
      dev: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>',
      market: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
      club: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 21h18"/><path d="M5 21V7l7-4 7 4v14"/><path d="M9 21v-6h6v6"/></svg>',
    };
    return icons[key] || "";
  }

  function copyToClipboard(text, btnEl) {
    if (!text) return;
    const finish = () => {
      if (!btnEl) return;
      const prev = btnEl.textContent;
      btnEl.textContent = "Copied";
      setTimeout(() => { btnEl.textContent = prev; }, 1400);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(finish).catch(() => {});
    } else {
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { document.execCommand("copy"); finish(); } catch (_) {}
      document.body.removeChild(area);
    }
  }

  let activeKeyHandler = null;

  function buildShellMarkup(club, meta, footerNote) {
    const clubName = club.name || "World League Football Club";
    const initials = clubInitials(clubName);
    const sourceText = SOURCE_LABEL_MAP[meta.sourceKind] || meta.sourceKind || "save";
    const savedShort = (meta.savedAt || "").slice(0, 16).replace("T", " ");

    const navDefs = [
      { key: "pulse", label: "Pulse" },
      { key: "tactics", label: "Tactics" },
      { key: "squad", label: "Squad" },
      { key: "dev", label: "Dev & Loans" },
      { key: "market", label: "Market" },
      { key: "club", label: "Club" },
    ];

    return `
<div class="mobile-nav" data-el="mobile-nav" aria-label="Views">
  ${navDefs.map((n) => `<button type="button" class="btn" data-nav="${n.key}">${esc(n.label)}</button>`).join("")}
</div>
<div class="app-shell" data-el="app-shell">
  <aside class="cmd-rail" aria-label="Workspace navigation">
    <div class="rail-club">
      <div class="rail-crest" aria-hidden="true">${esc(initials)}</div>
      <div class="rail-club-info">
        <div class="rail-club-name" title="${esc(clubName)}">${esc(clubName)}</div>
        <div class="rail-club-sub" data-el="rail-club-sub"></div>
      </div>
    </div>

    <nav class="rail-nav" data-el="rail-nav">
      ${navDefs.map((n) => `
        <button type="button" class="rail-item" data-nav="${n.key}">
          ${navIcon(n.key)}
          <span class="rail-label">${esc(n.label)}</span>
          <span class="rail-count" data-rail-badge="${n.key}" style="display:none"></span>
        </button>
      `).join("")}
    </nav>

    <div class="rail-footer">
      <button type="button" class="rail-queue-btn" data-el="rail-queue-btn" title="Open pinned scout observation targets">
        <span>To Scout Queue</span>
        <span class="badge b-blue" data-el="rail-queue-count">0</span>
      </button>
      <div data-el="rail-vitals"></div>
      <div class="rail-meta">
        <span>${esc(sourceText)}${footerNote ? " · " + esc(footerNote) : ""}</span>
        <span>${savedShort ? "Saved " + esc(savedShort) : ""}</span>
      </div>
    </div>
  </aside>

  <main class="workspace" data-el="workspace">
    <!-- VIEW 1: PULSE -->
    <div class="view-panel" data-view="pulse">
      <div class="view-header">
        <div class="view-header-left">
          <h1 class="view-title">Pulse</h1>
          <span class="view-sub" data-el="pulse-sub"></span>
        </div>
        <div class="view-header-right" data-el="pulse-badges"></div>
      </div>
      <div class="kpi-strip" data-el="kpi-strip"></div>
      <div class="grid-2-weighted">
        <div class="surface" data-el="dispatch-card"></div>
        <div style="display:flex;flex-direction:column;gap:18px" data-el="pulse-right"></div>
      </div>
      <div class="grid-2" data-el="pulse-diagnostics" style="display:none"></div>
    </div>

    <!-- VIEW 2: TACTICS -->
    <div class="view-panel" data-view="tactics">
      <div class="view-header">
        <div class="view-header-left">
          <h1 class="view-title" data-el="tactics-title">Tactics</h1>
          <span class="view-sub" data-el="tactics-sub"></span>
        </div>
      </div>
      <div class="grid-2-weighted">
        <div class="surface">
          <div class="surface-head">
            <h3>Starting XI</h3>
            <span class="surface-meta">Click any starter to inspect</span>
          </div>
          <div class="pitch-wrap">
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
                <circle cx="400" cy="255" r="3" fill="rgba(231,237,245,0.4)"/>
                <rect class="pitch-line" x="210" y="18" width="380" height="86"/>
                <rect class="pitch-line" x="305" y="18" width="190" height="36"/>
                <path class="pitch-line" d="M 332 104 A 68 38 0 0 0 468 104"/>
                <rect class="pitch-line" x="210" y="406" width="380" height="86"/>
                <rect class="pitch-line" x="305" y="456" width="190" height="36"/>
                <path class="pitch-line" d="M 332 406 A 68 38 0 0 1 468 406"/>
              </svg>
            </div>
            <div class="pitch-caption" data-el="pitch-caption"></div>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:16px" data-el="tactics-side"></div>
      </div>
      <div class="grid-2" data-el="tactics-schedule"></div>
    </div>

    <!-- VIEW 3: SQUAD -->
    <div class="view-panel" data-view="squad" id="sec-squad">
      <div class="view-header">
        <div class="view-header-left">
          <h1 class="view-title">Squad</h1>
          <span class="view-sub" data-el="squad-count-note"></span>
        </div>
        <div class="view-header-right">
          <div class="seg-tabs" data-el="squad-subtabs">
            <button type="button" class="seg-tab active" data-squad-tab="roster">First Team</button>
            <button type="button" class="seg-tab" data-squad-tab="renewals">Priority Contract Renewals</button>
            <button type="button" class="seg-tab" data-squad-tab="sells">Sell / Offload Candidates</button>
          </div>
        </div>
      </div>

      <div data-el="squad-roster-pane">
        <div class="filter-bar" style="margin-bottom:12px" data-el="squad-filters">
          <div class="filter-group">
            <button class="btn active" type="button" data-filter="all">All</button>
            <button class="btn" type="button" data-filter="expiring">Expiring</button>
            <button class="btn" type="button" data-filter="highpot">High upside (+5)</button>
            <button class="btn" type="button" data-filter="sell">Unhappy or listed</button>
            <button class="btn" type="button" data-filter="youth">U21</button>
          </div>
          <div class="search-wrap">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input class="search-input" data-el="squad-search" type="search" placeholder="Search player or role..." aria-label="Search squad" />
          </div>
        </div>
        <div class="surface">
          <div class="table-scroll">
            <table>
              <thead>
                <tr>
                  <th class="sortable" data-sort="name">Player <span class="sort-ind"></span></th>
                  <th class="sortable" data-sort="role">Role <span class="sort-ind"></span></th>
                  <th class="sortable" data-sort="age">Age <span class="sort-ind"></span></th>
                  <th class="sortable sorted" data-sort="rating">OVR / POT <span class="sort-ind">▼</span></th>
                  <th class="sortable" data-sort="energy">Energy <span class="sort-ind"></span></th>
                  <th class="sortable" data-sort="contractEnd">Contract &amp; Wage <span class="sort-ind"></span></th>
                  <th></th>
                </tr>
              </thead>
              <tbody data-el="squad-tbody"></tbody>
            </table>
          </div>
          <div data-el="squad-more"></div>
        </div>
      </div>

      <div data-el="squad-renewals-pane" style="display:none"></div>
      <div data-el="squad-sells-pane" style="display:none"></div>
    </div>

    <!-- VIEW 4: DEV & LOANS -->
    <div class="view-panel" data-view="dev">
      <div class="view-header">
        <div class="view-header-left">
          <h1 class="view-title">Development &amp; Loans</h1>
          <span class="view-sub" data-el="dev-sub"></span>
        </div>
      </div>
      <div class="kpi-strip" data-el="dev-kpi"></div>
      <div class="grid-2" data-el="dev-grid"></div>
    </div>

    <!-- VIEW 5: MARKET & SCOUTING -->
    <div class="view-panel" data-view="market" id="sec-scanner">
      <div class="view-header">
        <div class="view-header-left">
          <h1 class="view-title">Market Scanner</h1>
          <span class="view-sub" data-el="scanner-meta"></span>
        </div>
        <div class="view-header-right">
          <button type="button" class="btn" data-el="toggle-depth-table">Positional Depth Audit</button>
          <button type="button" class="btn" data-el="toggle-shortlist-panel">Shortlist Tracker</button>
        </div>
      </div>

      <div class="needs-bar" data-el="market-needs-bar"></div>
      <div data-el="depth-drawer" style="display:none"></div>
      <div data-el="shortlist-drawer" style="display:none"></div>

      <div style="display:flex;flex-direction:column;gap:10px">
        <div class="filter-group" data-el="scanner-channels"></div>
        <div class="filter-bar">
          <div class="filter-group" data-el="scanner-scope">
            <button class="btn active" type="button" data-scope="all">All targets</button>
            <button class="btn" type="button" data-scope="scouted">Scouted</button>
            <button class="btn" type="button" data-scope="open">Needs scouting</button>
            <button class="btn" type="button" data-scope="queue" data-el="scanner-queue-btn">To Scout (0)</button>
            <button class="btn" type="button" data-el="scanner-needs-btn" style="display:none"></button>
          </div>
          <div class="filter-group">
            <select class="filter-select" data-el="scanner-pos" aria-label="Filter by position group">
              <option value="ALL">All positions</option>
              <option value="GK">GK</option>
              <option value="DEF">DEF</option>
              <option value="MID">MID</option>
              <option value="ATT">ATT</option>
            </select>
            <div class="search-wrap">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
              <input class="search-input" data-el="scanner-search" type="search" placeholder="Search player, club, league, role..." aria-label="Search market scanner" />
            </div>
            <button class="btn" type="button" data-el="scanner-copy-queue" style="display:none">Copy queue</button>
          </div>
        </div>
      </div>

      <div class="surface">
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th title="Pin to Scout Observation queue">Pin</th>
                <th class="sortable" data-sort="name">Player <span class="sort-ind"></span></th>
                <th class="sortable" data-sort="club">Club &amp; League <span class="sort-ind"></span></th>
                <th class="sortable" data-sort="role">Role / Age <span class="sort-ind"></span></th>
                <th class="sortable" data-sort="rating">Scout / Profile <span class="sort-ind"></span></th>
                <th class="sortable sorted" data-sort="scanScore">Markets &amp; Next Step <span class="sort-ind">▼</span></th>
                <th></th>
              </tr>
            </thead>
            <tbody data-el="scanner-tbody"></tbody>
          </table>
        </div>
        <div data-el="scanner-more"></div>
      </div>
    </div>

    <!-- VIEW 6: CLUB & BOARDROOM -->
    <div class="view-panel" data-view="club">
      <div class="view-header">
        <div class="view-header-left">
          <h1 class="view-title">Club &amp; Boardroom</h1>
          <span class="view-sub" data-el="club-sub"></span>
        </div>
      </div>
      <div class="grid-2" data-el="club-grid"></div>
    </div>
  </main>

  <aside class="inspector-pane" data-el="inspector-pane" aria-label="Detail inspector">
    <div class="insp-header">
      <span class="insp-header-title" data-el="insp-title">Inspector</span>
      <button type="button" class="insp-close" data-el="insp-close" title="Reset / close inspector">&times;</button>
    </div>
    <div class="insp-body" data-el="insp-body"></div>
  </aside>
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
    const scanner = DIGEST.marketScanner || {};
    const scouting = DIGEST.scouting || {};
    const loans = DIGEST.loans || {};
    const youth = DIGEST.youth || {};
    const climate = DIGEST.clubClimate || {};
    const standings = DIGEST.leagueStandings || {};
    const xiAvg = Number(market.xiAvgRating || 65);

    rootEl.innerHTML = buildShellMarkup(club, meta, opts.footerNote);

    const $ = (sel) => rootEl.querySelector(sel);
    const $$ = (sel) => Array.from(rootEl.querySelectorAll(sel));

    const appShell = $('[data-el="app-shell"]');
    const inspTitle = $('[data-el="insp-title"]');
    const inspBody = $('[data-el="insp-body"]');

    const allSquad = DIGEST.squad || [];
    const squadById = {};
    for (const p of allSquad) {
      if (p.id) squadById[p.id] = p;
      if (p.name) squadById[p.name] = p;
    }
    const allCands = Array.isArray(scanner.candidates) ? scanner.candidates : [];
    const candById = {};
    for (const c of allCands) {
      if (c.id) candById[c.id] = c;
    }
    const expiringSet = new Set((DIGEST.expiringContracts || []).map((p) => p.id || p.name));

    // Persistent localStorage state: Action Checklist + Scout Observation Queue
    const checkKey = `wlf-checks:${club.id || club.name || "club"}:${club.seasonYear || "season"}`;
    let savedChecks = {};
    try { savedChecks = JSON.parse(window.localStorage.getItem(checkKey) || "{}"); } catch (_) {}
    function saveChecks() {
      try { window.localStorage.setItem(checkKey, JSON.stringify(savedChecks)); } catch (_) {}
    }

    const obsKey = `wlf-obs:${club.id || club.name || "club"}:${club.seasonYear || "season"}`;
    let observedMap = {};
    try { observedMap = JSON.parse(window.localStorage.getItem(obsKey) || "{}"); } catch (_) {}
    function saveObserved() {
      try { window.localStorage.setItem(obsKey, JSON.stringify(observedMap)); } catch (_) {}
    }

    let selectedEntity = null; // { kind: 'squad'|'market'|'loan'|'youth'|'match', data }
    const urlState = readUrlState();
    const validViews = new Set(["pulse", "tactics", "squad", "dev", "market", "club"]);
    let activeView = validViews.has(urlState.view) ? urlState.view : "pulse";

    // Squad & Market filter state (referenced by cross-view jumps)
    let squadTab = "roster";
    let currentFilter = ["all", "expiring", "highpot", "sell", "youth"].includes(urlState.filter) ? urlState.filter : "all";
    let currentSearch = urlState.q || "";
    let sortKey = ["name", "role", "age", "rating", "energy", "contractEnd"].includes(urlState.sort) ? urlState.sort : "rating";
    let sortDir = urlState.dir;
    let showAllSquad = false;

    let activeChannel = "all";
    let activeScope = "all";
    let onlyNeeds = false;
    let activeRoleChip = null;
    let activePos = "ALL";
    let scanQuery = "";
    let scSortKey = "scanScore";
    let scSortDir = -1;
    let showAllScan = false;

    function syncUrl() {
      writeUrlState({ view: activeView, filter: currentFilter, q: currentSearch.trim(), sort: sortKey, dir: sortDir });
    }

    function setActiveView(viewKey) {
      activeView = validViews.has(viewKey) ? viewKey : "pulse";
      $$(".view-panel").forEach((el) => el.classList.toggle("active", el.dataset.view === activeView));
      $$("[data-nav]").forEach((btn) => btn.classList.toggle("active", btn.dataset.nav === activeView));
      syncUrl();
    }

    function pinnedCandidates() {
      return allCands.filter((c) => observedMap[c.id]);
    }

    function updateQueueBadges() {
      const n = pinnedCandidates().length;
      const rCnt = $('[data-el="rail-queue-count"]');
      if (rCnt) rCnt.textContent = String(n);
      const qBtn = $('[data-el="scanner-queue-btn"]');
      if (qBtn) qBtn.textContent = `To Scout (${n})`;
      const cBtn = $('[data-el="scanner-copy-queue"]');
      if (cBtn) cBtn.style.display = n > 0 ? "" : "none";
    }

    function openInspectorDrawer() {
      appShell.classList.add("inspector-open");
    }

    function closeInspectorDrawer() {
      appShell.classList.remove("inspector-open");
    }

    function renderInspectorDefault() {
      selectedEntity = null;
      inspTitle.textContent = "Scout Queue & Shortcuts";
      const pinned = pinnedCandidates();
      const mgrSkills = manager.skills || {};
      const mgrCrew = manager.crew || {};
      const mgrCourses = manager.courses || {};

      inspBody.innerHTML = `
        <div>
          <div class="insp-section-title">Scout Observation Queue (${pinned.length})</div>
          ${pinned.length ? `
            <div class="queue-list" data-el="insp-queue-list">
              ${pinned.map((c) => `
                <div class="queue-item" data-inspect-cand="${esc(c.id)}">
                  <div class="queue-item-info">
                    <div class="queue-item-name">${esc(c.name)} <span class="role-txt ${roleClass(c.roleGroup)}">${esc(c.role)}</span></div>
                    <div class="queue-item-sub">${esc(c.club || "Free Agent")} · ${esc(c.actionHint || "")}</div>
                  </div>
                  <button type="button" class="btn" style="height:24px;padding:0 7px" data-unpin="${esc(c.id)}" title="Remove from queue">&times;</button>
                </div>
              `).join("")}
            </div>
            <div style="display:flex;gap:6px;margin-top:8px">
              <button type="button" class="btn btn-primary" style="flex:1" data-el="insp-copy-queue">Copy queue</button>
              <button type="button" class="btn" data-el="insp-clear-queue">Clear</button>
            </div>
          ` : `
            <p class="empty-state" style="padding:10px;background:var(--bg-surface);border:1px solid var(--border);border-radius:6px">
              Pin players in Market Scanner to build your in-game scout observation list. Click any player row anywhere to inspect full details here.
            </p>
          `}
        </div>

        <div>
          <div class="insp-section-title">Manager Snapshot</div>
          <div class="insp-kv">
            <dl class="kv-list">
              <div class="kv-row"><dt>Manager</dt><dd>${esc(manager.name || "—")}</dd></div>
              <div class="kv-row"><dt>Board confidence</dt><dd>${manager.boardConfidence != null ? esc(manager.boardConfidence) + "%" : "—"}</dd></div>
              <div class="kv-row"><dt>Abilities</dt><dd>${(mgrSkills.takenNodes || []).length} taken${mgrSkills.freePoints ? ` (${mgrSkills.freePoints} free)` : ""}</dd></div>
              <div class="kv-row"><dt>Crew seats</dt><dd>${mgrCrew.allocatedSeats || 0} allocated${mgrCrew.freeCrewPoints ? ` (${mgrCrew.freeCrewPoints} free)` : ""}</dd></div>
              <div class="kv-row"><dt>Licence</dt><dd>${esc(mgrCourses.licenceLevel || "None")}</dd></div>
            </dl>
          </div>
        </div>

        <div>
          <div class="insp-section-title">Shortcuts</div>
          <div class="kbd-hint">
            <span><kbd>1</kbd>–<kbd>6</kbd> Switch views</span>
            <span><kbd>/</kbd> Search</span>
            <span><kbd>Esc</kbd> Reset inspector</span>
          </div>
        </div>
      `;

      inspBody.querySelectorAll("[data-inspect-cand]").forEach((el) => {
        el.addEventListener("click", (e) => {
          if (e.target.closest("[data-unpin]")) return;
          const c = candById[el.dataset.inspectCand];
          if (c) inspectMarketCandidate(c);
        });
      });
      inspBody.querySelectorAll("[data-unpin]").forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          delete observedMap[btn.dataset.unpin];
          saveObserved();
          updateQueueBadges();
          drawScanner();
          renderInspectorDefault();
        });
      });
      const copyBtn = inspBody.querySelector('[data-el="insp-copy-queue"]');
      if (copyBtn) {
        copyBtn.addEventListener("click", () => {
          const text = pinnedCandidates()
            .map((c) => `${c.name} (${c.role}, ${c.age != null ? c.age + "yo" : "?"}) — ${c.club || "Free Agent"} [${(c.markets || []).join(", ")}] -> ${c.actionHint}`)
            .join("\n");
          copyToClipboard(text, copyBtn);
        });
      }
      const clearBtn = inspBody.querySelector('[data-el="insp-clear-queue"]');
      if (clearBtn) {
        clearBtn.addEventListener("click", () => {
          observedMap = {};
          saveObserved();
          updateQueueBadges();
          drawScanner();
          renderInspectorDefault();
        });
      }
    }

    function inspectSquadPlayer(p, extraNote) {
      if (!p) return;
      selectedEntity = { kind: "squad", data: p };
      openInspectorDrawer();
      inspTitle.textContent = "Squad Player";

      const cs = p.currentSeason || {};
      const wageShown = p.isLoan && p.clubWageYearly != null ? p.clubWageYearly : p.wageYearly;
      const flags = [];
      if (expiringSet.has(p.id || p.name)) flags.push(badge("Expiring", "b-amber"));
      if (p.unsettled || p.transferRequest) flags.push(badge("Unhappy", "b-red"));
      if (p.isTransferListed) flags.push(badge("Transfer Listed", "b-red"));
      if (p.injuredWeeks > 0) flags.push(badge(`Injured ${p.injuredWeeks}w`, "b-red"));
      if (p.suspendedMatches > 0) flags.push(badge(`Suspended ${p.suspendedMatches}m`, "b-red"));
      if (!p.isLoan && p.releaseClauseFee && p.value && p.releaseClauseFee <= p.value * 1.25) {
        flags.push(badge("Low Clause", "b-amber"));
      }
      if (p.isLoan) flags.push(badge("On Loan", "b-blue"));
      if (extraNote) flags.push(badge(extraNote, "b-amber"));

      const potGap = (p.potential != null && p.rating != null) ? (p.potential - p.rating) : null;
      inspBody.innerHTML = `
        <div>
          <div class="insp-hero-name">${esc(p.name)}</div>
          <div class="insp-hero-sub">
            <span class="role-txt ${roleClass(p.roleGroup)}">${esc(p.role)}</span>
            ${(p.altRoles || []).length ? ` · Alt: ${esc(p.altRoles.join(", "))}` : ""}
            · ${esc(p.age)}yo${p.foot ? ` · ${esc(p.foot)} ft` : ""}${p.weakFoot ? ` (WF ${esc(p.weakFoot)})` : ""}
          </div>
          ${flags.length ? `<div class="mkt-badges" style="margin-top:8px">${flags.join("")}</div>` : ""}
        </div>

        <div class="insp-metrics">
          <div class="insp-metric"><div class="insp-metric-k">OVR / POT</div><div class="insp-metric-v"><span class="ovr-num ${ovrClass(p.rating, xiAvg)}">${esc(p.rating != null ? p.rating : "—")}</span> / ${esc(p.potential != null ? p.potential : "—")}${potGap != null && potGap >= 5 ? ` <span class="t-good" style="font-size:12px">+${potGap}</span>` : ""}</div></div>
          <div class="insp-metric"><div class="insp-metric-k">Energy / Morale</div><div class="insp-metric-v"><span class="${p.energy != null && p.energy < 82 ? "energy-low" : ""}">${p.energy != null ? p.energy + "%" : "—"}</span> / ${esc(p.morale)}</div></div>
        </div>

        <div>
          <div class="insp-section-title">Contract &amp; Status</div>
          <div class="insp-kv">
            <dl class="kv-list">
              <div class="kv-row"><dt>Wage / yr${p.isLoan ? " (club share)" : ""}</dt><dd>${fmtMoney(wageShown)}</dd></div>
              <div class="kv-row"><dt>Market value</dt><dd>${fmtMoney(p.value)}</dd></div>
              <div class="kv-row"><dt>Contract</dt><dd>${esc(p.isLoan && p.loanEnd ? p.loanEnd + " (loan)" : (p.contractEnd || "—"))}</dd></div>
              ${p.releaseClauseFee ? `<div class="kv-row"><dt>Release clause</dt><dd>${fmtMoney(p.releaseClauseFee)}</dd></div>` : ""}
              ${p.rolePromise ? `<div class="kv-row"><dt>Role promise</dt><dd>${esc(p.rolePromise)}</dd></div>` : ""}
              ${p.settled != null ? `<div class="kv-row"><dt>Adaptation</dt><dd>${esc(p.settled)}%</dd></div>` : ""}
              ${p.individualGoal ? `<div class="kv-row"><dt>Individual focus</dt><dd>${esc(p.individualGoal.group || "Active")}</dd></div>` : ""}
            </dl>
          </div>
        </div>

        <div>
          <div class="insp-section-title">Season Output</div>
          <div class="insp-kv">
            <dl class="kv-list">
              <div class="kv-row"><dt>Appearances / Mins</dt><dd>${esc(cs.apps || 0)} apps · ${esc(cs.mins || 0)}m</dd></div>
              <div class="kv-row"><dt>Goals / Assists</dt><dd>${esc(cs.goals || 0)} G · ${esc(cs.assists || 0)} A</dd></div>
              <div class="kv-row"><dt>Recent avg rating</dt><dd>${cs.recentAvg != null ? esc(cs.recentAvg) : "—"}</dd></div>
              <div class="kv-row"><dt>Discipline</dt><dd>${esc(cs.yc || 0)} YC · ${esc(cs.rc || 0)} RC</dd></div>
            </dl>
          </div>
        </div>
      `;
    }

    function inspectMarketCandidate(c) {
      if (!c) return;
      selectedEntity = { kind: "market", data: c };
      openInspectorDrawer();
      inspTitle.textContent = c.scouted ? "Scouted Target" : "Open-Market Lead";

      const isPinned = Boolean(observedMap[c.id]);
      const potTxt = fmtPot(c.potential);
      const srcTxt = c.scoutSource ? (SOURCE_KNOW_LABEL[c.scoutSource] || c.scoutSource) : (meta.spoilersIncluded ? "Spoiler" : "Scouted");
      const mktBadges = (c.markets || []).map((m) => {
        const def = MARKET_PILL[m] || [m, "b-slate"];
        const label = m === "loan" && !c.isLoanListed && c.isLoanOpportunity ? "Loan Lead" : def[0];
        return badge(label, def[1]);
      }).join("");

      const talk = c.agentTalk;
      inspBody.innerHTML = `
        <div>
          <div class="insp-hero-name">${esc(c.name)}</div>
          <div class="insp-hero-sub">
            <span class="role-txt ${roleClass(c.roleGroup)}">${esc(c.role)}</span>
            ${(c.altRoles || []).length ? ` (${esc(c.altRoles.join(", "))})` : ""}
            · ${c.age != null ? esc(c.age) + "yo" : "?"}${c.foot ? ` · ${esc(c.foot)} ft` : ""}
          </div>
          <div class="insp-hero-sub">${esc(c.club || "Free Agent")}${c.league ? ` · ${esc(c.league)}` : ""}${c.country ? ` (${esc(c.country)})` : ""}</div>
          <div class="mkt-badges" style="margin-top:8px">
            ${c.fitsNeed ? badge(`Fits ${(c.matchedNeeds || []).join("/")}`, "b-green") : ""}
            ${mktBadges}
          </div>
        </div>

        <button type="button" class="btn ${isPinned ? "" : "btn-primary"}" data-el="insp-toggle-pin" style="width:100%">
          ${isPinned ? "Pinned in To-Scout Queue (Remove)" : "Pin to Scout Observation Queue"}
        </button>

        ${c.rating != null ? `
          <div class="insp-metrics">
            <div class="insp-metric"><div class="insp-metric-k">OVR / POT (${esc(srcTxt)})</div><div class="insp-metric-v"><span class="ovr-num ${ovrClass(c.rating, xiAvg)}">${esc(c.rating)}</span>${potTxt ? ` / ${esc(potTxt)}` : ""}</div></div>
            <div class="insp-metric"><div class="insp-metric-k">Value / Est. Wage</div><div class="insp-metric-v" style="font-size:13.5px">${c.isFreeAgent ? "Free" : fmtMoney(c.value)}<span class="cell-sub">${fmtMoney(c.wageYearly)}/yr</span></div></div>
          </div>
        ` : `
          <div class="insp-notice">
            <strong>Fog-of-War Masked</strong> — OVR, potential, value, and wage stay hidden until scouted. Ranked strictly on public stats below.
          </div>
        `}

        <div>
          <div class="insp-section-title">Public Market Profile</div>
          <div class="insp-kv">
            <dl class="kv-list">
              <div class="kv-row"><dt>Next step</dt><dd class="${c.scouted ? "t-good" : "t-info"}">${esc(c.actionHint || "—")}</dd></div>
              <div class="kv-row"><dt>Reputation</dt><dd>${c.reputation != null ? esc(c.reputation) : "—"}${c.clubReputation != null ? ` (club ${esc(c.clubReputation)})` : ""}</dd></div>
              <div class="kv-row"><dt>Season stats</dt><dd>${c.avgRating != null ? `Avg ${esc(c.avgRating)} · ` : ""}${esc(c.mins || 0)}m (${esc(c.apps || 0)} apps)</dd></div>
              <div class="kv-row"><dt>Output / Caps</dt><dd>${esc(c.goals || 0)}G ${esc(c.assists || 0)}A${c.caps ? ` · ${esc(c.caps)} caps` : ""}</dd></div>
              <div class="kv-row"><dt>Contract</dt><dd>${c.isFreeAgent ? (c.freeSince ? "Free since " + esc(c.freeSince) : "Free agent") : esc(c.contractEnd || "—")}</dd></div>
              ${c.releaseClauseFee ? `<div class="kv-row"><dt>Release clause</dt><dd>${fmtMoney(c.releaseClauseFee)}</dd></div>` : ""}
              ${(c.watchLists || []).length ? `<div class="kv-row"><dt>Watchlists</dt><dd>${esc(c.watchLists.join(", "))}</dd></div>` : ""}
            </dl>
          </div>
        </div>

        ${talk ? `
          <div>
            <div class="insp-section-title">Agent Talk (${esc(talk.day || "")})</div>
            <div class="insp-kv">
              <dl class="kv-list">
                <div class="kv-row"><dt>Matter</dt><dd>${esc(talk.matter || "—")}${talk.locked ? " (locked)" : ""}</dd></div>
                ${talk.quotes ? `<div class="kv-row"><dt>Quotes</dt><dd style="font-family:var(--mono);font-size:11px">${esc(JSON.stringify(talk.quotes))}</dd></div>` : ""}
              </dl>
            </div>
          </div>
        ` : ""}
      `;

      inspBody.querySelector('[data-el="insp-toggle-pin"]').addEventListener("click", () => {
        if (observedMap[c.id]) delete observedMap[c.id];
        else observedMap[c.id] = true;
        saveObserved();
        updateQueueBadges();
        drawScanner();
        inspectMarketCandidate(c);
      });
    }

    function inspectGeneric(title, name, sub, rows) {
      selectedEntity = { kind: "generic", data: name };
      openInspectorDrawer();
      inspTitle.textContent = title;
      inspBody.innerHTML = `
        <div>
          <div class="insp-hero-name">${esc(name)}</div>
          ${sub ? `<div class="insp-hero-sub">${esc(sub)}</div>` : ""}
        </div>
        <div class="insp-kv">
          <dl class="kv-list">
            ${rows.map(([k, v]) => `<div class="kv-row"><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}
          </dl>
        </div>
      `;
    }

    $('[data-el="insp-close"]').addEventListener("click", () => {
      closeInspectorDrawer();
      renderInspectorDefault();
      $$("tbody tr.selected, .p-token.selected").forEach((el) => el.classList.remove("selected"));
    });

    // ================= RAIL HEADER, VITALS & BADGES =================
    const userRow = standings.userRow || null;
    const totalRounds = club.leagueTotalRounds || club.totalRounds || "?";
    $('[data-el="rail-club-sub"]').textContent = `${club.leagueName || "League"}${userRow ? ` · #${userRow.rank}` : ""} · ${club.calendarDate || ""}`;

    const wagePct = finances.wageToRevenuePct;
    const cf = finances.cashFlow || null;
    $('[data-el="rail-vitals"]').innerHTML = `
      <div class="rail-stat-row"><span class="rail-stat-k">Cash</span><span class="rail-stat-v ${finances.cash < 0 ? "danger" : ""}">${fmtMoney(finances.cash)}</span></div>
      <div class="rail-stat-row"><span class="rail-stat-k">XI Avg OVR</span><span class="rail-stat-v good">${esc(xiAvg)}</span></div>
      ${cf && cf.runwayWeeks != null ? `<div class="rail-stat-row"><span class="rail-stat-k">Runway</span><span class="rail-stat-v ${cf.runwayWeeks < 26 ? "warn" : ""}">${esc(cf.runwayWeeks)}w</span></div>` : ""}
    `;

    function setRailBadge(key, count, tone) {
      const el = $(`[data-rail-badge="${key}"]`);
      if (!el) return;
      if (!count) {
        el.style.display = "none";
        return;
      }
      el.style.display = "";
      el.textContent = String(count);
      el.className = `rail-count${tone ? " " + tone : ""}`;
    }

    const actions = DIGEST.actionItems || [];
    const tacFlags = tactics.tacticalFlags || [];
    const devFlags = (growth.flags || []).concat(loans.flags || []);
    const clubFlags = (finances.economyFlags || []).concat(climate.flags || []);
    const openNeedLeads = (scanner.summary && scanner.summary.needFitOpenCount) || 0;
    const squadAttention = (DIGEST.renewalPriorities || []).length + (market.sellCandidates || []).length;

    function refreshPulseBadge() {
      const unresolved = actions.filter((a) => !savedChecks[a.id]).length;
      setRailBadge("pulse", unresolved, unresolved > 0 ? "warn" : "");
    }
    refreshPulseBadge();
    setRailBadge("tactics", tacFlags.length, tacFlags.length > 0 ? "danger" : "");
    setRailBadge("squad", squadAttention, squadAttention > 0 ? "warn" : "");
    setRailBadge("dev", devFlags.length, devFlags.length > 0 ? "warn" : "");
    setRailBadge("market", openNeedLeads || (market.marketNeeds || []).length, openNeedLeads > 0 ? "info" : "warn");
    setRailBadge("club", clubFlags.length, clubFlags.length > 0 ? "danger" : "");

    $('[data-el="rail-queue-btn"]').addEventListener("click", () => {
      setActiveView("market");
      activeScope = "queue";
      $$('[data-el="scanner-scope"] [data-scope]').forEach((b) => b.classList.toggle("active", b.dataset.scope === "queue"));
      drawScanner();
      renderInspectorDefault();
      openInspectorDrawer();
    });

    // ================= VIEW 1: PULSE =================
    $('[data-el="pulse-sub"]').textContent = `${club.name || "Club"} · Round ${club.currentRound != null ? club.currentRound : "?"}/${totalRounds} · Target: ${club.boardTarget || (club.boardExpectedRank ? "#" + club.boardExpectedRank : "—")}`;
    $('[data-el="pulse-badges"]').innerHTML = [
      meta.spoilersIncluded ? badge("Spoilers ON", "b-amber") : badge("Fog-of-War Safe", "b-green"),
      (manager.skills && manager.skills.freePoints > 0) ? badge(`${manager.skills.freePoints} Skill Pt`, "b-amber") : "",
      (manager.crew && manager.crew.freeCrewPoints > 0) ? badge(`${manager.crew.freeCrewPoints} Crew Seat`, "b-amber") : "",
    ].join(" ");

    const kpis = [
      {
        label: "League Standing",
        val: userRow ? `#${userRow.rank}` : "Pre-season",
        sub: userRow ? `${userRow.PTS} pts · ${userRow.W}W-${userRow.D}D-${userRow.L}L · GD ${userRow.GD >= 0 ? "+" : ""}${userRow.GD}` : `Target: ${club.boardTarget || "—"}`,
        cls: userRow && club.boardExpectedRank && userRow.rank <= club.boardExpectedRank ? "good" : "",
      },
      {
        label: "Cash & Weekly Burn",
        val: fmtMoney(finances.cash),
        sub: cf ? `${cf.weeklyNet >= 0 ? "+" : ""}${fmtMoney(cf.weeklyNet)}/wk${cf.runwayWeeks != null ? ` · ${cf.runwayWeeks}w runway` : ""}` : `Wages ${fmtMoney(finances.wageBillYearly)}/yr`,
        cls: (cf && cf.runwayWeeks != null && cf.runwayWeeks < 26) ? "warn" : (finances.cash < 0 ? "danger" : ""),
      },
      {
        label: "Wage Ratio",
        val: wagePct != null ? `${wagePct}%` : "n/a",
        sub: `${fmtMoney(finances.wageBillYearly)}/yr vs est. rev`,
        cls: wagePct > 60 ? "danger" : wagePct > 55 ? "warn" : "good",
      },
      {
        label: "Market Radar",
        val: `${(scanner.counts && scanner.counts.scouted) || scouting.knownCount || 0} scouted`,
        sub: `${(scanner.counts && scanner.counts.needsScoutingCount) || 0} open leads · Needs: ${(scanner.neededSlots || []).join(", ") || "None"}`,
        cls: openNeedLeads > 0 ? "" : "good",
      },
    ];
    $('[data-el="kpi-strip"]').innerHTML = kpis.map((k) => `
      <div class="kpi-card ${k.cls}">
        <span class="kpi-label">${esc(k.label)}</span>
        <span class="kpi-val">${esc(k.val)}</span>
        <span class="kpi-sub">${esc(k.sub)}</span>
      </div>
    `).join("");

    // Action Dispatch
    let actionFilter = "all";
    let expandActions = false;
    const dispatchCard = $('[data-el="dispatch-card"]');
    function renderDispatch() {
      const doneCount = actions.filter((a) => savedChecks[a.id]).length;
      const pct = actions.length ? Math.round((doneCount / actions.length) * 100) : 100;
      const filtered = actions.filter((a) => {
        if (actionFilter === "open") return !savedChecks[a.id];
        if (actionFilter === "done") return Boolean(savedChecks[a.id]);
        return true;
      });
      const visible = expandActions ? filtered : filtered.slice(0, 10);

      dispatchCard.innerHTML = `
        <div class="surface-head">
          <h2>Action Dispatch</h2>
          <div class="filter-group">
            <button type="button" class="btn ${actionFilter === "all" ? "active" : ""}" style="height:24px;padding:0 8px" data-af="all">All (${actions.length})</button>
            <button type="button" class="btn ${actionFilter === "open" ? "active" : ""}" style="height:24px;padding:0 8px" data-af="open">Open (${actions.length - doneCount})</button>
            <button type="button" class="btn" style="height:24px;padding:0 8px" data-el="reset-checks">Reset</button>
          </div>
        </div>
        <div class="dispatch-progress">
          <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
          <span class="surface-meta">${doneCount}/${actions.length} resolved</span>
        </div>
        <div class="action-list">
          ${visible.length ? visible.map((item) => {
            const isDone = Boolean(savedChecks[item.id]);
            const catCls = CAT_CLASS_MAP[item.tag] || "cat-market";
            const targetView = TAG_TO_VIEW[item.tag] || "pulse";
            return `
              <div class="action-row ${isDone ? "done" : ""}">
                <input type="checkbox" class="action-check" data-aid="${esc(item.id)}" ${isDone ? "checked" : ""} aria-label="Mark resolved: ${esc(item.title)}" />
                <div class="action-main" data-jump-view="${esc(targetView)}" data-jump-id="${esc(item.id)}">
                  <div class="action-head">
                    <span class="action-tag ${catCls}">${esc(item.tag)}</span>
                    <span class="action-title">${esc(item.title)}</span>
                  </div>
                  <div class="action-desc">${esc(item.desc)}</div>
                </div>
                <button type="button" class="btn action-jump" data-jump-view="${esc(targetView)}" data-jump-id="${esc(item.id)}">Open</button>
              </div>
            `;
          }).join("") : '<p class="empty-state">No urgent action items — club looks in great shape.</p>'}
        </div>
        ${filtered.length > 10 ? `<button type="button" class="btn-link" data-el="toggle-actions">${expandActions ? "Show fewer actions" : `Show all ${filtered.length} actions`}</button>` : ""}
      `;

      dispatchCard.querySelectorAll("[data-af]").forEach((btn) => {
        btn.addEventListener("click", () => {
          actionFilter = btn.dataset.af;
          renderDispatch();
        });
      });
      const resetBtn = dispatchCard.querySelector('[data-el="reset-checks"]');
      if (resetBtn) {
        resetBtn.addEventListener("click", () => {
          savedChecks = {};
          saveChecks();
          refreshPulseBadge();
          renderDispatch();
        });
      }
      dispatchCard.querySelectorAll(".action-check").forEach((cb) => {
        cb.addEventListener("change", () => {
          if (cb.checked) savedChecks[cb.dataset.aid] = true;
          else delete savedChecks[cb.dataset.aid];
          saveChecks();
          refreshPulseBadge();
          renderDispatch();
        });
      });
      dispatchCard.querySelectorAll("[data-jump-view]").forEach((el) => {
        el.addEventListener("click", () => {
          const v = el.dataset.jumpView;
          const aid = el.dataset.jumpId || "";
          setActiveView(v);
          if (v === "market" && aid === "mkt:scout-observations") {
            activeScope = "open";
            onlyNeeds = true;
            $$('[data-el="scanner-scope"] [data-scope]').forEach((b) => b.classList.toggle("active", b.dataset.scope === "open"));
            const nb = $('[data-el="scanner-needs-btn"]');
            if (nb) nb.classList.add("active");
            drawScanner();
          } else if (v === "squad" && aid.startsWith("contract:")) {
            switchSquadTab("renewals");
          }
        });
      });
      const toggleBtn = dispatchCard.querySelector('[data-el="toggle-actions"]');
      if (toggleBtn) {
        toggleBtn.addEventListener("click", () => {
          expandActions = !expandActions;
          renderDispatch();
        });
      }
    }
    renderDispatch();

    // Pulse Right: Next Match Dossier + Compact Table & Recent Form
    const nmp = DIGEST.nextMatchPreview || null;
    const recent = DIGEST.recentResults || [];
    const baseTop = (standings.tableTop || []).slice(0, 7);
    const hasUserInTop = userRow && baseTop.some((r) => r.teamId === club.id || r.team === club.name);
    const displayStandings = hasUserInTop || !userRow ? baseTop : baseTop.slice(0, 6).concat([userRow]);
    const nmpRef = nmp && nmp.referee && typeof nmp.referee === "object" ? nmp.referee : null;
    const nmpComp = nmp ? (nmp.cupStage ? `${nmp.competitionType} (${nmp.cupStage})` : (nmp.competitionType || "League")) : "";

    $('[data-el="pulse-right"]').innerHTML = `
      <div class="surface">
        <div class="surface-head">
          <h3>Next Match Dossier</h3>
          <span class="surface-meta">${nmp ? esc(nmp.date || "") : "No fixture scheduled"}</span>
        </div>
        ${nmp ? `
          <dl class="kv-list">
            <div class="kv-row"><dt>Opponent</dt><dd>${esc(nmp.opponent)} (${nmp.home ? "Home" : "Away"}${nmp.isDerby ? " · Derby" : ""})</dd></div>
            <div class="kv-row"><dt>Competition</dt><dd>${esc(nmpComp)}${nmp.daysToFollowing != null ? ` · next in ${esc(nmp.daysToFollowing)}d` : ""}</dd></div>
            ${nmp.weather ? `<div class="kv-row"><dt>Weather</dt><dd>${esc(nmp.weather)}${nmp.temp != null ? ` (${esc(nmp.temp)}°C)` : ""}</dd></div>` : ""}
            ${nmp.pitchWear != null ? `<div class="kv-row"><dt>Pitch wear</dt><dd class="${nmp.pitchWear >= 0.55 ? "t-amber" : ""}">${Math.round(nmp.pitchWear * 100)}%</dd></div>` : ""}
            ${nmpRef && nmpRef.strictness != null ? `<div class="kv-row"><dt>Referee</dt><dd class="${nmpRef.strictness >= 0.75 ? "t-red" : ""}">${esc(nmpRef.name || "Assigned")} (${Math.round(nmpRef.strictness * 100)}% strict)</dd></div>` : ""}
            ${nmp.ticketsSold ? `<div class="kv-row"><dt>Tickets sold</dt><dd>${Number(nmp.ticketsSold).toLocaleString("en-US")}${nmp.behindClosedDoors ? " (Closed doors)" : ""}</dd></div>` : ""}
          </dl>
        ` : '<p class="empty-state">Pre-season or end of schedule.</p>'}
      </div>

      <div class="surface">
        <div class="surface-head">
          <h3>Form &amp; Standings</h3>
          <div class="form-strip">${recent.slice(0, 5).map((r) => `<span class="form-pill ${esc(r.result)}" title="${esc(r.date + " vs " + r.opponent + " (" + r.score + ")")}">${esc(r.result)}</span>`).join("")}</div>
        </div>
        ${displayStandings.length ? `
          <div class="table-scroll"><table>
            <thead><tr><th>#</th><th>Club</th><th>P</th><th>GD</th><th>PTS</th></tr></thead>
            <tbody>
              ${displayStandings.map((r) => {
                const isUser = Boolean(r.isUser || (club.id && r.teamId === club.id) || (club.name && r.team === club.name));
                return `
                <tr class="${isUser ? "row-user" : ""}">
                  <td>${esc(r.rank)}</td>
                  <td><strong>${esc(r.team)}</strong></td>
                  <td>${esc(r.P)}</td>
                  <td>${r.GD >= 0 ? "+" + r.GD : r.GD}</td>
                  <td><strong>${esc(r.PTS)}</strong></td>
                </tr>`;
              }).join("")}
            </tbody>
          </table></div>
        ` : '<p class="empty-state">No league matches played yet.</p>'}
      </div>
    `;

    // Pulse Season Performance Diagnostics (only when league matches have been played)
    const sdiag = DIGEST.seasonDiagnostics || null;
    const pulseDiagEl = $('[data-el="pulse-diagnostics"]');
    if (pulseDiagEl && sdiag && sdiag.played > 0) {
      const ss = sdiag.shotStopping || {};
      const st = sdiag.streaks || {};
      const ha = sdiag.homeAway || {};
      const hRec = ha.home || {};
      const aRec = ha.away || {};
      const fmtSigned = (v) => (v == null ? "—" : `${v > 0 ? "+" : ""}${Number(v).toFixed(1)}`);
      const fmtXgPair = (g, xg) => (xg != null ? `${g} (${Number(xg).toFixed(1)})` : String(g));
      const gaDiffCls = sdiag.gaDiff != null ? (sdiag.gaDiff >= 4 ? "danger" : (sdiag.gaDiff <= -3 ? "good" : "")) : "";
      const srCls =
        ss.saveRatePct != null && ss.leagueAvgSaveRatePct != null
          ? (ss.saveRatePct <= ss.leagueAvgSaveRatePct - 5 ? "danger" : (ss.saveRatePct >= ss.leagueAvgSaveRatePct + 3 ? "good" : ""))
          : "";
      const gks = ss.goalkeepers || [];

      const splitRows = [
        { label: "Home", rec: hRec, hasXg: true },
        { label: "Away", rec: aRec, hasXg: true },
      ];
      if (sdiag.vsTiers) {
        for (const key of ["top", "mid", "bottom"]) {
          const t = sdiag.vsTiers[key];
          if (t && t.P > 0) splitRows.push({ label: t.label, rec: t, hasXg: false });
        }
      }

      pulseDiagEl.style.display = "";
      pulseDiagEl.innerHTML = `
        <div class="surface">
          <div class="surface-head">
            <h3>xG &amp; Shot-Stopping Audit</h3>
            <span class="surface-meta">${esc(sdiag.played)} league matches</span>
          </div>
          <div class="diag-strip">
            <div class="diag-cell">
              <span class="diag-label">Actual vs xGD</span>
              <span class="diag-val">#${esc(sdiag.actualRank || "—")}${sdiag.xgdRank != null ? ` / #${esc(sdiag.xgdRank)}` : ""}</span>
              <span class="diag-sub">${sdiag.xGD != null ? `xGD ${fmtSigned(sdiag.xGD)}` : `GF ${esc(sdiag.gf)} / GA ${esc(sdiag.ga)}`}${sdiag.xgaRank != null ? ` · xGA #${esc(sdiag.xgaRank)}` : ""}</span>
            </div>
            <div class="diag-cell">
              <span class="diag-label">GA vs xGA</span>
              <span class="diag-val ${gaDiffCls}">${fmtSigned(sdiag.gaDiff)}</span>
              <span class="diag-sub">${esc(sdiag.ga)} GA vs ${sdiag.xGA != null ? Number(sdiag.xGA).toFixed(1) : "—"} xGA</span>
            </div>
            <div class="diag-cell">
              <span class="diag-label">Team Save %</span>
              <span class="diag-val ${srCls}">${ss.saveRatePct != null ? `${ss.saveRatePct}%` : "—"}</span>
              <span class="diag-sub">${ss.leagueAvgSaveRatePct != null ? `Avg ${ss.leagueAvgSaveRatePct}%` : "No shot data"}${ss.saveRateRank != null ? ` (#${esc(ss.saveRateRank)}/${esc(ss.saveRateLeagueSize)})` : ""}</span>
            </div>
            <div class="diag-cell">
              <span class="diag-label">Result Variance</span>
              <span class="diag-val ${(st.blownLeads || 0) >= 4 ? "warn" : ""}">${esc(st.blownLeads || 0)} blown leads</span>
              <span class="diag-sub">${esc(st.wonXgNoWin || 0)} won-xG non-wins · ${esc(st.lateGoalsConceded || 0)} late GA (75'+)</span>
            </div>
          </div>
          ${gks.length ? `
            <div class="table-scroll"><table>
              <thead><tr><th>Goalkeeper</th><th>P</th><th>GA</th><th>xGA</th><th>Diff</th><th>Save %</th><th>Avg</th><th></th></tr></thead>
              <tbody>
                ${gks.map((g) => {
                  const dCls = g.gaDiff != null ? (g.gaDiff >= 3 ? "t-red" : (g.gaDiff <= -2 ? "t-good" : "")) : "";
                  return `<tr class="clickable" data-gk-id="${esc(g.playerId)}">
                    <td><strong>${esc(g.name)}</strong>${g.rating != null ? ` <span class="t-dim">${esc(g.rating)}</span>` : ""}</td>
                    <td style="font-family:var(--mono)">${esc(g.matches)}</td>
                    <td style="font-family:var(--mono)">${esc(g.ga)}</td>
                    <td style="font-family:var(--mono)">${g.xGA != null ? Number(g.xGA).toFixed(1) : "—"}</td>
                    <td style="font-family:var(--mono)" class="${dCls}">${fmtSigned(g.gaDiff)}</td>
                    <td style="font-family:var(--mono)">${g.saveRatePct != null ? `${g.saveRatePct}%` : "—"}</td>
                    <td style="font-family:var(--mono)">${g.avgRating != null ? Number(g.avgRating).toFixed(2) : "—"}</td>
                    <td class="row-cue">&#8250;</td>
                  </tr>`;
                }).join("")}
              </tbody>
            </table></div>
          ` : ""}
        </div>

        <div class="surface">
          <div class="surface-head">
            <h3>Splits &amp; Streaks</h3>
            <span class="surface-meta">Home / Away &amp; opponent tiers</span>
          </div>
          <div class="table-scroll"><table>
            <thead><tr><th>Split</th><th>Record</th><th>PPG</th><th>GF (xGF)</th><th>GA (xGA)</th></tr></thead>
            <tbody>
              ${splitRows.map(({ label, rec, hasXg }) => {
                const ppg = rec.ppg != null ? Number(rec.ppg).toFixed(2) : "—";
                const ppgCls = rec.ppg >= 1.7 ? "t-good" : (rec.ppg < 1.0 && rec.P >= 3 ? "t-red" : "");
                return `<tr>
                  <td><strong>${esc(label)}</strong></td>
                  <td style="font-family:var(--mono)">${esc(rec.W || 0)}W-${esc(rec.D || 0)}D-${esc(rec.L || 0)}L</td>
                  <td style="font-family:var(--mono)" class="${ppgCls}"><strong>${ppg}</strong></td>
                  <td style="font-family:var(--mono)">${hasXg ? esc(fmtXgPair(rec.GF || 0, rec.xGF)) : "—"}</td>
                  <td style="font-family:var(--mono)">${hasXg ? esc(fmtXgPair(rec.GA || 0, rec.xGA)) : "—"}</td>
                </tr>`;
              }).join("")}
            </tbody>
          </table></div>
          <div class="diag-foot">
            <span>Max win streak: <strong>${esc(st.longestWin || 0)}</strong></span>
            <span>Unbeaten: <strong>${esc(st.longestUnbeaten || 0)}</strong></span>
            <span>Winless: <strong class="${(st.longestWinless || 0) >= 5 ? "t-red" : ""}">${esc(st.longestWinless || 0)}</strong></span>
            ${ss.avgPossession != null ? `<span>Avg possession: <strong>${ss.avgPossession}%</strong></span>` : ""}
          </div>
        </div>
      `;

      pulseDiagEl.querySelectorAll("[data-gk-id]").forEach((tr) => {
        tr.addEventListener("click", () => {
          const sq = squadById[tr.dataset.gkId];
          if (sq) inspectSquadPlayer(sq, "League Shot-Stopping Audit");
        });
      });
    }

    // ================= VIEW 2: TACTICS =================
    const styleFit = tactics.styleFit || {};
    const fam = tactics.familiarity || {};
    const fitPct = styleFit.fit != null ? Math.round(Number(styleFit.fit) <= 1 ? Number(styleFit.fit) * 100 : Number(styleFit.fit)) : null;
    const planBFitPct = styleFit.planBFit != null ? Math.round(Number(styleFit.planBFit) <= 1 ? Number(styleFit.planBFit) * 100 : Number(styleFit.planBFit)) : null;
    const activeFormFam = tactics.formation && fam[`F:${tactics.formation}`] != null ? fam[`F:${tactics.formation}`] : null;

    $('[data-el="tactics-title"]').textContent = `Tactics · ${tactics.formation || "XI"}`;
    $('[data-el="tactics-sub"]').textContent = `${tactics.mentality || "Balanced"} · Line: ${tactics.line || "—"} · Pressing: ${tactics.pressing || "—"} · Tempo: ${tactics.tempo || "—"} · Style: ${styleFit.style || "—"}${fitPct != null ? ` (${fitPct}%)` : ""}`;

    const pitchEl = $('[data-el="pitch"]');
    const lineup = tactics.lineup || [];
    const fallbackPos = {
      GK: [50, 90], LB: [16, 72], LWB: [14, 62], CB: [38, 76], RB: [84, 72], RWB: [86, 62],
      DM: [50, 58], CM: [40, 48], LM: [16, 44], RM: [84, 44], AM: [50, 34], AMC: [50, 34], CAM: [50, 34],
      LW: [18, 24], RW: [82, 24], ST: [50, 14],
    };
    const slotSeen = {};
    lineup.forEach((slotObj) => {
      let x = slotObj.slotX != null ? (Number(slotObj.slotX) <= 1 ? Number(slotObj.slotX) * 100 : Number(slotObj.slotX)) : null;
      let y = slotObj.slotY != null ? (Number(slotObj.slotY) <= 1 ? Number(slotObj.slotY) * 100 : Number(slotObj.slotY)) : null;
      if (x == null || y == null) {
        const key = slotObj.slot || "CM";
        slotSeen[key] = (slotSeen[key] || 0) + 1;
        const base = fallbackPos[key] || [50, 50];
        x = base[0];
        y = base[1];
        if (key === "CB" && slotSeen[key] === 2) x = 62;
        if (key === "CM" && slotSeen[key] === 2) x = 60;
        if (key === "ST" && slotSeen[key] === 2) x = 62;
      }
      const pName = slotObj.playerName || slotObj.name || "Empty";
      const pId = slotObj.playerId || slotObj.id;
      const isNatural = slotObj.isNaturalFit !== undefined ? Boolean(slotObj.isNaturalFit) : true;
      const isUnavail = Boolean(slotObj.isUnavailable || (slotObj.injuredWeeks > 0) || (slotObj.suspendedMatches > 0));
      const isFatigued = Boolean(slotObj.isFatigued || (slotObj.energy != null && slotObj.energy < 82));
      const isBad = !isNatural || isUnavail;
      const isWarn = !isBad && isFatigued;
      const cls = isBad ? "bad" : (isWarn ? "warn" : "");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `p-token ${cls}`;
      btn.style.left = `${x}%`;
      btn.style.top = `${y}%`;
      btn.title = `${pName} (${slotObj.naturalRole || "?"} at ${slotObj.slot || "?"}) · OVR ${slotObj.rating != null ? slotObj.rating : "?"} · Energy ${slotObj.energy != null ? slotObj.energy + "%" : "?"}`;
      btn.innerHTML = `
        <div class="p-dot">${esc(slotObj.rating != null ? slotObj.rating : "?")}</div>
        <span class="p-name">${esc(pName)}</span>
        <span class="p-role">${esc(slotObj.slot || "")}${!isNatural ? " OOP" : ""}${isUnavail ? " OUT" : ""}</span>
      `;
      btn.addEventListener("click", () => {
        $$(".p-token.selected").forEach((t) => t.classList.remove("selected"));
        btn.classList.add("selected");
        const sq = squadById[pId] || squadById[pName];
        if (sq) inspectSquadPlayer(sq, !isNatural ? `OOP at ${slotObj.slot}` : (isUnavail ? "Unavailable" : ""));
      });
      pitchEl.appendChild(btn);
    });

    $('[data-el="pitch-caption"]').innerHTML = `
      <span>Captain: <strong>${esc(tactics.captain || "—")}</strong>${styleFit.planBStyle ? ` · Plan B: ${esc(styleFit.planBStyle)}${planBFitPct != null ? ` (${planBFitPct}%)` : ""}` : ""}</span>
      <span>Formation familiarity: <strong>${activeFormFam != null ? esc(activeFormFam) + "%" : "—"}</strong></span>
    `;

    const setPieces = tactics.setPieceAudit || {};
    const spDefs = [["corners", "Corners"], ["freeKicks", "Free Kicks"], ["penalties", "Penalties"]];
    const spRows = spDefs
      .filter(([k]) => setPieces[k])
      .map(([k, lbl]) => {
        const s = setPieces[k];
        const ass = s.assigned;
        const best = s.bestXI;
        const assTxt = ass ? `${esc(ass.name)} (${esc(ass.score)})` : '<span class="t-amber">Unassigned</span>';
        const bestTxt = best && (!ass || ass.name !== best.name) ? ` <span class="t-good">→ ${esc(best.name)} (${esc(best.score)})</span>` : "";
        return `<div class="kv-row"><dt>${esc(lbl)}</dt><dd>${assTxt}${bestTxt}</dd></div>`;
      }).join("");

    const formDiag = sdiag && sdiag.formations ? sdiag.formations : null;
    const formRows = formDiag && Array.isArray(formDiag.breakdown) ? formDiag.breakdown : [];

    $('[data-el="tactics-side"]').innerHTML = `
      <div class="surface">
        <div class="surface-head">
          <h3>Tactical Flags</h3>
          ${tacFlags.length ? badge(String(tacFlags.length), "b-red") : badge("Clean", "b-green")}
        </div>
        <div class="surface-body">
          ${tacFlags.length ? `<ul class="flag-list">${tacFlags.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state" style="padding:0">No tactical, fatigue, or discipline issues flagged.</p>'}
        </div>
      </div>
      ${formRows.length ? `
        <div class="surface">
          <div class="surface-head">
            <h3>Formation Stability</h3>
            ${badge(`${formDiag.switchCount || 0} switch${formDiag.switchCount === 1 ? "" : "es"}`, (formDiag.switchCount || 0) >= 4 ? "b-amber" : "b-slate")}
          </div>
          <div class="table-scroll"><table>
            <thead><tr><th>Shape</th><th>P</th><th>W-D-L</th><th>PPG</th><th>GF (xGF)</th><th>GA (xGA)</th></tr></thead>
            <tbody>
              ${formRows.map((f) => {
                const ppgCls = f.ppg >= 1.6 ? "t-good" : (f.ppg < 1.1 && f.matches >= 3 ? "t-red" : "");
                const gfTxt = f.xGF != null ? `${f.GF} (${Number(f.xGF).toFixed(1)})` : String(f.GF);
                const gaTxt = f.xGA != null ? `${f.GA} (${Number(f.xGA).toFixed(1)})` : String(f.GA);
                return `<tr>
                  <td><strong>${esc(f.formation)}</strong></td>
                  <td style="font-family:var(--mono)">${esc(f.matches)}</td>
                  <td style="font-family:var(--mono)">${esc(f.W)}-${esc(f.D)}-${esc(f.L)}</td>
                  <td style="font-family:var(--mono)" class="${ppgCls}"><strong>${Number(f.ppg).toFixed(2)}</strong></td>
                  <td style="font-family:var(--mono)">${esc(gfTxt)}</td>
                  <td style="font-family:var(--mono)">${esc(gaTxt)}</td>
                </tr>`;
              }).join("")}
            </tbody>
          </table></div>
        </div>
      ` : ""}
      ${spRows ? `
        <div class="surface">
          <div class="surface-head"><h3>Set-Piece Takers</h3></div>
          <dl class="kv-list">${spRows}</dl>
        </div>
      ` : ""}
    `;

    const upcoming = DIGEST.upcomingFixtures || [];
    const schedHost = $('[data-el="tactics-schedule"]');
    schedHost.innerHTML = `
      <div class="surface">
        <div class="surface-head"><h3>Recent Results</h3><span class="surface-meta">Click match for post-mortem</span></div>
        ${recent.length ? `<div class="table-scroll"><table>
          <thead><tr><th>Date</th><th>Opponent</th><th>Score</th><th>xG</th><th>Res</th><th></th></tr></thead>
          <tbody>
            ${recent.slice(0, 8).map((r, idx) => `<tr class="clickable" data-res-idx="${idx}">
              <td style="font-family:var(--mono);font-size:11.5px;white-space:nowrap">${esc(r.date)}</td>
              <td><strong>${esc(r.opponent)}</strong> <span class="t-dim">${r.home ? "H" : "A"}</span></td>
              <td style="font-family:var(--mono);white-space:nowrap">${esc(r.score)}</td>
              <td style="font-family:var(--mono);font-size:11.5px;white-space:nowrap">${esc(r.xG || "—")}</td>
              <td><span class="form-pill ${esc(r.result)}">${esc(r.result)}</span></td>
              <td class="row-cue">&#8250;</td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : '<p class="empty-state">No recent results.</p>'}
      </div>
      <div class="surface">
        <div class="surface-head"><h3>Upcoming Fixtures</h3><span class="surface-meta">${upcoming.length} scheduled</span></div>
        ${upcoming.length ? `<div class="table-scroll"><table>
          <thead><tr><th>Date</th><th>Opponent</th><th>Venue</th><th>Comp</th></tr></thead>
          <tbody>
            ${upcoming.slice(0, 8).map((f) => `<tr>
              <td style="font-family:var(--mono);font-size:11.5px;white-space:nowrap">${esc(f.date)}</td>
              <td><strong>${esc(f.opponent)}</strong></td>
              <td>${f.home ? "Home" : "Away"}</td>
              <td><span class="t-muted">${esc(f.cupStage ? `${f.competitionType} (${f.cupStage})` : (f.competitionType || "League"))}</span></td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : '<p class="empty-state">No upcoming fixtures.</p>'}
      </div>
    `;
    schedHost.querySelectorAll("[data-res-idx]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const r = recent[Number(tr.dataset.resIdx)];
        if (!r) return;
        const st = r.stats || {};
        const rows = [
          ["Score / xG", `${r.score} (xG ${r.xG || "—"})`],
          ["Venue / Comp", `${r.home ? "Home" : "Away"} · ${r.cupStage ? r.competitionType + " (" + r.cupStage + ")" : (r.competitionType || "League")}`],
          ["Man of Match", r.manOfMatch || "—"],
        ];
        if (st.possession != null) rows.push(["Possession", `${st.possession}%`]);
        if (st.shots != null) rows.push(["Shots (On target)", `${st.shots} (${st.shotsOnTarget || 0}) vs ${st.oppShots || 0} (${st.oppShotsOnTarget || 0})`]);
        if (r.shapes) rows.push(["Shapes", `${r.shapes.us || "?"} vs ${r.shapes.opp || "?"}`]);
        if (r.userRatings && r.userRatings.best) rows.push(["Top rated", `${r.userRatings.best.name} (${r.userRatings.best.rating})`]);
        if (r.userRatings && r.userRatings.worst) rows.push(["Lowest rated", `${r.userRatings.worst.name} (${r.userRatings.worst.rating})`]);
        if ((r.goalMinutes || []).length) rows.push(["Goals", r.goalMinutes.join(", ")]);
        inspectGeneric("Match Post-Mortem", `${r.opponent} (${r.score})`, `${r.date} · Result: ${r.result}`, rows);
      });
    });

    // ================= VIEW 3: SQUAD =================
    const renewals = DIGEST.renewalPriorities || [];
    const sells = market.sellCandidates || [];
    const squadRosterPane = $('[data-el="squad-roster-pane"]');
    const squadRenewalsPane = $('[data-el="squad-renewals-pane"]');
    const squadSellsPane = $('[data-el="squad-sells-pane"]');

    function switchSquadTab(tabKey) {
      squadTab = tabKey;
      $$('[data-el="squad-subtabs"] .seg-tab').forEach((b) => b.classList.toggle("active", b.dataset.squadTab === tabKey));
      squadRosterPane.style.display = tabKey === "roster" ? "" : "none";
      squadRenewalsPane.style.display = tabKey === "renewals" ? "" : "none";
      squadSellsPane.style.display = tabKey === "sells" ? "" : "none";
    }

    $$('[data-el="squad-subtabs"] .seg-tab').forEach((btn) => {
      btn.addEventListener("click", () => switchSquadTab(btn.dataset.squadTab));
    });

    const squadSearchInput = $('[data-el="squad-search"]');
    squadSearchInput.value = currentSearch;
    $$('[data-el="squad-filters"] .btn').forEach((b) => b.classList.toggle("active", b.dataset.filter === currentFilter));

    function updateSquadSortHeaders() {
      $$("#sec-squad th.sortable").forEach((th) => {
        const isSorted = th.dataset.sort === sortKey;
        th.classList.toggle("sorted", isSorted);
        const ind = th.querySelector(".sort-ind");
        if (ind) ind.textContent = isSorted ? (sortDir === -1 ? "▼" : "▲") : "";
      });
    }

    function renderSquad() {
      const q = currentSearch.trim().toLowerCase();
      const rows = allSquad.filter((p) => {
        const isExp = expiringSet.has(p.id || p.name);
        const gap = (p.potential || 0) - (p.rating || 0);
        if (currentFilter === "expiring" && !isExp) return false;
        if (currentFilter === "highpot" && gap < 5) return false;
        if (currentFilter === "sell" && !p.isUnhappyOrListed) return false;
        if (currentFilter === "youth" && (p.age == null || p.age > 21)) return false;
        if (q) {
          const hay = `${p.name} ${p.role} ${(p.altRoles || []).join(" ")}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      rows.sort((a, b) => {
        const va = a[sortKey];
        const vb = b[sortKey];
        if (typeof va === "number" || typeof vb === "number") return ((Number(va) || 0) - (Number(vb) || 0)) * sortDir;
        return String(va || "").localeCompare(String(vb || "")) * sortDir;
      });

      updateSquadSortHeaders();
      $('[data-el="squad-count-note"]').textContent = `${rows.length} of ${allSquad.length} first-team players · click any row to inspect`;

      const SQUAD_LIMIT = 15;
      const shouldCap = !showAllSquad && currentFilter === "all" && !q && rows.length > SQUAD_LIMIT;
      const visible = shouldCap ? rows.slice(0, SQUAD_LIMIT) : rows;

      const tbody = $('[data-el="squad-tbody"]');
      tbody.innerHTML = visible.map((p) => {
        const tags = [];
        if (expiringSet.has(p.id || p.name)) tags.push(badge("Expiring", "b-amber"));
        if (p.unsettled || p.transferRequest) tags.push(badge("Unhappy", "b-red"));
        if (p.isTransferListed) tags.push(badge("Listed", "b-red"));
        if (p.injuredWeeks > 0) tags.push(badge(`Inj ${p.injuredWeeks}w`, "b-red"));
        if (p.suspendedMatches > 0) tags.push(badge(`Susp ${p.suspendedMatches}m`, "b-red"));
        if (!p.isLoan && p.releaseClauseFee && p.value && p.releaseClauseFee <= p.value * 1.25) tags.push(badge("Clause", "b-amber"));
        const wageShown = p.isLoan && p.clubWageYearly != null ? p.clubWageYearly : p.wageYearly;
        const contractShown = p.isLoan && p.loanEnd ? `${p.loanEnd} (loan)` : (p.contractEnd || "—");
        const isSel = selectedEntity && selectedEntity.kind === "squad" && selectedEntity.data.id === p.id;
        return `<tr class="clickable ${isSel ? "selected" : ""}" data-sq-id="${esc(p.id || p.name)}">
          <td><strong>${esc(p.name)}</strong> ${tags.join(" ")}</td>
          <td><span class="role-txt ${roleClass(p.roleGroup)}">${esc(p.role)}</span></td>
          <td>${esc(p.age)}</td>
          <td><span class="ovr-num ${ovrClass(p.rating, xiAvg)}">${esc(p.rating != null ? p.rating : "—")}</span> <span class="t-dim">/ ${esc(p.potential != null ? p.potential : "—")}</span></td>
          <td class="${p.energy != null && p.energy < 82 ? "energy-low" : ""}">${p.energy != null ? p.energy + "%" : "—"}</td>
          <td>${esc(contractShown)}<span class="cell-sub">${fmtMoney(wageShown)}/yr</span></td>
          <td class="row-cue">&#8250;</td>
        </tr>`;
      }).join("") || '<tr><td colspan="7" class="empty-state" style="text-align:center">No players match the current filter.</td></tr>';

      tbody.querySelectorAll("[data-sq-id]").forEach((tr) => {
        tr.addEventListener("click", () => {
          $$("tbody tr.selected").forEach((r) => r.classList.remove("selected"));
          tr.classList.add("selected");
          const pl = squadById[tr.dataset.sqId];
          if (pl) inspectSquadPlayer(pl);
        });
      });

      const moreHost = $('[data-el="squad-more"]');
      if (shouldCap || (showAllSquad && rows.length > SQUAD_LIMIT)) {
        moreHost.innerHTML = `<button type="button" class="btn-link" data-el="toggle-squad">${showAllSquad ? "Show fewer players" : `Show all ${rows.length} players`}</button>`;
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
        syncUrl();
        renderSquad();
      });
    });
    squadSearchInput.addEventListener("input", () => {
      currentSearch = squadSearchInput.value;
      syncUrl();
      renderSquad();
    });
    $$("#sec-squad th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (sortKey === key) sortDir *= -1;
        else { sortKey = key; sortDir = (key === "name" || key === "role" || key === "contractEnd") ? 1 : -1; }
        syncUrl();
        renderSquad();
      });
    });

    // Priority Contract Renewals sub-pane
    squadRenewalsPane.innerHTML = `
      <div class="surface">
        <div class="surface-head"><h3>Priority Contract Renewals</h3><span class="surface-meta">${renewals.length} expiring within 12 months</span></div>
        ${renewals.length ? `<div class="table-scroll"><table>
          <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR / POT</th><th>Wage / yr</th><th>Ends</th><th></th></tr></thead>
          <tbody>
            ${renewals.map((r) => `<tr class="clickable" data-sq-name="${esc(r.name)}">
              <td><strong>${esc(r.name)}</strong></td>
              <td><span class="role-txt ${roleClass(r.roleGroup)}">${esc(r.role)}</span></td>
              <td>${esc(r.age)}</td>
              <td><span class="ovr-num ${ovrClass(r.rating, xiAvg)}">${esc(r.rating)}</span> / ${esc(r.potential)}</td>
              <td>${fmtMoney(r.wageYearly)}</td>
              <td>${esc(r.contractEnd || "—")}</td>
              <td class="row-cue">&#8250;</td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : '<p class="empty-state">No contracts expiring within 12 months.</p>'}
      </div>
    `;
    squadRenewalsPane.querySelectorAll("[data-sq-name]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const pl = squadById[tr.dataset.sqName];
        if (pl) inspectSquadPlayer(pl, "Expiring");
      });
    });

    // Sell / Offload Candidates sub-pane
    squadSellsPane.innerHTML = `
      <div class="surface">
        <div class="surface-head"><h3>Sell / Offload Candidates</h3><span class="surface-meta">${sells.length} flagged</span></div>
        ${sells.length ? `<div class="table-scroll"><table>
          <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR</th><th>Wage / yr</th><th>Reason</th><th></th></tr></thead>
          <tbody>
            ${sells.map((s) => `<tr class="clickable" data-sq-name="${esc(s.name)}">
              <td><strong>${esc(s.name)}</strong></td>
              <td><span class="role-txt ${roleClass(s.roleGroup)}">${esc(s.role)}</span></td>
              <td>${esc(s.age)}</td>
              <td><span class="ovr-num">${esc(s.rating)}</span></td>
              <td>${fmtMoney(s.wageYearly)}</td>
              <td>${badge(s.reason, "b-red")}</td>
              <td class="row-cue">&#8250;</td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : '<p class="empty-state">No surplus or unhappy players flagged.</p>'}
      </div>
    `;
    squadSellsPane.querySelectorAll("[data-sq-name]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const pl = squadById[tr.dataset.sqName];
        if (pl) inspectSquadPlayer(pl, "Sell candidate");
      });
    });

    // ================= VIEW 4: DEV & LOANS =================
    const tAudit = growth.trainingAudit || {};
    const mentoringList = Array.isArray(growth.mentoring) ? growth.mentoring : [];
    const loanedOut = loans.loanedOut || [];
    const loanedIn = loans.loanedIn || [];
    const youthPool = []
      .concat((youth.intakeBoys || []).map((y) => ({ ...y, pool: "Intake" })))
      .concat((youth.academyBoys || []).map((y) => ({ ...y, pool: "Academy" })))
      .concat((youth.topReserveProspects || []).slice(0, 10).map((y) => ({ ...y, pool: "Reserve" })));

    $('[data-el="dev-sub"]').textContent = `${growth.activeFocusCount || 0}/5 focus slots active · ${loanedOut.length} loaned out · ${loanedIn.length} loaned in`;
    $('[data-el="dev-kpi"]').innerHTML = [
      { label: "Individual Focus", val: `${growth.activeFocusCount || 0} / 5`, sub: (growth.activeFocusCount || 0) < 5 ? "Open slots available" : "All slots allocated", cls: (growth.activeFocusCount || 0) < 5 ? "warn" : "good" },
      { label: "Training Load Risk", val: tAudit.risk != null ? `${tAudit.risk}x` : "n/a", sub: tAudit.template ? `Template: ${tAudit.template}` : "Standard load", cls: tAudit.risk >= 1.15 ? "danger" : "" },
      { label: "Youth Mentoring", val: `${mentoringList.length} pair(s)`, sub: mentoringList.length ? `${mentoringList[0].playerName} ← ${mentoringList[0].mentorName}` : "No active mentoring", cls: mentoringList.length === 0 ? "warn" : "good" },
      { label: "Loan Army", val: `${loanedOut.length} out / ${loanedIn.length} in`, sub: (loans.flags || []).length ? `${loans.flags.length} loan alert(s)` : "All loanees on track", cls: (loans.flags || []).length ? "warn" : "good" },
    ].map((k) => `<div class="kpi-card ${k.cls}"><span class="kpi-label">${esc(k.label)}</span><span class="kpi-val">${esc(k.val)}</span><span class="kpi-sub">${esc(k.sub)}</span></div>`).join("");

    const devPlayers = (growth.players || []).slice(0, 12);
    const allLoans = loanedOut.map((l) => ({ ...l, dir: "Out", clubLabel: l.toTeam || l.club })).concat(loanedIn.map((l) => ({ ...l, dir: "In", clubLabel: l.fromTeam || l.club })));

    $('[data-el="dev-grid"]').innerHTML = `
      <div class="surface">
        <div class="surface-head"><h3>Growth &amp; Training Flags</h3>${devFlags.length ? badge(String(devFlags.length), "b-amber") : badge("Healthy", "b-green")}</div>
        <div class="surface-body">
          ${devFlags.length ? `<ul class="flag-list">${devFlags.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state" style="padding:0">Focus slots, mentoring, and loanees look healthy.</p>'}
        </div>
        ${devPlayers.length ? `<div class="table-scroll"><table>
          <thead><tr><th>Player</th><th>Role</th><th>Age</th><th>OVR/POT</th><th>Gap</th><th>Mins</th><th></th></tr></thead>
          <tbody>
            ${devPlayers.map((p) => `<tr class="clickable" data-dev-name="${esc(p.name)}">
              <td><strong>${esc(p.name)}</strong>${p.goal ? ` <span class="t-dim" style="font-size:11px">${esc(typeof p.goal === "object" ? (p.goal.group || "focus") : p.goal)}</span>` : ""}</td>
              <td><span class="role-txt ${roleClass(p.roleGroup)}">${esc(p.role)}</span></td>
              <td>${esc(p.age)}</td>
              <td>${esc(p.rating)}/${esc(p.potential)}</td>
              <td class="${(p.potGap || 0) >= 8 ? "t-good" : ""}">+${esc(p.potGap || 0)}</td>
              <td>${esc(p.seasonMinutes || 0)}</td>
              <td class="row-cue">&#8250;</td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : ""}
      </div>

      <div style="display:flex;flex-direction:column;gap:18px">
        <div class="surface">
          <div class="surface-head"><h3>Youth, Academy &amp; Reserves</h3><span class="surface-meta">${youthPool.length} prospects</span></div>
          ${youthPool.length ? `<div class="table-scroll"><table>
            <thead><tr><th>Prospect</th><th>Pool</th><th>Role</th><th>Age</th><th>OVR / POT</th><th></th></tr></thead>
            <tbody>
              ${youthPool.slice(0, 10).map((y, idx) => `<tr class="clickable" data-youth-idx="${idx}">
                <td><strong>${esc(y.name)}</strong></td>
                <td>${badge(y.pool, "b-slate")}</td>
                <td><span class="role-txt ${roleClass(y.roleGroup)}">${esc(y.role)}</span></td>
                <td>${esc(y.age != null ? y.age : "—")}</td>
                <td>${esc(y.rating != null ? y.rating : "—")} / ${esc(fmtPot(y.potential) || "—")}</td>
                <td class="row-cue">&#8250;</td>
              </tr>`).join("")}
            </tbody>
          </table></div>` : '<p class="empty-state">No youth prospects listed.</p>'}
        </div>

        <div class="surface">
          <div class="surface-head"><h3>Loan Army</h3><span class="surface-meta">${loanedOut.length} out · ${loanedIn.length} in</span></div>
          ${allLoans.length ? `<div class="table-scroll"><table>
            <thead><tr><th>Player</th><th>Dir</th><th>Club</th><th>Mins</th><th>Growth</th><th></th></tr></thead>
            <tbody>
              ${allLoans.map((l, idx) => {
                const minsVal = l.mins != null ? l.mins : (l.seasonMinutes || 0);
                const canRecall = Boolean(l.loanRecall || l.recallable);
                return `<tr class="clickable" data-loan-idx="${idx}">
                <td><strong>${esc(l.name)}</strong>${canRecall && l.dir === "Out" ? " " + badge("Recall", "b-amber") : ""}</td>
                <td>${badge(l.dir, l.dir === "Out" ? "b-blue" : "b-slate")}</td>
                <td>${esc(l.clubLabel || "—")}</td>
                <td class="${l.dir === "Out" && minsVal < 180 ? "t-red" : ""}">${esc(minsVal)}</td>
                <td>${l.ratingDelta != null ? (l.ratingDelta > 0 ? `+${l.ratingDelta}` : String(l.ratingDelta)) : "—"}</td>
                <td class="row-cue">&#8250;</td>
              </tr>`;
              }).join("")}
            </tbody>
          </table></div>` : '<p class="empty-state">No active loaned-out or loaned-in players.</p>'}
        </div>
      </div>
    `;

    $('[data-el="dev-grid"]').querySelectorAll("[data-dev-name]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const pl = squadById[tr.dataset.devName];
        if (pl) inspectSquadPlayer(pl);
      });
    });
    $('[data-el="dev-grid"]').querySelectorAll("[data-youth-idx]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const y = youthPool[Number(tr.dataset.youthIdx)];
        if (y) inspectGeneric(`${y.pool} Prospect`, y.name, `${y.role} · ${y.age != null ? y.age + "yo" : "?"}`, [
          ["Pool", y.pool],
          ["OVR / POT", `${y.rating != null ? y.rating : "—"} / ${fmtPot(y.potential) || "—"}`],
          ["Foot", y.foot || "—"],
          ["Height", y.heightCm ? `${y.heightCm} cm` : "—"],
          ["Recent minutes", String(y.recentMinutes || 0)],
        ]);
      });
    });
    $('[data-el="dev-grid"]').querySelectorAll("[data-loan-idx]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const l = allLoans[Number(tr.dataset.loanIdx)];
        if (l) {
          const minsVal = l.mins != null ? l.mins : (l.seasonMinutes || 0);
          inspectGeneric(`Loan ${l.dir}`, l.name, `${l.role} · ${l.age}yo · ${l.clubLabel || "—"}`, [
            ["Direction", l.dir === "Out" ? "Loaned out" : "Loaned in"],
            ["OVR / Growth", `${l.rating != null ? l.rating : "—"} (${l.ratingDelta != null ? (l.ratingDelta >= 0 ? "+" : "") + l.ratingDelta : "—"})`],
            ["Minutes / Apps", `${minsVal}m (${l.apps || 0} apps)`],
            ["Loan ends", l.loanEnd || "—"],
            ["Recallable", (l.loanRecall || l.recallable) ? "Yes" : "No"],
          ]);
        }
      });
    });

    // ================= VIEW 5: MARKET SCANNER =================
    const depth = market.roleDepth || [];
    const neededSlots = Array.isArray(scanner.neededSlots) ? scanner.neededSlots : [];
    const counts = scanner.counts || {};
    const shortlist = scouting.shortlistResolved || [];

    $('[data-el="scanner-meta"]').textContent = `${Number(counts.scannedTotal || 0).toLocaleString("en-US")} players scanned · ${counts.scouted || 0} scouted · ${counts.needsScoutingCount || 0} open leads · Assignments: ${scouting.activeAssignmentsCount || 0} active / ${scouting.completedAssignmentsCount || 0} done`;

    const needsBar = $('[data-el="market-needs-bar"]');
    needsBar.innerHTML = `<span class="needs-bar-label">Squad Depth (click role to filter):</span>` + depth.map((d) => {
      const isThin = d.count < 2 || neededSlots.includes(d.role);
      return `<button type="button" class="depth-chip ${isThin ? "thin" : ""}" data-depth-role="${esc(d.role)}" title="Best: ${esc(d.bestName)} (${esc(d.best)})">
        <span class="role-txt ${roleClass(d.roleGroup)}">${esc(d.role)}</span>
        <span>${esc(d.count)}</span>
      </button>`;
    }).join("") + (neededSlots.length ? `<span class="surface-meta" style="margin-left:auto">Flagged gaps: <strong>${esc(neededSlots.join(", "))}</strong></span>` : "");

    const depthDrawer = $('[data-el="depth-drawer"]');
    depthDrawer.innerHTML = `
      <div class="surface">
        <div class="surface-head"><h3>Positional Depth Audit</h3><span class="surface-meta">XI Avg OVR ${esc(xiAvg)}</span></div>
        <div class="table-scroll"><table>
          <thead><tr><th>Role</th><th>Depth</th><th>Starter</th><th>Best OVR</th><th>2nd OVR</th></tr></thead>
          <tbody>
            ${depth.map((d) => `<tr>
              <td><span class="role-txt ${roleClass(d.roleGroup)}">${esc(d.role)}</span></td>
              <td>${d.count < 2 ? badge(String(d.count), "b-amber") : esc(d.count)}</td>
              <td><strong>${esc(d.bestName)}</strong></td>
              <td><span class="ovr-num ${ovrClass(d.best, xiAvg)}">${esc(d.best != null ? d.best : "—")}</span></td>
              <td>${esc(d.second != null ? d.second : "—")}</td>
            </tr>`).join("")}
          </tbody>
        </table></div>
      </div>
    `;
    const shortlistDrawer = $('[data-el="shortlist-drawer"]');
    shortlistDrawer.innerHTML = `
      <div class="surface">
        <div class="surface-head"><h3>Shortlist Tracker</h3><span class="surface-meta">${shortlist.filter((s) => s.scouted).length} of ${shortlist.length} scouted</span></div>
        ${shortlist.length ? `<div class="table-scroll"><table>
          <thead><tr><th>Player</th><th>Club</th><th>Role</th><th>Age</th><th>OVR</th><th>Value</th><th>Contract</th></tr></thead>
          <tbody>
            ${shortlist.map((s) => `<tr class="clickable" data-sl-id="${esc(s.id)}">
              <td><strong>${esc(s.name)}</strong>${s.scouted && s.isExpiring ? " " + badge("Bosman", "b-amber") : ""}${!s.scouted ? " " + badge("Unscouted", "b-blue") : ""}</td>
              <td>${esc(s.club || "—")}</td>
              <td><span class="role-txt ${roleClass(s.roleGroup)}">${esc(s.role)}</span></td>
              <td>${esc(s.age != null ? s.age : "—")}</td>
              <td>${esc(s.rating != null ? s.rating : "—")}</td>
              <td>${s.value != null ? fmtMoney(s.value) : "—"}</td>
              <td>${esc(s.contractEnd || "—")}</td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : '<p class="empty-state">No players on your shortlist or watchlists yet.</p>'}
      </div>
    `;
    shortlistDrawer.querySelectorAll("[data-sl-id]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const c = candById[tr.dataset.slId];
        if (c) inspectMarketCandidate(c);
      });
    });

    $('[data-el="toggle-depth-table"]').addEventListener("click", (e) => {
      const open = depthDrawer.style.display === "none";
      depthDrawer.style.display = open ? "" : "none";
      e.currentTarget.classList.toggle("active", open);
    });
    $('[data-el="toggle-shortlist-panel"]').addEventListener("click", (e) => {
      const open = shortlistDrawer.style.display === "none";
      shortlistDrawer.style.display = open ? "" : "none";
      e.currentTarget.classList.toggle("active", open);
    });

    const CHANNEL_DEFS = [
      { key: "all", label: "All Markets" },
      { key: "scouted", label: "Scouted Pool" },
      { key: "shortlist", label: "Shortlist" },
      { key: "transfer_listed", label: "Transfer Listed" },
      { key: "free_agent", label: "Free Agents" },
      { key: "bosman", label: "Bosman" },
      { key: "loan", label: "Loan Market" },
      { key: "release_clause", label: "Release Clauses" },
      { key: "open_market", label: "Open Leads" },
    ];
    const channelsHost = $('[data-el="scanner-channels"]');
    channelsHost.innerHTML = CHANNEL_DEFS.map((def) => {
      const cnt = def.key === "all" ? allCands.length : allCands.filter((c) => (c.markets || []).includes(def.key)).length;
      return `<button class="btn ${def.key === activeChannel ? "active" : ""}" type="button" data-channel="${esc(def.key)}">${esc(def.label)} (${cnt})</button>`;
    }).join("");

    const needsBtn = $('[data-el="scanner-needs-btn"]');
    if (neededSlots.length) {
      needsBtn.style.display = "";
      needsBtn.textContent = `Fits needs (${neededSlots.join(", ")})`;
      needsBtn.addEventListener("click", () => {
        onlyNeeds = !onlyNeeds;
        needsBtn.classList.toggle("active", onlyNeeds);
        showAllScan = false;
        drawScanner();
      });
    }

    function updateScannerHeaders() {
      $$("#sec-scanner th.sortable").forEach((th) => {
        const isSorted = th.dataset.sort === scSortKey;
        th.classList.toggle("sorted", isSorted);
        const ind = th.querySelector(".sort-ind");
        if (ind) ind.textContent = isSorted ? (scSortDir === -1 ? "▼" : "▲") : "";
      });
    }

    function drawScanner() {
      const q = scanQuery.trim().toLowerCase();
      const rows = allCands.filter((c) => {
        if (activeChannel !== "all" && !(c.markets || []).includes(activeChannel)) return false;
        if (activeScope === "scouted" && !c.scouted) return false;
        if (activeScope === "open" && !c.needsScouting) return false;
        if (activeScope === "queue" && !observedMap[c.id]) return false;
        if (onlyNeeds && !c.fitsNeed) return false;
        if (activeRoleChip) {
          const rSet = [c.role, ...(c.altRoles || [])].map((r) => String(r || "").toUpperCase());
          const norm = activeRoleChip.toUpperCase();
          if (!rSet.includes(norm) && !(c.matchedNeeds || []).includes(activeRoleChip)) return false;
        }
        if (activePos !== "ALL" && c.roleGroup !== activePos) return false;
        if (q) {
          const hay = `${c.name || ""} ${c.club || ""} ${c.league || ""} ${c.country || ""} ${c.role || ""} ${(c.altRoles || []).join(" ")} ${(c.markets || []).join(" ")}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      rows.sort((a, b) => {
        const va = a[scSortKey];
        const vb = b[scSortKey];
        if (va == null && vb == null) return (b.scanScore || 0) - (a.scanScore || 0);
        if (va == null) return 1;
        if (vb == null) return -1;
        if (typeof va === "number" || typeof vb === "number") {
          const d = ((Number(va) || 0) - (Number(vb) || 0)) * scSortDir;
          if (d !== 0) return d;
        } else {
          const d = String(va).localeCompare(String(vb)) * scSortDir;
          if (d !== 0) return d;
        }
        return (b.scanScore || 0) - (a.scanScore || 0);
      });

      updateScannerHeaders();
      const LIMIT = 18;
      const shouldCap = !showAllScan && rows.length > LIMIT;
      const visible = shouldCap ? rows.slice(0, LIMIT) : rows;
      const tbody = $('[data-el="scanner-tbody"]');

      tbody.innerHTML = visible.map((c) => {
        const isPinned = Boolean(observedMap[c.id]);
        const isSel = selectedEntity && selectedEntity.kind === "market" && selectedEntity.data.id === c.id;
        const needPill = c.fitsNeed ? " " + badge("Need", "b-green") : "";
        let profCell;
        if (c.rating != null) {
          const potTxt = fmtPot(c.potential);
          profCell = `<span class="ovr-num ${ovrClass(c.rating, xiAvg)}">${esc(c.rating)}</span>${potTxt ? ` <span class="t-dim">/ ${esc(potTxt)}</span>` : ""}<span class="cell-sub">${c.isFreeAgent ? "Free" : fmtMoney(c.value)}</span>`;
        } else {
          const pubBits = [];
          if (c.reputation != null) pubBits.push(`Rep ${c.reputation}`);
          if (c.avgRating != null) pubBits.push(`Avg ${c.avgRating}`);
          if (c.releaseClauseFee != null) pubBits.push(`Clause ${fmtMoney(c.releaseClauseFee)}`);
          profCell = `${badge("Unscouted", "b-blue")}<span class="cell-sub">${esc(pubBits.join(" · ") || "Public profile")}</span>`;
        }
        const mktBadges = (c.markets || []).slice(0, 2).map((m) => {
          const def = MARKET_PILL[m] || [m, "b-slate"];
          const label = m === "loan" && !c.isLoanListed && c.isLoanOpportunity ? "Loan Lead" : def[0];
          return badge(label, def[1]);
        }).join("");

        return `<tr class="clickable ${isSel ? "selected" : ""} ${isPinned ? "row-observed" : ""}" data-cand-id="${esc(c.id)}">
          <td><input type="checkbox" class="obs-check" data-obs-id="${esc(c.id)}" ${isPinned ? "checked" : ""} aria-label="Pin ${esc(c.name)}" /></td>
          <td><strong>${esc(c.name)}</strong>${needPill}<span class="cell-sub">${c.isFreeAgent ? "Free agent" : (c.contractEnd ? "Ends " + esc(c.contractEnd) : "")}</span></td>
          <td><strong>${esc(c.club || "Free Agent")}</strong>${c.league ? `<span class="cell-sub">${esc(c.league)}</span>` : ""}</td>
          <td><span class="role-txt ${roleClass(c.roleGroup)}">${esc(c.role)}</span><span class="cell-sub">${c.age != null ? esc(c.age) + "yo" : "—"}</span></td>
          <td>${profCell}</td>
          <td><div class="mkt-badges">${mktBadges}</div><span class="cell-sub">${esc(c.actionHint || "")}</span></td>
          <td class="row-cue">&#8250;</td>
        </tr>`;
      }).join("") || '<tr><td colspan="7" class="empty-state" style="text-align:center">No market targets match the current filters.</td></tr>';

      tbody.querySelectorAll("[data-cand-id]").forEach((tr) => {
        tr.addEventListener("click", (e) => {
          if (e.target.closest(".obs-check")) return;
          $$("tbody tr.selected").forEach((r) => r.classList.remove("selected"));
          tr.classList.add("selected");
          const c = candById[tr.dataset.candId];
          if (c) inspectMarketCandidate(c);
        });
      });

      tbody.querySelectorAll(".obs-check").forEach((cb) => {
        cb.addEventListener("change", () => {
          const pid = cb.dataset.obsId;
          if (cb.checked) observedMap[pid] = true;
          else delete observedMap[pid];
          saveObserved();
          updateQueueBadges();
          const tr = cb.closest("tr");
          if (tr) tr.classList.toggle("row-observed", cb.checked);
          if (selectedEntity && selectedEntity.kind === "market" && selectedEntity.data.id === pid) {
            inspectMarketCandidate(selectedEntity.data);
          } else if (!selectedEntity) {
            renderInspectorDefault();
          }
          if (activeScope === "queue") drawScanner();
        });
      });

      const moreHost = $('[data-el="scanner-more"]');
      if (rows.length > LIMIT) {
        moreHost.innerHTML = `<button type="button" class="btn-link" data-el="toggle-scanner">${showAllScan ? "Show fewer targets" : `Show all ${rows.length} matching targets`}</button>`;
        moreHost.querySelector('[data-el="toggle-scanner"]').addEventListener("click", () => {
          showAllScan = !showAllScan;
          drawScanner();
        });
      } else {
        moreHost.innerHTML = "";
      }
    }

    needsBar.querySelectorAll("[data-depth-role]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const r = btn.dataset.depthRole;
        activeRoleChip = activeRoleChip === r ? null : r;
        needsBar.querySelectorAll("[data-depth-role]").forEach((b) => b.classList.toggle("active", b.dataset.depthRole === activeRoleChip));
        showAllScan = false;
        drawScanner();
      });
    });

    channelsHost.querySelectorAll("[data-channel]").forEach((btn) => {
      btn.addEventListener("click", () => {
        channelsHost.querySelectorAll("[data-channel]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeChannel = btn.dataset.channel;
        showAllScan = false;
        drawScanner();
      });
    });

    $$('[data-el="scanner-scope"] [data-scope]').forEach((btn) => {
      btn.addEventListener("click", () => {
        $$('[data-el="scanner-scope"] [data-scope]').forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeScope = btn.dataset.scope;
        showAllScan = false;
        drawScanner();
      });
    });

    $('[data-el="scanner-pos"]').addEventListener("change", (e) => {
      activePos = e.target.value;
      showAllScan = false;
      drawScanner();
    });

    $('[data-el="scanner-search"]').addEventListener("input", (e) => {
      scanQuery = e.target.value;
      showAllScan = false;
      drawScanner();
    });

    $$("#sec-scanner th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (scSortKey === key) scSortDir *= -1;
        else { scSortKey = key; scSortDir = (key === "name" || key === "club" || key === "role") ? 1 : -1; }
        drawScanner();
      });
    });

    $('[data-el="scanner-copy-queue"]').addEventListener("click", (e) => {
      const text = pinnedCandidates()
        .map((c) => `${c.name} (${c.role}, ${c.age != null ? c.age + "yo" : "?"}) — ${c.club || "Free Agent"} [${(c.markets || []).join(", ")}] -> ${c.actionHint}`)
        .join("\n");
      copyToClipboard(text, e.currentTarget);
    });

    updateQueueBadges();
    drawScanner();

    // ================= VIEW 6: CLUB & BOARDROOM =================
    const att = finances.lastSeasonAttendance || {};
    const projects = finances.projects || {};
    const projParts = [];
    if (projects.facility) projParts.push(`${projects.facility.kind} L${projects.facility.level || "?"} (ready ${projects.facility.ready || "?"})`);
    if (projects.stadium) projParts.push(`${projects.stadium.kind} +${(projects.stadium.seats || 0).toLocaleString("en-US")} seats (ready ${projects.stadium.ready || "?"})`);
    const sponsorName = finances.activeSponsor
      ? (finances.activeSponsor.name || finances.activeSponsor.sponsor || JSON.stringify(finances.activeSponsor))
      : "None";

    const econRows = [
      ["Cash", fmtMoney(finances.cash)],
      ["Est. annual revenue", fmtMoney(finances.estAnnualRevenue)],
      ["Wage bill / yr", `${fmtMoney(finances.wageBillYearly)}${wagePct != null ? ` (${wagePct}%)` : ""}`],
      ["Weekly cash flow", cf ? `${cf.weeklyNet >= 0 ? "+" : ""}${fmtMoney(cf.weeklyNet)} / wk${cf.runwayWeeks != null ? ` (~${cf.runwayWeeks}w runway)` : ""}` : "n/a"],
      ["Bank loan", fmtMoney(finances.bankLoan || 0)],
      ["Instalments owed", fmtMoney(finances.owedTotal || 0)],
      ["Stadium", `${finances.stadiumName || "Stadium"} (${(finances.stadiumCapacity || 0).toLocaleString("en-US")} seats)`],
      [`Average fill${att.season ? ` (${att.season})` : ""}`, att.avgFillPct != null ? `${att.avgFillPct}% (${att.sellouts || 0} sellouts)` : "n/a"],
      ["Ticket price", finances.ticketPrice != null ? `${finances.ticketPrice} €` : "—"],
      ["Main sponsor", sponsorName],
    ];
    if (projParts.length) econRows.push(["Active works", projParts.join("; ")]);
    if (climate.supporters && climate.supporters.anger != null) {
      econRows.push(["Supporter anger", `${Math.round(climate.supporters.anger)}%${climate.supporters.form ? ` (${climate.supporters.form})` : ""}`]);
    }

    const sellOns = finances.sellOns || {};
    const sellOnRows = []
      .concat((sellOns.incoming || []).map((s) => ({ name: s.playerName, dir: "Windfall", club: s.club, pct: `${s.sharePct}%`, est: fmtMoney(s.estWindfall) })))
      .concat((sellOns.outgoing || []).map((s) => ({ name: s.playerName, dir: "Cut owed", club: s.holderClub, pct: `${s.sharePct}%`, est: fmtMoney(s.value) })));

    const rec = manager.record || {};
    const mgrRows = [
      ["Manager", manager.name || "—"],
      ["Record", `${rec.W || 0}W-${rec.D || 0}D-${rec.L || 0}L (${rec.managed || 0} managed)`],
      ["Board confidence", manager.boardConfidence != null ? `${manager.boardConfidence}%` : "—"],
      ["Ability points", `${((manager.skills || {}).takenNodes || []).length} taken (${(manager.skills || {}).freePoints || 0} free)`],
      ["Backroom crew", `${(manager.crew || {}).allocatedSeats || 0} seats (${(manager.crew || {}).freeCrewPoints || 0} free)`],
      ["Courses & licence", `${(manager.courses || {}).licenceLevel || "None"} · ${(manager.courses || {}).doneCount || 0} completed · ${((manager.courses || {}).running || []).length} running`],
      ["Active promises", String((manager.activePromises || []).length)],
    ];
    if (youth.academyDeep) {
      mgrRows.push(["Academy satellites", String(youth.academyDeep.satellitePartnersCount || 0)]);
    }

    $('[data-el="club-sub"]').textContent = `${club.name || "Club"} · Reputation ${club.reputation != null ? club.reputation : "—"} · Fan mood ${club.fanMood != null ? Math.round(club.fanMood) : "—"}`;
    $('[data-el="club-grid"]').innerHTML = `
      <div class="surface">
        <div class="surface-head"><h3>Stadium, Cash Flow &amp; Sponsors</h3></div>
        <dl class="kv-list">${econRows.map(([k, v]) => `<div class="kv-row"><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>
      </div>

      <div style="display:flex;flex-direction:column;gap:18px">
        <div class="surface">
          <div class="surface-head"><h3>Economy &amp; Club Flags</h3>${clubFlags.length ? badge(String(clubFlags.length), "b-red") : badge("Healthy", "b-green")}</div>
          <div class="surface-body">
            ${clubFlags.length ? `<ul class="flag-list">${clubFlags.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>` : '<p class="empty-state" style="padding:0">Finances, sponsors, stadium pricing, and club climate look healthy.</p>'}
          </div>
        </div>

        <div class="surface">
          <div class="surface-head"><h3>Manager &amp; Backroom</h3></div>
          <dl class="kv-list">${mgrRows.map(([k, v]) => `<div class="kv-row"><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>
        </div>
      </div>

      ${sellOnRows.length ? `
        <div class="surface" style="grid-column:1 / -1">
          <div class="surface-head"><h3>Active Sell-On Clauses</h3><span class="surface-meta">${sellOnRows.length} clause(s)</span></div>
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
      ` : ""}
    `;

    // ================= NAVIGATION & KEYBOARD SHORTCUTS =================
    $$("[data-nav]").forEach((btn) => {
      btn.addEventListener("click", () => setActiveView(btn.dataset.nav));
    });

    if (activeKeyHandler) {
      window.removeEventListener("keydown", activeKeyHandler);
    }
    const keyViews = ["pulse", "tactics", "squad", "dev", "market", "club"];
    activeKeyHandler = (e) => {
      const tag = (e.target && e.target.tagName || "").toUpperCase();
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || e.metaKey || e.ctrlKey || e.altKey) {
        if (e.key === "Escape" && e.target) e.target.blur();
        return;
      }
      if (e.key >= "1" && e.key <= "6") {
        setActiveView(keyViews[Number(e.key) - 1]);
      } else if (e.key === "/") {
        const search = activeView === "market" ? $('[data-el="scanner-search"]') : (activeView === "squad" ? $('[data-el="squad-search"]') : null);
        if (search) {
          e.preventDefault();
          search.focus();
        }
      } else if (e.key === "Escape") {
        closeInspectorDrawer();
        renderInspectorDefault();
        $$("tbody tr.selected, .p-token.selected").forEach((el) => el.classList.remove("selected"));
      }
    };
    window.addEventListener("keydown", activeKeyHandler);

    setActiveView(activeView);
    renderInspectorDefault();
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
