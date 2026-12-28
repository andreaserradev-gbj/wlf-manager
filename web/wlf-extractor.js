(function (globalScope) {
  "use strict";

  const FATIGUE_THRESHOLD = 82;
  const WAGE_RATIO_WARN_PCT = 55;
  const CASH_BUFFER_WEEKS = 8;
  const POT_GAP_STAR_THRESHOLD = 8;
  const MIN_FOCUS_SLOTS = 5;
  const MAX_MANAGER_SKILLS = 10;
  const EXPIRING_WINDOW_DAYS = 365;
  const YELLOW_RISK_THRESHOLD = 4;
  const STRICT_REFEREE_THRESHOLD = 0.75;
  const PITCH_WEAR_WARN = 0.55;
  const CONGESTION_MAX_DAYS = 3;
  const SET_PIECE_GAP_THRESHOLD = 12;
  const PLANB_FAMILIARITY_MIN = 60;
  const TRAINING_RISK_WARN = 1.15;

  const SLOT_TO_ROLES = {
    GK: new Set(["GK", "POR"]),
    LB: new Set(["DL", "LB", "TS"]),
    CB: new Set(["DC", "CB"]),
    RB: new Set(["DR", "RB", "TD"]),
    LWB: new Set(["DL", "WBL", "TS"]),
    RWB: new Set(["DR", "WBR", "TD"]),
    DM: new Set(["DM", "MED", "MDC"]),
    CM: new Set(["MC", "CM", "CC"]),
    LM: new Set(["ML", "LM", "CS"]),
    RM: new Set(["MR", "RM", "CD"]),
    AM: new Set(["AMC", "CAM", "TRQ", "AM"]),
    AMC: new Set(["AMC", "CAM", "TRQ", "AM"]),
    CAM: new Set(["AMC", "CAM", "TRQ", "AM"]),
    LW: new Set(["AML", "LW", "AS"]),
    RW: new Set(["AMR", "RW", "AD"]),
    ST: new Set(["ST", "CF", "FW", "ATT"]),
  };

  const GK_ROLES = SLOT_TO_ROLES.GK;
  const DEF_ROLES = new Set([
    ...SLOT_TO_ROLES.LB,
    ...SLOT_TO_ROLES.CB,
    ...SLOT_TO_ROLES.RB,
    ...SLOT_TO_ROLES.LWB,
    ...SLOT_TO_ROLES.RWB,
    "DF",
  ]);
  const ATT_ROLES = new Set([
    ...SLOT_TO_ROLES.ST,
    ...SLOT_TO_ROLES.LW,
    ...SLOT_TO_ROLES.RW,
  ]);

  const INDEXEDDB_MARKER = new Uint8Array([0x22, 0x04, 0x64, 0x61, 0x74, 0x61, 0x42]); // \x22\x04data\x42
  const WLF_JSON_MARKER = new Uint8Array([0x22, 0x07, 0x77, 0x6c, 0x66, 0x4a, 0x73, 0x6f, 0x6e]); // \x22\x07wlfJson

  function isPlainObject(val) {
    return val !== null && typeof val === "object" && !Array.isArray(val);
  }

  function safeDict(obj, key) {
    const val = isPlainObject(obj) ? obj[key] : null;
    return isPlainObject(val) ? val : {};
  }

  function getOrNull(obj, key) {
    if (isPlainObject(obj) && Object.prototype.hasOwnProperty.call(obj, key)) {
      return obj[key] === undefined ? null : obj[key];
    }
    return null;
  }

  function isEmptyObj(obj) {
    return !isPlainObject(obj) || Object.keys(obj).length === 0;
  }

  function isNumber(val) {
    return typeof val === "number" && !Number.isNaN(val);
  }

  function pyRound(val, ndigits = 0) {
    const num = Number(val);
    const factor = ndigits ? Math.pow(10, ndigits) : 1;
    const scaled = num * factor;
    const floorVal = Math.floor(scaled);
    const diff = scaled - floorVal;
    let rounded;
    if (Math.abs(diff - 0.5) < 1e-12) {
      rounded = floorVal % 2 === 0 ? floorVal : floorVal + 1;
    } else {
      rounded = Math.round(scaled);
    }
    const res = ndigits ? rounded / factor : rounded;
    return Object.is(res, -0) ? 0 : res;
  }

  function pyFloatStr(val) {
    const num = Number(val);
    return Number.isInteger(num) ? num.toFixed(1) : String(num);
  }

  function fmtComma(val) {
    const num = Number(val);
    const sign = num < 0 ? "-" : "";
    const parts = Math.abs(num).toString().split(".");
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return sign + parts.join(".");
  }

  function cmpStr(a, b) {
    const sa = String(a);
    const sb = String(b);
    return sa < sb ? -1 : (sa > sb ? 1 : 0);
  }

  function median(nums) {
    if (!nums.length) return 0;
    const sorted = nums.slice().sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 === 1 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  }

  function basename(filePath) {
    const raw = String(filePath || "");
    const parts = raw.split(/[\\/]/);
    return parts[parts.length - 1] || raw;
  }

  function findBytes(haystack, needle) {
    const limit = haystack.length - needle.length;
    for (let i = 0; i <= limit; i++) {
      let match = true;
      for (let j = 0; j < needle.length; j++) {
        if (haystack[i + j] !== needle[j]) {
          match = false;
          break;
        }
      }
      if (match) return i;
    }
    return -1;
  }

  async function decompressBytes(bytes, format) {
    if (typeof DecompressionStream === "undefined") {
      throw new Error(
        "Your browser does not support DecompressionStream. Please use Chrome/Edge 103+, Firefox 113+, or Safari 16.4+."
      );
    }
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream(format));
    const buf = await new Response(stream).arrayBuffer();
    return new Uint8Array(buf);
  }

  function isPreExtractedDigest(obj) {
    return (
      isPlainObject(obj) &&
      isPlainObject(obj.meta) &&
      isPlainObject(obj.club) &&
      Array.isArray(obj.squad) &&
      !("career" in obj)
    );
  }

  function formatUtcIso(ms) {
    const d = new Date(ms);
    if (Number.isNaN(d.getTime())) return null;
    return d.toISOString().replace(/\.000Z$/, "+00:00").replace(/Z$/, "+00:00");
  }

  function snappyDecompress(src) {
    const n = src.length;
    if (n === 0) throw new Error("Empty Snappy payload.");
    let i = 0;
    let uncompressedLen = 0;
    let shift = 0;
    while (true) {
      if (i >= n || shift > 35) throw new Error("Corrupted Snappy varint header.");
      const byte = src[i++];
      uncompressedLen |= (byte & 0x7f) << shift;
      if (!(byte & 0x80)) break;
      shift += 7;
    }
    if (uncompressedLen < 0) throw new Error("Invalid Snappy uncompressed length.");
    const out = new Uint8Array(uncompressedLen);
    let outPos = 0;
    while (i < n) {
      const tag = src[i++];
      const tagType = tag & 0x03;
      if (tagType === 0) {
        const litLen = tag >> 2;
        let length;
        if (litLen < 60) {
          length = litLen + 1;
        } else {
          const nb = litLen - 59;
          if (i + nb > n) throw new Error("Truncated Snappy literal length.");
          let extra = 0;
          for (let b = 0; b < nb; b++) extra += src[i + b] * Math.pow(256, b);
          length = extra + 1;
          i += nb;
        }
        if (i + length > n || outPos + length > uncompressedLen) {
          throw new Error("Truncated Snappy literal bytes.");
        }
        out.set(src.subarray(i, i + length), outPos);
        i += length;
        outPos += length;
      } else {
        let length;
        let offset;
        if (tagType === 1) {
          if (i >= n) throw new Error("Truncated Snappy copy-1 offset.");
          length = ((tag >> 2) & 0x07) + 4;
          offset = ((tag & 0xe0) << 3) | src[i++];
        } else if (tagType === 2) {
          if (i + 2 > n) throw new Error("Truncated Snappy copy-2 offset.");
          length = (tag >> 2) + 1;
          offset = src[i] | (src[i + 1] << 8);
          i += 2;
        } else {
          if (i + 4 > n) throw new Error("Truncated Snappy copy-4 offset.");
          length = (tag >> 2) + 1;
          offset = (src[i] | (src[i + 1] << 8) | (src[i + 2] << 16) | (src[i + 3] << 24)) >>> 0;
          i += 4;
        }
        if (offset <= 0 || offset > outPos || outPos + length > uncompressedLen) {
          throw new Error("Invalid Snappy back-reference offset.");
        }
        const start = outPos - offset;
        if (length <= offset) {
          out.set(out.subarray(start, start + length), outPos);
          outPos += length;
        } else {
          for (let k = 0; k < length; k++) {
            out[outPos++] = out[start + k];
          }
        }
      }
    }
    if (outPos !== uncompressedLen) {
      throw new Error(`Snappy length mismatch (${outPos} != ${uncompressedLen}).`);
    }
    return out;
  }

  function readLeb128(bytes, startPos) {
    let pos = startPos;
    let shift = 0;
    let length = 0;
    while (true) {
      if (pos >= bytes.length || shift > 35) {
        throw new Error("Corrupted IndexedDB save blob: invalid length header.");
      }
      const byte = bytes[pos++];
      length |= (byte & 0x7f) << shift;
      if (!(byte & 0x80)) break;
      shift += 7;
    }
    return [length, pos];
  }

  function isStandaloneCareer(career) {
    if (!isPlainObject(career) || !career.userTeamId) return false;
    if (Array.isArray(career.teams) && career.teams.length > 0 && !isPlainObject(career.teams[0])) {
      return false;
    }
    return true;
  }

  function wrapIndexedDbPayload(payload, opts) {
    if (isPlainObject(payload) && "career" in payload && "format" in payload) {
      if (!isStandaloneCareer(payload.career)) {
        throw new Error(
          "This IndexedDB blob is an incremental careerBook checkpoint, not a standalone save. Please drop cloud/career.wlf instead."
        );
      }
      return { root: payload, sourceKind: "gzip-json", isDigest: false };
    }
    if (!isStandaloneCareer(payload)) {
      if (isPlainObject(payload) && ("careerBook" in payload || "careerDelta" in payload)) {
        throw new Error(
          "This IndexedDB blob is an incremental careerBook checkpoint, not a standalone save. Please drop cloud/career.wlf instead."
        );
      }
      throw new Error("Decompressed IndexedDB blob does not look like a World League Football career save.");
    }
    const savedAt =
      opts.savedAt !== undefined
        ? opts.savedAt
        : opts.lastModified != null
          ? formatUtcIso(opts.lastModified)
          : formatUtcIso(Date.now());
    return {
      root: {
        format: "wlf-indexeddb-live",
        savedAt,
        game: null,
        schema: getOrNull(payload, "schemaVersion"),
        career: payload,
      },
      sourceKind: "indexeddb-live",
      isDigest: false,
    };
  }

  async function decodeSaveBuffer(arrayBuffer, options) {
    const opts = options || {};
    let bytes = arrayBuffer instanceof Uint8Array ? arrayBuffer : new Uint8Array(arrayBuffer);
    if (!bytes || bytes.byteLength === 0) {
      throw new Error("The selected file is empty.");
    }

    const decoder = new TextDecoder("utf-8", { fatal: true });

    // Unwrap Chromium IndexedDB Snappy compression (\xff\x11\x02) when present
    if (bytes.length > 3 && bytes[0] === 0xff && bytes[1] === 0x11 && bytes[2] === 0x02) {
      try {
        bytes = snappyDecompress(bytes.subarray(3));
      } catch (err) {
        throw new Error(`Could not decompress Snappy IndexedDB save blob: ${err.message || err}`);
      }
    }

    // 1. Check for live Electron IndexedDB raw-deflate blob marker (\x22\x04data\x42 + LEB128 varint)
    const markerIdx = findBytes(bytes, INDEXEDDB_MARKER);
    if (markerIdx !== -1) {
      const [length, pos] = readLeb128(bytes, markerIdx + INDEXEDDB_MARKER.length);
      if (length <= 0 || pos + length > bytes.length) {
        throw new Error("Corrupted IndexedDB save blob: compressed payload length out of bounds.");
      }
      let payload;
      try {
        const raw = await decompressBytes(bytes.subarray(pos, pos + length), "deflate-raw");
        payload = JSON.parse(decoder.decode(raw));
      } catch (err) {
        throw new Error(`Could not decompress Electron IndexedDB save blob: ${err.message || err}`);
      }
      return wrapIndexedDbPayload(payload, opts);
    }

    // 2. Check for live Electron IndexedDB wlfJson V8 string (\x22\x07wlfJson + 0x22/0x63 + LEB128 byte length)
    const wlfJsonIdx = findBytes(bytes, WLF_JSON_MARKER);
    if (wlfJsonIdx !== -1 && wlfJsonIdx + WLF_JSON_MARKER.length < bytes.length) {
      const tagPos = wlfJsonIdx + WLF_JSON_MARKER.length;
      const strTag = bytes[tagPos];
      if (strTag === 0x22 || strTag === 0x63) {
        const [length, pos] = readLeb128(bytes, tagPos + 1);
        if (length <= 0 || pos + length > bytes.length) {
          throw new Error("Corrupted IndexedDB save blob: wlfJson payload length out of bounds.");
        }
        let payload;
        try {
          const slice = bytes.subarray(pos, pos + length);
          let text;
          if (strTag === 0x63) {
            text = new TextDecoder("utf-16le").decode(slice);
          } else {
            try {
              text = decoder.decode(slice);
            } catch (_) {
              text = new TextDecoder("iso-8859-1").decode(slice);
            }
          }
          payload = JSON.parse(text);
        } catch (err) {
          throw new Error(`Could not parse Electron IndexedDB wlfJson blob: ${err.message || err}`);
        }
        return wrapIndexedDbPayload(payload, opts);
      }
    }

    // 2. Check for gzip header (0x1f 0x8b) — standard career.wlf cloud save or gzipped JSON
    if (bytes.length >= 2 && bytes[0] === 0x1f && bytes[1] === 0x8b) {
      let parsed;
      try {
        const raw = await decompressBytes(bytes, "gzip");
        parsed = JSON.parse(decoder.decode(raw));
      } catch (err) {
        throw new Error(`Could not decompress gzip .wlf save: ${err.message || err}`);
      }
      if (isPreExtractedDigest(parsed)) {
        return {
          digest: parsed,
          sourceKind: (parsed.meta && parsed.meta.sourceKind) || "digest-json",
          isDigest: true,
        };
      }
      if (isPlainObject(parsed) && isPlainObject(parsed.career)) {
        return { root: parsed, sourceKind: "cloud", isDigest: false };
      }
      throw new Error("Gzip file does not contain a recognized World League Football career save.");
    }

    // 3. Plain UTF-8 JSON (raw save or pre-extracted digest.json)
    let parsed;
    try {
      parsed = JSON.parse(decoder.decode(bytes));
    } catch (_) {
      throw new Error(
        "Unrecognized file format. Please drop a World League Football career.wlf file, an Electron IndexedDB save blob, a plain .json save, or a pre-extracted digest.json."
      );
    }

    if (isPlainObject(parsed) && isPlainObject(parsed.career)) {
      return { root: parsed, sourceKind: "json", isDigest: false };
    }
    if (isPreExtractedDigest(parsed)) {
      return {
        digest: parsed,
        sourceKind: (parsed.meta && parsed.meta.sourceKind) || "digest-json",
        isDigest: true,
      };
    }

    throw new Error(
      "JSON file is neither a World League Football career save (missing 'career') nor a WLF Manager digest.json."
    );
  }

  function roleCode(player) {
    return player.role || player.position || "?";
  }

  function roleGroup(role) {
    const code = String(role || "").toUpperCase();
    if (GK_ROLES.has(code)) return "GK";
    if (DEF_ROLES.has(code)) return "DEF";
    if (ATT_ROLES.has(code)) return "ATT";
    return "MID";
  }

  function slugify(text) {
    const slug = String(text || "item")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
    return slug || "item";
  }

  function parseIsoDateUtc(dateStr) {
    if (typeof dateStr !== "string") return null;
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(dateStr.slice(0, 10));
    if (!m) return null;
    const y = Number(m[1]);
    const mo = Number(m[2]);
    const d = Number(m[3]);
    const ms = Date.UTC(y, mo - 1, d);
    const check = new Date(ms);
    if (
      check.getUTCFullYear() !== y ||
      check.getUTCMonth() !== mo - 1 ||
      check.getUTCDate() !== d
    ) {
      return null;
    }
    return ms;
  }

  function formatIsoDateUtc(ms) {
    const d = new Date(ms);
    const y = String(d.getUTCFullYear()).padStart(4, "0");
    const mo = String(d.getUTCMonth() + 1).padStart(2, "0");
    const day = String(d.getUTCDate()).padStart(2, "0");
    return `${y}-${mo}-${day}`;
  }

  function recentDateCutoff(calendarDate, days = 90) {
    const ms = parseIsoDateUtc(calendarDate);
    if (ms === null) return "";
    return formatIsoDateUtc(ms - days * 86400000);
  }

  function daysBetween(dateA, dateB) {
    if (!dateA || !dateB) return null;
    const msA = parseIsoDateUtc(String(dateA));
    const msB = parseIsoDateUtc(String(dateB));
    if (msA === null || msB === null) return null;
    return Math.round((msB - msA) / 86400000);
  }

  function resolveTransferBudget(team) {
    const tb = getOrNull(team, "transferBudget");
    if (isPlainObject(tb)) {
      return isNumber(tb.own) ? pyRound(tb.own) : null;
    }
    if (isNumber(tb)) return tb;
    return null;
  }

  function isExpiringContract(contractEnd, calendarDate, seasonYear) {
    if (!contractEnd) return false;
    const endMs = parseIsoDateUtc(contractEnd);
    const calMs = parseIsoDateUtc(calendarDate);
    if (endMs !== null && calMs !== null) {
      return endMs <= calMs + EXPIRING_WINDOW_DAYS * 86400000;
    }
    const str = String(contractEnd);
    return str.startsWith(String(seasonYear)) || str.startsWith(String(seasonYear + 1));
  }

  function isUnhappyOrListed(player) {
    return Boolean(player.unsettled || player.transferRequest || player.isTransferListed);
  }

  function playerBrief(player, extra) {
    return Object.assign(
      {
        name: player.name,
        role: player.role,
        roleGroup: player.roleGroup,
        age: player.age,
        rating: player.rating,
        potential: player.potential,
        wageYearly: player.wageYearly,
        value: player.value,
      },
      extra || {}
    );
  }

  function playerStatsRow(player, includeSpoilers = false) {
    const apps = player.matchesPlayed || 0;
    const recent = Array.isArray(player.recentRatings) ? player.recentRatings : [];
    const avgRating = recent.length
      ? pyRound(recent.reduce((a, b) => a + b, 0) / recent.length, 2)
      : null;
    const lastSeason = player.lastSeason;
    const role = roleCode(player);
    const rawWage = player.wage || 0;
    const loanParentPays = player.loanParentPays || 0;
    const isLoan = Boolean(player.isLoan);
    const clubWageWeekly = isLoan ? Math.max(0, rawWage - loanParentPays) : rawWage;
    const rawInj = player.injury;
    const injurySummary = isPlainObject(rawInj)
      ? {
          type: getOrNull(rawInj, "type"),
          until: getOrNull(rawInj, "until"),
          weeksRemaining: getOrNull(rawInj, "weeksRemaining"),
          reinjury: Boolean(rawInj.reinjury),
        }
      : null;
    const clauses = safeDict(player, "contractClauses");
    const relClause = safeDict(player, "releaseClause");
    const settledRaw = getOrNull(player, "settled");
    const row = {
      id: getOrNull(player, "id"),
      number: getOrNull(player, "number"),
      name: getOrNull(player, "name"),
      age: getOrNull(player, "age"),
      nationality: getOrNull(player, "nationality"),
      position: getOrNull(player, "position"),
      side: getOrNull(player, "side"),
      role,
      roleGroup: roleGroup(role),
      altRoles: Array.isArray(player.altRoles) ? player.altRoles : [],
      foot: getOrNull(player, "foot"),
      weakFoot: getOrNull(player, "weakFoot"),
      wageYearly: pyRound(rawWage * 52),
      wageWeekly: rawWage,
      loanParentPays,
      clubWageWeekly,
      clubWageYearly: pyRound(clubWageWeekly * 52),
      value: player.value || 0,
      contractEnd: getOrNull(player, "contractEnd"),
      contractYears: getOrNull(player, "contractYears"),
      loanEnd: getOrNull(player, "loanEnd"),
      loanFromTeamId: getOrNull(player, "loanFromTeamId"),
      loanRole: getOrNull(player, "loanRole"),
      rolePromise: getOrNull(clauses, "rolePromise"),
      appearanceFee: getOrNull(clauses, "appearanceFee"),
      releaseClauseFee: getOrNull(relClause, "fee"),
      wageRefusals: player.wageRefusals || 0,
      settled: isNumber(settledRaw) ? pyRound(settledRaw, 1) : null,
      morale: pyRound(player.morale || 0),
      energy: player.energy != null ? pyRound(player.energy) : null,
      injuredWeeks: player.injuredWeeks || 0,
      injury: injurySummary,
      suspendedMatches: player.suspendedMatches || 0,
      unsettled: Boolean(player.unsettled),
      unsettledReason: getOrNull(player, "unsettledReason"),
      transferRequest: Boolean(player.transferRequest),
      isTransferListed: Boolean(player.isTransferListed),
      isLoanListed: Boolean(player.isLoanListed),
      isLoan,
      isUnhappyOrListed: isUnhappyOrListed(player),
      homegrown: Boolean(safeDict(player, "hg").club),
      individualGoal: getOrNull(player, "goal"),
      rating: getOrNull(player, "rating"),
      potential: getOrNull(player, "potential"),
      currentSeason: {
        apps,
        mins: player.seasonMinutes || 0,
        goals: player.goals || 0,
        assists: player.assists || 0,
        yc: player.yellowCards || 0,
        rc: player.redCards || 0,
        recentAvg: avgRating,
      },
      lastSeason: isPlainObject(lastSeason) ? lastSeason : null,
    };
    if (player.potentialBand && !includeSpoilers) {
      row.potentialBand = player.potentialBand;
    }
    return row;
  }

  function fallbackYouthName(entry, poolLabel) {
    const rawId = String(entry.id || "");
    const colonIdx = rawId.lastIndexOf(":");
    const suffix = colonIdx !== -1 ? rawId.slice(colonIdx + 1) : rawId;
    const born = entry.born;
    const tag = suffix ? `#${suffix}` : "Prospect";
    if (typeof born === "number" && Number.isInteger(born)) {
      return `${poolLabel} ${tag} (b.${born})`;
    }
    return `${poolLabel} ${tag}`;
  }

  function summarizeYouthList(
    entries,
    includeSpoilers,
    seasonYear = null,
    poolLabel = "Youth",
    maskWithoutBand = false
  ) {
    const out = [];
    for (const entry of entries || []) {
      const born = getOrNull(entry, "born");
      let age = getOrNull(entry, "age");
      if (
        age == null &&
        typeof born === "number" &&
        Number.isInteger(born) &&
        typeof seasonYear === "number" &&
        Number.isInteger(seasonYear)
      ) {
        age = Math.max(0, seasonYear - born);
      }
      const name = entry.name || fallbackYouthName(entry, poolLabel);
      const role = entry.role || entry.position || "?";

      let potential;
      if (includeSpoilers) {
        potential = getOrNull(entry, "potential");
      } else if (
        Object.prototype.hasOwnProperty.call(entry, "potentialBand") &&
        entry.potentialBand != null
      ) {
        potential = entry.potentialBand;
      } else if (maskWithoutBand) {
        potential = null;
      } else {
        potential = getOrNull(entry, "potential");
      }

      const avail = safeDict(entry, "availability");
      const item = {
        id: getOrNull(entry, "id"),
        name,
        born,
        age,
        position: getOrNull(entry, "position"),
        role,
        roleGroup: roleGroup(role),
        foot: getOrNull(entry, "foot"),
        heightCm: getOrNull(entry, "heightCm"),
        rating: getOrNull(entry, "rating"),
        potential,
        recentMinutes: avail.recentMinutes !== undefined ? avail.recentMinutes : 0,
      };
      if (Object.prototype.hasOwnProperty.call(entry, "devProgress")) {
        item.devProgress = getOrNull(entry, "devProgress");
      }
      out.push(item);
    }

    out.sort((a, b) => {
      const ra = -(a.rating || 0);
      const rb = -(b.rating || 0);
      if (ra !== rb) return ra - rb;
      const pa = -(isNumber(a.potential) ? a.potential : 0);
      const pb = -(isNumber(b.potential) ? b.potential : 0);
      return pa - pb;
    });
    return out;
  }

  function parseFixtureScoreXg(fx) {
    const homeScore = fx.homeScore || 0;
    const awayScore = fx.awayScore || 0;
    const xgPair = fx.xg;
    if (
      Array.isArray(xgPair) &&
      xgPair.length >= 2 &&
      xgPair[0] != null &&
      xgPair[1] != null
    ) {
      return [
        homeScore,
        awayScore,
        pyRound(xgPair[0] / 100.0, 2),
        pyRound(xgPair[1] / 100.0, 2),
      ];
    }
    return [homeScore, awayScore, null, null];
  }

  function buildStandingsAndFixtures(career, userTeamId, userLeagueId, teamsById, playersMap) {
    const calendarDate = career.calendarDate || "";
    const allPlayerNames = {};
    for (const plist of Object.values(playersMap || {})) {
      if (!Array.isArray(plist)) continue;
      for (const p of plist) {
        if (isPlainObject(p) && Object.prototype.hasOwnProperty.call(p, "id")) {
          allPlayerNames[p.id] = p.name !== undefined ? p.name : p.id;
        }
      }
    }

    const userPlayerIds = new Set();
    for (const p of playersMap[userTeamId] || []) {
      if (isPlainObject(p) && Object.prototype.hasOwnProperty.call(p, "id")) {
        userPlayerIds.add(p.id);
      }
    }

    function buildRecentResultRow(fx, isHome, oppId, competitionType) {
      const [homeScore, awayScore, homeXg, awayXg] = parseFixtureScoreXg(fx);
      const gf = isHome ? homeScore : awayScore;
      const ga = isHome ? awayScore : homeScore;
      const xgFor = isHome ? homeXg : awayXg;
      const xgAg = isHome ? awayXg : homeXg;
      const result = gf > ga ? "W" : (gf === ga ? "D" : "L");
      const oppObj = teamsById[oppId] || {};
      const oppName = oppObj.name !== undefined ? oppObj.name : oppId;
      const momId = getOrNull(fx, "manOfMatch");

      const shapesRaw = safeDict(fx, "shapes");
      let shapes = null;
      if (shapesRaw.home || shapesRaw.away) {
        shapes = {
          us: getOrNull(shapesRaw, isHome ? "home" : "away"),
          opp: getOrNull(shapesRaw, isHome ? "away" : "home"),
        };
      }

      const homeStats = safeDict(fx, "homeStats");
      const awayStats = safeDict(fx, "awayStats");
      let stats = null;
      if (!isEmptyObj(homeStats) && !isEmptyObj(awayStats)) {
        const usS = isHome ? homeStats : awayStats;
        const oppS = isHome ? awayStats : homeStats;
        stats = {
          possession: getOrNull(usS, "possession"),
          shots: getOrNull(usS, "shots"),
          shotsOnTarget: getOrNull(usS, "shotsOnTarget"),
          corners: getOrNull(usS, "corners"),
          oppShots: getOrNull(oppS, "shots"),
          oppShotsOnTarget: getOrNull(oppS, "shotsOnTarget"),
          oppCorners: getOrNull(oppS, "corners"),
        };
      }

      let firstHalf = null;
      const paperHalf = safeDict(fx, "paper").half;
      if (
        Array.isArray(paperHalf) &&
        paperHalf.length >= 2 &&
        Array.isArray(paperHalf[0]) &&
        Array.isArray(paperHalf[1]) &&
        paperHalf[0].length >= 4 &&
        paperHalf[1].length >= 4
      ) {
        const usH = isHome ? paperHalf[0] : paperHalf[1];
        const oppH = isHome ? paperHalf[1] : paperHalf[0];
        firstHalf = {
          score: `${usH[0]}-${oppH[0]}`,
          shots: `${usH[1]}-${oppH[1]}`,
          xG: `${pyFloatStr(pyRound(usH[3] / 1000.0, 2))}-${pyFloatStr(pyRound(oppH[3] / 1000.0, 2))}`,
        };
      }

      let goalMinutes = null;
      if (Array.isArray(fx.events)) {
        goalMinutes = [];
        for (const ev of fx.events) {
          if (!isPlainObject(ev)) continue;
          if (ev.type === "GOAL" || ev.type === "PENALTY_GOAL" || ev.type === "OWN_GOAL") {
            const sideLbl = ev.teamId === userTeamId ? "us" : "opp";
            goalMinutes.push(`${ev.minute}' ${sideLbl}`);
          }
        }
      }

      let userRatings = null;
      const ratingsMap = safeDict(fx, "playerRatings");
      if (!isEmptyObj(ratingsMap)) {
        const mine = [];
        for (const [pid, val] of Object.entries(ratingsMap)) {
          if (userPlayerIds.has(pid) && isNumber(val)) {
            mine.push([
              Number(val),
              Object.prototype.hasOwnProperty.call(allPlayerNames, pid) ? allPlayerNames[pid] : pid,
            ]);
          }
        }
        if (mine.length) {
          const bestSorted = mine.slice().sort((a, b) => (b[0] !== a[0] ? b[0] - a[0] : cmpStr(a[1], b[1])));
          const worstSorted = mine.slice().sort((a, b) => (a[0] !== b[0] ? a[0] - b[0] : cmpStr(a[1], b[1])));
          userRatings = {
            best: { name: bestSorted[0][1], rating: pyRound(bestSorted[0][0], 1) },
            worst: { name: worstSorted[0][1], rating: pyRound(worstSorted[0][0], 1) },
          };
        }
      }

      return {
        date: getOrNull(fx, "date"),
        matchday: getOrNull(fx, "matchday"),
        leagueId: getOrNull(fx, "leagueId"),
        competitionType,
        cupStage:
          competitionType === "cup" ||
          competitionType === "continental" ||
          competitionType === "playoff"
            ? getOrNull(fx, "cupStage")
            : null,
        home: isHome,
        opponent: oppName,
        score: `${gf}-${ga}`,
        result,
        xG: xgFor != null && xgAg != null ? `${pyFloatStr(xgFor)}-${pyFloatStr(xgAg)}` : null,
        attendance: getOrNull(fx, "attendance"),
        gate: getOrNull(fx, "gate"),
        manOfMatch:
          momId != null && Object.prototype.hasOwnProperty.call(allPlayerNames, momId)
            ? allPlayerNames[momId]
            : momId,
        shapes,
        stats,
        firstHalf,
        goalMinutes,
        userRatings,
      };
    }

    const standingsAcc = {};
    const recentResults = [];
    const upcomingPairs = [];

    for (const fx of career.fixtures || []) {
      const homeId = fx.homeTeamId || fx.homeId;
      const awayId = fx.awayTeamId || fx.awayId;
      const isPlayed = fx.played === true;
      const [homeScore, awayScore, homeXg, awayXg] = parseFixtureScoreXg(fx);

      if (isPlayed && getOrNull(fx, "leagueId") === userLeagueId && homeId && awayId) {
        const sides = [
          [homeId, homeScore, awayScore, homeXg, awayXg],
          [awayId, awayScore, homeScore, awayXg, homeXg],
        ];
        for (const [sideId, gf, ga, xgf, xga] of sides) {
          if (!standingsAcc[sideId]) {
            const teamObj = teamsById[sideId] || {};
            standingsAcc[sideId] = {
              teamId: sideId,
              team: teamObj.name !== undefined ? teamObj.name : sideId,
              P: 0,
              W: 0,
              D: 0,
              L: 0,
              GF: 0,
              GA: 0,
              PTS: 0,
              xGF: 0.0,
              xGA: 0.0,
            };
          }
          const row = standingsAcc[sideId];
          row.P += 1;
          row.GF += gf;
          row.GA += ga;
          if (xgf != null) row.xGF = pyRound(row.xGF + xgf, 2);
          if (xga != null) row.xGA = pyRound(row.xGA + xga, 2);
          if (gf > ga) {
            row.W += 1;
            row.PTS += 3;
          } else if (gf === ga) {
            row.D += 1;
            row.PTS += 1;
          } else {
            row.L += 1;
          }
        }
      }

      if (homeId === userTeamId || awayId === userTeamId) {
        const isHome = homeId === userTeamId;
        const oppId = isHome ? awayId : homeId;
        const oppObj = teamsById[oppId] || {};
        const oppName = oppObj.name !== undefined ? oppObj.name : oppId;
        if (isPlayed) {
          recentResults.push(buildRecentResultRow(fx, isHome, oppId, "league"));
        } else if ((fx.date || "") >= calendarDate) {
          upcomingPairs.push([
            {
              date: getOrNull(fx, "date"),
              matchday: getOrNull(fx, "matchday"),
              round: getOrNull(fx, "round"),
              home: isHome,
              opponent: oppName,
              opponentId: oppId,
              leagueId: getOrNull(fx, "leagueId"),
              competitionType: "league",
              cupStage: null,
            },
            fx,
          ]);
        }
      }
    }

    const extraFixtures = [];
    const seenExtraFxIds = new Set();
    for (const cup of career.cups || []) {
      if (!isPlainObject(cup)) continue;
      const compType = cup.continental ? "continental" : "cup";
      for (const fx of cup.fixtures || []) {
        if (!isPlainObject(fx)) continue;
        if (typeof fx.id === "string") {
          if (seenExtraFxIds.has(fx.id)) continue;
          seenExtraFxIds.add(fx.id);
        }
        extraFixtures.push([fx, compType]);
      }
    }
    const playoffs = safeDict(career, "divisionPlayoffs");
    for (const fx of playoffs.fixtures || []) {
      if (!isPlainObject(fx)) continue;
      if (typeof fx.id === "string") {
        if (seenExtraFxIds.has(fx.id)) continue;
        seenExtraFxIds.add(fx.id);
      }
      extraFixtures.push([fx, "playoff"]);
    }

    for (const [fx, compType] of extraFixtures) {
      const homeId = fx.homeTeamId || fx.homeId;
      const awayId = fx.awayTeamId || fx.awayId;
      if (homeId !== userTeamId && awayId !== userTeamId) continue;
      const isHome = homeId === userTeamId;
      const oppId = isHome ? awayId : homeId;
      const oppObj = teamsById[oppId] || {};
      const oppName = oppObj.name !== undefined ? oppObj.name : oppId;
      if (fx.played === true) {
        recentResults.push(buildRecentResultRow(fx, isHome, oppId, compType));
      } else if ((fx.date || "") >= calendarDate) {
        upcomingPairs.push([
          {
            date: getOrNull(fx, "date"),
            matchday: getOrNull(fx, "matchday"),
            round: getOrNull(fx, "round"),
            home: isHome,
            opponent: oppName,
            opponentId: oppId,
            leagueId: getOrNull(fx, "leagueId"),
            competitionType: compType,
            cupStage: getOrNull(fx, "cupStage"),
          },
          fx,
        ]);
      }
    }

    upcomingPairs.sort((a, b) => {
      const c1 = cmpStr(a[0].date || "", b[0].date || "");
      if (c1 !== 0) return c1;
      const c2 = cmpStr(a[0].competitionType || "", b[0].competitionType || "");
      if (c2 !== 0) return c2;
      return cmpStr(a[0].opponent || "", b[0].opponent || "");
    });
    const upcoming = upcomingPairs.map((pair) => pair[0]);
    recentResults.sort((a, b) => {
      const c1 = cmpStr(b.date || "", a.date || "");
      if (c1 !== 0) return c1;
      return cmpStr(b.competitionType || "", a.competitionType || "");
    });

    let nextMatchPreview = null;
    if (upcomingPairs.length) {
      const [nextRow, nextRaw] = upcomingPairs[0];
      const userTeam = teamsById[userTeamId] || {};
      const rivalsSet = new Set(Array.isArray(userTeam.rivals) ? userTeam.rivals : []);
      const refsById = {};
      for (const r of career.referees || []) {
        if (isPlainObject(r) && Object.prototype.hasOwnProperty.call(r, "id")) {
          refsById[r.id] = r;
        }
      }
      const refId = getOrNull(nextRaw, "refereeId");
      const refObj = refId ? refsById[refId] : null;
      let refereeInfo = null;
      if (refObj) {
        refereeInfo = {
          id: getOrNull(refObj, "id"),
          name: getOrNull(refObj, "name"),
          strictness: isNumber(refObj.strictness) ? pyRound(refObj.strictness, 2) : null,
          tolerance: isNumber(refObj.tolerance) ? pyRound(refObj.tolerance, 2) : null,
          advantage: isNumber(refObj.advantage) ? pyRound(refObj.advantage, 2) : null,
        };
      }
      let rawPitch = getOrNull(nextRaw, "pitch");
      if (!isNumber(rawPitch)) {
        const teamPitch = safeDict(userTeam, "pitch").wear;
        rawPitch = nextRow.home && isNumber(teamPitch) ? teamPitch : null;
      }
      const daysToFollowing =
        upcoming.length >= 2 ? daysBetween(nextRow.date, upcoming[1].date) : null;
      nextMatchPreview = {
        date: nextRow.date,
        opponent: nextRow.opponent,
        opponentId: nextRow.opponentId,
        home: nextRow.home,
        competitionType: nextRow.competitionType,
        cupStage: nextRow.cupStage,
        isDerby: rivalsSet.has(nextRow.opponentId),
        daysUntil: daysBetween(calendarDate, nextRow.date),
        daysToFollowing,
        weather: getOrNull(nextRaw, "weather"),
        temp: getOrNull(nextRaw, "temp"),
        wind: getOrNull(nextRaw, "wind"),
        pitchWear: isNumber(rawPitch) ? pyRound(rawPitch, 3) : null,
        behindClosedDoors: Boolean(nextRaw.behindClosedDoors),
        ticketsSold: getOrNull(nextRaw, "ticketsSold"),
        referee: refereeInfo,
      };
    }

    const standingsRows = Object.values(standingsAcc);
    standingsRows.sort((a, b) => {
      if (a.PTS !== b.PTS) return b.PTS - a.PTS;
      const gdA = a.GF - a.GA;
      const gdB = b.GF - b.GA;
      if (gdA !== gdB) return gdB - gdA;
      if (a.GF !== b.GF) return b.GF - a.GF;
      return cmpStr(a.team, b.team);
    });

    let userStanding = null;
    for (let i = 0; i < standingsRows.length; i++) {
      const row = standingsRows[i];
      row.rank = i + 1;
      row.GD = row.GF - row.GA;
      if (row.teamId === userTeamId) {
        userStanding = row;
      }
    }

    const playedMatchesCount = standingsRows.length
      ? Math.max(...standingsRows.map((s) => s.P))
      : 0;

    return [
      {
        userRow: userStanding,
        tableTop: standingsRows.slice(0, 8),
        tableBottom: standingsRows.length > 8 ? standingsRows.slice(-3) : [],
        playedMatchesCount,
      },
      recentResults.slice(0, 10),
      upcoming.slice(0, 6),
      nextMatchPreview,
    ];
  }

  function makeSplitBucket() {
    return {
      P: 0,
      W: 0,
      D: 0,
      L: 0,
      GF: 0,
      GA: 0,
      xGF: 0.0,
      xGA: 0.0,
      xgMatches: 0,
    };
  }

  function finalizeSplitBucket(raw) {
    const p = raw.P;
    const ppg = p > 0 ? pyRound((raw.W * 3 + raw.D) / p, 2) : 0.0;
    const hasXg = raw.xgMatches > 0;
    const xgf = hasXg ? pyRound(raw.xGF, 2) : null;
    const xga = hasXg ? pyRound(raw.xGA, 2) : null;
    const gaDiff = hasXg ? pyRound(raw.GA - raw.xGA, 2) : null;
    return {
      P: p,
      W: raw.W,
      D: raw.D,
      L: raw.L,
      GF: raw.GF,
      GA: raw.GA,
      xGF: xgf,
      xGA: xga,
      gaDiff,
      ppg,
    };
  }

  function analyzeSeasonPerformance(career, userTeamId, userLeagueId, teamsById, playersMap) {
    if (!userLeagueId) return [null, []];

    const standingsAcc = {};
    const teamShotsAcc = {};
    const userFixtures = [];

    for (const fx of career.fixtures || []) {
      if (!isPlainObject(fx) || fx.played !== true) continue;
      if (getOrNull(fx, "leagueId") !== userLeagueId) continue;
      const homeId = fx.homeTeamId || fx.homeId;
      const awayId = fx.awayTeamId || fx.awayId;
      if (!homeId || !awayId) continue;

      const [homeScore, awayScore, homeXg, awayXg] = parseFixtureScoreXg(fx);
      const hStats = safeDict(fx, "homeStats");
      const aStats = safeDict(fx, "awayStats");

      const sides = [
        [homeId, homeScore, awayScore, homeXg, awayXg, aStats],
        [awayId, awayScore, homeScore, awayXg, homeXg, hStats],
      ];
      for (const [sideId, gf, ga, xgf, xga, oppStats] of sides) {
        if (!standingsAcc[sideId]) {
          const teamObj = teamsById[sideId] || {};
          standingsAcc[sideId] = {
            teamId: sideId,
            team: teamObj.name !== undefined ? teamObj.name : sideId,
            P: 0,
            W: 0,
            D: 0,
            L: 0,
            GF: 0,
            GA: 0,
            PTS: 0,
            xGF: 0.0,
            xGA: 0.0,
            xgMatches: 0,
          };
        }
        const row = standingsAcc[sideId];
        row.P += 1;
        row.GF += gf;
        row.GA += ga;
        if (xgf != null && xga != null) {
          row.xGF = pyRound(row.xGF + xgf, 2);
          row.xGA = pyRound(row.xGA + xga, 2);
          row.xgMatches += 1;
        }
        if (gf > ga) {
          row.W += 1;
          row.PTS += 3;
        } else if (gf === ga) {
          row.D += 1;
          row.PTS += 1;
        } else {
          row.L += 1;
        }

        const oppSot = oppStats.shotsOnTarget;
        if (isNumber(oppSot)) {
          if (!teamShotsAcc[sideId]) teamShotsAcc[sideId] = { ga: 0, sot: 0 };
          teamShotsAcc[sideId].ga += ga;
          teamShotsAcc[sideId].sot += Math.trunc(oppSot);
        }
      }

      if (homeId === userTeamId || awayId === userTeamId) {
        userFixtures.push(fx);
      }
    }

    if (!userFixtures.length || !standingsAcc[userTeamId]) {
      return [null, []];
    }

    userFixtures.sort((a, b) => {
      const da = cmpStr(a.date || "", b.date || "");
      if (da !== 0) return da;
      const ma = typeof a.matchday === "number" && Number.isInteger(a.matchday) ? a.matchday : 0;
      const mb = typeof b.matchday === "number" && Number.isInteger(b.matchday) ? b.matchday : 0;
      if (ma !== mb) return ma - mb;
      return cmpStr(a.id || "", b.id || "");
    });

    const standingsRows = Object.values(standingsAcc);
    standingsRows.sort((a, b) => {
      if (a.PTS !== b.PTS) return b.PTS - a.PTS;
      const gdA = a.GF - a.GA;
      const gdB = b.GF - b.GA;
      if (gdA !== gdB) return gdB - gdA;
      if (a.GF !== b.GF) return b.GF - a.GF;
      return cmpStr(a.team, b.team);
    });
    const rankByTeam = {};
    for (let i = 0; i < standingsRows.length; i++) {
      rankByTeam[standingsRows[i].teamId] = i + 1;
    }

    const leagueSize = standingsRows.length;
    const userRow = standingsAcc[userTeamId];
    const actualRank = rankByTeam[userTeamId] != null ? rankByTeam[userTeamId] : null;
    const hasXg = userRow.xgMatches > 0;

    let xgdRank = null;
    let xgfRank = null;
    let xgaRank = null;
    if (hasXg) {
      const xgTeams = standingsRows.filter((r) => r.xgMatches > 0);
      const byXgd = xgTeams.slice().sort((a, b) => {
        const da = a.xGF - a.xGA;
        const db = b.xGF - b.xGA;
        if (da !== db) return db - da;
        if (a.xGF !== b.xGF) return b.xGF - a.xGF;
        return cmpStr(a.team, b.team);
      });
      const byXgf = xgTeams.slice().sort((a, b) => (a.xGF !== b.xGF ? b.xGF - a.xGF : cmpStr(a.team, b.team)));
      const byXga = xgTeams.slice().sort((a, b) => (a.xGA !== b.xGA ? a.xGA - b.xGA : cmpStr(a.team, b.team)));
      const iXgd = byXgd.findIndex((r) => r.teamId === userTeamId);
      const iXgf = byXgf.findIndex((r) => r.teamId === userTeamId);
      const iXga = byXga.findIndex((r) => r.teamId === userTeamId);
      xgdRank = iXgd >= 0 ? iXgd + 1 : null;
      xgfRank = iXgf >= 0 ? iXgf + 1 : null;
      xgaRank = iXga >= 0 ? iXga + 1 : null;
    }

    const srEntries = [];
    for (const [tid, st] of Object.entries(teamShotsAcc)) {
      if (st.sot > 0) {
        const sr = ((st.sot - st.ga) / st.sot) * 100.0;
        srEntries.push([sr, tid]);
      }
    }
    srEntries.sort((a, b) => {
      if (a[0] !== b[0]) return b[0] - a[0];
      const ta = standingsAcc[a[1]] ? standingsAcc[a[1]].team : a[1];
      const tb = standingsAcc[b[1]] ? standingsAcc[b[1]].team : b[1];
      return cmpStr(ta, tb);
    });
    const srIdx = srEntries.findIndex((e) => e[1] === userTeamId);
    const saveRateRank = srIdx >= 0 ? srIdx + 1 : null;
    const leagueAvgSr = srEntries.length
      ? pyRound(srEntries.reduce((sum, e) => sum + e[0], 0) / srEntries.length, 1)
      : null;

    const userSquad = Array.isArray(playersMap[userTeamId]) ? playersMap[userTeamId] : [];
    const userGks = userSquad.filter(
      (p) => isPlainObject(p) && p.id && roleGroup(roleCode(p)) === "GK"
    );
    const gkAcc = {};

    const homeBucket = makeSplitBucket();
    const awayBucket = makeSplitBucket();
    const tierCut1 = Math.floor((leagueSize + 2) / 3);
    const tierCut2 = Math.floor((2 * leagueSize + 2) / 3);
    const tierBuckets = {
      top: { label: `Top ${tierCut1}`, P: 0, W: 0, D: 0, L: 0 },
      mid: { label: `Mid (#${tierCut1 + 1}-#${tierCut2})`, P: 0, W: 0, D: 0, L: 0 },
      bottom: { label: `Bottom ${leagueSize - tierCut2}`, P: 0, W: 0, D: 0, L: 0 },
    };

    const formAcc = {};
    let prevForm = null;
    let switchCount = 0;

    let longestWin = 0;
    let curWin = 0;
    let longestUnbeaten = 0;
    let curUnbeaten = 0;
    let longestWinless = 0;
    let curWinless = 0;
    let blownLeads = 0;
    let wonXgNoWin = 0;
    let wonXgLost = 0;
    let lateGoalsConceded = 0;
    let totalGoalEventsConceded = 0;

    let shotsFor = 0;
    let shotsAgainst = 0;
    let sotFor = 0;
    let sotAgainst = 0;
    let gaWithStats = 0;
    let possSum = 0.0;
    let possCount = 0;

    for (const fx of userFixtures) {
      const homeId = fx.homeTeamId || fx.homeId;
      const awayId = fx.awayTeamId || fx.awayId;
      const isHome = homeId === userTeamId;
      const sideKey = isHome ? "home" : "away";
      const oppId = isHome ? awayId : homeId;

      const [homeScore, awayScore, homeXg, awayXg] = parseFixtureScoreXg(fx);
      const gf = isHome ? homeScore : awayScore;
      const ga = isHome ? awayScore : homeScore;
      const xgf = isHome ? homeXg : awayXg;
      const xga = isHome ? awayXg : homeXg;
      const res = gf > ga ? "W" : (gf === ga ? "D" : "L");

      if (res === "W") {
        curWin += 1;
        curUnbeaten += 1;
        curWinless = 0;
      } else if (res === "D") {
        curWin = 0;
        curUnbeaten += 1;
        curWinless += 1;
      } else {
        curWin = 0;
        curUnbeaten = 0;
        curWinless += 1;
      }
      if (curWin > longestWin) longestWin = curWin;
      if (curUnbeaten > longestUnbeaten) longestUnbeaten = curUnbeaten;
      if (curWinless > longestWinless) longestWinless = curWinless;

      if (xgf != null && xga != null && xgf - xga >= 0.3 && res !== "W") {
        wonXgNoWin += 1;
        if (res === "L") wonXgLost += 1;
      }

      const bucket = isHome ? homeBucket : awayBucket;
      bucket.P += 1;
      bucket[res] += 1;
      bucket.GF += gf;
      bucket.GA += ga;
      if (xgf != null && xga != null) {
        bucket.xGF = pyRound(bucket.xGF + xgf, 2);
        bucket.xGA = pyRound(bucket.xGA + xga, 2);
        bucket.xgMatches += 1;
      }

      const oppRank = oppId ? rankByTeam[oppId] : null;
      if (oppRank != null && leagueSize >= 6) {
        const tKey = oppRank <= tierCut1 ? "top" : (oppRank <= tierCut2 ? "mid" : "bottom");
        tierBuckets[tKey].P += 1;
        tierBuckets[tKey][res] += 1;
      }

      const hStats = safeDict(fx, "homeStats");
      const aStats = safeDict(fx, "awayStats");
      const usS = isHome ? hStats : aStats;
      const oppS = isHome ? aStats : hStats;
      if (!isEmptyObj(usS) && !isEmptyObj(oppS)) {
        if (isNumber(usS.shots)) shotsFor += Math.trunc(usS.shots);
        if (isNumber(oppS.shots)) shotsAgainst += Math.trunc(oppS.shots);
        if (isNumber(usS.shotsOnTarget)) sotFor += Math.trunc(usS.shotsOnTarget);
        if (isNumber(oppS.shotsOnTarget)) {
          sotAgainst += Math.trunc(oppS.shotsOnTarget);
          gaWithStats += ga;
        }
        if (isNumber(usS.possession)) {
          possSum += Number(usS.possession);
          possCount += 1;
        }
      }

      const ratingsMap = safeDict(fx, "playerRatings");
      const minutesMap = safeDict(fx, "playerMinutes");
      const oppSotVal = !isEmptyObj(oppS) ? oppS.shotsOnTarget : null;
      for (const gk of userGks) {
        const gid = gk.id;
        const playedGk =
          Object.prototype.hasOwnProperty.call(ratingsMap, gid) ||
          (isNumber(minutesMap[gid]) && minutesMap[gid] > 0);
        if (!playedGk) continue;
        if (!gkAcc[gid]) {
          gkAcc[gid] = {
            playerId: gid,
            name: gk.name !== undefined ? gk.name : gid,
            rating: getOrNull(gk, "rating"),
            matches: 0,
            ga: 0,
            xGA: 0.0,
            xgMatches: 0,
            sotAgainst: 0,
            gaWithStats: 0,
            ratSum: 0.0,
            ratCount: 0,
          };
        }
        const grec = gkAcc[gid];
        grec.matches += 1;
        grec.ga += ga;
        if (xga != null) {
          grec.xGA = pyRound(grec.xGA + xga, 2);
          grec.xgMatches += 1;
        }
        if (isNumber(oppSotVal)) {
          grec.sotAgainst += Math.trunc(oppSotVal);
          grec.gaWithStats += ga;
        }
        const rval = ratingsMap[gid];
        if (isNumber(rval)) {
          grec.ratSum += Number(rval);
          grec.ratCount += 1;
        }
      }

      if (Array.isArray(fx.events)) {
        let myG = 0;
        let oppG = 0;
        let led = false;
        for (const ev of fx.events) {
          if (!isPlainObject(ev)) continue;
          if (ev.type === "GOAL" || ev.type === "PENALTY_GOAL" || ev.type === "OWN_GOAL") {
            if (ev.teamId === userTeamId) {
              myG += 1;
              if (myG > oppG) led = true;
            } else {
              oppG += 1;
              totalGoalEventsConceded += 1;
              if (isNumber(ev.minute) && ev.minute >= 75) {
                lateGoalsConceded += 1;
              }
            }
          }
        }
        if (led && res !== "W") blownLeads += 1;
      }

      const obSide = safeDict(safeDict(fx, "openingBoard"), sideKey);
      const shapesRaw = safeDict(fx, "shapes");
      const shape = obSide.withBall || shapesRaw[sideKey];
      if (typeof shape === "string" && shape) {
        if (prevForm != null && shape !== prevForm) switchCount += 1;
        prevForm = shape;
        if (!formAcc[shape]) formAcc[shape] = makeSplitBucket();
        const fb = formAcc[shape];
        fb.P += 1;
        fb[res] += 1;
        fb.GF += gf;
        fb.GA += ga;
        if (xgf != null && xga != null) {
          fb.xGF = pyRound(fb.xGF + xgf, 2);
          fb.xGA = pyRound(fb.xGA + xga, 2);
          fb.xgMatches += 1;
        }
      }
    }

    const goalkeepersOut = Object.values(gkAcc)
      .sort((a, b) => (a.matches !== b.matches ? b.matches - a.matches : cmpStr(a.name, b.name)))
      .map((grec) => {
        const hasGkXg = grec.xgMatches > 0;
        const srVal =
          grec.sotAgainst > 0
            ? pyRound(((grec.sotAgainst - grec.gaWithStats) / grec.sotAgainst) * 100.0, 1)
            : null;
        return {
          playerId: grec.playerId,
          name: grec.name,
          rating: grec.rating,
          matches: grec.matches,
          ga: grec.ga,
          xGA: hasGkXg ? pyRound(grec.xGA, 2) : null,
          gaDiff: hasGkXg ? pyRound(grec.ga - grec.xGA, 2) : null,
          sotAgainst: grec.sotAgainst,
          saveRatePct: srVal,
          avgRating: grec.ratCount > 0 ? pyRound(grec.ratSum / grec.ratCount, 2) : null,
        };
      });

    const formationsOut = Object.entries(formAcc)
      .sort((a, b) => (a[1].P !== b[1].P ? b[1].P - a[1].P : cmpStr(a[0], b[0])))
      .map(([shape, fb]) => {
        const finFb = finalizeSplitBucket(fb);
        return {
          formation: shape,
          matches: finFb.P,
          W: finFb.W,
          D: finFb.D,
          L: finFb.L,
          ppg: finFb.ppg,
          GF: finFb.GF,
          GA: finFb.GA,
          xGF: finFb.xGF,
          xGA: finFb.xGA,
          gaDiff: finFb.gaDiff,
        };
      });

    const homeFin = finalizeSplitBucket(homeBucket);
    const awayFin = finalizeSplitBucket(awayBucket);

    let vsTiersOut = null;
    if (leagueSize >= 6) {
      vsTiersOut = {};
      for (const k of ["top", "mid", "bottom"]) {
        const tb = tierBuckets[k];
        const p = tb.P;
        vsTiersOut[k] = {
          label: tb.label,
          P: p,
          W: tb.W,
          D: tb.D,
          L: tb.L,
          ppg: p > 0 ? pyRound((tb.W * 3 + tb.D) / p, 2) : 0.0,
        };
      }
    }

    const saveRatePct =
      sotAgainst > 0 ? pyRound(((sotAgainst - gaWithStats) / sotAgainst) * 100.0, 1) : null;
    const avgPoss = possCount > 0 ? pyRound(possSum / possCount, 1) : null;

    const gfTotal = userRow.GF;
    const gaTotal = userRow.GA;
    const xgfTotal = hasXg ? pyRound(userRow.xGF, 2) : null;
    const xgaTotal = hasXg ? pyRound(userRow.xGA, 2) : null;
    const gfDiff = hasXg ? pyRound(gfTotal - userRow.xGF, 2) : null;
    const gaDiff = hasXg ? pyRound(gaTotal - userRow.xGA, 2) : null;
    const xgdVal = hasXg ? pyRound(userRow.xGF - userRow.xGA, 2) : null;

    const perfFlags = [];
    const perfActions = [];
    const playedN = userFixtures.length;

    if (
      playedN >= 5 &&
      sotAgainst >= 15 &&
      saveRatePct != null &&
      leagueAvgSr != null &&
      saveRatePct <= leagueAvgSr - 5.0 &&
      gaDiff != null &&
      gaDiff >= 4.0
    ) {
      const rankTxt = saveRateRank != null ? `#${saveRateRank}/${srEntries.length}, ` : "";
      const msg = `Shot-Stopping Leak: ${pyFloatStr(saveRatePct)}% save rate vs ${pyFloatStr(leagueAvgSr)}% league avg (${rankTxt}+${pyFloatStr(gaDiff)} GA over xGA)`;
      perfFlags.push(msg);
      perfActions.push({
        id: "perf:save-rate-leak",
        tag: "Tactics",
        severity: "warn",
        title: msg,
        desc: "Upgrade or rotate goalkeeper, put a high-upside GK on Individual Focus, and reduce open counter chances.",
      });
    }

    if (
      homeFin.P >= 4 &&
      awayFin.P >= 4 &&
      homeFin.ppg - awayFin.ppg >= 0.65 &&
      awayFin.gaDiff != null &&
      awayFin.gaDiff >= 4.0
    ) {
      const msg = `Away Vulnerability: ${awayFin.W}W-${awayFin.D}D-${awayFin.L}L away (${pyFloatStr(awayFin.ppg)} PPG, +${pyFloatStr(awayFin.gaDiff)} GA over xGA) vs ${pyFloatStr(homeFin.ppg)} PPG at home`;
      perfFlags.push(msg);
      perfActions.push({
        id: "perf:away-collapse",
        tag: "Tactics",
        severity: "warn",
        title: msg,
        desc: "Use a more conservative Plan B away from home (mid block / holding fullback) to cut transition goals.",
      });
    }

    if (playedN >= 8 && switchCount >= 4) {
      const msg = `Formation Churn: ${switchCount} mid-season shape switches across ${formationsOut.length} formations — hurts tactical familiarity`;
      perfFlags.push(msg);
      perfActions.push({
        id: "perf:formation-churn",
        tag: "Tactics",
        severity: "info",
        title: msg,
        desc: "Stick to one primary formation and one neighboring Plan B so pattern familiarity stays high.",
      });
    }

    const diagnostics = {
      played: playedN,
      actualRank,
      leagueSize,
      xgdRank,
      xgfRank,
      xgaRank,
      gf: gfTotal,
      ga: gaTotal,
      xGF: xgfTotal,
      xGA: xgaTotal,
      gfDiff,
      gaDiff,
      xGD: xgdVal,
      shotStopping: {
        shotsFor,
        shotsAgainst,
        sotFor,
        sotAgainst,
        avgPossession: avgPoss,
        saveRatePct,
        leagueAvgSaveRatePct: leagueAvgSr,
        saveRateRank,
        saveRateLeagueSize: srEntries.length,
        goalkeepers: goalkeepersOut,
      },
      streaks: {
        longestWin,
        longestUnbeaten,
        longestWinless,
        blownLeads,
        wonXgNoWin,
        wonXgLost,
        lateGoalsConceded,
        totalGoalEventsConceded,
      },
      homeAway: {
        home: homeFin,
        away: awayFin,
      },
      vsTiers: vsTiersOut,
      formations: {
        switchCount,
        breakdown: formationsOut,
      },
      flags: perfFlags,
    };
    return [diagnostics, perfActions];
  }

  function resolveSlotCoords(slotObj) {
    const rawX = getOrNull(slotObj, "x");
    const rawY = getOrNull(slotObj, "y");
    if (isNumber(rawX) && isNumber(rawY)) return [rawX, rawY];
    const width = getOrNull(slotObj, "width");
    const depth = getOrNull(slotObj, "depth");
    if (isNumber(width) && isNumber(depth)) {
      const mappedY = pyRound(Math.max(0.11, Math.min(0.88, 0.90 - depth * 1.1)), 4);
      return [pyRound(width, 4), mappedY];
    }
    return [rawX, rawY];
  }

  function playerSuspendedMatches(player) {
    let susp = player.suspendedMatches || 0;
    const disc = safeDict(player, "discipline");
    for (const compData of Object.values(disc)) {
      if (isPlainObject(compData)) {
        const ml = compData.matchesLeft || 0;
        if (ml > susp) susp = ml;
      }
    }
    return susp;
  }

  function playerInjuredWeeks(player) {
    const iw = player.injuredWeeks || 0;
    const inj = safeDict(player, "injury");
    const wr = inj.weeksRemaining || 0;
    return Math.max(iw, wr);
  }

  function analyzeTactics(career, team, squadRaw, teamsById, playersMap, nextOpponentId, nextMatchPreview) {
    const tactics = safeDict(career, "tactics");
    const pidToPlayer = {};
    const pidToName = {};
    for (const p of squadRaw) {
      pidToPlayer[p.id] = p;
      pidToName[p.id] = p.name;
    }
    const slots = Array.isArray(tactics.slots) ? tactics.slots : [];
    const outSlots = Array.isArray(tactics.outSlots) ? tactics.outSlots : [];
    const slotRoles = Array.isArray(tactics.slotRoles) ? tactics.slotRoles : [];

    const lineupSummary = [];
    const tacticalFlags = [];
    const structuredActions = [];

    const lineup = Array.isArray(tactics.lineup) ? tactics.lineup : [];
    const bench = Array.isArray(tactics.bench) ? tactics.bench : [];
    const lineupSet = new Set(lineup);
    for (let i = 0; i < lineup.length; i++) {
      const pid = lineup[i];
      const slotObj = i < slots.length && isPlainObject(slots[i]) ? slots[i] : {};
      const outSlotObj = i < outSlots.length && isPlainObject(outSlots[i]) ? outSlots[i] : {};
      const slotPos = getOrNull(slotObj, "role");
      const slotInst = i < slotRoles.length ? (slotRoles[i] === undefined ? null : slotRoles[i]) : null;
      const [slotX, slotY] = resolveSlotCoords(slotObj);
      const player = pidToPlayer[pid];
      const rowInfo = {
        slot: slotPos,
        slotInstruction: slotInst,
        slotX,
        slotY,
        playerId: pid,
        playerName: player ? getOrNull(player, "name") : pid,
      };
      if (player) {
        const naturalRoles = new Set([getOrNull(player, "role"), ...(player.altRoles || [])]);
        const accepted = SLOT_TO_ROLES[slotPos || ""] || new Set();
        let isNatural = true;
        if (accepted.size > 0) {
          isNatural = false;
          for (const r of naturalRoles) {
            if (accepted.has(r)) {
              isNatural = true;
              break;
            }
          }
        }
        const rawEnergy = getOrNull(player, "energy");
        const energyVal = rawEnergy != null ? pyRound(rawEnergy) : null;
        const isFatigued = energyVal != null && energyVal < FATIGUE_THRESHOLD;
        const injWeeks = playerInjuredWeeks(player);
        const suspMatches = playerSuspendedMatches(player);
        const isUnavailable = injWeeks > 0 || suspMatches > 0;
        Object.assign(rowInfo, {
          naturalRole: getOrNull(player, "role"),
          altRoles: Array.isArray(player.altRoles) ? player.altRoles : [],
          foot: getOrNull(player, "foot"),
          weakFoot: getOrNull(player, "weakFoot"),
          rating: getOrNull(player, "rating"),
          potential: getOrNull(player, "potential"),
          energy: energyVal,
          injuredWeeks: injWeeks,
          suspendedMatches: suspMatches,
          isNaturalFit: isNatural,
          isFatigued,
          isUnavailable,
        });

        if (injWeeks > 0) {
          const injType = getOrNull(safeDict(player, "injury"), "type");
          const detail = injType ? `${injType}, ${injWeeks}w` : `${injWeeks}w`;
          const msg = `Unavailable Starter: ${player.name} injured (${detail})`;
          tacticalFlags.push(msg);
          structuredActions.push({
            id: `tac:unavailable:${slugify(player.name)}`,
            tag: "Tactics",
            severity: "alert",
            title: msg,
            desc: "Replace this injured starter in Tactics -> Starting XI before kick-off.",
          });
        } else if (suspMatches > 0) {
          const msg = `Unavailable Starter: ${player.name} suspended (${suspMatches} match(es))`;
          tacticalFlags.push(msg);
          structuredActions.push({
            id: `tac:unavailable:${slugify(player.name)}`,
            tag: "Tactics",
            severity: "alert",
            title: msg,
            desc: "Replace this suspended starter in Tactics -> Starting XI before kick-off.",
          });
        }

        if (!isNatural) {
          const msg = `OOP: ${player.name} (${getOrNull(player, "role")}) in ${slotPos} slot`;
          tacticalFlags.push(msg);
          structuredActions.push({
            id: `tac:oop:${slugify(player.name)}:${slugify(slotPos || "")}`,
            tag: "Tactics",
            severity: "warn",
            title: msg,
            desc: "Review Tactics -> Starting XI and swap for a natural fit or change formation.",
          });
        }
        if (isFatigued) {
          const msg = `Fatigue: ${player.name} at ${energyVal}% energy`;
          tacticalFlags.push(msg);
          structuredActions.push({
            id: `tac:fatigue:${slugify(player.name)}`,
            tag: "Tactics",
            severity: "alert",
            title: msg,
            desc: "Rotate this starter or schedule a recovery session before the next fixture.",
          });
        }
        const rawMorale = getOrNull(player, "morale");
        const moraleVal = rawMorale != null ? pyRound(rawMorale) : null;
        if (isUnhappyOrListed(player) || (moraleVal != null && moraleVal < 55)) {
          const morTxt = moraleVal != null ? `morale ${moraleVal}` : "unhappy/listed";
          const msg = `Unhappy Starter: ${player.name} in XI (${morTxt})`;
          tacticalFlags.push(msg);
          structuredActions.push({
            id: `tac:unhappy:${slugify(player.name)}`,
            tag: "Tactics",
            severity: "warn",
            title: msg,
            desc: "Consider rotating an unhappy/low-morale starter until morale recovers or a sale is completed.",
          });
        }
        const wIn = isNumber(slotObj.width) ? slotObj.width : slotObj.x;
        const wOut = isNumber(outSlotObj.width) ? outSlotObj.width : outSlotObj.x;
        if (
          isNumber(wIn) &&
          isNumber(wOut) &&
          Math.abs(wIn - 0.5) >= 0.2 &&
          Math.abs(wOut - 0.5) >= 0.2 &&
          (wIn - 0.5) * (wOut - 0.5) < 0
        ) {
          const outPos = getOrNull(outSlotObj, "role") || "opposite flank";
          const msg = `Crossed Flanks: ${player.name} shifts ${slotPos} -> ${outPos} out of possession`;
          tacticalFlags.push(msg);
          structuredActions.push({
            id: `tac:crossed:${slugify(player.name)}`,
            tag: "Tactics",
            severity: "warn",
            title: msg,
            desc: "Align in-possession and out-of-possession wide slots so players do not swap flanks on transitions.",
          });
        }
        if (slotInst && (slotPos === "LW" || slotPos === "RW")) {
          const foot = getOrNull(player, "foot");
          const weakFoot = player.weakFoot || 0;
          if (String(slotInst).includes("insideForward") && weakFoot < 4) {
            if ((slotPos === "LW" && foot === "L") || (slotPos === "RW" && foot === "R")) {
              const msg = `Footedness: ${player.name} (${foot}-ft) as insideForward on ${slotPos} — consider winger/touchline`;
              tacticalFlags.push(msg);
              structuredActions.push({
                id: `tac:foot:${slugify(player.name)}:${slotPos.toLowerCase()}`,
                tag: "Tactics",
                severity: "warn",
                title: msg,
                desc: "Match wide player role instruction to their stronger foot.",
              });
            }
          }
          if (String(slotInst).includes("touchline") && weakFoot < 4) {
            if ((slotPos === "LW" && foot === "R") || (slotPos === "RW" && foot === "L")) {
              const msg = `Footedness: ${player.name} (${foot}-ft) as touchline winger on ${slotPos} — consider insideForward`;
              tacticalFlags.push(msg);
              structuredActions.push({
                id: `tac:foot:${slugify(player.name)}:${slotPos.toLowerCase()}`,
                tag: "Tactics",
                severity: "warn",
                title: msg,
                desc: "Match wide player role instruction to their stronger foot.",
              });
            }
          }
        }
      }
      lineupSummary.push(rowInfo);
    }

    const styleFit = safeDict(team, "styleFit");
    const fitVal = getOrNull(styleFit, "fit");
    if (isNumber(fitVal) && fitVal < 0.5) {
      const fitPct = pyRound(fitVal * 100);
      const planBStyle = getOrNull(styleFit, "planBStyle");
      const planBFit = getOrNull(styleFit, "planBFit");
      let msg;
      if (planBStyle && isNumber(planBFit) && planBFit >= fitVal + 0.2) {
        msg = `Style Fit Mismatch: ${getOrNull(styleFit, "style")} at ${fitPct}% (Plan B ${planBStyle} is ${pyRound(planBFit * 100)}%)`;
      } else {
        msg = `Low Style Fit: ${getOrNull(styleFit, "style")} at ${fitPct}%`;
      }
      tacticalFlags.push(msg);
      structuredActions.push({
        id: "tac:style-fit",
        tag: "Tactics",
        severity: "warn",
        title: msg,
        desc: "Align your team instructions with your primary style or switch primary style to match your higher-fit Plan B.",
      });
    }

    const captainId = getOrNull(tactics, "captainId");
    const benchSet = new Set(bench);
    if (
      captainId &&
      Object.prototype.hasOwnProperty.call(pidToPlayer, captainId) &&
      !lineupSet.has(captainId) &&
      !benchSet.has(captainId)
    ) {
      const cap = pidToPlayer[captainId];
      if ((cap.injuredWeeks || 0) === 0 && (cap.suspendedMatches || 0) === 0) {
        const msg = `Captain Omitted: ${cap.name} (${getOrNull(cap, "role")}) is healthy but not in matchday squad`;
        tacticalFlags.push(msg);
        structuredActions.push({
          id: `tac:captain-omitted:${slugify(cap.name)}`,
          tag: "Tactics",
          severity: "info",
          title: msg,
          desc: "Include your club captain on the bench/XI or assign captaincy to a regular starter.",
        });
      }
    }

    const oppInst = safeDict(tactics, "opposition");
    if (!isEmptyObj(oppInst) && playersMap && teamsById) {
      const pidToTid = {};
      for (const [tid, plist] of Object.entries(playersMap)) {
        if (!Array.isArray(plist)) continue;
        for (const p of plist) {
          if (isPlainObject(p) && Object.prototype.hasOwnProperty.call(p, "id")) {
            pidToTid[p.id] = tid;
          }
        }
      }
      const userTid = getOrNull(team, "id");
      const staleClubs = [];
      let staleCount = 0;
      for (const oppPid of Object.keys(oppInst)) {
        const oppTid = pidToTid[oppPid];
        if (oppTid && oppTid !== userTid && (!nextOpponentId || oppTid !== nextOpponentId)) {
          staleCount += 1;
          const cname = (teamsById[oppTid] && teamsById[oppTid].name !== undefined) ? teamsById[oppTid].name : oppTid;
          if (!staleClubs.includes(cname)) staleClubs.push(cname);
        }
      }
      if (staleCount > 0) {
        staleClubs.sort(cmpStr);
        const msg = `Stale Opposition Instructions: ${staleCount} player(s) targeted at ${staleClubs.join(", ")}`;
        tacticalFlags.push(msg);
        structuredActions.push({
          id: "tac:stale-opposition",
          tag: "Tactics",
          severity: "info",
          title: msg,
          desc: "Clear old opposition instructions in Tactics -> Opposition before your next match.",
        });
      }
    }

    // Yellow-card accumulation risk across squad
    const disciplineRisks = [];
    for (const player of squadRaw) {
      const disc = safeDict(player, "discipline");
      for (const compId of Object.keys(disc).sort(cmpStr)) {
        const entry = disc[compId];
        if (!isPlainObject(entry)) continue;
        const yellows = entry.yellows || 0;
        const matchesLeft = entry.matchesLeft || 0;
        if (yellows >= YELLOW_RISK_THRESHOLD && matchesLeft === 0) {
          const inXi = lineupSet.has(player.id);
          disciplineRisks.push({
            playerName: getOrNull(player, "name"),
            role: roleCode(player),
            competition: compId,
            yellows,
            inLineup: inXi,
          });
          if (inXi) {
            const msg = `Yellow Card Risk: ${player.name} on ${yellows} yellows (${compId})`;
            tacticalFlags.push(msg);
            structuredActions.push({
              id: `tac:yellows:${slugify(player.name)}:${slugify(compId)}`,
              tag: "Tactics",
              severity: "warn",
              title: msg,
              desc: "Avoid hard tackling or rotate to manage suspension risk.",
            });
          }
        }
      }
    }
    disciplineRisks.sort((a, b) => {
      if (a.yellows !== b.yellows) return b.yellows - a.yellows;
      return cmpStr(a.playerName || "", b.playerName || "");
    });

    // Next-match tactical checks (referee strictness, pitch wear, fixture congestion)
    if (isPlainObject(nextMatchPreview)) {
      const ref = nextMatchPreview.referee;
      const agg = String(tactics.aggression || "").toUpperCase();
      if (
        isPlainObject(ref) &&
        isNumber(ref.strictness) &&
        ref.strictness >= STRICT_REFEREE_THRESHOLD &&
        (agg === "HARD" || agg === "AGGRESSIVE" || agg === "RECKLESS")
      ) {
        const msg = `Strict Referee Risk: ${ref.name || "Referee"} (strictness ${pyRound(ref.strictness * 100)}%) with ${getOrNull(tactics, "aggression")} aggression`;
        tacticalFlags.push(msg);
        structuredActions.push({
          id: "tac:referee-aggression",
          tag: "Tactics",
          severity: "warn",
          title: msg,
          desc: "Dial aggression back to Normal in Tactics to reduce card and penalty risk.",
        });
      }
      const pwear = nextMatchPreview.pitchWear;
      const buildup = String(tactics.buildUp || "").toUpperCase();
      if (isNumber(pwear) && pwear >= PITCH_WEAR_WARN && buildup === "SHORT") {
        const msg = `Heavy Pitch Wear (${pyRound(pwear * 100)}%): short build-up may struggle on worn turf`;
        tacticalFlags.push(msg);
        structuredActions.push({
          id: "tac:pitch-wear",
          tag: "Tactics",
          severity: "info",
          title: msg,
          desc: "Consider a more direct build-up or relay pitch wear into match-day adjustments.",
        });
      }
      const daysNext = nextMatchPreview.daysToFollowing;
      if (typeof daysNext === "number" && Number.isInteger(daysNext) && daysNext >= 0 && daysNext <= CONGESTION_MAX_DAYS) {
        const msg = `Fixture Congestion: only ${daysNext} day(s) between next two matches — plan rotation`;
        tacticalFlags.push(msg);
        structuredActions.push({
          id: "tac:congestion",
          tag: "Tactics",
          severity: "info",
          title: msg,
          desc: "Rotate tired starters and lower pressing/tempo to protect squad energy.",
        });
      }
    }

    // Set-piece taker audit (when abilityProfile.values exist)
    const plans = Array.isArray(tactics.plans) ? tactics.plans : [];
    const planOpen = tactics.planOpen;
    const activePlan =
      typeof planOpen === "number" &&
      Number.isInteger(planOpen) &&
      planOpen >= 0 &&
      planOpen < plans.length &&
      isPlainObject(plans[planOpen])
        ? plans[planOpen]
        : {};
    const setPieceSpecs = [
      ["corners", "Corner", tactics.cornerTakerId || activePlan.cornerTakerId || null, "crossing"],
      ["freeKicks", "Free Kick", tactics.freeKickTakerId || activePlan.freeKickTakerId || null, "freeKick"],
      ["penalties", "Penalty", tactics.penaltyTakerId || activePlan.penaltyTakerId || null, "penalty"],
    ];
    let setPieceAudit = null;
    const spResults = {};
    for (const [keyName, label, takerId, attrKey] of setPieceSpecs) {
      const xiScores = [];
      for (const pid of lineup) {
        const pl = pidToPlayer[pid];
        if (!pl) continue;
        const vals = safeDict(safeDict(pl, "abilityProfile"), "values");
        const v = vals[attrKey];
        if (isNumber(v)) {
          xiScores.push([Number(v), pl.name || pid, pid]);
        }
      }
      if (!xiScores.length && !takerId) continue;
      xiScores.sort((a, b) => (b[0] !== a[0] ? b[0] - a[0] : cmpStr(a[1], b[1])));
      const best = xiScores.length
        ? { playerId: xiScores[0][2], name: xiScores[0][1], score: pyRound(xiScores[0][0]) }
        : null;
      let assigned = null;
      if (takerId) {
        const tp = pidToPlayer[takerId];
        const tVals = tp ? safeDict(safeDict(tp, "abilityProfile"), "values") : {};
        const tScore = tVals[attrKey];
        assigned = {
          playerId: takerId,
          name: Object.prototype.hasOwnProperty.call(pidToName, takerId) ? pidToName[takerId] : takerId,
          score: isNumber(tScore) ? pyRound(tScore) : null,
          inLineup: lineupSet.has(takerId),
        };
        if (best) {
          if (!lineupSet.has(takerId)) {
            const msg = `Set-Piece Taker Not in XI: ${label} taker ${assigned.name} is not starting — top XI option is ${best.name} (${best.score})`;
            tacticalFlags.push(msg);
            structuredActions.push({
              id: `tac:setpiece:${slugify(label)}`,
              tag: "Tactics",
              severity: "info",
              title: msg,
              desc: "Update your set-piece taker in Tactics -> Set Pieces to a regular starter.",
            });
          } else if (assigned.score != null && best.score - assigned.score >= SET_PIECE_GAP_THRESHOLD) {
            const msg = `Suboptimal ${label} Taker: ${assigned.name} (${assigned.score}) vs ${best.name} (${best.score})`;
            tacticalFlags.push(msg);
            structuredActions.push({
              id: `tac:setpiece:${slugify(label)}`,
              tag: "Tactics",
              severity: "info",
              title: msg,
              desc: `Consider assigning ${best.name} to ${label.toLowerCase()} duties in Tactics -> Set Pieces.`,
            });
          }
        }
      }
      spResults[keyName] = { assigned, bestXI: best };
    }
    if (Object.keys(spResults).length) {
      setPieceAudit = spResults;
    }

    // Tactical slider contradiction checks (year-round, including pre-season)
    const tacLine = String(tactics.line || "").toUpperCase();
    const tacDefPlan = String(tactics.defencePlan || "").toUpperCase();
    const tacPress = String(tactics.pressing || "").toUpperCase();
    const tacTempo = String(tactics.tempo || "").toUpperCase();
    const tacBuildup = String(tactics.buildUp || "").toUpperCase();
    const tacAttack = String(tactics.attackPlan || "").toUpperCase();
    const primaryStyle = String(styleFit.style || "").toUpperCase();

    if ((tacLine === "HIGH" || tacDefPlan === "HIGH_BLOCK") && (tacPress === "LOW" || tacPress === "MID")) {
      const lineLbl = tacLine === "HIGH" ? "HIGH line" : "HIGH_BLOCK";
      const msg = `Tactical Exposure: ${lineLbl} paired with ${tacPress} pressing — leaves space in behind without ball pressure`;
      tacticalFlags.push(msg);
      structuredActions.push({
        id: "tac:high-line-mid-press",
        tag: "Tactics",
        severity: "warn",
        title: msg,
        desc: "Raise pressing to HIGH when holding a high line, or drop the defensive line to MID/LOW to cut counter-attacks.",
      });
    }

    const lbAttacking = lineupSummary.some(
      (row) =>
        (row.slot === "LB" || row.slot === "LWB") &&
        typeof row.slotInstruction === "string" &&
        row.slotInstruction.toLowerCase().includes("attack")
    );
    const rbAttacking = lineupSummary.some(
      (row) =>
        (row.slot === "RB" || row.slot === "RWB") &&
        typeof row.slotInstruction === "string" &&
        row.slotInstruction.toLowerCase().includes("attack")
    );
    if (tacLine === "HIGH" && lbAttacking && rbAttacking) {
      const msg = "Flank Exposure: HIGH defensive line with both fullbacks on attack — vulnerable on transitions";
      tacticalFlags.push(msg);
      structuredActions.push({
        id: "tac:high-line-attack-fbs",
        tag: "Tactics",
        severity: "warn",
        title: msg,
        desc: "Set at least one fullback to hold/support or drop the defensive line in away and tough matches.",
      });
    }

    if (primaryStyle === "PRESS" && tacTempo === "SLOW" && (tacBuildup === "SHORT" || tacAttack === "POSITIONAL")) {
      const msg = "Style Clash: PRESS identity paired with SLOW positional build-up — slows transitions after turnovers";
      tacticalFlags.push(msg);
      structuredActions.push({
        id: "tac:style-slider-clash",
        tag: "Tactics",
        severity: "info",
        title: msg,
        desc: "Raise tempo to NORMAL/FAST to punish turnovers, or switch your primary style to POSSESSION.",
      });
    } else if (primaryStyle === "POSSESSION" && tacTempo === "FAST" && tacBuildup === "DIRECT") {
      const msg = "Style Clash: POSSESSION identity paired with FAST direct build-up — gives the ball away too quickly";
      tacticalFlags.push(msg);
      structuredActions.push({
        id: "tac:style-slider-clash",
        tag: "Tactics",
        severity: "info",
        title: msg,
        desc: "Switch build-up toward SHORT/MIXED with calmer tempo, or align primary style with direct play.",
      });
    }

    // Plan B formation familiarity check
    const planBIdx = tactics.planB;
    if (
      typeof planBIdx === "number" &&
      Number.isInteger(planBIdx) &&
      planBIdx >= 0 &&
      planBIdx < plans.length &&
      isPlainObject(plans[planBIdx])
    ) {
      const planBForm = plans[planBIdx].formation;
      const famMap = safeDict(team, "familiarity");
      if (planBForm && planBForm !== tactics.formation) {
        const famVal = famMap[`F:${planBForm}`];
        if (isNumber(famVal) && famVal < PLANB_FAMILIARITY_MIN) {
          const msg = `Low Plan B Familiarity: ${planBForm} at ${pyRound(famVal)}% — schedule match prep before switching`;
          tacticalFlags.push(msg);
          structuredActions.push({
            id: `tac:planb-familiarity:${slugify(planBForm)}`,
            tag: "Tactics",
            severity: "info",
            title: msg,
            desc: "Build familiarity in training or cup/friendly matches before relying on Plan B.",
          });
        }
      }
    }

    const tacticsDigest = {
      formation: getOrNull(tactics, "formation"),
      mentality: getOrNull(tactics, "mentality"),
      aggression: getOrNull(tactics, "aggression"),
      attackPlan: getOrNull(tactics, "attackPlan"),
      defencePlan: getOrNull(tactics, "defencePlan"),
      buildUp: getOrNull(tactics, "buildUp"),
      tempo: getOrNull(tactics, "tempo"),
      line: getOrNull(tactics, "line"),
      width: getOrNull(tactics, "width"),
      pressing: getOrNull(tactics, "pressing"),
      captain:
        captainId != null && Object.prototype.hasOwnProperty.call(pidToName, captainId)
          ? pidToName[captainId]
          : captainId,
      familiarity: getOrNull(team, "familiarity"),
      styleFit: getOrNull(team, "styleFit"),
      lineup: lineupSummary,
      tacticalFlags,
      disciplineRisks,
      setPieceAudit,
      bench: bench.map((pid) =>
        Object.prototype.hasOwnProperty.call(pidToName, pid) ? pidToName[pid] : pid
      ),
      plansCount: plans.length,
    };
    return [tacticsDigest, structuredActions];
  }

  function analyzeGrowth(career, squadRaw, team, nextMatchPreview) {
    const growthRows = [];
    const devFlags = [];
    const structuredActions = [];
    const currentRound = career.currentRound !== undefined ? career.currentRound : 1;

    for (const player of squadRaw) {
      const rating = player.rating || 0;
      const potential = player.potential || 0;
      const seasonStartRating = player.seasonStartRating || rating;
      const history = Array.isArray(player.ratingHistory) ? player.ratingHistory : [];
      const histDelta =
        history.length && isPlainObject(history[0]) && Object.prototype.hasOwnProperty.call(history[0], "r")
          ? rating - history[0].r
          : null;
      const goal = getOrNull(player, "goal");
      const minutes = player.seasonMinutes || 0;
      const potGap = potential - rating;
      const benchStreak = player.consecutiveBenchMatches || 0;
      const rawEnergy = getOrNull(player, "energy");

      growthRows.push({
        name: getOrNull(player, "name"),
        age: getOrNull(player, "age"),
        role: roleCode(player),
        roleGroup: roleGroup(roleCode(player)),
        rating,
        potential,
        potGap,
        isHighUpside: potGap >= POT_GAP_STAR_THRESHOLD,
        seasonDelta: rating - seasonStartRating,
        careerHistoryDelta: histDelta,
        seasonMinutes: minutes,
        apps: player.matchesPlayed || 0,
        formScore: getOrNull(player, "formScore"),
        energy: rawEnergy != null ? pyRound(rawEnergy) : null,
        morale: pyRound(player.morale || 0),
        benchStreak,
        goal,
        trained: getOrNull(player, "trained"),
      });

      const goalTruthy = goal && (!isPlainObject(goal) || Object.keys(goal).length > 0);
      if (goalTruthy && potGap <= 1) {
        const group = isPlainObject(goal) ? getOrNull(goal, "group") : null;
        const progress = isPlainObject(goal) ? getOrNull(goal, "progress") : null;
        const msg = `Capped Focus: ${player.name} (${rating}/${potential}) holds ${group === null ? "None" : group} slot (${progress === null ? "None" : progress}%)`;
        devFlags.push(msg);
        structuredActions.push({
          id: `dev:capped:${slugify(player.name)}`,
          tag: "Growth",
          severity: "warn",
          title: msg,
          desc: "Reassign this individual focus slot to a younger player with high potential gap.",
        });
      }

      if (
        (player.age || 99) <= 22 &&
        potGap >= POT_GAP_STAR_THRESHOLD &&
        currentRound >= 4 &&
        minutes < 180
      ) {
        const msg = `Starved Prospect: ${player.name} (${getOrNull(player, "age")}yo, ${rating}/${potential}) only ${minutes} mins — play, send to reserves, or loan`;
        devFlags.push(msg);
        structuredActions.push({
          id: `dev:starved:${slugify(player.name)}`,
          tag: "Growth",
          severity: "warn",
          title: msg,
          desc: "Give minutes in favourable fixtures, move to reserves, or loan out.",
        });
      }

      if (benchStreak >= 4) {
        const msg = `Bench Streak: ${player.name} benched ${benchStreak} matches straight (morale ${pyRound(player.morale || 0)})`;
        devFlags.push(msg);
        structuredActions.push({
          id: `dev:bench:${slugify(player.name)}`,
          tag: "Growth",
          severity: "warn",
          title: msg,
          desc: "Rotate in or manage playing-time expectations before morale drops.",
        });
      }

      const clauses = safeDict(player, "contractClauses");
      const rolePromise = getOrNull(clauses, "rolePromise");
      const apps = player.matchesPlayed || 0;
      if (
        (rolePromise === "STARTER" || rolePromise === "KEY") &&
        playerInjuredWeeks(player) === 0 &&
        (benchStreak >= 3 || (currentRound >= 5 && apps < currentRound * 0.45))
      ) {
        const msg = `Role Promise Risk: ${player.name} promised ${rolePromise} (${apps} apps, bench streak ${benchStreak})`;
        devFlags.push(msg);
        structuredActions.push({
          id: `dev:role-promise:${slugify(player.name)}`,
          tag: "Growth",
          severity: "warn",
          title: msg,
          desc: "Increase playing time or adjust squad role expectations before morale breaks.",
        });
      }
    }

    // Youth mentoring tracker
    const pidToName = {};
    for (const p of squadRaw) {
      if (isPlainObject(p)) pidToName[p.id] = p.name;
    }
    const mentoring = [];
    for (const player of squadRaw) {
      const yp = player.youthPlan;
      if (isPlainObject(yp) && Object.keys(yp).length > 0) {
        const mentorId = getOrNull(yp, "mentorId");
        mentoring.push({
          playerName: getOrNull(player, "name"),
          age: getOrNull(player, "age"),
          role: roleCode(player),
          kind: getOrNull(yp, "kind"),
          mentorName:
            mentorId != null && Object.prototype.hasOwnProperty.call(pidToName, mentorId)
              ? pidToName[mentorId]
              : mentorId,
          share: getOrNull(yp, "share"),
          since: getOrNull(yp, "since"),
        });
      }
    }
    mentoring.sort((a, b) => cmpStr(a.playerName || "", b.playerName || ""));

    if (!mentoring.length) {
      const seniorGroups = new Set();
      for (const p of squadRaw) {
        if ((p.age || 0) >= 26) seniorGroups.add(roleGroup(roleCode(p)));
      }
      const eligibleU21s = squadRaw.filter(
        (p) =>
          (p.age || 99) <= 20 &&
          (p.potential || 0) - (p.rating || 0) >= POT_GAP_STAR_THRESHOLD &&
          seniorGroups.has(roleGroup(roleCode(p)))
      );
      if (eligibleU21s.length) {
        const msg = `Youth Mentoring Unused: ${eligibleU21s.length} high-upside U21(s) have no mentor assigned`;
        devFlags.push(msg);
        structuredActions.push({
          id: "dev:mentoring-available",
          tag: "Growth",
          severity: "info",
          title: msg,
          desc: "Pair promising U21 players with experienced veterans in Training -> Youth Plan.",
        });
      }
    }

    const activeFocusCount = growthRows.filter(
      (row) => row.goal && (!isPlainObject(row.goal) || Object.keys(row.goal).length > 0)
    ).length;

    if (activeFocusCount < MIN_FOCUS_SLOTS && squadRaw.length >= MIN_FOCUS_SLOTS) {
      const msg = `Open Focus Slots: ${activeFocusCount}/${MIN_FOCUS_SLOTS} active — assign high-potential youngsters`;
      devFlags.push(msg);
      structuredActions.push({
        id: "dev:open-focus-slots",
        tag: "Growth",
        severity: "info",
        title: msg,
        desc: "Open Training -> Individual Focus and fill empty development slots.",
      });
    }

    // Training focus imbalance, injury risk & stuck recovery template
    const training = isPlainObject(team) ? safeDict(team, "training") : {};
    const focus = safeDict(training, "focus");
    const numFocus = {};
    for (const [k, v] of Object.entries(focus)) {
      if (isNumber(v)) numFocus[k] = Number(v);
    }
    const focusVals = Object.values(numFocus);
    let neglectedGroups = [];
    if (focusVals.length >= 4) {
      const maxV = Math.max(...focusVals);
      const minV = Math.min(...focusVals);
      const neglected = Object.keys(numFocus)
        .filter((k) => numFocus[k] < 0.35)
        .sort(cmpStr);
      if (neglected.length && (maxV >= 0.7 || maxV - minV >= 0.35)) {
        neglectedGroups = neglected;
        const msg = `Neglected Training Focus: ${neglected.join(", ")} below 35% (peak ${pyRound(maxV * 100)}%)`;
        devFlags.push(msg);
        structuredActions.push({
          id: "dev:training-focus",
          tag: "Growth",
          severity: "warn",
          title: msg,
          desc: "Rebalance weekly training sessions in Training to lift neglected focus groups.",
        });
      }
    }

    const facTraining = isPlainObject(team)
      ? safeDict(safeDict(team, "facilities"), "training")
      : {};
    const trRisk = getOrNull(facTraining, "risk");
    if (isNumber(trRisk) && trRisk >= TRAINING_RISK_WARN) {
      const msg = `Elevated Training Injury Risk: load risk at ${pyFloatStr(pyRound(trRisk, 2))}x — ease session intensity`;
      devFlags.push(msg);
      structuredActions.push({
        id: "dev:training-risk",
        tag: "Growth",
        severity: "warn",
        title: msg,
        desc: "Swap one heavy physical session for recovery or rest to lower injury risk.",
      });
    }

    const trTemplate = getOrNull(training, "template");
    if (trTemplate === "RECOVERY") {
      const lineupIds = new Set(Array.isArray(safeDict(career, "tactics").lineup) ? safeDict(career, "tactics").lineup : []);
      const starterEnergies = squadRaw
        .filter((p) => lineupIds.has(p.id) && isNumber(p.energy))
        .map((p) => p.energy);
      const daysUntil = isPlainObject(nextMatchPreview) ? nextMatchPreview.daysUntil : null;
      if (
        starterEnergies.length &&
        Math.min(...starterEnergies) >= 85 &&
        starterEnergies.reduce((a, b) => a + b, 0) / starterEnergies.length >= 90 &&
        (daysUntil == null || daysUntil > 3)
      ) {
        const msg = "Recovery Training Active: squad energy is high with no imminent match — switch back to a development template";
        devFlags.push(msg);
        structuredActions.push({
          id: "dev:training-recovery",
          tag: "Growth",
          severity: "info",
          title: msg,
          desc: "Open Training and switch from RECOVERY to an in-season development template.",
        });
      }
    }

    const trainingAudit = {
      template: trTemplate,
      risk: isNumber(trRisk) ? pyRound(trRisk, 2) : null,
      neglectedGroups,
    };

    growthRows.sort((a, b) => {
      if (a.potGap !== b.potGap) return b.potGap - a.potGap;
      return b.rating - a.rating;
    });

    return [
      {
        flags: devFlags,
        activeFocusCount,
        trainingAudit,
        mentoring,
        players: growthRows,
      },
      structuredActions,
    ];
  }

  function analyzeLoans(career, userTeamId, squadRaw, playersMap, teamsById, xiAvg, calendarDate, seasonYear) {
    const currRound = career.currentRound !== undefined ? career.currentRound : 1;
    const loanedOut = [];
    const loanedIn = [];
    const loanFlags = [];
    const structuredActions = [];

    for (const [tid, plist] of Object.entries(playersMap || {})) {
      if (tid === userTeamId || !Array.isArray(plist)) continue;
      const toTeam = teamsById[tid] && teamsById[tid].name !== undefined ? teamsById[tid].name : tid;
      for (const p of plist) {
        if (!isPlainObject(p) || p.loanFromTeamId !== userTeamId) continue;
        const rating = getOrNull(p, "rating");
        const startR = getOrNull(p, "loanStartRating");
        const delta = isNumber(rating) && isNumber(startR) ? rating - startR : null;
        const avgR = getOrNull(p, "averageRating");
        const mins = p.seasonMinutes || 0;
        const recall = Boolean(p.loanRecall);
        const role = roleCode(p);
        const row = {
          id: getOrNull(p, "id"),
          name: getOrNull(p, "name"),
          age: getOrNull(p, "age"),
          role,
          roleGroup: roleGroup(role),
          rating,
          potential: getOrNull(p, "potential"),
          loanStartRating: startR,
          ratingDelta: delta,
          toTeam,
          loanRole: getOrNull(p, "loanRole"),
          loanEnd: getOrNull(p, "loanEnd"),
          loanRecall: recall,
          loanParentPays: p.loanParentPays || 0,
          apps: p.matchesPlayed || 0,
          mins,
          avgRating: isNumber(avgR) ? pyRound(avgR, 2) : null,
        };
        loanedOut.push(row);
        if (currRound >= 4 && mins < 180 && recall) {
          const msg = `Starved Loanee (Recallable): ${row.name} (${row.age}yo, ${rating}/${row.potential}) has ${mins} mins at ${toTeam} — recall and re-loan`;
          loanFlags.push(msg);
          structuredActions.push({
            id: `dev:loan-starved:${slugify(row.name || "")}`,
            tag: "Growth",
            severity: "warn",
            title: msg,
            desc: "Recall this loaned-out prospect and find a club offering regular starts.",
          });
        }
      }
    }

    for (const p of squadRaw) {
      if (!(p.isLoan || p.loanFromTeamId)) continue;
      const fromId = getOrNull(p, "loanFromTeamId");
      const fromTeam = fromId
        ? (teamsById[fromId] && teamsById[fromId].name !== undefined ? teamsById[fromId].name : fromId)
        : null;
      const role = roleCode(p);
      const rating = getOrNull(p, "rating");
      const loanEnd = getOrNull(p, "loanEnd");
      const rowIn = {
        id: getOrNull(p, "id"),
        name: getOrNull(p, "name"),
        age: getOrNull(p, "age"),
        role,
        roleGroup: roleGroup(role),
        rating,
        potential: getOrNull(p, "potential"),
        fromTeam,
        loanRole: getOrNull(p, "loanRole"),
        loanEnd,
        loanFeePaid: p.loanFeePaid || 0,
        loanParentPays: p.loanParentPays || 0,
        loanRecall: Boolean(p.loanRecall),
        apps: p.matchesPlayed || 0,
        mins: p.seasonMinutes || 0,
      };
      loanedIn.push(rowIn);
      if (isNumber(rating) && rating >= xiAvg - 2 && isExpiringContract(loanEnd, calendarDate, seasonYear)) {
        const msg = `Key Loan Ending: ${rowIn.name} (${role}, OVR ${rating}) returns to ${fromTeam || "parent club"} on ${loanEnd}`;
        loanFlags.push(msg);
        structuredActions.push({
          id: `mkt:loan-ending:${slugify(rowIn.name || "")}`,
          tag: "Market",
          severity: "warn",
          title: msg,
          desc: "Scout a permanent replacement or negotiate a loan extension before the summer window.",
        });
      }
    }

    loanedOut.sort((a, b) => {
      const ra = -(a.rating || 0);
      const rb = -(b.rating || 0);
      if (ra !== rb) return ra - rb;
      return cmpStr(a.name || "", b.name || "");
    });
    loanedIn.sort((a, b) => {
      const ra = -(a.rating || 0);
      const rb = -(b.rating || 0);
      if (ra !== rb) return ra - rb;
      return cmpStr(a.name || "", b.name || "");
    });

    return [
      {
        loanedOut,
        loanedIn,
        flags: loanFlags,
      },
      structuredActions,
    ];
  }

  function analyzeEconomy(career, team, totalWagesYearly, inboxCutoff, teamsById, globalPlayers) {
    const seasons = safeDict(team, "growth").seasons || [];
    const playedSeasons = seasons.filter(
      (s) => isPlainObject(s) && (s.homeMatches || 0) > 0
    );
    const lastSeasonGrowth = playedSeasons.length ? playedSeasons[playedSeasons.length - 1] : {};
    const homeMatches = lastSeasonGrowth.homeMatches || 0;
    const avgFillPct = homeMatches
      ? pyRound(((lastSeasonGrowth.fillTotal || 0) / homeMatches) * 100, 1)
      : null;

    const seasonTickets = safeDict(team, "seasonTickets");
    const annualRevEst = pyRound(
      (team.commercialWeekly || 0) * 52 +
        (team.broadcastWeekly || 0) * 52 +
        (team.broadcastVariableYearly || 0) +
        (seasonTickets.holders || 0) * (seasonTickets.price || 0)
    );
    const wageToRevPct = annualRevEst
      ? pyRound((totalWagesYearly / annualRevEst) * 100, 1)
      : null;
    const payables = Array.isArray(team.payables) ? team.payables : [];
    const owedTotal = payables.reduce((sum, p) => sum + ((p && p.remaining) || 0), 0);

    const cash = pyRound(team.budget || 0);
    const cashBufferTarget = pyRound((totalWagesYearly / 52) * CASH_BUFFER_WEEKS);
    const lowCashBuffer = cash < cashBufferTarget;
    const highWageRatio = wageToRevPct != null && wageToRevPct > WAGE_RATIO_WARN_PCT;

    const economyFlags = [];
    const structuredActions = [];

    if (highWageRatio) {
      const msg = `High Wage Ratio: ${pyFloatStr(wageToRevPct)}% of est. revenue — trim wages or raise commercial/gate income`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:high-wage-ratio",
        tag: "Economy",
        severity: "alert",
        title: msg,
        desc: "Offload high-wage surplus players or grow commercial/gate revenue.",
      });
    }
    if (lowCashBuffer) {
      const msg = `Low Cash Reserve: ${fmtComma(cash)} € < ${CASH_BUFFER_WEEKS}-week wage buffer (${fmtComma(cashBufferTarget)} €)`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:low-cash-reserve",
        tag: "Economy",
        severity: "alert",
        title: msg,
        desc: "Avoid upfront transfer fees until cash exceeds 8 weeks of payroll.",
      });
    }
    if (owedTotal > 0) {
      const nextVals = payables.map((p) => (p ? p.next : null)).filter(Boolean);
      const nextDue = nextVals.length
        ? nextVals.reduce((best, cur) => (cmpStr(cur, best) < 0 ? cur : best))
        : null;
      const msg = `Transfer Instalments Owed: ${fmtComma(pyRound(owedTotal))} € remaining (next due ${nextDue === null ? "None" : nextDue})`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:transfer-instalments",
        tag: "Economy",
        severity: "warn",
        title: msg,
        desc: "Keep cash reserved for upcoming scheduled transfer instalments.",
      });
    }
    const rawTeams = career.teams;
    const allTeams = Array.isArray(rawTeams)
      ? rawTeams
      : isPlainObject(rawTeams)
      ? Object.values(rawTeams)
      : [];
    const peerPrices = allTeams
      .filter(
        (t) =>
          isPlainObject(t) &&
          t.id !== team.id &&
          t.leagueId === team.leagueId &&
          (t.ticketPrice || 0) > 0
      )
      .map((t) => t.ticketPrice)
      .sort((a, b) => a - b);
    let peerMedianPrice = null;
    if (peerPrices.length) {
      const mid = Math.floor(peerPrices.length / 2);
      const med =
        peerPrices.length % 2 === 1
          ? peerPrices[mid]
          : (peerPrices[mid - 1] + peerPrices[mid]) / 2;
      peerMedianPrice = pyRound(med);
    }
    const ticketPrice = getOrNull(team, "ticketPrice");
    const sellouts = lastSeasonGrowth.sellouts || 0;
    const overpricedVsPeers =
      ticketPrice != null &&
      peerMedianPrice != null &&
      ticketPrice > peerMedianPrice * 1.1 &&
      sellouts === 0;
    const capacityConstrained =
      avgFillPct != null &&
      avgFillPct >= 82 &&
      (sellouts >= 3 || avgFillPct >= 96) &&
      !overpricedVsPeers;

    if (overpricedVsPeers) {
      const msg = `Ticket Price Above League Peers (${ticketPrice} € vs ${peerMedianPrice} € median, 0 sellouts): check lowering in Stadium -> Pricing`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:ticket-price-above-peers",
        tag: "Economy",
        severity: "info",
        title: msg,
        desc: "Check WLF's live per-match revenue preview — lowering closer to league peers can boost crowd and gate income.",
      });
    } else if (capacityConstrained) {
      const homeBest = getOrNull(lastSeasonGrowth, "homeBest");
      const cap = getOrNull(team, "stadiumCapacity");
      const msg = `High Stadium Fill (${pyFloatStr(avgFillPct)}% avg, ${sellouts} sellouts, peak ${homeBest === null ? "None" : homeBest}/${cap === null ? "None" : cap}): test raising ticket price (${ticketPrice === null ? "None" : ticketPrice} €)`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:ticket-price-high-fill",
        tag: "Economy",
        severity: "info",
        title: msg,
        desc: "Test +1 € steps in Stadium -> Pricing and confirm the live per-match revenue preview increases.",
      });
    }
    if (avgFillPct != null && avgFillPct < 55) {
      const tp = getOrNull(team, "ticketPrice");
      const msg = `Low Stadium Fill (${pyFloatStr(avgFillPct)}% avg): test lowering ticket price (${tp === null ? "None" : tp} €) for crowd & gate balance`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:ticket-price-low-fill",
        tag: "Economy",
        severity: "warn",
        title: msg,
        desc: "Test lowering ticket price in Stadium -> Pricing to boost attendance.",
      });
    }
    if (isEmptyObj(team.stadiumSponsors)) {
      const msg = "Empty Stadium Sponsor Slot: check Stadium / Sponsors tab for naming or stand revenue";
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:empty-stadium-sponsor",
        tag: "Economy",
        severity: "info",
        title: msg,
        desc: "Open Sponsors -> Stadium to sign available naming/stand deals.",
      });
    }
    if (team.autoSponsors) {
      const msg = "Auto-Sponsors Active: watch out for long multi-year board deals (e.g. 5-10 yrs) before promotion";
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:auto-sponsors",
        tag: "Economy",
        severity: "warn",
        title: msg,
        desc: "Disable auto-sponsors if you expect promotion or rapid reputation growth.",
      });
    }
    for (const message of career.inboxMessages || []) {
      if (
        message &&
        message.kind === "BOARD_SPONSORS" &&
        (!inboxCutoff || (message.date || "") >= inboxCutoff)
      ) {
        for (const line of message.lines || []) {
          const params = safeDict(line, "params");
          const years = params.years || 0;
          if (years >= 5) {
            const fee = params.fee;
            const feeTxt = isNumber(fee) ? `${fmtComma(fee)} €/yr` : "unknown fee";
            const sponsorName = params.sponsor || "Sponsor";
            const msg = `Long Sponsor Offer: ${sponsorName} (${years} yrs, ${feeTxt}) — avoid locking long term`;
            economyFlags.push(msg);
            structuredActions.push({
              id: `econ:long-sponsor:${slugify(String(sponsorName))}`,
              tag: "Economy",
              severity: "warn",
              title: msg,
              desc: "Prefer shorter 1-3 year deals before moving up a division.",
            });
          }
        }
      }
    }
    if ((team.bankLoan || 0) > 0) {
      const msg = `Bank Debt: ${fmtComma(pyRound(team.bankLoan || 0))} € (paying ${fmtComma(team.loanWeeklyPayment || 0)} €/wk)`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:bank-debt",
        tag: "Economy",
        severity: "warn",
        title: msg,
        desc: "Track weekly repayments and consider early payoff once cash reserve is safe.",
      });
    }

    // Weekly cash-flow burn rate, runway & monthly cashBook summary
    const wip = safeDict(career, "weekInProgress");
    const lfs = safeDict(career, "lastFinancialSummary");
    const finSrc = !isEmptyObj(wip) ? wip : lfs;
    let cashFlow = null;
    if (!isEmptyObj(finSrc) && (isNumber(finSrc.netProfit) || isNumber(finSrc.totalExpense))) {
      const wkInc = pyRound(finSrc.totalIncome || 0);
      const wkExp = pyRound(finSrc.totalExpense || 0);
      const wkNet = isNumber(finSrc.netProfit) ? pyRound(finSrc.netProfit) : wkInc - wkExp;
      let runwayWeeks = null;
      if (wkNet < 0) {
        runwayWeeks = cash > 0 ? pyRound(cash / Math.abs(wkNet)) : 0;
        if (runwayWeeks < 26) {
          const msg = `Cash Runway Tight: losing ${fmtComma(Math.abs(wkNet))} €/wk (~${runwayWeeks} weeks runway at current burn)`;
          economyFlags.push(msg);
          structuredActions.push({
            id: "econ:cash-runway",
            tag: "Economy",
            severity: "alert",
            title: msg,
            desc: "Cut weekly operating/wage costs or raise cash via player sales before reserves run dry.",
          });
        }
      }
      const cashBookMonths = [];
      const rawMonths = safeDict(team, "cashBook").m || [];
      for (const mRow of rawMonths.slice(-6)) {
        if (Array.isArray(mRow) && mRow.length >= 4 && isPlainObject(mRow[3])) {
          const entry = mRow[3];
          let mSum = 0;
          for (const v of Object.values(entry)) {
            if (isNumber(v)) mSum += v;
          }
          cashBookMonths.push({
            month: mRow[0],
            net: pyRound(mSum),
            wages: pyRound(entry.w || 0),
            gate: pyRound(entry.g || 0),
            transfersNet: pyRound((entry.ti || 0) + (entry.to || 0)),
          });
        }
      }
      cashFlow = {
        weeklyIncome: wkInc,
        weeklyExpense: wkExp,
        weeklyNet: wkNet,
        operatingCosts: pyRound(finSrc.operatingCosts || 0),
        playerWages: pyRound(finSrc.playerWages || 0),
        loanPayment: pyRound(finSrc.loanPayment || 0),
        merchandiseRevenue: pyRound(finSrc.merchandiseRevenue || 0),
        tvAndSponsorRevenue: pyRound(finSrc.tvAndSponsorRevenue || 0),
        runwayWeeks,
        monthlyHistory: cashBookMonths,
      };
    }

    // Parachute payment cliff check
    const parachuteWeekly = team.parachuteWeekly || 0;
    const parachuteSeasons = team.parachuteSeasons || 0;
    if (parachuteWeekly > 0 && parachuteSeasons <= 1) {
      const msg = `Parachute Payment Cliff: ${fmtComma(pyRound(parachuteWeekly))} €/wk ends after this season — prepare wage reductions`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:parachute-cliff",
        tag: "Economy",
        severity: "warn",
        title: msg,
        desc: "Plan wage cuts or promotion before parachute payments expire.",
      });
    }

    // Active sell-on clauses (incoming windfalls & outgoing sale cuts)
    const userTid = getOrNull(team, "id");
    const sellOnsIn = [];
    const sellOnsOut = [];
    const gp = globalPlayers || {};
    const tmap = teamsById || {};
    for (const s of career.sellOns || []) {
      if (!isPlainObject(s)) continue;
      const share = s.share || 0;
      const pid = getOrNull(s, "playerId");
      if (!pid || share <= 0) continue;
      const pEntry = gp[pid];
      const pObj = pEntry ? pEntry[0] : {};
      const pName = pObj.name || pid;
      const pVal = pObj.value || 0;
      if (s.holder === userTid) {
        const clubId = getOrNull(s, "club");
        const clubName = pEntry
          ? pEntry[1]
          : (tmap[clubId] && tmap[clubId].name !== undefined ? tmap[clubId].name : clubId);
        sellOnsIn.push({
          playerId: pid,
          playerName: pName,
          club: clubName,
          value: pVal,
          sharePct: pyRound(share * 100, 1),
          estWindfall: pyRound(pVal * share),
        });
      } else if (s.club === userTid) {
        const holderId = getOrNull(s, "holder");
        const holderName = tmap[holderId] && tmap[holderId].name !== undefined ? tmap[holderId].name : holderId;
        sellOnsOut.push({
          playerId: pid,
          playerName: pName,
          holderClub: holderName,
          value: pVal,
          sharePct: pyRound(share * 100, 1),
        });
      }
    }
    sellOnsIn.sort((a, b) => (a.estWindfall !== b.estWindfall ? b.estWindfall - a.estWindfall : cmpStr(a.playerName || "", b.playerName || "")));
    sellOnsOut.sort((a, b) => (a.sharePct !== b.sharePct ? b.sharePct - a.sharePct : cmpStr(a.playerName || "", b.playerName || "")));

    // Granular commercial & sponsor expiry audit
    const emptyExtraSlots = [];
    const expiringDeals = [];
    const rawExtra = team.extraSponsors;
    if (isPlainObject(rawExtra)) {
      for (const slotK of ["back", "sleeve", "shorts", "training", "travel"]) {
        const deal = rawExtra[slotK];
        if (!deal) {
          emptyExtraSlots.push(slotK);
        } else if (isPlainObject(deal)) {
          const yrs = deal.years;
          if (isNumber(yrs) && yrs <= 1) {
            expiringDeals.push({ slot: slotK, name: deal.name || slotK, years: yrs });
          }
        }
      }
    }
    const actSp = team.activeSponsor;
    if (isPlainObject(actSp)) {
      const yrs = Object.prototype.hasOwnProperty.call(actSp, "durationYears") ? actSp.durationYears : actSp.years;
      if (isNumber(yrs) && yrs <= 1) {
        expiringDeals.push({ slot: "main", name: actSp.name || "Main", years: yrs });
      }
    }
    const stNameDeal = team.stadiumNameDeal;
    if (isPlainObject(stNameDeal)) {
      const yrs = stNameDeal.years;
      if (isNumber(yrs) && yrs <= 1) {
        expiringDeals.push({ slot: "naming", name: stNameDeal.id || "Naming", years: yrs });
      }
    }
    const rawStands = team.standDeals;
    if (isPlainObject(rawStands)) {
      for (const stK of Object.keys(rawStands).sort(cmpStr)) {
        const deal = rawStands[stK];
        if (isPlainObject(deal)) {
          const yrs = deal.years;
          if (isNumber(yrs) && yrs <= 1) {
            expiringDeals.push({ slot: stK, name: deal.id || stK, years: yrs });
          }
        }
      }
    }
    const kitMk = team.kitMaker;
    if (isPlainObject(kitMk)) {
      const yrs = kitMk.years;
      if (isNumber(yrs) && yrs <= 1) {
        expiringDeals.push({ slot: "kitMaker", name: kitMk.id || "Kit", years: yrs });
      }
    }

    if (emptyExtraSlots.length) {
      const msg = `Empty Commercial Slots: ${emptyExtraSlots.join(", ")} — check Sponsors tab`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:empty-commercial-slots",
        tag: "Economy",
        severity: "info",
        title: msg,
        desc: "Fill open kit/training/travel sponsor slots for extra weekly commercial income.",
      });
    }
    if (expiringDeals.length >= 2) {
      const slotsPreview = expiringDeals.slice(0, 4).map((d) => d.slot).join(", ");
      const msg = `Sponsors Expiring Soon: ${expiringDeals.length} deal(s) in final year (${slotsPreview})`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:expiring-sponsors",
        tag: "Economy",
        severity: "info",
        title: msg,
        desc: "Plan commercial renewals and avoid multi-year locks if promotion is likely.",
      });
    }

    // Active facility & stadium expansion projects
    const facObj = safeDict(team, "facilities");
    const rawFacProj = facObj.project;
    const facProject =
      isPlainObject(rawFacProj) && rawFacProj.kind
        ? {
            kind: getOrNull(rawFacProj, "kind"),
            level: getOrNull(rawFacProj, "level"),
            ready: getOrNull(rawFacProj, "ready"),
          }
        : null;
    const rawStadProj = safeDict(team, "growth").project;
    const stadProject =
      isPlainObject(rawStadProj) && rawStadProj.kind
        ? {
            kind: getOrNull(rawStadProj, "kind"),
            seats: rawStadProj.seats || 0,
            closed: rawStadProj.closed || 0,
            ready: getOrNull(rawStadProj, "ready"),
          }
        : null;
    if (stadProject && stadProject.closed > 0) {
      const msg = `Stadium Works: ${fmtComma(stadProject.closed)} seats closed until ${stadProject.ready === null ? "None" : stadProject.ready} (+${fmtComma(stadProject.seats)} seats on completion)`;
      economyFlags.push(msg);
      structuredActions.push({
        id: "econ:stadium-closed-seats",
        tag: "Economy",
        severity: "info",
        title: msg,
        desc: "Temporary capacity drop during stand construction will lower home gate receipts until completion.",
      });
    }

    const finances = {
      cash,
      transferBudget: resolveTransferBudget(team),
      planCredit: getOrNull(team, "planCredit"),
      bankLoan: pyRound(team.bankLoan || 0),
      loanWeeklyPayment: team.loanWeeklyPayment || 0,
      wageBillYearly: totalWagesYearly,
      estAnnualRevenue: annualRevEst,
      wageToRevenuePct: wageToRevPct,
      lowCashBuffer,
      highWageRatio,
      payables,
      owedTotal: pyRound(owedTotal),
      commercialWeekly: team.commercialWeekly || 0,
      broadcastWeekly: team.broadcastWeekly || 0,
      broadcastVariableYearly: team.broadcastVariableYearly || 0,
      operatingWeekly: team.operatingWeekly || 0,
      parachuteWeekly,
      parachuteSeasons,
      budgetSplit: getOrNull(team, "budgetSplit"),
      ticketPrice: getOrNull(team, "ticketPrice"),
      seasonTicketPrice: getOrNull(team, "seasonTicketPrice"),
      seasonTickets: isEmptyObj(seasonTickets) ? null : seasonTickets,
      lastSeasonAttendance: {
        season: getOrNull(lastSeasonGrowth, "season"),
        homeMatches,
        avgFillPct,
        homeBest: getOrNull(lastSeasonGrowth, "homeBest"),
        sellouts: getOrNull(lastSeasonGrowth, "sellouts"),
        capacity: getOrNull(team, "stadiumCapacity"),
      },
      stadiumName: getOrNull(team, "stadiumName"),
      stadiumCapacity: getOrNull(team, "stadiumCapacity"),
      activeSponsor: getOrNull(team, "activeSponsor"),
      extraSponsors: getOrNull(team, "extraSponsors"),
      stadiumSponsors: getOrNull(team, "stadiumSponsors"),
      kitMaker: getOrNull(team, "kitMaker"),
      autoSponsors: getOrNull(team, "autoSponsors"),
      facilities: getOrNull(team, "facilities"),
      lastFinancialSummary: getOrNull(career, "lastFinancialSummary"),
      cashFlow,
      sellOns: { incoming: sellOnsIn, outgoing: sellOnsOut },
      sponsorAudit: { emptyExtraSlots, expiringDeals },
      projects: {
        facility: facProject,
        stadium: stadProject,
        facilitiesFund: getOrNull(facObj, "fund"),
      },
      economyFlags,
    };
    return [finances, structuredActions];
  }

  function analyzeClubClimate(career, team, userTeamId, seasonYear) {
    const sup = safeDict(team, "supporters");
    const fed = safeDict(team, "federation");
    const pending = (career.crowdPending || []).filter(
      (c) => isPlainObject(c) && c.teamId === userTeamId
    );
    const records = Array.isArray(fed.records) ? fed.records : [];
    const seasonPrefix = seasonYear ? `${seasonYear}-` : "";
    let seasonFines = 0;
    for (const r of records) {
      if (isPlainObject(r) && (!seasonPrefix || String(r.date || "").startsWith(seasonPrefix))) {
        seasonFines += r.fine || 0;
      }
    }

    const anger = getOrNull(sup, "anger");
    const winless = sup.winless || 0;
    const reports = fed.reports || 0;
    const closedStand = fed.closedStand || 0;
    const closedDoors = fed.closedDoors || 0;

    const flags = [];
    const structuredActions = [];

    if ((isNumber(anger) && anger >= 75) || winless >= 5) {
      const angerTxt = isNumber(anger) ? `${pyRound(anger)}%` : "n/a";
      const msg = `Supporter Pressure High: anger ${angerTxt} (${winless} winless, form ${sup.form || "n/a"})`;
      flags.push(msg);
      structuredActions.push({
        id: "club:fan-anger",
        tag: "Club",
        severity: "warn",
        title: msg,
        desc: "Stabilize results, use measured press responses, and consider a team meeting.",
      });
    }

    if (closedStand > 0 || closedDoors > 0 || reports >= 3 || pending.length > 0) {
      const sev = closedStand > 0 || closedDoors > 0 || pending.length > 0 ? "alert" : "warn";
      const msg = `Federation Sanctions Risk: ${reports} report(s), ${pending.length} pending case(s), closed stands/doors ${closedStand}/${closedDoors}`;
      flags.push(msg);
      structuredActions.push({
        id: "club:federation-sanction",
        tag: "Club",
        severity: sev,
        title: msg,
        desc: "Crowd incidents risk fines or stadium/stand closures — watch federation hearings.",
      });
    }

    return [
      {
        supporters: !isEmptyObj(sup)
          ? {
              anger: isNumber(anger) ? pyRound(anger, 1) : null,
              board: isNumber(sup.board) ? pyRound(sup.board, 1) : null,
              manager: isNumber(sup.manager) ? pyRound(sup.manager, 1) : null,
              winless,
              form: getOrNull(sup, "form"),
            }
          : null,
        federation: !isEmptyObj(fed) || pending.length > 0
          ? {
              reports,
              closedStand,
              closedDoors,
              seasonFines: pyRound(seasonFines),
              pendingCases: pending.length,
            }
          : null,
        flags,
      },
      structuredActions,
    ];
  }

  function analyzeMarket(squad, lineupSummary) {
    const posBuckets = {};
    for (const player of squad) {
      const rk = player.role;
      if (!posBuckets[rk]) posBuckets[rk] = [];
      posBuckets[rk].push(player);
    }

    const roleDepth = [];
    for (const roleKey of Object.keys(posBuckets).sort(cmpStr)) {
      const plistSorted = posBuckets[roleKey]
        .slice()
        .sort((a, b) => -(a.rating || 0) - -(b.rating || 0));
      roleDepth.push({
        role: roleKey,
        roleGroup: roleGroup(roleKey),
        count: plistSorted.length,
        best: getOrNull(plistSorted[0], "rating"),
        bestName: getOrNull(plistSorted[0], "name"),
        second: plistSorted.length > 1 ? getOrNull(plistSorted[1], "rating") : null,
      });
    }

    const starterOvrs = lineupSummary
      .map((x) => x.rating)
      .filter((r) => isNumber(r));
    const xiAvg = starterOvrs.length
      ? pyRound(starterOvrs.reduce((a, b) => a + b, 0) / starterOvrs.length, 1)
      : 0.0;

    const starterRoles = new Set(lineupSummary.map((x) => x.naturalRole));
    const marketNeeds = [];
    const neededSlotsSet = new Set();
    const structuredActions = [];

    for (const depth of roleDepth) {
      if (isNumber(depth.best) && depth.best <= xiAvg - 5 && starterRoles.has(depth.role)) {
        neededSlotsSet.add(depth.role);
        const msg = `Upgrade ${depth.role}: best is ${depth.bestName} (${depth.best} vs XI avg ${pyFloatStr(xiAvg)})`;
        marketNeeds.push(msg);
        structuredActions.push({
          id: `mkt:upgrade:${slugify(depth.role)}`,
          tag: "Market",
          severity: "info",
          title: msg,
          desc: "Assign scouts or review free agents to raise starter quality here.",
        });
      }
    }

    const uniqueSlots = Array.from(
      new Set(lineupSummary.map((x) => x.slot).filter(Boolean))
    ).sort(cmpStr);
    for (const slot of uniqueSlots) {
      const accepted = SLOT_TO_ROLES[slot] || new Set();
      let natCount = 0;
      for (const p of squad) {
        const roles = [p.role, ...(p.altRoles || [])];
        if (roles.some((r) => accepted.has(r))) natCount += 1;
      }
      if (natCount < 2) {
        neededSlotsSet.add(slot);
        const msg = `Thin Depth at ${slot}: only ${natCount} natural player(s) in first team`;
        marketNeeds.push(msg);
        structuredActions.push({
          id: `mkt:depth:${slugify(slot)}`,
          tag: "Market",
          severity: "warn",
          title: msg,
          desc: "Promote a reserve prospect or sign cover for this formation slot.",
        });
      }
    }

    const nonZeroWages = squad
      .map((p) => p.wageYearly)
      .filter((w) => (w || 0) > 0);
    const surplusWageFloor = nonZeroWages.length ? median(nonZeroWages) * 0.5 : 0;

    const sellCandidates = [];
    for (const player of squad) {
      if (player.isUnhappyOrListed) {
        sellCandidates.push(playerBrief(player, { reason: "unhappy/transfer-listed" }));
      } else if (
        (player.age || 0) >= 26 &&
        isNumber(player.rating) &&
        player.rating <= xiAvg - 7 &&
        (player.wageYearly || 0) >= surplusWageFloor
      ) {
        sellCandidates.push(playerBrief(player, { reason: "surplus/high-wage depth" }));
      }
    }

    const goalkeepers = squad
      .filter((p) => GK_ROLES.has(String(p.role || "").toUpperCase()))
      .slice()
      .sort((a, b) => -(a.rating || 0) - -(b.rating || 0));
    if (goalkeepers.length >= 3) {
      const existingNames = new Set(sellCandidates.map((sc) => sc.name));
      for (const extraGk of goalkeepers.slice(2)) {
        if (!existingNames.has(extraGk.name)) {
          sellCandidates.push(
            playerBrief(extraGk, { reason: "surplus GK (3+ in first team)" })
          );
        }
      }
    }

    return [
      {
        xiAvgRating: xiAvg,
        roleDepth,
        neededSlots: Array.from(neededSlotsSet).sort(cmpStr),
        marketNeeds,
        sellCandidates,
      },
      structuredActions,
    ];
  }

  const MARKET_CHANNELS = [
    "shortlist",
    "scouted",
    "transfer_listed",
    "free_agent",
    "bosman",
    "loan",
    "release_clause",
    "open_market",
  ];

  function acceptedRolesForSlot(slot) {
    if (Object.prototype.hasOwnProperty.call(SLOT_TO_ROLES, slot)) {
      return SLOT_TO_ROLES[slot];
    }
    for (const roles of Object.values(SLOT_TO_ROLES)) {
      if (roles.has(slot)) return roles;
    }
    return new Set([slot]);
  }

  function potentialBandMidpoint(band) {
    if (Array.isArray(band) && band.length === 2) {
      if (isNumber(band[0]) && isNumber(band[1])) {
        return (band[0] + band[1]) / 2.0;
      }
    }
    if (typeof band === "string" && band.includes("-")) {
      const idx = band.indexOf("-");
      const a = Number(band.slice(0, idx).trim());
      const b = Number(band.slice(idx + 1).trim());
      if (!Number.isNaN(a) && !Number.isNaN(b) && band.slice(0, idx).trim() !== "" && band.slice(idx + 1).trim() !== "") {
        return (a + b) / 2.0;
      }
    }
    return null;
  }

  function scoutSourceForPlayer(pid, knownMap, assignmentPids) {
    if (!Object.prototype.hasOwnProperty.call(knownMap, pid)) return null;
    const kinfo = knownMap[pid];
    if (isPlainObject(kinfo)) {
      if (kinfo.report) return "report";
      if (kinfo.missionKnow || assignmentPids.has(pid)) return "mission";
      if (kinfo.met) return "met";
      return "known";
    }
    return assignmentPids.has(pid) ? "mission" : "known";
  }

  function actionHintForCandidate(
    isKnown,
    inShortlist,
    isFa,
    isExp,
    isTlisted,
    isDistressed,
    isLlisted,
    isLoanOpp,
    hasAffordableClause
  ) {
    if (!isKnown) {
      if (inShortlist) return "Scout shortlisted target";
      if (isFa) return "Scout free agent";
      if (isExp) return "Scout for Bosman";
      if (isTlisted || isDistressed) return "Scout listed target";
      if (isLlisted || isLoanOpp) return "Scout for loan";
      if (hasAffordableClause) return "Scout (clause target)";
      return "Add to scout observation";
    }
    if (isFa) return "Approach free agent";
    if (isExp) return "Approach pre-contract";
    if (isTlisted || isDistressed) return "Bid (listed target)";
    if (isLlisted || isLoanOpp) return "Loan enquiry";
    if (hasAffordableClause) return "Check release clause";
    if (inShortlist) return "Shortlisted — ready";
    return "Scouted — shortlist/bid";
  }

  function scanMarkets(
    career,
    userTeamId,
    team,
    teamsById,
    leagueMap,
    playersMap,
    xiAvg,
    neededSlots,
    agentByPid,
    calendarDate,
    seasonYear,
    includeSpoilers,
    perMarketLimit
  ) {
    const scouting = safeDict(career, "scouting");
    const knownMap = safeDict(scouting, "known");
    const assignments = Array.isArray(scouting.assignments) ? scouting.assignments : [];
    const assignmentPids = new Set();
    for (const a of assignments) {
      if (!isPlainObject(a)) continue;
      for (const pid of a.scannedIds || []) {
        if (typeof pid === "string") assignmentPids.add(pid);
      }
      for (const hl of a.highlights || []) {
        if (isPlainObject(hl) && typeof hl.playerId === "string") {
          assignmentPids.add(hl.playerId);
        }
      }
    }

    const shortlistSet = new Set();
    for (const pid of career.shortlist || []) {
      if (typeof pid === "string") shortlistSet.add(pid);
    }
    const watchlistsByPid = {};
    for (const wl of career.watchLists || []) {
      if (!isPlainObject(wl)) continue;
      const wlName = String(wl.name || "Watchlist");
      for (const pid of wl.ids || []) {
        if (typeof pid === "string") {
          if (!watchlistsByPid[pid]) watchlistsByPid[pid] = [];
          if (!watchlistsByPid[pid].includes(wlName)) {
            watchlistsByPid[pid].push(wlName);
          }
        }
      }
    }

    const neededSlotRoles = neededSlots.map((slot) => [slot, acceptedRolesForSlot(slot)]);
    const neededGroups = Array.from(new Set(neededSlots.map((slot) => roleGroup(slot)))).sort(cmpStr);

    const userRep = isNumber(team.reputation) ? Number(team.reputation) : null;
    const cash = isNumber(team.budget) ? pyRound(team.budget) : 0;
    const tbRaw = resolveTransferBudget(team);
    const tbPos = isNumber(tbRaw) && tbRaw > 0 ? Number(tbRaw) : 0.0;
    const maxClauseFee = pyRound(Math.max(tbPos, cash > 0 ? cash * 0.6 : 0.0, 1500000.0));
    const affordRef = Math.max(tbPos, cash > 0 ? Number(cash) : 0.0);

    const counts = {
      scannedTotal: 0,
      shortlist: 0,
      scouted: 0,
      transferListed: 0,
      freeAgents: 0,
      bosman: 0,
      loanMarket: 0,
      releaseClause: 0,
      openMarket: 0,
    };

    const buckets = {};
    for (const ch of MARKET_CHANNELS) buckets[ch] = [];

    function evaluatePlayer(p, isFa, tid, clubName, leagueDisplay, clubCountry, crep) {
      const pid = p.id;
      if (typeof pid !== "string" || !pid) return;
      if (!isFa && p.loanFromTeamId === userTeamId) return;

      counts.scannedTotal += 1;

      const isKnown = Object.prototype.hasOwnProperty.call(knownMap, pid);
      const inShortlist = shortlistSet.has(pid) || Object.prototype.hasOwnProperty.call(watchlistsByPid, pid);
      const isTlisted = Boolean(p.isTransferListed);
      const isLlisted = Boolean(p.isLoanListed);
      const isDistressed = Boolean(p.transferRequest || p.unsettled);
      const isOnLoan = Boolean(p.isLoan);
      const cEnd = isFa ? null : getOrNull(p, "contractEnd");
      const hasPreContract = Boolean(p.preContract);
      const isExp =
        !isFa &&
        !isOnLoan &&
        !hasPreContract &&
        isExpiringContract(cEnd, calendarDate, seasonYear);
      const rcObj = safeDict(p, "releaseClause");
      const rcRaw = isFa ? null : rcObj.fee;
      const rcFee = isNumber(rcRaw) && rcRaw > 0 ? pyRound(rcRaw) : null;
      const hasAffordableClause = rcFee !== null && rcFee <= maxClauseFee;

      const age = isNumber(p.age) ? p.age : null;
      const prep = isNumber(p.reputation) ? Number(p.reputation) : null;
      const apps = p.matchesPlayed || 0;
      const mins = p.seasonMinutes || 0;
      const goals = p.goals || 0;
      const assists = p.assists || 0;
      const avgR = isNumber(p.averageRating) ? Number(p.averageRating) : null;
      const caps = p.caps || 0;

      const isLoanOpp =
        !isFa &&
        !isOnLoan &&
        !isTlisted &&
        age !== null &&
        age <= 22 &&
        mins <= 300 &&
        crep !== null &&
        userRep !== null &&
        crep >= userRep + 4.0 &&
        (prep === null || prep >= userRep - 12.0);

      if (inShortlist) counts.shortlist += 1;
      if (isKnown) counts.scouted += 1;
      if (isTlisted || isDistressed) counts.transferListed += 1;
      if (isFa) counts.freeAgents += 1;
      if (isExp) counts.bosman += 1;
      if (isLlisted || isLoanOpp) counts.loanMarket += 1;
      if (hasAffordableClause) counts.releaseClause += 1;

      const repGated = userRep !== null && prep !== null;
      const matchedChannels = [];

      if (inShortlist) matchedChannels.push("shortlist");
      if (isKnown) matchedChannels.push("scouted");

      if ((isTlisted || isDistressed) && (age === null || age <= 33)) {
        if (
          !repGated ||
          (prep >= userRep - 14.0 && prep <= userRep + 10.0) ||
          (isKnown && prep <= userRep + 14.0)
        ) {
          matchedChannels.push("transfer_listed");
        }
      }

      if (isFa && (age === null || age <= 34)) {
        if (!repGated || prep >= userRep - 18.0 || isKnown) {
          matchedChannels.push("free_agent");
        }
      }

      if (isExp && (age === null || age <= 32)) {
        const hasActivity = isKnown || mins >= 270 || caps >= 5 || !repGated;
        if (hasActivity && (!repGated || (prep >= userRep - 12.0 && prep <= userRep + 10.0))) {
          matchedChannels.push("bosman");
        }
      }

      if (isLlisted && (!repGated || prep <= userRep + 14.0)) {
        matchedChannels.push("loan");
      } else if (isLoanOpp) {
        matchedChannels.push("loan");
      }

      if (hasAffordableClause && (age === null || age <= 30)) {
        if (!repGated || (prep >= userRep - 12.0 && prep <= userRep + 12.0)) {
          matchedChannels.push("release_clause");
        }
      }

      const isOpenLead =
        !isKnown &&
        !isFa &&
        !isTlisted &&
        !isDistressed &&
        !isLlisted &&
        !isExp &&
        !isOnLoan &&
        avgR !== null &&
        avgR >= 7.0 &&
        ((repGated &&
          prep >= userRep - 10.0 &&
          prep <= userRep + 8.0 &&
          (age === null || age <= 29) &&
          mins >= 450) ||
          (!repGated && mins >= 270));
      if (isOpenLead) {
        counts.openMarket += 1;
        matchedChannels.push("open_market");
      }

      if (!matchedChannels.length) return;

      const role = roleCode(p);
      const altRoles = (p.altRoles || []).filter((r) => typeof r === "string");
      const pRoles = new Set([role, ...altRoles]);
      const matchedNeeds = [];
      for (const [slot, acc] of neededSlotRoles) {
        for (const r of pRoles) {
          if (acc.has(r)) {
            matchedNeeds.push(slot);
            break;
          }
        }
      }
      const fitsNeed = matchedNeeds.length > 0;
      const canSeeStats = isKnown || includeSpoilers;

      let score;
      if (canSeeStats) {
        const ratingNum = isNumber(p.rating) ? Number(p.rating) : xiAvg;
        score = 50.0 + (ratingNum - xiAvg) * 3.0;
        if (includeSpoilers && isNumber(p.potential)) {
          score += Math.max(0.0, Number(p.potential) - ratingNum) * 0.8;
        } else {
          const pbMid = potentialBandMidpoint(p.potentialBand);
          if (pbMid !== null) {
            score += Math.max(0.0, pbMid - ratingNum) * 0.6;
          }
        }
        if (fitsNeed) score += 12.0;
        if (isExp) score += 4.0;
        if (isTlisted || isDistressed) score += 3.5;
        if (isFa) score += 3.0;
        if (inShortlist) score += 2.5;
        if (isLlisted || isLoanOpp) score += 2.0;
        if (age !== null) {
          if (age <= 23) score += 2.5;
          else if (age > 29) score -= (age - 29) * 1.5;
        }
        if (isNumber(p.value) && affordRef > 0 && p.value > affordRef * 1.5 && !isExp && !isFa) {
          score -= 6.0;
        }
      } else {
        if (prep !== null) {
          if (userRep !== null) {
            const delta = Math.min(10.0, Math.max(-18.0, prep - userRep));
            score = 50.0 + delta * 1.4;
          } else {
            score = prep * 0.7;
          }
        } else {
          score = 45.0;
        }

        const minWeight = Math.min(1.0, mins / 450.0);
        if (avgR !== null) {
          score += (avgR - 6.5) * 8.0 * minWeight;
        }
        if (goals > 0 || assists > 0) {
          score += Math.min(6.0, (goals + assists * 0.8) * 0.45) * minWeight;
        }
        if (caps > 0) {
          score += Math.min(5.0, caps * 0.15);
        }
        if (fitsNeed) score += 12.0;
        if (isDistressed) score += 4.0;
        if (isTlisted) score += 2.5;
        if (isExp) score += 2.5;
        if (isLlisted) score += 2.5;
        if (isLoanOpp) {
          const repGap = Math.max(0.0, (crep || 0.0) - (userRep || 0.0));
          score += 4.0 + Math.min(6.0, repGap * 0.35);
        }
        if (hasAffordableClause && rcFee !== null) {
          score += Math.max(0.0, 4.0 * (1.0 - rcFee / Math.max(1, maxClauseFee)));
        }
        if (age !== null) {
          if (age <= 23) score += 3.0;
          else if (age <= 27) score += 1.0;
          else if (age > 29) score -= (age - 29) * 1.5;
        }
      }

      const scanScore = pyRound(score, 1);
      const scoutSource = scoutSourceForPlayer(pid, knownMap, assignmentPids);

      const ratingOut = canSeeStats ? getOrNull(p, "rating") : null;
      const potOut = canSeeStats
        ? (includeSpoilers ? getOrNull(p, "potential") : getOrNull(p, "potentialBand"))
        : null;
      const valOut = canSeeStats ? (p.value || 0) : null;
      const wageOut = canSeeStats ? pyRound((p.wage || 0) * 52) : null;

      const row = {
        id: pid,
        name: getOrNull(p, "name"),
        club: clubName,
        clubId: tid,
        league: leagueDisplay,
        country: clubCountry || getOrNull(p, "nationality"),
        nationality: getOrNull(p, "nationality"),
        age,
        role,
        roleGroup: roleGroup(role),
        altRoles,
        foot: getOrNull(p, "foot"),
        scouted: isKnown,
        needsScouting: !isKnown,
        scoutSource,
        inShortlist,
        watchLists: watchlistsByPid[pid] || [],
        markets: matchedChannels,
        primaryMarket: matchedChannels[0],
        isTransferListed: isTlisted,
        isLoanListed: isLlisted,
        isLoanOpportunity: isLoanOpp,
        isDistressed,
        isExpiring: isExp,
        isFreeAgent: isFa,
        contractEnd: cEnd,
        freeSince: isFa ? getOrNull(p, "freeSince") : null,
        releaseClauseFee: rcFee,
        reputation: prep !== null ? pyRound(prep, 1) : null,
        clubReputation: crep !== null ? pyRound(crep, 1) : null,
        caps,
        apps,
        mins,
        goals,
        assists,
        avgRating: avgR !== null ? pyRound(avgR, 2) : null,
        rating: ratingOut,
        potential: potOut,
        value: valOut,
        wageYearly: wageOut,
        fitsNeed,
        matchedNeeds,
        agentTalk: agentByPid[pid] || null,
        scanScore,
        actionHint: actionHintForCandidate(
          isKnown,
          inShortlist,
          isFa,
          isExp,
          isTlisted,
          isDistressed,
          isLlisted,
          isLoanOpp,
          hasAffordableClause
        ),
      };

      const nameSort = String(p.name || "");
      for (const ch of matchedChannels) {
        buckets[ch].push([scanScore, nameSort, pid, row]);
      }
    }

    for (const [tid, plist] of Object.entries(playersMap)) {
      if (tid === userTeamId || !Array.isArray(plist)) continue;
      const clubObj = teamsById[tid] || {};
      const clubName = clubObj.name || tid;
      const lg = leagueMap[clubObj.leagueId] || {};
      const lgDisplay = lg.name || lg.shortName || clubObj.leagueId || null;
      const clubCountry = getOrNull(clubObj, "country");
      const crep = isNumber(clubObj.reputation) ? Number(clubObj.reputation) : null;
      for (const p of plist) {
        if (isPlainObject(p)) {
          evaluatePlayer(p, false, tid, clubName, lgDisplay, clubCountry, crep);
        }
      }
    }

    for (const p of career.freeAgents || []) {
      if (isPlainObject(p)) {
        evaluatePlayer(p, true, null, "Free Agent", null, null, null);
      }
    }

    const limit = Math.max(1, Math.trunc(perMarketLimit));
    const selectedById = {};
    for (const ch of MARKET_CHANNELS) {
      const items = buckets[ch];
      items.sort((a, b) => {
        if (a[0] !== b[0]) return b[0] - a[0];
        const c1 = cmpStr(a[1], b[1]);
        if (c1 !== 0) return c1;
        return cmpStr(a[2], b[2]);
      });
      for (const [, , pid, row] of items.slice(0, limit)) {
        if (!Object.prototype.hasOwnProperty.call(selectedById, pid)) {
          selectedById[pid] = row;
        }
      }
    }

    const candidates = Object.values(selectedById);
    candidates.sort((a, b) => {
      if (a.scanScore !== b.scanScore) return b.scanScore - a.scanScore;
      const c1 = cmpStr(a.name || "", b.name || "");
      if (c1 !== 0) return c1;
      return cmpStr(a.id || "", b.id || "");
    });

    const needsScoutingCount = candidates.filter((c) => c.needsScouting).length;
    const needFitOpen = candidates.filter((c) => c.needsScouting && c.fitsNeed);
    const needFitScouted = candidates.filter((c) => c.scouted && c.fitsNeed);

    counts.candidatesTotal = candidates.length;
    counts.needsScoutingCount = needsScoutingCount;
    counts.scoutedCandidatesCount = candidates.length - needsScoutingCount;

    const structuredActions = [];
    if (needFitOpen.length > 0) {
      const topNames = needFitOpen.slice(0, 3).map((c) => `${c.name} (${c.role})`).join(", ");
      const slotsTxt = neededSlots.join(", ");
      structuredActions.push({
        id: "mkt:scout-observations",
        tag: "Market",
        severity: "info",
        title: `Scout Observation Leads: ${needFitOpen.length} open-market target(s) fit ${slotsTxt}`,
        desc: `Top leads to put under scout observation: ${topNames}. Open Market Scanner to filter by market.`,
      });
    }

    return [
      {
        neededSlots: neededSlots.slice(),
        neededRoleGroups: neededGroups,
        clubContext: {
          reputation: userRep !== null ? pyRound(userRep, 1) : null,
          xiAvgRating: xiAvg,
          cash,
          transferBudget: isNumber(tbRaw) ? pyRound(tbRaw) : null,
          maxClauseFee,
          scoutPackage: getOrNull(team, "scoutPackage"),
        },
        counts,
        summary: {
          needFitOpenCount: needFitOpen.length,
          needFitScoutedCount: needFitScouted.length,
        },
        candidates,
      },
      structuredActions,
    ];
  }

  function extractDigestFromRoot(root, options) {
    const opts = options || {};
    const includeSpoilers = Boolean(opts.includeSpoilers);
    const maxFreeAgents = opts.maxFreeAgents != null ? opts.maxFreeAgents : 25;
    const redact = Boolean(opts.redact);
    const marketLimit = opts.marketLimit != null ? opts.marketLimit : 20;
    const rawSavePath = opts.savePath != null ? String(opts.savePath) : "career.wlf";
    const sourceKind = opts.sourceKind != null ? String(opts.sourceKind) : "browser-file";

    if (!isPlainObject(root) || !isPlainObject(root.career)) {
      throw new Error("Invalid save structure: missing 'career' object.");
    }
    const career = root.career;
    const userTeamId = career.userTeamId;
    const teamsById = {};
    for (const t of career.teams || []) {
      if (isPlainObject(t) && t.id != null) {
        teamsById[t.id] = t;
      }
    }
    const team = teamsById[userTeamId];
    if (!team) {
      throw new Error("Invalid save structure: managed club not found in career teams.");
    }

    const playersMap = isPlainObject(career.playersMap) ? career.playersMap : {};
    const squadRaw = Array.isArray(playersMap[userTeamId]) ? playersMap[userTeamId] : [];

    const leagueMap = {};
    for (const lg of career.leagues || []) {
      if (isPlainObject(lg) && lg.id != null) {
        leagueMap[lg.id] = lg;
      }
    }
    const league = leagueMap[team.leagueId] || {};
    const calendarDate = career.calendarDate || "";
    const seasonYear = career.seasonYear || 0;
    const inboxCutoff = recentDateCutoff(calendarDate, 90);

    // Squad & expiring contracts (net loan wages)
    const squad = squadRaw.map((p) => playerStatsRow(p, true));
    squad.sort((a, b) => {
      const ra = -(a.rating || 0);
      const rb = -(b.rating || 0);
      if (ra !== rb) return ra - rb;
      return -(a.potential || 0) - -(b.potential || 0);
    });
    let loanedOutWageWeekly = 0;
    for (const [tid, plist] of Object.entries(playersMap)) {
      if (tid === userTeamId || !Array.isArray(plist)) continue;
      for (const p of plist) {
        if (isPlainObject(p) && p.loanFromTeamId === userTeamId) {
          loanedOutWageWeekly += p.loanParentPays || 0;
        }
      }
    }
    const totalWagesYearly = pyRound(
      (squad.reduce((sum, p) => sum + p.clubWageWeekly, 0) + loanedOutWageWeekly) * 52
    );
    const expiring = squad.filter(
      (p) => !p.isLoan && isExpiringContract(p.contractEnd, calendarDate, seasonYear)
    );
    const unhappy = squad.filter(
      (p) => p.isUnhappyOrListed || (p.morale != null ? p.morale : 100) < 55
    );
    const unhappySet = new Set(unhappy);

    // Youth intake & club squads
    const academy = safeDict(team, "academy");
    const intake = safeDict(academy, "intake");
    const intakeBoys = summarizeYouthList(
      intake.boys || [],
      includeSpoilers,
      seasonYear,
      "Intake",
      true
    );
    const academyBoys = summarizeYouthList(
      academy.boys || [],
      includeSpoilers,
      seasonYear,
      "Academy"
    );
    const reserveSquad = summarizeYouthList(
      team.reserveSquad || [],
      includeSpoilers,
      seasonYear,
      "Reserve"
    );
    const academySquad = summarizeYouthList(
      team.academySquad || [],
      includeSpoilers,
      seasonYear,
      "U19"
    );

    // Preseason friendly offers
    const preseason = safeDict(career, "preseason");
    const friendlyOffers = [];
    for (const offer of preseason.offers || []) {
      const opp = teamsById[offer.opponentId] || {};
      let avgOvr = null;
      if (includeSpoilers) {
        const oppPlayers = playersMap[offer.opponentId] || [];
        if (oppPlayers.length) {
          avgOvr = pyRound(
            oppPlayers.reduce((sum, p) => sum + (p.rating || 0), 0) / oppPlayers.length,
            1
          );
        }
      }
      friendlyOffers.push({
        date: getOrNull(offer, "date"),
        home: Boolean(offer.home),
        opponent: opp.name || getOrNull(offer, "opponentId"),
        opponentAvgOVR: avgOvr,
        opponentRep: getOrNull(opp, "reputation"),
      });
    }

    // Build global player index once (reused for sell-ons, shortlist & agent talks)
    const globalPlayers = {};
    for (const [tid, plist] of Object.entries(playersMap)) {
      if (!Array.isArray(plist)) continue;
      const cname = teamsById[tid] && teamsById[tid].name !== undefined ? teamsById[tid].name : tid;
      for (const p of plist) {
        if (isPlainObject(p) && p.id) {
          globalPlayers[p.id] = [p, cname];
        }
      }
    }
    for (const p of career.freeAgents || []) {
      if (isPlainObject(p) && p.id && !Object.prototype.hasOwnProperty.call(globalPlayers, p.id)) {
        globalPlayers[p.id] = [p, "Free Agent"];
      }
    }

    // Domain section builders
    const [leagueStandings, recentResults, upcoming, nextMatchPreview] = buildStandingsAndFixtures(
      career,
      userTeamId,
      getOrNull(team, "leagueId"),
      teamsById,
      playersMap
    );
    const [seasonDiagnostics, perfActions] = analyzeSeasonPerformance(
      career,
      userTeamId,
      getOrNull(team, "leagueId"),
      teamsById,
      playersMap
    );
    const nextOpponentId = upcoming.length ? getOrNull(upcoming[0], "opponentId") : null;
    const [tacticsDigest, tacActions] = analyzeTactics(
      career,
      team,
      squadRaw,
      teamsById,
      playersMap,
      nextOpponentId,
      nextMatchPreview
    );
    const [growthDigest, devActions] = analyzeGrowth(career, squadRaw, team, nextMatchPreview);
    const [financesDigest, econActions] = analyzeEconomy(
      career,
      team,
      totalWagesYearly,
      inboxCutoff,
      teamsById,
      globalPlayers
    );
    const [clubClimateDigest, climateActions] = analyzeClubClimate(
      career,
      team,
      userTeamId,
      seasonYear
    );
    const [marketDigest, mktActions] = analyzeMarket(squad, tacticsDigest.lineup);
    const [loansDigest, loanActions] = analyzeLoans(
      career,
      userTeamId,
      squadRaw,
      playersMap,
      teamsById,
      marketDigest.xiAvgRating,
      calendarDate,
      seasonYear
    );

    // Free agents, fog-of-war-safe shortlist resolution, idle scouts & agent talks
    const scouting = safeDict(career, "scouting");
    const knownIds = new Set(Object.keys(safeDict(scouting, "known")));
    const faCandidates = [];
    for (const player of career.freeAgents || []) {
      const isKnown = knownIds.has(player.id);
      if (!includeSpoilers && !isKnown) continue;
      faCandidates.push(
        Object.assign(playerStatsRow(player, includeSpoilers), { scouted: isKnown })
      );
    }
    faCandidates.sort((a, b) => {
      const ra = -(a.rating || 0);
      const rb = -(b.rating || 0);
      if (ra !== rb) return ra - rb;
      return (a.wageWeekly || 0) - (b.wageWeekly || 0);
    });
    const faSliced = faCandidates.slice(0, maxFreeAgents);

    const rawAgentTalks = safeDict(career, "agentTalks");
    const agentByPid = {};
    const agentTalksSummary = [];
    for (const talk of Object.values(rawAgentTalks)) {
      if (!isPlainObject(talk) || !talk.playerId) continue;
      const pid = talk.playerId;
      const plEntry = globalPlayers[pid];
      const plName = plEntry ? getOrNull(plEntry[0], "name") : pid;
      const item = {
        playerId: pid,
        playerName: plName,
        matter: getOrNull(talk, "matter"),
        locked: Boolean(talk.locked),
        day: getOrNull(talk, "day"),
        quotes: getOrNull(talk, "quotes"),
      };
      agentByPid[pid] = item;
      agentTalksSummary.push(item);
    }
    agentTalksSummary.sort((a, b) => {
      const c1 = cmpStr(b.day || "", a.day || "");
      if (c1 !== 0) return c1;
      return cmpStr(b.playerId || "", a.playerId || "");
    });

    const targetIds = [];
    const seenTargets = new Set();
    for (const pid of career.shortlist || []) {
      if (typeof pid === "string" && !seenTargets.has(pid)) {
        seenTargets.add(pid);
        targetIds.push(pid);
      }
    }
    for (const wl of career.watchLists || []) {
      if (isPlainObject(wl)) {
        for (const pid of wl.ids || []) {
          if (typeof pid === "string" && !seenTargets.has(pid)) {
            seenTargets.add(pid);
            targetIds.push(pid);
          }
        }
      }
    }

    const shortlistResolved = [];
    for (const pid of targetIds) {
      const entry = globalPlayers[pid];
      if (!entry) continue;
      const [p, clubName] = entry;
      const isKnown = knownIds.has(pid);
      const role = roleCode(p);
      if (isKnown || includeSpoilers) {
        const potVal = includeSpoilers ? getOrNull(p, "potential") : getOrNull(p, "potentialBand");
        const cEnd = getOrNull(p, "contractEnd");
        shortlistResolved.push({
          id: pid,
          name: getOrNull(p, "name"),
          club: clubName,
          age: getOrNull(p, "age"),
          role,
          roleGroup: roleGroup(role),
          rating: getOrNull(p, "rating"),
          potential: potVal,
          wageYearly: pyRound((p.wage || 0) * 52),
          value: p.value || 0,
          contractEnd: cEnd,
          isExpiring: isExpiringContract(cEnd, calendarDate, seasonYear),
          scouted: isKnown,
          agentTalk: agentByPid[pid] || null,
        });
      } else {
        shortlistResolved.push({
          id: pid,
          name: getOrNull(p, "name"),
          club: clubName,
          age: getOrNull(p, "age"),
          role,
          roleGroup: roleGroup(role),
          rating: null,
          potential: null,
          wageYearly: null,
          value: null,
          contractEnd: null,
          isExpiring: false,
          scouted: false,
          agentTalk: agentByPid[pid] || null,
        });
      }
    }
    shortlistResolved.sort((a, b) => {
      const sa = a.scouted ? 0 : 1;
      const sb = b.scouted ? 0 : 1;
      if (sa !== sb) return sa - sb;
      const ra = -(a.rating || 0);
      const rb = -(b.rating || 0);
      if (ra !== rb) return ra - rb;
      return cmpStr(a.name || "", b.name || "");
    });

    const assignments = Array.isArray(scouting.assignments) ? scouting.assignments : [];
    let activeAssignmentsCount = 0;
    for (const a of assignments) {
      if (
        isPlainObject(a) &&
        !a.done &&
        (!calendarDate || (a.endsOn || "") > calendarDate)
      ) {
        activeAssignmentsCount += 1;
      }
    }
    const completedAssignmentsCount = assignments.length - activeAssignmentsCount;
    if (assignments.length > 0 && activeAssignmentsCount === 0) {
      const msg = `Scouting Idle: all ${assignments.length} assignment(s) finished — send scouts out`;
      marketDigest.marketNeeds.push(msg);
      mktActions.push({
        id: "mkt:scouting-idle",
        tag: "Market",
        severity: "info",
        title: msg,
        desc: "Open Scouting -> Assignments to dispatch scouts to target leagues or regions.",
      });
    }

    const [marketScannerDigest, scannerActions] = scanMarkets(
      career,
      userTeamId,
      team,
      teamsById,
      leagueMap,
      playersMap,
      marketDigest.xiAvgRating,
      marketDigest.neededSlots,
      agentByPid,
      calendarDate,
      seasonYear,
      includeSpoilers,
      marketLimit
    );

    // Release clause poaching risk for own non-loan players
    const clauseActions = [];
    for (const p of squad) {
      const fee = p.releaseClauseFee;
      const val = p.value || 0;
      if (!p.isLoan && isNumber(fee) && fee > 0 && val > 0 && fee <= val * 1.25) {
        const msg = `Release Clause Risk: ${p.name} clause ${fmtComma(pyRound(fee))} € is close to market value (${fmtComma(pyRound(val))} €)`;
        clauseActions.push({
          id: `contract:release-clause:${slugify(p.name)}`,
          tag: "Contract",
          severity: "warn",
          title: msg,
          desc: "Renegotiate contract to raise or remove the release clause before clubs trigger it.",
        });
      }
    }

    // Active promises from career.contacts.promises
    const activePromises = (safeDict(career, "contacts").promises || [])
      .filter((pr) => isPlainObject(pr) && !pr.settled && pr.state === "RUNS")
      .map((pr) => ({
        kind: getOrNull(pr, "kind"),
        given: getOrNull(pr, "given"),
        to: getOrNull(pr, "to"),
        fixtureId: getOrNull(pr, "fixtureId"),
      }));
    activePromises.sort((a, b) => {
      const c1 = cmpStr(b.given || "", a.given || "");
      if (c1 !== 0) return c1;
      return cmpStr(b.kind || "", a.kind || "");
    });

    const rawNegotiations = career.negotiations;
    const negotiationsList = Array.isArray(rawNegotiations)
      ? rawNegotiations
      : isPlainObject(rawNegotiations)
      ? Object.values(rawNegotiations)
      : [];

    // Manager contract, abilities, crew seats, courses & personal
    const manager = safeDict(career, "manager");
    const skills = safeDict(manager, "skills");
    const earnedPts = (skills.earned || []).reduce((sum, e) => sum + ((e && e.points) || 0), 0);
    const takenNodes = Array.isArray(skills.nodes) ? skills.nodes : [];
    const remainingSkillSlots = Math.max(0, MAX_MANAGER_SKILLS - takenNodes.length);
    const freePoints = Math.min(Math.max(0, earnedPts - takenNodes.length), remainingSkillSlots);

    const crewRaw = safeDict(manager, "crew");
    const crewSeats = safeDict(crewRaw, "seats");
    const crewEarned = (crewRaw.earned || []).reduce(
      (sum, e) => sum + (isPlainObject(e) ? (e.points || 0) : 0),
      0
    );
    let crewUsed = 0;
    for (const v of Object.values(crewSeats)) {
      if (isNumber(v)) crewUsed += Math.trunc(v);
    }
    const freeCrewPoints = Math.max(0, crewEarned - crewUsed);

    const coursesRaw = safeDict(manager, "courses");
    const coursesDone = Array.isArray(coursesRaw.done) ? coursesRaw.done : [];
    const coursesRunning = Array.isArray(coursesRaw.running) ? coursesRaw.running : [];
    const licenceLevel = getOrNull(safeDict(manager, "licence"), "level");

    const academyDeepRaw = safeDict(academy, "deep");
    const academyPartners = Array.isArray(academy.partners) ? academy.partners : [];
    const academyDeep =
      !isEmptyObj(academyDeepRaw) || academyPartners.length > 0
        ? {
            prestige: getOrNull(academyDeepRaw, "prestige"),
            school: getOrNull(academyDeepRaw, "school"),
            specialistsCount: (academyDeepRaw.specialists || []).length,
            activeArcsCount: (academyDeepRaw.activeArcs || []).length,
            satellitePartnersCount: academyPartners.length,
          }
        : null;

    // Recent high-priority / unread inbox alerts
    const inboxAlerts = (career.inboxMessages || [])
      .filter(
        (msg) =>
          (msg.priority === "HIGH" || !msg.read) &&
          (!inboxCutoff || (msg.date || "") >= inboxCutoff)
      )
      .map((msg) => ({
        date: getOrNull(msg, "date"),
        category: getOrNull(msg, "category"),
        kind: getOrNull(msg, "kind"),
        priority: getOrNull(msg, "priority"),
        read: Boolean(msg.read),
        params: getOrNull(msg, "params"),
        lines: getOrNull(msg, "lines"),
      }));
    inboxAlerts.sort((a, b) => cmpStr(b.date || "", a.date || ""));

    const renewalPriorities = expiring
      .slice()
      .sort((a, b) => {
        const pa = -(a.potential || 0);
        const pb = -(b.potential || 0);
        if (pa !== pb) return pa - pb;
        return -(a.rating || 0) - -(b.rating || 0);
      })
      .map((p) => playerBrief(p, { contractEnd: p.contractEnd }));

    // Stable content-addressed action checklist items
    const actionItems = [];
    if (freePoints > 0) {
      actionItems.push({
        id: "mgr:free-skill-points",
        tag: "Manager",
        severity: "gold",
        title: `Spend ${freePoints} unspent manager ability point(s)`,
        desc: "Open Manager -> Skills and allocate your free points.",
      });
    }
    if (freeCrewPoints > 0) {
      actionItems.push({
        id: "mgr:free-crew-points",
        tag: "Manager",
        severity: "gold",
        title: `Allocate ${freeCrewPoints} unspent backroom crew seat(s)`,
        desc: "Open Manager -> Crew and assign earned backroom specialist seats.",
      });
    }
    if (
      !isEmptyObj(coursesRaw) &&
      coursesRunning.length === 0 &&
      (licenceLevel !== "PRO" || coursesDone.length < 5)
    ) {
      actionItems.push({
        id: "mgr:idle-course",
        tag: "Manager",
        severity: "info",
        title: `Manager Study Slot Free: no course running (licence ${licenceLevel || "none"}, ${coursesDone.length} completed)`,
        desc: "Start a coaching licence or specialist course in Manager -> Courses.",
      });
    }
    actionItems.push(...tacActions);
    actionItems.push(...perfActions);
    actionItems.push(...devActions);
    actionItems.push(...loanActions);
    actionItems.push(...econActions);
    actionItems.push(...climateActions);
    actionItems.push(...clauseActions);
    for (const player of renewalPriorities.slice(0, 4)) {
      actionItems.push({
        id: `contract:${slugify(player.name)}:${player.contractEnd || ""}`,
        tag: "Contract",
        severity: "info",
        title: `Contract decision: ${player.name} (${player.role}, ${player.rating}/${player.potential})`,
        desc: `Expires ${player.contractEnd} · ${fmtComma(player.wageYearly)} €/yr`,
      });
    }
    actionItems.push(...mktActions.slice(0, 5));
    actionItems.push(...scannerActions);

    const leagueDisplay = league.name || league.shortName || getOrNull(team, "leagueId");
    const leagueTotalRounds = league.totalRounds || getOrNull(career, "totalRounds");

    const intakeMeta = {};
    for (const k of ["day", "until", "pick"]) {
      if (Object.prototype.hasOwnProperty.call(intake, k)) {
        intakeMeta[k] = getOrNull(intake, k);
      }
    }

    return {
      meta: {
        savePath: redact ? basename(rawSavePath) : rawSavePath,
        sourceKind,
        savedAt: getOrNull(root, "savedAt"),
        gameVersion: getOrNull(root, "game"),
        schema: getOrNull(root, "schema"),
        attributeMasking: getOrNull(career, "attributeMasking"),
        spoilersIncluded: includeSpoilers,
      },
      club: {
        id: userTeamId,
        name: getOrNull(team, "name"),
        country: getOrNull(team, "country"),
        leagueId: getOrNull(team, "leagueId"),
        leagueName: leagueDisplay,
        leagueTeams: (league.teams || []).length,
        leagueTotalRounds,
        leagueBroadcastPool: getOrNull(league, "broadcastPool"),
        leagueTitleSponsor: getOrNull(league, "titleSponsor"),
        calendarDate,
        seasonYear,
        currentRound: getOrNull(career, "currentRound"),
        totalRounds: leagueTotalRounds,
        boardTarget: getOrNull(team, "boardTarget"),
        boardExpectedRank: getOrNull(team, "boardExpectedRank"),
        reputation: getOrNull(team, "reputation"),
        fanMood: getOrNull(team, "fanMood"),
        payLevel: getOrNull(team, "payLevel"),
      },
      manager: {
        name: redact ? "Manager" : getOrNull(manager, "name"),
        reputation: getOrNull(manager, "reputation"),
        boardConfidence: getOrNull(manager, "boardConfidence"),
        record: {
          managed: getOrNull(manager, "matchesManaged"),
          W: getOrNull(manager, "wins"),
          D: getOrNull(manager, "draws"),
          L: getOrNull(manager, "losses"),
        },
        trophies: getOrNull(manager, "trophies"),
        contract: getOrNull(manager, "contract"),
        renewalSeason: getOrNull(manager, "renewalSeason"),
        skills: {
          earnedPoints: earnedPts,
          takenNodes,
          freePoints,
          earnedLog: getOrNull(skills, "earned"),
        },
        crew: {
          earnedPoints: crewEarned,
          allocatedSeats: crewUsed,
          freeCrewPoints,
          seats: crewSeats,
        },
        courses: {
          licenceLevel,
          doneCount: coursesDone.length,
          running: coursesRunning,
        },
        personal: {
          sponsorDeal: getOrNull(safeDict(manager, "personalSponsor"), "deal"),
          sideJobOffersCount: (safeDict(manager, "sideJobs").offers || []).length,
          jobOffersCount: (manager.jobOffers || []).length,
        },
        activePromises,
      },
      actionItems,
      seasonReview: getOrNull(career, "seasonReview"),
      finances: financesDigest,
      clubClimate: clubClimateDigest,
      tactics: tacticsDigest,
      training: getOrNull(team, "training"),
      growthAndDev: growthDigest,
      loans: loansDigest,
      preseason: {
        season: getOrNull(preseason, "season"),
        camp: getOrNull(preseason, "camp"),
        friendlyOffers,
      },
      leagueStandings,
      seasonDiagnostics,
      recentResults,
      upcomingFixtures: upcoming,
      nextMatchPreview,
      squadSummary: {
        count: squad.length,
        avgAge: squad.length
          ? pyRound(squad.reduce((sum, p) => sum + (p.age || 0), 0) / squad.length, 1)
          : 0,
        totalWagesYearly,
        totalValue: squad.reduce((sum, p) => sum + (p.value || 0), 0),
        expiringCount: expiring.length,
        expiringNextSummerCount: expiring.length,
        unhappyCount: unhappy.length,
        injuredCount: squad.filter((p) => (p.injuredWeeks || 0) > 0).length,
      },
      squad,
      expiringContracts: expiring,
      renewalPriorities,
      unhappyOrListed: squad.filter(
        (p) => unhappySet.has(p) || p.isTransferListed || p.isLoanListed
      ),
      marketAudit: marketDigest,
      youth: {
        intakeMeta,
        intakeBoys,
        academyBoys,
        academyDirector: getOrNull(academy, "director"),
        academyDeep,
        reserveSquadCount: reserveSquad.length,
        topReserveProspects: reserveSquad.slice(0, 15),
        academySquadCount: academySquad.length,
        topAcademyProspects: academySquad.slice(0, 10),
      },
      scouting: {
        knownCount: knownIds.size,
        assignments,
        activeAssignmentsCount,
        completedAssignmentsCount,
        watchLists: career.watchLists || [],
        shortlist: career.shortlist || [],
        shortlistResolved,
        agentTalks: agentTalksSummary,
        incomingOffers: career.incomingOffers || [],
        negotiations: negotiationsList,
      },
      marketScanner: marketScannerDigest,
      freeAgentHighlights: faSliced,
      recentInboxAlerts: inboxAlerts.slice(0, 30),
    };
  }

  function applyDigestRedaction(digest, redact) {
    if (!redact || !isPlainObject(digest)) return digest;
    const copy = JSON.parse(JSON.stringify(digest));
    if (isPlainObject(copy.meta) && copy.meta.savePath) {
      copy.meta.savePath = basename(copy.meta.savePath);
    }
    if (isPlainObject(copy.manager)) {
      copy.manager.name = "Manager";
    }
    return copy;
  }

  const api = {
    decodeSaveBuffer,
    extractDigestFromRoot,
    applyDigestRedaction,
    slugify,
    pyRound,
    recentDateCutoff,
    isExpiringContract,
    SLOT_TO_ROLES,
  };

  if (typeof globalScope !== "undefined") {
    globalScope.WlfExtractor = api;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
