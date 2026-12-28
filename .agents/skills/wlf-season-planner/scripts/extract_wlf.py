#!/usr/bin/env python3
"""Read-only extractor for World League Football (.wlf) career saves.

Produces a compact JSON digest (~40-100 KB) covering club state, finances,
sponsors, stadium, tactics, training, squad + expiring contracts, youth intake,
reserve/academy squads, preseason offers/camp, manager contract & abilities,
inbox alerts, season review, and optionally free-agent / market candidates.

Can also print a Markdown terminal summary (--summary) or generate an
interactive single-file HTML Season Command Center (--html).

100% read-only: never modifies career.wlf or IndexedDB files.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import gzip
import json
import os
import re
import statistics
import sys
import webbrowser
import zlib
from pathlib import Path
from typing import Any

WLF_APP_ID = "5484940"
FATIGUE_THRESHOLD = 82
WAGE_RATIO_WARN_PCT = 55
CASH_BUFFER_WEEKS = 8
POT_GAP_STAR_THRESHOLD = 8
MIN_FOCUS_SLOTS = 5
MAX_MANAGER_SKILLS = 10
EXPIRING_WINDOW_DAYS = 365
YELLOW_RISK_THRESHOLD = 4
STRICT_REFEREE_THRESHOLD = 0.75
PITCH_WEAR_WARN = 0.55
CONGESTION_MAX_DAYS = 3
SET_PIECE_GAP_THRESHOLD = 12
PLANB_FAMILIARITY_MIN = 60
TRAINING_RISK_WARN = 1.15

_AUTO_HTML = object()

SLOT_TO_ROLES: dict[str, set[str]] = {
    "GK": {"GK", "POR"},
    "LB": {"DL", "LB", "TS"},
    "CB": {"DC", "CB"},
    "RB": {"DR", "RB", "TD"},
    "LWB": {"DL", "WBL", "TS"},
    "RWB": {"DR", "WBR", "TD"},
    "DM": {"DM", "MED", "MDC"},
    "CM": {"MC", "CM", "CC"},
    "LM": {"ML", "LM", "CS"},
    "RM": {"MR", "RM", "CD"},
    "AM": {"AMC", "CAM", "TRQ", "AM"},
    "AMC": {"AMC", "CAM", "TRQ", "AM"},
    "CAM": {"AMC", "CAM", "TRQ", "AM"},
    "LW": {"AML", "LW", "AS"},
    "RW": {"AMR", "RW", "AD"},
    "ST": {"ST", "CF", "FW", "ATT"},
}

GK_ROLES: set[str] = SLOT_TO_ROLES["GK"]
DEF_ROLES: set[str] = (
    SLOT_TO_ROLES["LB"]
    | SLOT_TO_ROLES["CB"]
    | SLOT_TO_ROLES["RB"]
    | SLOT_TO_ROLES["LWB"]
    | SLOT_TO_ROLES["RWB"]
    | {"DF"}
)
ATT_ROLES: set[str] = SLOT_TO_ROLES["ST"] | SLOT_TO_ROLES["LW"] | SLOT_TO_ROLES["RW"]


@dataclasses.dataclass(frozen=True)
class SaveSpec:
    path: Path
    source_kind: str
    explicit: bool = False


def _safe_dict(obj: Any, key: str) -> dict[str, Any]:
    val = obj.get(key) if isinstance(obj, dict) else None
    return val if isinstance(val, dict) else {}


def _configure_stdio_utf8() -> None:
    """Prevent UnicodeEncodeError on legacy Windows console codepages."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def candidate_wlf_roots(platform_name: str | None = None) -> list[Path]:
    """Return OS-appropriate candidate 'World League Football' data directories."""
    plat = platform_name or sys.platform
    home = Path.home()
    roots: list[Path] = []

    if plat.startswith("win"):
        appdata = os.environ.get("APPDATA")
        if appdata:
            roots.append(Path(appdata) / "World League Football")
        fallback = home / "AppData/Roaming/World League Football"
        if fallback not in roots:
            roots.append(fallback)
    elif plat == "darwin":
        roots.append(home / "Library/Application Support/World League Football")
    else:
        roots.append(home / ".config/World League Football")
        proton_rel = (
            f"steamapps/compatdata/{WLF_APP_ID}/pfx/drive_c/users/steamuser/"
            "AppData/Roaming/World League Football"
        )
        roots.append(home / ".local/share/Steam" / proton_rel)
        roots.append(home / ".steam/steam" / proton_rel)
        roots.append(home / ".var/app/com.valvesoftware.Steam/.local/share/Steam" / proton_rel)

    return roots


def _snappy_decompress(src: bytes) -> bytes:
    """Pure-stdlib raw Snappy decompressor for Chromium IndexedDB value blobs."""
    n = len(src)
    if n == 0:
        raise ValueError("Empty Snappy payload")
    i = 0
    uncompressed_len = 0
    shift = 0
    while True:
        if i >= n or shift > 35:
            raise ValueError("Corrupted Snappy varint header")
        byte = src[i]
        i += 1
        uncompressed_len |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            break
        shift += 7

    out = bytearray()
    while i < n:
        tag = src[i]
        i += 1
        tag_type = tag & 0x03
        if tag_type == 0:
            lit_len = tag >> 2
            if lit_len < 60:
                length = lit_len + 1
            else:
                nb = lit_len - 59
                if i + nb > n:
                    raise ValueError("Truncated Snappy literal length")
                length = int.from_bytes(src[i : i + nb], "little") + 1
                i += nb
            if i + length > n:
                raise ValueError("Truncated Snappy literal bytes")
            out.extend(src[i : i + length])
            i += length
        else:
            if tag_type == 1:
                if i >= n:
                    raise ValueError("Truncated Snappy copy-1 offset")
                length = ((tag >> 2) & 0x07) + 4
                offset = ((tag & 0xE0) << 3) | src[i]
                i += 1
            elif tag_type == 2:
                if i + 2 > n:
                    raise ValueError("Truncated Snappy copy-2 offset")
                length = (tag >> 2) + 1
                offset = int.from_bytes(src[i : i + 2], "little")
                i += 2
            else:
                if i + 4 > n:
                    raise ValueError("Truncated Snappy copy-4 offset")
                length = (tag >> 2) + 1
                offset = int.from_bytes(src[i : i + 4], "little")
                i += 4
            if offset <= 0 or offset > len(out):
                raise ValueError("Invalid Snappy back-reference offset")
            start = len(out) - offset
            if length <= offset:
                out.extend(out[start : start + length])
            else:
                for k in range(length):
                    out.append(out[start + k])
        if len(out) > uncompressed_len:
            raise ValueError("Snappy output exceeded declared length")

    if len(out) != uncompressed_len:
        raise ValueError(f"Snappy length mismatch ({len(out)} != {uncompressed_len})")
    return bytes(out)


def _read_leb128(buf: bytes, pos: int) -> tuple[int, int]:
    shift = 0
    length = 0
    while True:
        if pos >= len(buf) or shift > 35:
            raise ValueError("Corrupted varint length header")
        byte = buf[pos]
        pos += 1
        length |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            break
        shift += 7
    return length, pos


def find_newest_indexeddb_blob(wlf_root: Path) -> Path | None:
    """Locate the newest large standalone career blob inside Electron IndexedDB (skipping careerBook delta checkpoints)."""
    blob_dir = wlf_root / "IndexedDB/wlf_game_0.indexeddb.blob/1"
    if not blob_dir.is_dir():
        return None
    candidates: list[tuple[float, Path]] = []
    for path in blob_dir.rglob("*"):
        if not path.is_file():
            continue
        try:
            st = path.stat()
            if st.st_size < 1_000_000:
                continue
            with path.open("rb") as fh:
                head = fh.read(256)
            if b"careerBook" in head:
                continue
            if b"wlfRawDeflateUtf8" in head or b"wlfJson" in head:
                candidates.append((st.st_mtime, path))
        except OSError:
            continue
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def find_save_candidates(explicit: str | None, platform_name: str | None = None) -> list[SaveSpec]:
    """Return ranked candidate save specs (newest first across cloud .wlf and live IndexedDB)."""
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            sys.exit(f"Save file not found: {path}")
        kind = "cloud" if path.suffix == ".wlf" else "indexeddb-live"
        return [SaveSpec(path=path, source_kind=kind, explicit=True)]

    found: list[tuple[float, SaveSpec]] = []
    seen_resolved: set[Path] = set()
    roots = candidate_wlf_roots(platform_name=platform_name)
    for root in roots:
        cloud = root / "cloud/career.wlf"
        if cloud.is_file():
            try:
                resolved = cloud.resolve()
                if resolved not in seen_resolved:
                    seen_resolved.add(resolved)
                    found.append((cloud.stat().st_mtime, SaveSpec(path=cloud, source_kind="cloud")))
            except OSError:
                pass
        blob = find_newest_indexeddb_blob(root)
        if blob is not None:
            try:
                resolved = blob.resolve()
                if resolved not in seen_resolved:
                    seen_resolved.add(resolved)
                    found.append((blob.stat().st_mtime, SaveSpec(path=blob, source_kind="indexeddb-live")))
            except OSError:
                pass

    if found:
        found.sort(key=lambda item: item[0], reverse=True)
        return [spec for _, spec in found]

    searched = "\n  ".join(str(r) for r in roots)
    sys.exit(
        "Could not locate a World League Football career save.\n"
        "Pass --save <path-to-career.wlf> explicitly. Searched directories:\n"
        f"  {searched}"
    )


def _is_standalone_career(career: Any) -> bool:
    if not isinstance(career, dict) or not career.get("userTeamId"):
        return False
    teams = career.get("teams")
    if isinstance(teams, list) and teams and not isinstance(teams[0], dict):
        return False
    return True


def _wrap_indexeddb_payload(payload: Any, path: Path, explicit: bool) -> tuple[dict[str, Any], SaveSpec]:
    if isinstance(payload, dict) and "career" in payload and "format" in payload:
        if not _is_standalone_career(payload.get("career")):
            raise ValueError(
                f"IndexedDB blob is an incremental careerBook delta, not a standalone save: {path}"
            )
        return payload, SaveSpec(path=path, source_kind="gzip-json", explicit=explicit)
    if not _is_standalone_career(payload):
        if isinstance(payload, dict) and ("careerBook" in payload or "careerDelta" in payload):
            raise ValueError(
                f"IndexedDB blob is an incremental careerBook delta, not a standalone save (use cloud/career.wlf): {path}"
            )
        raise ValueError(f"Decoded IndexedDB blob is not a WLF career save: {path}")
    mtime_iso = datetime.datetime.fromtimestamp(
        path.stat().st_mtime, tz=datetime.timezone.utc
    ).isoformat()
    return (
        {
            "format": "wlf-indexeddb-live",
            "savedAt": mtime_iso,
            "game": None,
            "schema": payload.get("schemaVersion"),
            "career": payload,
        },
        SaveSpec(path=path, source_kind="indexeddb-live", explicit=explicit),
    )


def _decode_single_save(spec: SaveSpec) -> tuple[dict[str, Any], SaveSpec]:
    """Decode one save file (gzip .wlf, live IndexedDB raw-deflate or Snappy wlfJson blob, or plain JSON)."""
    path = spec.path
    if spec.source_kind == "cloud" and path.suffix == ".wlf":
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh), spec

    buf = path.read_bytes()
    # Unwrap Chromium IndexedDB Snappy compression (\xff\x11\x02) when present
    if len(buf) > 3 and buf[:3] == b"\xff\x11\x02":
        buf = _snappy_decompress(buf[3:])

    # 1. Live IndexedDB wlfRawDeflateUtf8 marker (\x22\x04data\x42 + LEB128 length)
    deflate_marker = b"\x22\x04data\x42"
    idx = buf.find(deflate_marker)
    if idx != -1:
        length, pos = _read_leb128(buf, idx + len(deflate_marker))
        if length <= 0 or pos + length > len(buf):
            raise ValueError(f"Corrupted IndexedDB deflate length in {path}")
        raw = zlib.decompress(buf[pos : pos + length], -15)
        return _wrap_indexeddb_payload(json.loads(raw), path, spec.explicit)

    # 2. Live IndexedDB wlfJson V8 string (\x22\x07wlfJson + 0x22/0x63 + LEB128 byte length)
    wlf_json_marker = b"\x22\x07wlfJson"
    j_idx = buf.find(wlf_json_marker)
    if j_idx != -1 and j_idx + len(wlf_json_marker) < len(buf):
        tag_pos = j_idx + len(wlf_json_marker)
        str_tag = buf[tag_pos]
        if str_tag in (0x22, 0x63):
            length, pos = _read_leb128(buf, tag_pos + 1)
            if length <= 0 or pos + length > len(buf):
                raise ValueError(f"Corrupted IndexedDB wlfJson length in {path}")
            raw_slice = buf[pos : pos + length]
            if str_tag == 0x63:
                text = raw_slice.decode("utf-16-le")
            else:
                try:
                    text = raw_slice.decode("utf-8")
                except UnicodeDecodeError:
                    text = raw_slice.decode("latin-1")
            return _wrap_indexeddb_payload(json.loads(text), path, spec.explicit)

    # 3. Standard gzipped .wlf or plain JSON save
    if buf[:2] == b"\x1f\x8b":
        parsed = json.loads(gzip.decompress(buf).decode("utf-8"))
        return parsed, SaveSpec(path=path, source_kind="cloud", explicit=spec.explicit)
    try:
        parsed = json.loads(buf.decode("utf-8"))
        if isinstance(parsed, dict) and "career" in parsed:
            return parsed, SaveSpec(path=path, source_kind="json", explicit=spec.explicit)
    except (UnicodeDecodeError, json.JSONDecodeError):
        pass
    raise ValueError(f"Unrecognized IndexedDB blob format: {path}")


def load_career_root(candidates: list[SaveSpec]) -> tuple[dict[str, Any], SaveSpec]:
    """Load the first readable save, falling back if a live IndexedDB blob is locked (e.g. Windows)."""
    last_error: Exception | None = None
    for idx, spec in enumerate(candidates):
        try:
            return _decode_single_save(spec)
        except (PermissionError, OSError, ValueError, zlib.error) as exc:
            last_error = exc
            if idx + 1 < len(candidates):
                print(
                    f"Warning: could not read {spec.source_kind} save ({exc}); falling back to next save.",
                    file=sys.stderr,
                )
                continue
    sys.exit(f"Failed to read career save: {last_error}")


def role_code(player: dict[str, Any]) -> str:
    return player.get("role") or player.get("position") or "?"


def role_group(role: str | None) -> str:
    code = (role or "").upper()
    if code in GK_ROLES:
        return "GK"
    if code in DEF_ROLES:
        return "DEF"
    if code in ATT_ROLES:
        return "ATT"
    return "MID"


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "item").lower()).strip("-")
    return slug or "item"


def recent_date_cutoff(calendar_date: str, days: int = 90) -> str:
    """Return an ISO date string N days before calendar_date (calendar-agnostic)."""
    try:
        dt = datetime.date.fromisoformat(calendar_date[:10])
        return (dt - datetime.timedelta(days=days)).isoformat()
    except (ValueError, TypeError):
        return ""


def _days_between(date_a: str | None, date_b: str | None) -> int | None:
    if not date_a or not date_b:
        return None
    try:
        dt_a = datetime.date.fromisoformat(str(date_a)[:10])
        dt_b = datetime.date.fromisoformat(str(date_b)[:10])
        return (dt_b - dt_a).days
    except (ValueError, TypeError):
        return None


def _resolve_transfer_budget(team: dict[str, Any]) -> int | float | None:
    tb = team.get("transferBudget")
    if isinstance(tb, dict):
        own = tb.get("own")
        return round(own) if isinstance(own, (int, float)) else None
    if isinstance(tb, (int, float)):
        return tb
    return None


def is_expiring_contract(contract_end: str | None, calendar_date: str, season_year: int) -> bool:
    """True if a contract expires within the next 365 days (works for any league calendar)."""
    if not contract_end:
        return False
    try:
        end_dt = datetime.date.fromisoformat(contract_end[:10])
        cal_dt = datetime.date.fromisoformat(calendar_date[:10])
        return end_dt <= cal_dt + datetime.timedelta(days=EXPIRING_WINDOW_DAYS)
    except (ValueError, TypeError):
        return contract_end.startswith(str(season_year)) or contract_end.startswith(str(season_year + 1))


def _is_unhappy_or_listed(player: dict[str, Any]) -> bool:
    return bool(
        player.get("unsettled")
        or player.get("transferRequest")
        or player.get("isTransferListed")
    )


def _player_brief(player: dict[str, Any], **extra: Any) -> dict[str, Any]:
    brief = {
        "name": player["name"],
        "role": player["role"],
        "roleGroup": player["roleGroup"],
        "age": player["age"],
        "rating": player["rating"],
        "potential": player["potential"],
        "wageYearly": player["wageYearly"],
        "value": player["value"],
    }
    brief.update(extra)
    return brief


def player_stats_row(player: dict[str, Any], include_spoilers: bool = False) -> dict[str, Any]:
    """Build normalized player row for own-squad or already-filtered scouted/spoiler free agents."""
    apps = player.get("matchesPlayed", 0) or 0
    recent = player.get("recentRatings") or []
    avg_rating = round(sum(recent) / len(recent), 2) if recent else None
    last_season = player.get("lastSeason")
    role = role_code(player)
    raw_wage = player.get("wage") or 0
    loan_parent_pays = player.get("loanParentPays") or 0
    is_loan = bool(player.get("isLoan"))
    club_wage_weekly = max(0, raw_wage - loan_parent_pays) if is_loan else raw_wage
    raw_inj = player.get("injury")
    injury_summary = (
        {
            "type": raw_inj.get("type"),
            "until": raw_inj.get("until"),
            "weeksRemaining": raw_inj.get("weeksRemaining"),
            "reinjury": bool(raw_inj.get("reinjury")),
        }
        if isinstance(raw_inj, dict)
        else None
    )
    clauses = _safe_dict(player, "contractClauses")
    rel_clause = _safe_dict(player, "releaseClause")
    settled_raw = player.get("settled")
    row: dict[str, Any] = {
        "id": player.get("id"),
        "number": player.get("number"),
        "name": player.get("name"),
        "age": player.get("age"),
        "nationality": player.get("nationality"),
        "position": player.get("position"),
        "side": player.get("side"),
        "role": role,
        "roleGroup": role_group(role),
        "altRoles": player.get("altRoles") or [],
        "foot": player.get("foot"),
        "weakFoot": player.get("weakFoot"),
        "wageYearly": round(raw_wage * 52),
        "wageWeekly": raw_wage,
        "loanParentPays": loan_parent_pays,
        "clubWageWeekly": club_wage_weekly,
        "clubWageYearly": round(club_wage_weekly * 52),
        "value": player.get("value") or 0,
        "contractEnd": player.get("contractEnd"),
        "contractYears": player.get("contractYears"),
        "loanEnd": player.get("loanEnd"),
        "loanFromTeamId": player.get("loanFromTeamId"),
        "loanRole": player.get("loanRole"),
        "rolePromise": clauses.get("rolePromise"),
        "appearanceFee": clauses.get("appearanceFee"),
        "releaseClauseFee": rel_clause.get("fee"),
        "wageRefusals": player.get("wageRefusals") or 0,
        "settled": round(settled_raw, 1) if isinstance(settled_raw, (int, float)) else None,
        "morale": round(player.get("morale") or 0),
        "energy": round(player.get("energy")) if player.get("energy") is not None else None,
        "injuredWeeks": player.get("injuredWeeks") or 0,
        "injury": injury_summary,
        "suspendedMatches": player.get("suspendedMatches") or 0,
        "unsettled": bool(player.get("unsettled")),
        "unsettledReason": player.get("unsettledReason"),
        "transferRequest": bool(player.get("transferRequest")),
        "isTransferListed": bool(player.get("isTransferListed")),
        "isLoanListed": bool(player.get("isLoanListed")),
        "isLoan": is_loan,
        "isUnhappyOrListed": _is_unhappy_or_listed(player),
        "homegrown": bool(_safe_dict(player, "hg").get("club")),
        "individualGoal": player.get("goal"),
        "rating": player.get("rating"),
        "potential": player.get("potential"),
        "currentSeason": {
            "apps": apps,
            "mins": player.get("seasonMinutes") or 0,
            "goals": player.get("goals") or 0,
            "assists": player.get("assists") or 0,
            "yc": player.get("yellowCards") or 0,
            "rc": player.get("redCards") or 0,
            "recentAvg": avg_rating,
        },
        "lastSeason": last_season if isinstance(last_season, dict) else None,
    }
    if player.get("potentialBand") and not include_spoilers:
        row["potentialBand"] = player.get("potentialBand")
    return row


def _fallback_youth_name(entry: dict[str, Any], pool_label: str) -> str:
    raw_id = str(entry.get("id") or "")
    suffix = raw_id.rsplit(":", 1)[-1] if ":" in raw_id else raw_id
    born = entry.get("born")
    tag = f"#{suffix}" if suffix else "Prospect"
    if isinstance(born, int):
        return f"{pool_label} {tag} (b.{born})"
    return f"{pool_label} {tag}"


def summarize_youth_list(
    entries: list[dict[str, Any]],
    include_spoilers: bool,
    season_year: int | None = None,
    pool_label: str = "Youth",
    mask_without_band: bool = False,
) -> list[dict[str, Any]]:
    """Normalize intake/academy/reserve youth prospects with computed age and readable fallback names."""
    out: list[dict[str, Any]] = []
    for entry in entries:
        born = entry.get("born")
        age = entry.get("age")
        if age is None and isinstance(born, int) and isinstance(season_year, int):
            age = max(0, season_year - born)
        name = entry.get("name") or _fallback_youth_name(entry, pool_label)
        role = entry.get("role") or entry.get("position") or "?"

        if include_spoilers:
            potential = entry.get("potential")
        elif "potentialBand" in entry and entry.get("potentialBand") is not None:
            potential = entry.get("potentialBand")
        elif mask_without_band:
            potential = None
        else:
            # Signed club youth without a potentialBand expose potential in-game
            potential = entry.get("potential")

        item: dict[str, Any] = {
            "id": entry.get("id"),
            "name": name,
            "born": born,
            "age": age,
            "position": entry.get("position"),
            "role": role,
            "roleGroup": role_group(role),
            "foot": entry.get("foot"),
            "heightCm": entry.get("heightCm"),
            "rating": entry.get("rating"),
            "potential": potential,
            "recentMinutes": _safe_dict(entry, "availability").get("recentMinutes", 0),
        }
        if "devProgress" in entry:
            item["devProgress"] = entry.get("devProgress")
        out.append(item)

    out.sort(
        key=lambda x: (
            -(x.get("rating") or 0),
            -(x.get("potential") if isinstance(x.get("potential"), (int, float)) else 0),
        )
    )
    return out


def _parse_fixture_score_xg(fx: dict[str, Any]) -> tuple[int, int, float | None, float | None]:
    home_score = fx.get("homeScore") or 0
    away_score = fx.get("awayScore") or 0
    xg_pair = fx.get("xg")
    if (
        isinstance(xg_pair, (list, tuple))
        and len(xg_pair) >= 2
        and xg_pair[0] is not None
        and xg_pair[1] is not None
    ):
        return home_score, away_score, round(xg_pair[0] / 100.0, 2), round(xg_pair[1] / 100.0, 2)
    return home_score, away_score, None, None


def _build_recent_result_row(
    fx: dict[str, Any],
    user_team_id: str,
    is_home: bool,
    opp_id: str | None,
    teams_by_id: dict[str, dict[str, Any]],
    all_player_names: dict[str, str],
    user_player_ids: set[str],
    competition_type: str,
) -> dict[str, Any]:
    home_score, away_score, home_xg, away_xg = _parse_fixture_score_xg(fx)
    gf, ga = (home_score, away_score) if is_home else (away_score, home_score)
    xg_for, xg_ag = (home_xg, away_xg) if is_home else (away_xg, home_xg)
    result = "W" if gf > ga else ("D" if gf == ga else "L")

    shapes_raw = _safe_dict(fx, "shapes")
    shapes = None
    if shapes_raw.get("home") or shapes_raw.get("away"):
        shapes = {
            "us": shapes_raw.get("home") if is_home else shapes_raw.get("away"),
            "opp": shapes_raw.get("away") if is_home else shapes_raw.get("home"),
        }

    home_stats = _safe_dict(fx, "homeStats")
    away_stats = _safe_dict(fx, "awayStats")
    stats = None
    if home_stats and away_stats:
        us_s = home_stats if is_home else away_stats
        opp_s = away_stats if is_home else home_stats
        stats = {
            "possession": us_s.get("possession"),
            "shots": us_s.get("shots"),
            "shotsOnTarget": us_s.get("shotsOnTarget"),
            "corners": us_s.get("corners"),
            "oppShots": opp_s.get("shots"),
            "oppShotsOnTarget": opp_s.get("shotsOnTarget"),
            "oppCorners": opp_s.get("corners"),
        }

    first_half = None
    paper_half = _safe_dict(fx, "paper").get("half")
    if (
        isinstance(paper_half, list)
        and len(paper_half) >= 2
        and isinstance(paper_half[0], list)
        and isinstance(paper_half[1], list)
        and len(paper_half[0]) >= 4
        and len(paper_half[1]) >= 4
    ):
        us_h = paper_half[0] if is_home else paper_half[1]
        opp_h = paper_half[1] if is_home else paper_half[0]
        first_half = {
            "score": f"{us_h[0]}-{opp_h[0]}",
            "shots": f"{us_h[1]}-{opp_h[1]}",
            "xG": f"{round(us_h[3] / 1000.0, 2)}-{round(opp_h[3] / 1000.0, 2)}",
        }

    goal_minutes: list[str] | None = None
    events = fx.get("events")
    if isinstance(events, list):
        g_list: list[str] = []
        for ev in events:
            if not isinstance(ev, dict):
                continue
            if ev.get("type") in ("GOAL", "PENALTY_GOAL", "OWN_GOAL"):
                side_lbl = "us" if ev.get("teamId") == user_team_id else "opp"
                g_list.append(f"{ev.get('minute')}' {side_lbl}")
        goal_minutes = g_list

    user_ratings = None
    ratings_map = _safe_dict(fx, "playerRatings")
    if ratings_map:
        mine = [
            (float(val), all_player_names.get(pid, pid))
            for pid, val in ratings_map.items()
            if pid in user_player_ids and isinstance(val, (int, float))
        ]
        if mine:
            mine.sort(key=lambda item: (-item[0], item[1]))
            best_r, best_n = mine[0]
            worst_r, worst_n = sorted(mine, key=lambda item: (item[0], item[1]))[0]
            user_ratings = {
                "best": {"name": best_n, "rating": round(best_r, 1)},
                "worst": {"name": worst_n, "rating": round(worst_r, 1)},
            }

    return {
        "date": fx.get("date"),
        "matchday": fx.get("matchday"),
        "leagueId": fx.get("leagueId"),
        "competitionType": competition_type,
        "cupStage": fx.get("cupStage") if competition_type in ("cup", "continental", "playoff") else None,
        "home": is_home,
        "opponent": teams_by_id.get(opp_id, {}).get("name", opp_id),
        "score": f"{gf}-{ga}",
        "result": result,
        "xG": f"{xg_for}-{xg_ag}" if xg_for is not None and xg_ag is not None else None,
        "attendance": fx.get("attendance"),
        "gate": fx.get("gate"),
        "manOfMatch": all_player_names.get(fx.get("manOfMatch"), fx.get("manOfMatch")),
        "shapes": shapes,
        "stats": stats,
        "firstHalf": first_half,
        "goalMinutes": goal_minutes,
        "userRatings": user_ratings,
    }


def _iter_extra_fixtures(career: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    out: list[tuple[dict[str, Any], str]] = []
    seen_ids: set[str] = set()
    for cup in career.get("cups") or []:
        if not isinstance(cup, dict):
            continue
        comp_type = "continental" if cup.get("continental") else "cup"
        for fx in cup.get("fixtures") or []:
            if not isinstance(fx, dict):
                continue
            fx_id = fx.get("id")
            if isinstance(fx_id, str):
                if fx_id in seen_ids:
                    continue
                seen_ids.add(fx_id)
            out.append((fx, comp_type))
    playoffs = _safe_dict(career, "divisionPlayoffs")
    for fx in playoffs.get("fixtures") or []:
        if not isinstance(fx, dict):
            continue
        fx_id = fx.get("id")
        if isinstance(fx_id, str):
            if fx_id in seen_ids:
                continue
            seen_ids.add(fx_id)
        out.append((fx, "playoff"))
    return out


def build_standings_and_fixtures(
    career: dict[str, Any],
    user_team_id: str,
    user_league_id: str | None,
    teams_by_id: dict[str, dict[str, Any]],
    players_map: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
    calendar_date = career.get("calendarDate", "")
    all_player_names = {
        p["id"]: p.get("name", p["id"])
        for plist in players_map.values()
        for p in plist
        if isinstance(p, dict) and "id" in p
    }
    user_player_ids = {
        p["id"]
        for p in players_map.get(user_team_id, [])
        if isinstance(p, dict) and "id" in p
    }
    standings_acc: dict[str, dict[str, Any]] = {}
    recent_results: list[dict[str, Any]] = []
    upcoming_pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []

    for fx in career.get("fixtures", []):
        home_id = fx.get("homeTeamId") or fx.get("homeId")
        away_id = fx.get("awayTeamId") or fx.get("awayId")
        is_played = fx.get("played") is True
        home_score, away_score, home_xg, away_xg = _parse_fixture_score_xg(fx)

        if is_played and fx.get("leagueId") == user_league_id and home_id and away_id:
            for side_id, gf, ga, xgf, xga in (
                (home_id, home_score, away_score, home_xg, away_xg),
                (away_id, away_score, home_score, away_xg, home_xg),
            ):
                row = standings_acc.setdefault(
                    side_id,
                    {
                        "teamId": side_id,
                        "team": teams_by_id.get(side_id, {}).get("name", side_id),
                        "P": 0,
                        "W": 0,
                        "D": 0,
                        "L": 0,
                        "GF": 0,
                        "GA": 0,
                        "PTS": 0,
                        "xGF": 0.0,
                        "xGA": 0.0,
                    },
                )
                row["P"] += 1
                row["GF"] += gf
                row["GA"] += ga
                if xgf is not None:
                    row["xGF"] = round(row["xGF"] + xgf, 2)
                if xga is not None:
                    row["xGA"] = round(row["xGA"] + xga, 2)
                if gf > ga:
                    row["W"] += 1
                    row["PTS"] += 3
                elif gf == ga:
                    row["D"] += 1
                    row["PTS"] += 1
                else:
                    row["L"] += 1

        if home_id == user_team_id or away_id == user_team_id:
            is_home = home_id == user_team_id
            opp_id = away_id if is_home else home_id
            if is_played:
                recent_results.append(
                    _build_recent_result_row(
                        fx,
                        user_team_id,
                        is_home,
                        opp_id,
                        teams_by_id,
                        all_player_names,
                        user_player_ids,
                        "league",
                    )
                )
            elif (fx.get("date") or "") >= calendar_date:
                upcoming_pairs.append((
                    {
                        "date": fx.get("date"),
                        "matchday": fx.get("matchday"),
                        "round": fx.get("round"),
                        "home": is_home,
                        "opponent": teams_by_id.get(opp_id, {}).get("name", opp_id),
                        "opponentId": opp_id,
                        "leagueId": fx.get("leagueId"),
                        "competitionType": "league",
                        "cupStage": None,
                    },
                    fx,
                ))

    for fx, comp_type in _iter_extra_fixtures(career):
        home_id = fx.get("homeTeamId") or fx.get("homeId")
        away_id = fx.get("awayTeamId") or fx.get("awayId")
        if home_id != user_team_id and away_id != user_team_id:
            continue
        is_home = home_id == user_team_id
        opp_id = away_id if is_home else home_id
        if fx.get("played") is True:
            recent_results.append(
                _build_recent_result_row(
                    fx,
                    user_team_id,
                    is_home,
                    opp_id,
                    teams_by_id,
                    all_player_names,
                    user_player_ids,
                    comp_type,
                )
            )
        elif (fx.get("date") or "") >= calendar_date:
            upcoming_pairs.append((
                {
                    "date": fx.get("date"),
                    "matchday": fx.get("matchday"),
                    "round": fx.get("round"),
                    "home": is_home,
                    "opponent": teams_by_id.get(opp_id, {}).get("name", opp_id),
                    "opponentId": opp_id,
                    "leagueId": fx.get("leagueId"),
                    "competitionType": comp_type,
                    "cupStage": fx.get("cupStage"),
                },
                fx,
            ))

    upcoming_pairs.sort(
        key=lambda pair: (
            pair[0].get("date") or "",
            pair[0].get("competitionType") or "",
            pair[0].get("opponent") or "",
        )
    )
    upcoming = [pair[0] for pair in upcoming_pairs]
    recent_results.sort(key=lambda x: (x.get("date") or "", x.get("competitionType") or ""), reverse=True)

    next_match_preview: dict[str, Any] | None = None
    if upcoming_pairs:
        next_row, next_raw = upcoming_pairs[0]
        user_team = teams_by_id.get(user_team_id, {})
        rivals_set = set(user_team.get("rivals") or [])
        refs_by_id = {
            r["id"]: r
            for r in (career.get("referees") or [])
            if isinstance(r, dict) and "id" in r
        }
        ref_id = next_raw.get("refereeId")
        ref_obj = refs_by_id.get(ref_id) if ref_id else None
        referee_info = None
        if ref_obj:
            referee_info = {
                "id": ref_obj.get("id"),
                "name": ref_obj.get("name"),
                "strictness": round(ref_obj["strictness"], 2) if isinstance(ref_obj.get("strictness"), (int, float)) else None,
                "tolerance": round(ref_obj["tolerance"], 2) if isinstance(ref_obj.get("tolerance"), (int, float)) else None,
                "advantage": round(ref_obj["advantage"], 2) if isinstance(ref_obj.get("advantage"), (int, float)) else None,
            }
        raw_pitch = next_raw.get("pitch")
        if not isinstance(raw_pitch, (int, float)):
            team_pitch = _safe_dict(user_team, "pitch").get("wear")
            raw_pitch = team_pitch if next_row.get("home") and isinstance(team_pitch, (int, float)) else None
        days_to_following = (
            _days_between(next_row.get("date"), upcoming[1].get("date"))
            if len(upcoming) >= 2
            else None
        )
        next_match_preview = {
            "date": next_row.get("date"),
            "opponent": next_row.get("opponent"),
            "opponentId": next_row.get("opponentId"),
            "home": next_row.get("home"),
            "competitionType": next_row.get("competitionType"),
            "cupStage": next_row.get("cupStage"),
            "isDerby": next_row.get("opponentId") in rivals_set,
            "daysUntil": _days_between(calendar_date, next_row.get("date")),
            "daysToFollowing": days_to_following,
            "weather": next_raw.get("weather"),
            "temp": next_raw.get("temp"),
            "wind": next_raw.get("wind"),
            "pitchWear": round(raw_pitch, 3) if isinstance(raw_pitch, (int, float)) else None,
            "behindClosedDoors": bool(next_raw.get("behindClosedDoors")),
            "ticketsSold": next_raw.get("ticketsSold"),
            "referee": referee_info,
        }

    standings_rows = list(standings_acc.values())
    standings_rows.sort(key=lambda s: (-s["PTS"], -(s["GF"] - s["GA"]), -s["GF"], s["team"]))
    user_standing = None
    for idx, row in enumerate(standings_rows, 1):
        row["rank"] = idx
        row["GD"] = row["GF"] - row["GA"]
        if row["teamId"] == user_team_id:
            user_standing = row

    league_standings = {
        "userRow": user_standing,
        "tableTop": standings_rows[:8],
        "tableBottom": standings_rows[-3:] if len(standings_rows) > 8 else [],
        "playedMatchesCount": max((s["P"] for s in standings_rows), default=0),
    }
    return league_standings, recent_results[:10], upcoming[:6], next_match_preview


def _make_split_bucket() -> dict[str, Any]:
    return {
        "P": 0,
        "W": 0,
        "D": 0,
        "L": 0,
        "GF": 0,
        "GA": 0,
        "xGF": 0.0,
        "xGA": 0.0,
        "xgMatches": 0,
    }


def _finalize_split_bucket(raw: dict[str, Any]) -> dict[str, Any]:
    p = raw["P"]
    ppg = round((raw["W"] * 3 + raw["D"]) / p, 2) if p > 0 else 0.0
    has_xg = raw["xgMatches"] > 0
    xgf = round(raw["xGF"], 2) if has_xg else None
    xga = round(raw["xGA"], 2) if has_xg else None
    ga_diff = round(raw["GA"] - raw["xGA"], 2) if has_xg else None
    return {
        "P": p,
        "W": raw["W"],
        "D": raw["D"],
        "L": raw["L"],
        "GF": raw["GF"],
        "GA": raw["GA"],
        "xGF": xgf,
        "xGA": xga,
        "gaDiff": ga_diff,
        "ppg": ppg,
    }


def analyze_season_performance(
    career: dict[str, Any],
    user_team_id: str,
    user_league_id: str | None,
    teams_by_id: dict[str, dict[str, Any]],
    players_map: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Build league-wide xG, shot-stopping, home/away, tier-split, and formation diagnostics."""
    if not user_league_id:
        return None, []

    standings_acc: dict[str, dict[str, Any]] = {}
    team_shots_acc: dict[str, dict[str, int]] = {}
    user_fixtures: list[dict[str, Any]] = []

    for fx in career.get("fixtures", []):
        if not isinstance(fx, dict) or fx.get("played") is not True:
            continue
        if fx.get("leagueId") != user_league_id:
            continue
        home_id = fx.get("homeTeamId") or fx.get("homeId")
        away_id = fx.get("awayTeamId") or fx.get("awayId")
        if not home_id or not away_id:
            continue

        home_score, away_score, home_xg, away_xg = _parse_fixture_score_xg(fx)
        h_stats = _safe_dict(fx, "homeStats")
        a_stats = _safe_dict(fx, "awayStats")

        for side_id, gf, ga, xgf, xga, opp_stats in (
            (home_id, home_score, away_score, home_xg, away_xg, a_stats),
            (away_id, away_score, home_score, away_xg, home_xg, h_stats),
        ):
            row = standings_acc.setdefault(
                side_id,
                {
                    "teamId": side_id,
                    "team": teams_by_id.get(side_id, {}).get("name", side_id),
                    "P": 0,
                    "W": 0,
                    "D": 0,
                    "L": 0,
                    "GF": 0,
                    "GA": 0,
                    "PTS": 0,
                    "xGF": 0.0,
                    "xGA": 0.0,
                    "xgMatches": 0,
                },
            )
            row["P"] += 1
            row["GF"] += gf
            row["GA"] += ga
            if xgf is not None and xga is not None:
                row["xGF"] = round(row["xGF"] + xgf, 2)
                row["xGA"] = round(row["xGA"] + xga, 2)
                row["xgMatches"] += 1
            if gf > ga:
                row["W"] += 1
                row["PTS"] += 3
            elif gf == ga:
                row["D"] += 1
                row["PTS"] += 1
            else:
                row["L"] += 1

            opp_sot = opp_stats.get("shotsOnTarget")
            if isinstance(opp_sot, (int, float)):
                tshot = team_shots_acc.setdefault(side_id, {"ga": 0, "sot": 0})
                tshot["ga"] += ga
                tshot["sot"] += int(opp_sot)

        if home_id == user_team_id or away_id == user_team_id:
            user_fixtures.append(fx)

    if not user_fixtures or user_team_id not in standings_acc:
        return None, []

    user_fixtures.sort(
        key=lambda x: (
            x.get("date") or "",
            x.get("matchday") if isinstance(x.get("matchday"), int) else 0,
            x.get("id") or "",
        )
    )

    standings_rows = list(standings_acc.values())
    standings_rows.sort(key=lambda s: (-s["PTS"], -(s["GF"] - s["GA"]), -s["GF"], s["team"]))
    rank_by_team: dict[str, int] = {}
    for idx, row in enumerate(standings_rows, 1):
        rank_by_team[row["teamId"]] = idx

    league_size = len(standings_rows)
    user_row = standings_acc[user_team_id]
    actual_rank = rank_by_team.get(user_team_id)
    has_xg = user_row["xgMatches"] > 0

    xgd_rank: int | None = None
    xgf_rank: int | None = None
    xga_rank: int | None = None
    if has_xg:
        xg_teams = [r for r in standings_rows if r["xgMatches"] > 0]
        by_xgd = sorted(xg_teams, key=lambda r: (-(r["xGF"] - r["xGA"]), -r["xGF"], r["team"]))
        by_xgf = sorted(xg_teams, key=lambda r: (-r["xGF"], r["team"]))
        by_xga = sorted(xg_teams, key=lambda r: (r["xGA"], r["team"]))
        xgd_rank = next((i for i, r in enumerate(by_xgd, 1) if r["teamId"] == user_team_id), None)
        xgf_rank = next((i for i, r in enumerate(by_xgf, 1) if r["teamId"] == user_team_id), None)
        xga_rank = next((i for i, r in enumerate(by_xga, 1) if r["teamId"] == user_team_id), None)

    # League save rate comparison (1 = best save rate)
    sr_entries: list[tuple[float, str]] = []
    for tid, st in team_shots_acc.items():
        if st["sot"] > 0:
            sr = ((st["sot"] - st["ga"]) / st["sot"]) * 100.0
            sr_entries.append((sr, tid))
    sr_entries.sort(key=lambda item: (-item[0], standings_acc.get(item[1], {}).get("team", item[1])))
    save_rate_rank = next((i for i, (_, tid) in enumerate(sr_entries, 1) if tid == user_team_id), None)
    league_avg_sr = (
        round(sum(sr for sr, _ in sr_entries) / len(sr_entries), 1)
        if sr_entries
        else None
    )

    user_squad = players_map.get(user_team_id) or []
    user_gks = [
        p for p in user_squad
        if isinstance(p, dict) and p.get("id") and role_group(role_code(p)) == "GK"
    ]
    gk_acc: dict[str, dict[str, Any]] = {}

    home_bucket = _make_split_bucket()
    away_bucket = _make_split_bucket()
    tier_cut_1 = (league_size + 2) // 3
    tier_cut_2 = (2 * league_size + 2) // 3
    tier_buckets = {
        "top": {"label": f"Top {tier_cut_1}", "P": 0, "W": 0, "D": 0, "L": 0},
        "mid": {"label": f"Mid (#{tier_cut_1 + 1}-#{tier_cut_2})", "P": 0, "W": 0, "D": 0, "L": 0},
        "bottom": {"label": f"Bottom {league_size - tier_cut_2}", "P": 0, "W": 0, "D": 0, "L": 0},
    }

    form_acc: dict[str, dict[str, Any]] = {}
    prev_form: str | None = None
    switch_count = 0

    longest_win = cur_win = 0
    longest_unbeaten = cur_unbeaten = 0
    longest_winless = cur_winless = 0
    blown_leads = 0
    won_xg_no_win = 0
    won_xg_lost = 0
    late_goals_conceded = 0
    total_goal_events_conceded = 0

    shots_for = shots_against = sot_for = sot_against = 0
    ga_with_stats = 0
    poss_sum = 0.0
    poss_count = 0

    for fx in user_fixtures:
        home_id = fx.get("homeTeamId") or fx.get("homeId")
        away_id = fx.get("awayTeamId") or fx.get("awayId")
        is_home = home_id == user_team_id
        side_key = "home" if is_home else "away"
        opp_id = away_id if is_home else home_id

        home_score, away_score, home_xg, away_xg = _parse_fixture_score_xg(fx)
        gf, ga = (home_score, away_score) if is_home else (away_score, home_score)
        xgf, xga = (home_xg, away_xg) if is_home else (away_xg, home_xg)
        res = "W" if gf > ga else ("D" if gf == ga else "L")

        if res == "W":
            cur_win += 1
            cur_unbeaten += 1
            cur_winless = 0
        elif res == "D":
            cur_win = 0
            cur_unbeaten += 1
            cur_winless += 1
        else:
            cur_win = 0
            cur_unbeaten = 0
            cur_winless += 1
        if cur_win > longest_win:
            longest_win = cur_win
        if cur_unbeaten > longest_unbeaten:
            longest_unbeaten = cur_unbeaten
        if cur_winless > longest_winless:
            longest_winless = cur_winless

        if xgf is not None and xga is not None and (xgf - xga) >= 0.3 and res != "W":
            won_xg_no_win += 1
            if res == "L":
                won_xg_lost += 1

        bucket = home_bucket if is_home else away_bucket
        bucket["P"] += 1
        bucket[res] += 1
        bucket["GF"] += gf
        bucket["GA"] += ga
        if xgf is not None and xga is not None:
            bucket["xGF"] = round(bucket["xGF"] + xgf, 2)
            bucket["xGA"] = round(bucket["xGA"] + xga, 2)
            bucket["xgMatches"] += 1

        opp_rank = rank_by_team.get(opp_id) if opp_id else None
        if opp_rank is not None and league_size >= 6:
            t_key = "top" if opp_rank <= tier_cut_1 else ("mid" if opp_rank <= tier_cut_2 else "bottom")
            tier_buckets[t_key]["P"] += 1
            tier_buckets[t_key][res] += 1

        # Match stats + per-GK attribution
        h_stats = _safe_dict(fx, "homeStats")
        a_stats = _safe_dict(fx, "awayStats")
        us_s = h_stats if is_home else a_stats
        opp_s = a_stats if is_home else h_stats
        if us_s and opp_s:
            us_sh = us_s.get("shots")
            opp_sh = opp_s.get("shots")
            us_sot = us_s.get("shotsOnTarget")
            opp_sot = opp_s.get("shotsOnTarget")
            if isinstance(us_sh, (int, float)):
                shots_for += int(us_sh)
            if isinstance(opp_sh, (int, float)):
                shots_against += int(opp_sh)
            if isinstance(us_sot, (int, float)):
                sot_for += int(us_sot)
            if isinstance(opp_sot, (int, float)):
                sot_against += int(opp_sot)
                ga_with_stats += ga
            poss_val = us_s.get("possession")
            if isinstance(poss_val, (int, float)):
                poss_sum += float(poss_val)
                poss_count += 1

        ratings_map = _safe_dict(fx, "playerRatings")
        minutes_map = _safe_dict(fx, "playerMinutes")
        opp_sot_val = opp_s.get("shotsOnTarget") if opp_s else None
        for gk in user_gks:
            gid = gk["id"]
            played_gk = (gid in ratings_map) or (isinstance(minutes_map.get(gid), (int, float)) and minutes_map[gid] > 0)
            if not played_gk:
                continue
            grec = gk_acc.setdefault(
                gid,
                {
                    "playerId": gid,
                    "name": gk.get("name", gid),
                    "rating": gk.get("rating"),
                    "matches": 0,
                    "ga": 0,
                    "xGA": 0.0,
                    "xgMatches": 0,
                    "sotAgainst": 0,
                    "gaWithStats": 0,
                    "ratSum": 0.0,
                    "ratCount": 0,
                },
            )
            grec["matches"] += 1
            grec["ga"] += ga
            if xga is not None:
                grec["xGA"] = round(grec["xGA"] + xga, 2)
                grec["xgMatches"] += 1
            if isinstance(opp_sot_val, (int, float)):
                grec["sotAgainst"] += int(opp_sot_val)
                grec["gaWithStats"] += ga
            rval = ratings_map.get(gid)
            if isinstance(rval, (int, float)):
                grec["ratSum"] += float(rval)
                grec["ratCount"] += 1

        # Events: blown leads & late goals conceded (>= 75')
        events = fx.get("events")
        if isinstance(events, list):
            my_g = 0
            opp_g = 0
            led = False
            for ev in events:
                if not isinstance(ev, dict):
                    continue
                if ev.get("type") in ("GOAL", "PENALTY_GOAL", "OWN_GOAL"):
                    if ev.get("teamId") == user_team_id:
                        my_g += 1
                        if my_g > opp_g:
                            led = True
                    else:
                        opp_g += 1
                        total_goal_events_conceded += 1
                        minute = ev.get("minute")
                        if isinstance(minute, (int, float)) and minute >= 75:
                            late_goals_conceded += 1
            if led and res != "W":
                blown_leads += 1

        # Formation tracking (openingBoard[side].withBall -> shapes[side])
        ob_side = _safe_dict(_safe_dict(fx, "openingBoard"), side_key)
        shapes_raw = _safe_dict(fx, "shapes")
        shape = ob_side.get("withBall") or shapes_raw.get(side_key)
        if isinstance(shape, str) and shape:
            if prev_form is not None and shape != prev_form:
                switch_count += 1
            prev_form = shape
            fb = form_acc.setdefault(shape, _make_split_bucket())
            fb["P"] += 1
            fb[res] += 1
            fb["GF"] += gf
            fb["GA"] += ga
            if xgf is not None and xga is not None:
                fb["xGF"] = round(fb["xGF"] + xgf, 2)
                fb["xGA"] = round(fb["xGA"] + xga, 2)
                fb["xgMatches"] += 1

    goalkeepers_out: list[dict[str, Any]] = []
    for grec in sorted(gk_acc.values(), key=lambda g: (-g["matches"], g["name"])):
        has_gk_xg = grec["xgMatches"] > 0
        sr_val = (
            round(((grec["sotAgainst"] - grec["gaWithStats"]) / grec["sotAgainst"]) * 100.0, 1)
            if grec["sotAgainst"] > 0
            else None
        )
        goalkeepers_out.append({
            "playerId": grec["playerId"],
            "name": grec["name"],
            "rating": grec["rating"],
            "matches": grec["matches"],
            "ga": grec["ga"],
            "xGA": round(grec["xGA"], 2) if has_gk_xg else None,
            "gaDiff": round(grec["ga"] - grec["xGA"], 2) if has_gk_xg else None,
            "sotAgainst": grec["sotAgainst"],
            "saveRatePct": sr_val,
            "avgRating": round(grec["ratSum"] / grec["ratCount"], 2) if grec["ratCount"] > 0 else None,
        })

    formations_out: list[dict[str, Any]] = []
    for shape, fb in sorted(form_acc.items(), key=lambda item: (-item[1]["P"], item[0])):
        fin_fb = _finalize_split_bucket(fb)
        formations_out.append({
            "formation": shape,
            "matches": fin_fb["P"],
            "W": fin_fb["W"],
            "D": fin_fb["D"],
            "L": fin_fb["L"],
            "ppg": fin_fb["ppg"],
            "GF": fin_fb["GF"],
            "GA": fin_fb["GA"],
            "xGF": fin_fb["xGF"],
            "xGA": fin_fb["xGA"],
            "gaDiff": fin_fb["gaDiff"],
        })

    home_fin = _finalize_split_bucket(home_bucket)
    away_fin = _finalize_split_bucket(away_bucket)

    vs_tiers_out: dict[str, Any] | None = None
    if league_size >= 6:
        vs_tiers_out = {}
        for k in ("top", "mid", "bottom"):
            tb = tier_buckets[k]
            p = tb["P"]
            vs_tiers_out[k] = {
                "label": tb["label"],
                "P": p,
                "W": tb["W"],
                "D": tb["D"],
                "L": tb["L"],
                "ppg": round((tb["W"] * 3 + tb["D"]) / p, 2) if p > 0 else 0.0,
            }

    save_rate_pct = (
        round(((sot_against - ga_with_stats) / sot_against) * 100.0, 1)
        if sot_against > 0
        else None
    )
    avg_poss = round(poss_sum / poss_count, 1) if poss_count > 0 else None

    gf_total = user_row["GF"]
    ga_total = user_row["GA"]
    xgf_total = round(user_row["xGF"], 2) if has_xg else None
    xga_total = round(user_row["xGA"], 2) if has_xg else None
    gf_diff = round(gf_total - user_row["xGF"], 2) if has_xg else None
    ga_diff = round(ga_total - user_row["xGA"], 2) if has_xg else None
    xgd_val = round(user_row["xGF"] - user_row["xGA"], 2) if has_xg else None

    perf_flags: list[str] = []
    perf_actions: list[dict[str, str]] = []
    played_n = len(user_fixtures)

    if (
        played_n >= 5
        and sot_against >= 15
        and save_rate_pct is not None
        and league_avg_sr is not None
        and save_rate_pct <= league_avg_sr - 5.0
        and ga_diff is not None
        and ga_diff >= 4.0
    ):
        rank_txt = f"#{save_rate_rank}/{len(sr_entries)}, " if save_rate_rank is not None else ""
        msg = (
            f"Shot-Stopping Leak: {save_rate_pct}% save rate vs {league_avg_sr}% league avg "
            f"({rank_txt}+{ga_diff} GA over xGA)"
        )
        perf_flags.append(msg)
        perf_actions.append({
            "id": "perf:save-rate-leak",
            "tag": "Tactics",
            "severity": "warn",
            "title": msg,
            "desc": "Upgrade or rotate goalkeeper, put a high-upside GK on Individual Focus, and reduce open counter chances.",
        })

    if (
        home_fin["P"] >= 4
        and away_fin["P"] >= 4
        and (home_fin["ppg"] - away_fin["ppg"]) >= 0.65
        and away_fin["gaDiff"] is not None
        and away_fin["gaDiff"] >= 4.0
    ):
        msg = (
            f"Away Vulnerability: {away_fin['W']}W-{away_fin['D']}D-{away_fin['L']}L away "
            f"({away_fin['ppg']} PPG, +{away_fin['gaDiff']} GA over xGA) vs {home_fin['ppg']} PPG at home"
        )
        perf_flags.append(msg)
        perf_actions.append({
            "id": "perf:away-collapse",
            "tag": "Tactics",
            "severity": "warn",
            "title": msg,
            "desc": "Use a more conservative Plan B away from home (mid block / holding fullback) to cut transition goals.",
        })

    if played_n >= 8 and switch_count >= 4:
        msg = (
            f"Formation Churn: {switch_count} mid-season shape switches across "
            f"{len(formations_out)} formations — hurts tactical familiarity"
        )
        perf_flags.append(msg)
        perf_actions.append({
            "id": "perf:formation-churn",
            "tag": "Tactics",
            "severity": "info",
            "title": msg,
            "desc": "Stick to one primary formation and one neighboring Plan B so pattern familiarity stays high.",
        })

    diagnostics = {
        "played": played_n,
        "actualRank": actual_rank,
        "leagueSize": league_size,
        "xgdRank": xgd_rank,
        "xgfRank": xgf_rank,
        "xgaRank": xga_rank,
        "gf": gf_total,
        "ga": ga_total,
        "xGF": xgf_total,
        "xGA": xga_total,
        "gfDiff": gf_diff,
        "gaDiff": ga_diff,
        "xGD": xgd_val,
        "shotStopping": {
            "shotsFor": shots_for,
            "shotsAgainst": shots_against,
            "sotFor": sot_for,
            "sotAgainst": sot_against,
            "avgPossession": avg_poss,
            "saveRatePct": save_rate_pct,
            "leagueAvgSaveRatePct": league_avg_sr,
            "saveRateRank": save_rate_rank,
            "saveRateLeagueSize": len(sr_entries),
            "goalkeepers": goalkeepers_out,
        },
        "streaks": {
            "longestWin": longest_win,
            "longestUnbeaten": longest_unbeaten,
            "longestWinless": longest_winless,
            "blownLeads": blown_leads,
            "wonXgNoWin": won_xg_no_win,
            "wonXgLost": won_xg_lost,
            "lateGoalsConceded": late_goals_conceded,
            "totalGoalEventsConceded": total_goal_events_conceded,
        },
        "homeAway": {
            "home": home_fin,
            "away": away_fin,
        },
        "vsTiers": vs_tiers_out,
        "formations": {
            "switchCount": switch_count,
            "breakdown": formations_out,
        },
        "flags": perf_flags,
    }
    return diagnostics, perf_actions


def _resolve_slot_coords(slot_obj: dict[str, Any]) -> tuple[float | None, float | None]:
    raw_x = slot_obj.get("x")
    raw_y = slot_obj.get("y")
    if isinstance(raw_x, (int, float)) and isinstance(raw_y, (int, float)):
        return raw_x, raw_y
    width = slot_obj.get("width")
    depth = slot_obj.get("depth")
    if isinstance(width, (int, float)) and isinstance(depth, (int, float)):
        # Schema 63 stores width (0..1 left-to-right) and depth (0..1 GK-to-ST);
        # invert depth into top-down pitch coordinates matching dashboard.js.
        mapped_y = round(max(0.11, min(0.88, 0.90 - depth * 1.1)), 4)
        return round(width, 4), mapped_y
    return raw_x, raw_y


def _player_suspended_matches(player: dict[str, Any]) -> int:
    susp = player.get("suspendedMatches") or 0
    disc = _safe_dict(player, "discipline")
    for comp_data in disc.values():
        if isinstance(comp_data, dict):
            ml = comp_data.get("matchesLeft") or 0
            if ml > susp:
                susp = ml
    return susp


def _player_injured_weeks(player: dict[str, Any]) -> int:
    iw = player.get("injuredWeeks") or 0
    inj = _safe_dict(player, "injury")
    wr = inj.get("weeksRemaining") or 0
    return max(iw, wr)


def analyze_tactics(
    career: dict[str, Any],
    team: dict[str, Any],
    squad_raw: list[dict[str, Any]],
    teams_by_id: dict[str, dict[str, Any]] | None = None,
    players_map: dict[str, list[dict[str, Any]]] | None = None,
    next_opponent_id: str | None = None,
    next_match_preview: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    tactics = _safe_dict(career, "tactics")
    pid_to_player = {p["id"]: p for p in squad_raw}
    pid_to_name = {p["id"]: p["name"] for p in squad_raw}
    slots = tactics.get("slots") or []
    out_slots = tactics.get("outSlots") or []
    slot_roles = tactics.get("slotRoles") or []
    lineup_ids = tactics.get("lineup") or []
    bench_ids = tactics.get("bench") or []
    lineup_set = set(lineup_ids)

    lineup_summary: list[dict[str, Any]] = []
    tactical_flags: list[str] = []
    structured_actions: list[dict[str, str]] = []

    for i, pid in enumerate(lineup_ids):
        slot_obj = slots[i] if i < len(slots) and isinstance(slots[i], dict) else {}
        out_slot_obj = out_slots[i] if i < len(out_slots) and isinstance(out_slots[i], dict) else {}
        slot_pos = slot_obj.get("role")
        slot_inst = slot_roles[i] if i < len(slot_roles) else None
        slot_x, slot_y = _resolve_slot_coords(slot_obj)
        player = pid_to_player.get(pid)
        row_info: dict[str, Any] = {
            "slot": slot_pos,
            "slotInstruction": slot_inst,
            "slotX": slot_x,
            "slotY": slot_y,
            "playerId": pid,
            "playerName": player.get("name") if player else pid,
        }
        if player:
            natural_roles = {player.get("role")} | set(player.get("altRoles") or [])
            accepted = SLOT_TO_ROLES.get(slot_pos or "", set())
            is_natural = bool(natural_roles & accepted) if accepted else True
            raw_energy = player.get("energy")
            energy_val = round(raw_energy) if raw_energy is not None else None
            is_fatigued = energy_val is not None and energy_val < FATIGUE_THRESHOLD
            inj_weeks = _player_injured_weeks(player)
            susp_matches = _player_suspended_matches(player)
            is_unavailable = inj_weeks > 0 or susp_matches > 0
            row_info.update({
                "naturalRole": player.get("role"),
                "altRoles": player.get("altRoles") or [],
                "foot": player.get("foot"),
                "weakFoot": player.get("weakFoot"),
                "rating": player.get("rating"),
                "potential": player.get("potential"),
                "energy": energy_val,
                "injuredWeeks": inj_weeks,
                "suspendedMatches": susp_matches,
                "isNaturalFit": is_natural,
                "isFatigued": is_fatigued,
                "isUnavailable": is_unavailable,
            })
            if inj_weeks > 0:
                inj_type = _safe_dict(player, "injury").get("type")
                detail = f"{inj_type}, {inj_weeks}w" if inj_type else f"{inj_weeks}w"
                msg = f"Unavailable Starter: {player['name']} injured ({detail})"
                tactical_flags.append(msg)
                structured_actions.append({
                    "id": f"tac:unavailable:{slugify(player['name'])}",
                    "tag": "Tactics",
                    "severity": "alert",
                    "title": msg,
                    "desc": "Replace this injured starter in Tactics -> Starting XI before kick-off.",
                })
            elif susp_matches > 0:
                msg = f"Unavailable Starter: {player['name']} suspended ({susp_matches} match(es))"
                tactical_flags.append(msg)
                structured_actions.append({
                    "id": f"tac:unavailable:{slugify(player['name'])}",
                    "tag": "Tactics",
                    "severity": "alert",
                    "title": msg,
                    "desc": "Replace this suspended starter in Tactics -> Starting XI before kick-off.",
                })
            if not is_natural:
                msg = f"OOP: {player['name']} ({player.get('role')}) in {slot_pos} slot"
                tactical_flags.append(msg)
                structured_actions.append({
                    "id": f"tac:oop:{slugify(player['name'])}:{slugify(slot_pos or '')}",
                    "tag": "Tactics",
                    "severity": "warn",
                    "title": msg,
                    "desc": "Review Tactics -> Starting XI and swap for a natural fit or change formation.",
                })
            if is_fatigued:
                msg = f"Fatigue: {player['name']} at {energy_val}% energy"
                tactical_flags.append(msg)
                structured_actions.append({
                    "id": f"tac:fatigue:{slugify(player['name'])}",
                    "tag": "Tactics",
                    "severity": "alert",
                    "title": msg,
                    "desc": "Rotate this starter or schedule a recovery session before the next fixture.",
                })
            morale_val = round(player.get("morale") or 0) if player.get("morale") is not None else None
            if _is_unhappy_or_listed(player) or (morale_val is not None and morale_val < 55):
                mor_txt = f"morale {morale_val}" if morale_val is not None else "unhappy/listed"
                msg = f"Unhappy Starter: {player['name']} in XI ({mor_txt})"
                tactical_flags.append(msg)
                structured_actions.append({
                    "id": f"tac:unhappy:{slugify(player['name'])}",
                    "tag": "Tactics",
                    "severity": "warn",
                    "title": msg,
                    "desc": "Consider rotating an unhappy/low-morale starter until morale recovers or a sale is completed.",
                })
            # Check crossed flanks between in-possession slots and outSlots
            w_in = slot_obj.get("width") if isinstance(slot_obj.get("width"), (int, float)) else slot_obj.get("x")
            w_out = out_slot_obj.get("width") if isinstance(out_slot_obj.get("width"), (int, float)) else out_slot_obj.get("x")
            if (
                isinstance(w_in, (int, float))
                and isinstance(w_out, (int, float))
                and abs(w_in - 0.5) >= 0.2
                and abs(w_out - 0.5) >= 0.2
                and (w_in - 0.5) * (w_out - 0.5) < 0
            ):
                out_pos = out_slot_obj.get("role") or "opposite flank"
                msg = f"Crossed Flanks: {player['name']} shifts {slot_pos} -> {out_pos} out of possession"
                tactical_flags.append(msg)
                structured_actions.append({
                    "id": f"tac:crossed:{slugify(player['name'])}",
                    "tag": "Tactics",
                    "severity": "warn",
                    "title": msg,
                    "desc": "Align in-possession and out-of-possession wide slots so players do not swap flanks on transitions.",
                })
            if slot_inst and slot_pos in ("LW", "RW"):
                foot = player.get("foot")
                weak_foot = player.get("weakFoot") or 0
                if "insideForward" in slot_inst and weak_foot < 4:
                    if (slot_pos == "LW" and foot == "L") or (slot_pos == "RW" and foot == "R"):
                        msg = f"Footedness: {player['name']} ({foot}-ft) as insideForward on {slot_pos} — consider winger/touchline"
                        tactical_flags.append(msg)
                        structured_actions.append({
                            "id": f"tac:foot:{slugify(player['name'])}:{slot_pos.lower()}",
                            "tag": "Tactics",
                            "severity": "warn",
                            "title": msg,
                            "desc": "Match wide player role instruction to their stronger foot.",
                        })
                if "touchline" in slot_inst and weak_foot < 4:
                    if (slot_pos == "LW" and foot == "R") or (slot_pos == "RW" and foot == "L"):
                        msg = f"Footedness: {player['name']} ({foot}-ft) as touchline winger on {slot_pos} — consider insideForward"
                        tactical_flags.append(msg)
                        structured_actions.append({
                            "id": f"tac:foot:{slugify(player['name'])}:{slot_pos.lower()}",
                            "tag": "Tactics",
                            "severity": "warn",
                            "title": msg,
                            "desc": "Match wide player role instruction to their stronger foot.",
                        })
        lineup_summary.append(row_info)

    # Low style fit / off-style tactical identity check
    style_fit = _safe_dict(team, "styleFit")
    fit_val = style_fit.get("fit")
    if isinstance(fit_val, (int, float)) and fit_val < 0.5:
        fit_pct = round(fit_val * 100)
        plan_b_style = style_fit.get("planBStyle")
        plan_b_fit = style_fit.get("planBFit")
        if plan_b_style and isinstance(plan_b_fit, (int, float)) and plan_b_fit >= fit_val + 0.2:
            msg = (
                f"Style Fit Mismatch: {style_fit.get('style')} at {fit_pct}% "
                f"(Plan B {plan_b_style} is {round(plan_b_fit * 100)}%)"
            )
        else:
            msg = f"Low Style Fit: {style_fit.get('style')} at {fit_pct}%"
        tactical_flags.append(msg)
        structured_actions.append({
            "id": "tac:style-fit",
            "tag": "Tactics",
            "severity": "warn",
            "title": msg,
            "desc": "Align your team instructions with your primary style or switch primary style to match your higher-fit Plan B.",
        })

    # Healthy club captain omitted from matchday squad
    captain_id = tactics.get("captainId")
    if (
        captain_id
        and captain_id in pid_to_player
        and captain_id not in set(lineup_ids)
        and captain_id not in set(bench_ids)
    ):
        cap = pid_to_player[captain_id]
        if (cap.get("injuredWeeks") or 0) == 0 and (cap.get("suspendedMatches") or 0) == 0:
            msg = f"Captain Omitted: {cap['name']} ({cap.get('role')}) is healthy but not in matchday squad"
            tactical_flags.append(msg)
            structured_actions.append({
                "id": f"tac:captain-omitted:{slugify(cap['name'])}",
                "tag": "Tactics",
                "severity": "info",
                "title": msg,
                "desc": "Include your club captain on the bench/XI or assign captaincy to a regular starter.",
            })

    # Stale opposition instructions pointing at a different club
    opp_inst = _safe_dict(tactics, "opposition")
    if opp_inst and players_map and teams_by_id:
        pid_to_tid = {
            p["id"]: tid
            for tid, plist in players_map.items()
            for p in plist
            if isinstance(p, dict) and "id" in p
        }
        user_tid = team.get("id")
        stale_clubs: list[str] = []
        stale_count = 0
        for opp_pid in opp_inst.keys():
            opp_tid = pid_to_tid.get(opp_pid)
            if opp_tid and opp_tid != user_tid and (not next_opponent_id or opp_tid != next_opponent_id):
                stale_count += 1
                cname = teams_by_id.get(opp_tid, {}).get("name", opp_tid)
                if cname not in stale_clubs:
                    stale_clubs.append(cname)
        if stale_count > 0:
            stale_clubs.sort()
            msg = f"Stale Opposition Instructions: {stale_count} player(s) targeted at {', '.join(stale_clubs)}"
            tactical_flags.append(msg)
            structured_actions.append({
                "id": "tac:stale-opposition",
                "tag": "Tactics",
                "severity": "info",
                "title": msg,
                "desc": "Clear old opposition instructions in Tactics -> Opposition before your next match.",
            })

    # Yellow-card accumulation risk across squad
    discipline_risks: list[dict[str, Any]] = []
    for player in squad_raw:
        disc = _safe_dict(player, "discipline")
        for comp_id in sorted(disc.keys()):
            entry = disc.get(comp_id)
            if not isinstance(entry, dict):
                continue
            yellows = entry.get("yellows") or 0
            matches_left = entry.get("matchesLeft") or 0
            if yellows >= YELLOW_RISK_THRESHOLD and matches_left == 0:
                in_xi = player.get("id") in lineup_set
                discipline_risks.append({
                    "playerName": player.get("name"),
                    "role": role_code(player),
                    "competition": comp_id,
                    "yellows": yellows,
                    "inLineup": in_xi,
                })
                if in_xi:
                    msg = f"Yellow Card Risk: {player['name']} on {yellows} yellows ({comp_id})"
                    tactical_flags.append(msg)
                    structured_actions.append({
                        "id": f"tac:yellows:{slugify(player['name'])}:{slugify(comp_id)}",
                        "tag": "Tactics",
                        "severity": "warn",
                        "title": msg,
                        "desc": "Avoid hard tackling or rotate to manage suspension risk.",
                    })
    discipline_risks.sort(key=lambda r: (-r["yellows"], r["playerName"] or ""))

    # Next-match tactical checks (referee strictness, pitch wear, fixture congestion)
    if isinstance(next_match_preview, dict):
        ref = next_match_preview.get("referee")
        agg = (tactics.get("aggression") or "").upper()
        if (
            isinstance(ref, dict)
            and isinstance(ref.get("strictness"), (int, float))
            and ref["strictness"] >= STRICT_REFEREE_THRESHOLD
            and agg in ("HARD", "AGGRESSIVE", "RECKLESS")
        ):
            msg = f"Strict Referee Risk: {ref.get('name') or 'Referee'} (strictness {round(ref['strictness'] * 100)}%) with {tactics.get('aggression')} aggression"
            tactical_flags.append(msg)
            structured_actions.append({
                "id": "tac:referee-aggression",
                "tag": "Tactics",
                "severity": "warn",
                "title": msg,
                "desc": "Dial aggression back to Normal in Tactics to reduce card and penalty risk.",
            })
        pwear = next_match_preview.get("pitchWear")
        buildup = (tactics.get("buildUp") or "").upper()
        if isinstance(pwear, (int, float)) and pwear >= PITCH_WEAR_WARN and buildup == "SHORT":
            msg = f"Heavy Pitch Wear ({round(pwear * 100)}%): short build-up may struggle on worn turf"
            tactical_flags.append(msg)
            structured_actions.append({
                "id": "tac:pitch-wear",
                "tag": "Tactics",
                "severity": "info",
                "title": msg,
                "desc": "Consider a more direct build-up or relay pitch wear into match-day adjustments.",
            })
        days_next = next_match_preview.get("daysToFollowing")
        if isinstance(days_next, int) and 0 <= days_next <= CONGESTION_MAX_DAYS:
            msg = f"Fixture Congestion: only {days_next} day(s) between next two matches — plan rotation"
            tactical_flags.append(msg)
            structured_actions.append({
                "id": "tac:congestion",
                "tag": "Tactics",
                "severity": "info",
                "title": msg,
                "desc": "Rotate tired starters and lower pressing/tempo to protect squad energy.",
            })

    # Set-piece taker audit (when abilityProfile.values exist)
    plans = tactics.get("plans") or []
    plan_open = tactics.get("planOpen")
    active_plan = (
        plans[plan_open]
        if isinstance(plan_open, int) and 0 <= plan_open < len(plans) and isinstance(plans[plan_open], dict)
        else {}
    )
    set_piece_specs = [
        ("corners", "Corner", tactics.get("cornerTakerId") or active_plan.get("cornerTakerId"), "crossing"),
        ("freeKicks", "Free Kick", tactics.get("freeKickTakerId") or active_plan.get("freeKickTakerId"), "freeKick"),
        ("penalties", "Penalty", tactics.get("penaltyTakerId") or active_plan.get("penaltyTakerId"), "penalty"),
    ]
    set_piece_audit: dict[str, Any] | None = None
    sp_results: dict[str, Any] = {}
    for key_name, label, taker_id, attr_key in set_piece_specs:
        xi_scores: list[tuple[float, str, str]] = []
        for pid in lineup_ids:
            pl = pid_to_player.get(pid)
            if not pl:
                continue
            vals = _safe_dict(_safe_dict(pl, "abilityProfile"), "values")
            v = vals.get(attr_key)
            if isinstance(v, (int, float)):
                xi_scores.append((float(v), pl.get("name") or pid, pid))
        if not xi_scores and not taker_id:
            continue
        xi_scores.sort(key=lambda item: (-item[0], item[1]))
        best = (
            {"playerId": xi_scores[0][2], "name": xi_scores[0][1], "score": round(xi_scores[0][0])}
            if xi_scores
            else None
        )
        assigned = None
        if taker_id:
            tp = pid_to_player.get(taker_id)
            t_vals = _safe_dict(_safe_dict(tp, "abilityProfile"), "values") if tp else {}
            t_score = t_vals.get(attr_key)
            assigned = {
                "playerId": taker_id,
                "name": pid_to_name.get(taker_id, taker_id),
                "score": round(t_score) if isinstance(t_score, (int, float)) else None,
                "inLineup": taker_id in lineup_set,
            }
            if best:
                if taker_id not in lineup_set:
                    msg = f"Set-Piece Taker Not in XI: {label} taker {assigned['name']} is not starting — top XI option is {best['name']} ({best['score']})"
                    tactical_flags.append(msg)
                    structured_actions.append({
                        "id": f"tac:setpiece:{slugify(label)}",
                        "tag": "Tactics",
                        "severity": "info",
                        "title": msg,
                        "desc": "Update your set-piece taker in Tactics -> Set Pieces to a regular starter.",
                    })
                elif assigned["score"] is not None and best["score"] - assigned["score"] >= SET_PIECE_GAP_THRESHOLD:
                    msg = f"Suboptimal {label} Taker: {assigned['name']} ({assigned['score']}) vs {best['name']} ({best['score']})"
                    tactical_flags.append(msg)
                    structured_actions.append({
                        "id": f"tac:setpiece:{slugify(label)}",
                        "tag": "Tactics",
                        "severity": "info",
                        "title": msg,
                        "desc": f"Consider assigning {best['name']} to {label.lower()} duties in Tactics -> Set Pieces.",
                    })
        sp_results[key_name] = {"assigned": assigned, "bestXI": best}
    if sp_results:
        set_piece_audit = sp_results

    # Tactical slider contradiction checks (year-round, including pre-season)
    tac_line = (tactics.get("line") or "").upper()
    tac_def_plan = (tactics.get("defencePlan") or "").upper()
    tac_press = (tactics.get("pressing") or "").upper()
    tac_tempo = (tactics.get("tempo") or "").upper()
    tac_buildup = (tactics.get("buildUp") or "").upper()
    tac_attack = (tactics.get("attackPlan") or "").upper()
    primary_style = (style_fit.get("style") or "").upper()

    if (tac_line == "HIGH" or tac_def_plan == "HIGH_BLOCK") and tac_press in ("LOW", "MID"):
        line_lbl = "HIGH line" if tac_line == "HIGH" else "HIGH_BLOCK"
        msg = f"Tactical Exposure: {line_lbl} paired with {tac_press} pressing — leaves space in behind without ball pressure"
        tactical_flags.append(msg)
        structured_actions.append({
            "id": "tac:high-line-mid-press",
            "tag": "Tactics",
            "severity": "warn",
            "title": msg,
            "desc": "Raise pressing to HIGH when holding a high line, or drop the defensive line to MID/LOW to cut counter-attacks.",
        })

    lb_attacking = any(
        (row.get("slot") in ("LB", "LWB")) and isinstance(row.get("slotInstruction"), str) and "attack" in row["slotInstruction"].lower()
        for row in lineup_summary
    )
    rb_attacking = any(
        (row.get("slot") in ("RB", "RWB")) and isinstance(row.get("slotInstruction"), str) and "attack" in row["slotInstruction"].lower()
        for row in lineup_summary
    )
    if tac_line == "HIGH" and lb_attacking and rb_attacking:
        msg = "Flank Exposure: HIGH defensive line with both fullbacks on attack — vulnerable on transitions"
        tactical_flags.append(msg)
        structured_actions.append({
            "id": "tac:high-line-attack-fbs",
            "tag": "Tactics",
            "severity": "warn",
            "title": msg,
            "desc": "Set at least one fullback to hold/support or drop the defensive line in away and tough matches.",
        })

    if primary_style == "PRESS" and tac_tempo == "SLOW" and (tac_buildup == "SHORT" or tac_attack == "POSITIONAL"):
        msg = "Style Clash: PRESS identity paired with SLOW positional build-up — slows transitions after turnovers"
        tactical_flags.append(msg)
        structured_actions.append({
            "id": "tac:style-slider-clash",
            "tag": "Tactics",
            "severity": "info",
            "title": msg,
            "desc": "Raise tempo to NORMAL/FAST to punish turnovers, or switch your primary style to POSSESSION.",
        })
    elif primary_style == "POSSESSION" and tac_tempo == "FAST" and tac_buildup == "DIRECT":
        msg = "Style Clash: POSSESSION identity paired with FAST direct build-up — gives the ball away too quickly"
        tactical_flags.append(msg)
        structured_actions.append({
            "id": "tac:style-slider-clash",
            "tag": "Tactics",
            "severity": "info",
            "title": msg,
            "desc": "Switch build-up toward SHORT/MIXED with calmer tempo, or align primary style with direct play.",
        })

    # Plan B formation familiarity check
    plan_b_idx = tactics.get("planB")
    if isinstance(plan_b_idx, int) and 0 <= plan_b_idx < len(plans) and isinstance(plans[plan_b_idx], dict):
        plan_b_form = plans[plan_b_idx].get("formation")
        fam_map = _safe_dict(team, "familiarity")
        if plan_b_form and plan_b_form != tactics.get("formation"):
            fam_val = fam_map.get(f"F:{plan_b_form}")
            if isinstance(fam_val, (int, float)) and fam_val < PLANB_FAMILIARITY_MIN:
                msg = f"Low Plan B Familiarity: {plan_b_form} at {round(fam_val)}% — schedule match prep before switching"
                tactical_flags.append(msg)
                structured_actions.append({
                    "id": f"tac:planb-familiarity:{slugify(plan_b_form)}",
                    "tag": "Tactics",
                    "severity": "info",
                    "title": msg,
                    "desc": "Build familiarity in training or cup/friendly matches before relying on Plan B.",
                })

    tactics_digest = {
        "formation": tactics.get("formation"),
        "mentality": tactics.get("mentality"),
        "aggression": tactics.get("aggression"),
        "attackPlan": tactics.get("attackPlan"),
        "defencePlan": tactics.get("defencePlan"),
        "buildUp": tactics.get("buildUp"),
        "tempo": tactics.get("tempo"),
        "line": tactics.get("line"),
        "width": tactics.get("width"),
        "pressing": tactics.get("pressing"),
        "captain": pid_to_name.get(captain_id, captain_id),
        "familiarity": team.get("familiarity"),
        "styleFit": team.get("styleFit"),
        "lineup": lineup_summary,
        "tacticalFlags": tactical_flags,
        "disciplineRisks": discipline_risks,
        "setPieceAudit": set_piece_audit,
        "bench": [pid_to_name.get(pid, pid) for pid in bench_ids],
        "plansCount": len(plans),
    }
    return tactics_digest, structured_actions


def analyze_growth(
    career: dict[str, Any],
    squad_raw: list[dict[str, Any]],
    team: dict[str, Any] | None = None,
    next_match_preview: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    growth_rows: list[dict[str, Any]] = []
    dev_flags: list[str] = []
    structured_actions: list[dict[str, str]] = []

    for player in squad_raw:
        rating = player.get("rating") or 0
        potential = player.get("potential") or 0
        season_start_rating = player.get("seasonStartRating") or rating
        history = player.get("ratingHistory") or []
        hist_delta = (
            (rating - history[0]["r"])
            if history and isinstance(history[0], dict) and "r" in history[0]
            else None
        )
        goal = player.get("goal")
        minutes = player.get("seasonMinutes") or 0
        pot_gap = potential - rating
        bench_streak = player.get("consecutiveBenchMatches") or 0
        raw_energy = player.get("energy")

        growth_rows.append({
            "name": player.get("name"),
            "age": player.get("age"),
            "role": role_code(player),
            "roleGroup": role_group(role_code(player)),
            "rating": rating,
            "potential": potential,
            "potGap": pot_gap,
            "isHighUpside": pot_gap >= POT_GAP_STAR_THRESHOLD,
            "seasonDelta": rating - season_start_rating,
            "careerHistoryDelta": hist_delta,
            "seasonMinutes": minutes,
            "apps": player.get("matchesPlayed") or 0,
            "formScore": player.get("formScore"),
            "energy": round(raw_energy) if raw_energy is not None else None,
            "morale": round(player.get("morale") or 0),
            "benchStreak": bench_streak,
            "goal": goal,
            "trained": player.get("trained"),
        })
        if goal and pot_gap <= 1:
            msg = f"Capped Focus: {player['name']} ({rating}/{potential}) holds {goal.get('group')} slot ({goal.get('progress')}%)"
            dev_flags.append(msg)
            structured_actions.append({
                "id": f"dev:capped:{slugify(player['name'])}",
                "tag": "Growth",
                "severity": "warn",
                "title": msg,
                "desc": "Reassign this individual focus slot to a younger player with high potential gap.",
            })
        if (
            (player.get("age") or 99) <= 22
            and pot_gap >= POT_GAP_STAR_THRESHOLD
            and career.get("currentRound", 1) >= 4
            and minutes < 180
        ):
            msg = f"Starved Prospect: {player['name']} ({player.get('age')}yo, {rating}/{potential}) only {minutes} mins — play, send to reserves, or loan"
            dev_flags.append(msg)
            structured_actions.append({
                "id": f"dev:starved:{slugify(player['name'])}",
                "tag": "Growth",
                "severity": "warn",
                "title": msg,
                "desc": "Give minutes in favourable fixtures, move to reserves, or loan out.",
            })
        if bench_streak >= 4:
            msg = f"Bench Streak: {player['name']} benched {bench_streak} matches straight (morale {round(player.get('morale') or 0)})"
            dev_flags.append(msg)
            structured_actions.append({
                "id": f"dev:bench:{slugify(player['name'])}",
                "tag": "Growth",
                "severity": "warn",
                "title": msg,
                "desc": "Rotate in or manage playing-time expectations before morale drops.",
            })
        clauses = _safe_dict(player, "contractClauses")
        role_promise = clauses.get("rolePromise")
        apps = player.get("matchesPlayed") or 0
        curr_round = career.get("currentRound", 1)
        if (
            role_promise in ("STARTER", "KEY")
            and _player_injured_weeks(player) == 0
            and (bench_streak >= 3 or (curr_round >= 5 and apps < curr_round * 0.45))
        ):
            msg = f"Role Promise Risk: {player['name']} promised {role_promise} ({apps} apps, bench streak {bench_streak})"
            dev_flags.append(msg)
            structured_actions.append({
                "id": f"dev:role-promise:{slugify(player['name'])}",
                "tag": "Growth",
                "severity": "warn",
                "title": msg,
                "desc": "Increase playing time or adjust squad role expectations before morale breaks.",
            })

    # Youth mentoring tracker
    pid_to_name = {p.get("id"): p.get("name") for p in squad_raw if isinstance(p, dict)}
    mentoring: list[dict[str, Any]] = []
    for player in squad_raw:
        yp = player.get("youthPlan")
        if isinstance(yp, dict) and yp:
            mentor_id = yp.get("mentorId")
            mentoring.append({
                "playerName": player.get("name"),
                "age": player.get("age"),
                "role": role_code(player),
                "kind": yp.get("kind"),
                "mentorName": pid_to_name.get(mentor_id, mentor_id),
                "share": yp.get("share"),
                "since": yp.get("since"),
            })
    mentoring.sort(key=lambda m: m.get("playerName") or "")

    if not mentoring:
        senior_groups = {
            role_group(role_code(p))
            for p in squad_raw
            if (p.get("age") or 0) >= 26
        }
        eligible_u21s = [
            p for p in squad_raw
            if (p.get("age") or 99) <= 20
            and ((p.get("potential") or 0) - (p.get("rating") or 0)) >= POT_GAP_STAR_THRESHOLD
            and role_group(role_code(p)) in senior_groups
        ]
        if eligible_u21s:
            msg = f"Youth Mentoring Unused: {len(eligible_u21s)} high-upside U21(s) have no mentor assigned"
            dev_flags.append(msg)
            structured_actions.append({
                "id": "dev:mentoring-available",
                "tag": "Growth",
                "severity": "info",
                "title": msg,
                "desc": "Pair promising U21 players with experienced veterans in Training -> Youth Plan.",
            })

    active_focus_count = sum(1 for row in growth_rows if row["goal"])
    if active_focus_count < MIN_FOCUS_SLOTS and len(squad_raw) >= MIN_FOCUS_SLOTS:
        msg = f"Open Focus Slots: {active_focus_count}/{MIN_FOCUS_SLOTS} active — assign high-potential youngsters"
        dev_flags.append(msg)
        structured_actions.append({
            "id": "dev:open-focus-slots",
            "tag": "Growth",
            "severity": "info",
            "title": msg,
            "desc": "Open Training -> Individual Focus and fill empty development slots.",
        })

    # Training focus imbalance, injury risk & stuck recovery template
    training = _safe_dict(team, "training") if isinstance(team, dict) else {}
    focus = _safe_dict(training, "focus")
    num_focus = {k: float(v) for k, v in focus.items() if isinstance(v, (int, float))}
    neglected_groups: list[str] = []
    if len(num_focus) >= 4:
        max_v = max(num_focus.values())
        min_v = min(num_focus.values())
        neglected = sorted([k for k, v in num_focus.items() if v < 0.35])
        if neglected and (max_v >= 0.70 or (max_v - min_v) >= 0.35):
            neglected_groups = neglected
            msg = f"Neglected Training Focus: {', '.join(neglected)} below 35% (peak {round(max_v * 100)}%)"
            dev_flags.append(msg)
            structured_actions.append({
                "id": "dev:training-focus",
                "tag": "Growth",
                "severity": "warn",
                "title": msg,
                "desc": "Rebalance weekly training sessions in Training to lift neglected focus groups.",
            })

    fac_training = _safe_dict(_safe_dict(team, "facilities"), "training") if isinstance(team, dict) else {}
    tr_risk = fac_training.get("risk")
    if isinstance(tr_risk, (int, float)) and tr_risk >= TRAINING_RISK_WARN:
        msg = f"Elevated Training Injury Risk: load risk at {round(tr_risk, 2)}x — ease session intensity"
        dev_flags.append(msg)
        structured_actions.append({
            "id": "dev:training-risk",
            "tag": "Growth",
            "severity": "warn",
            "title": msg,
            "desc": "Swap one heavy physical session for recovery or rest to lower injury risk.",
        })

    tr_template = training.get("template")
    if tr_template == "RECOVERY":
        lineup_ids = set(_safe_dict(career, "tactics").get("lineup") or [])
        starter_energies = [
            p.get("energy")
            for p in squad_raw
            if p.get("id") in lineup_ids and isinstance(p.get("energy"), (int, float))
        ]
        days_until = (
            next_match_preview.get("daysUntil")
            if isinstance(next_match_preview, dict)
            else None
        )
        if (
            starter_energies
            and min(starter_energies) >= 85
            and (sum(starter_energies) / len(starter_energies)) >= 90
            and (days_until is None or days_until > 3)
        ):
            msg = "Recovery Training Active: squad energy is high with no imminent match — switch back to a development template"
            dev_flags.append(msg)
            structured_actions.append({
                "id": "dev:training-recovery",
                "tag": "Growth",
                "severity": "info",
                "title": msg,
                "desc": "Open Training and switch from RECOVERY to an in-season development template.",
            })

    training_audit = {
        "template": tr_template,
        "risk": round(tr_risk, 2) if isinstance(tr_risk, (int, float)) else None,
        "neglectedGroups": neglected_groups,
    }

    growth_rows.sort(key=lambda x: (-x["potGap"], -x["rating"]))
    return {
        "flags": dev_flags,
        "activeFocusCount": active_focus_count,
        "trainingAudit": training_audit,
        "mentoring": mentoring,
        "players": growth_rows,
    }, structured_actions


def analyze_loans(
    career: dict[str, Any],
    user_team_id: str,
    squad_raw: list[dict[str, Any]],
    players_map: dict[str, list[dict[str, Any]]],
    teams_by_id: dict[str, dict[str, Any]],
    xi_avg: float,
    calendar_date: str,
    season_year: int,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    curr_round = career.get("currentRound", 1)
    loaned_out: list[dict[str, Any]] = []
    loaned_in: list[dict[str, Any]] = []
    loan_flags: list[str] = []
    structured_actions: list[dict[str, str]] = []

    for tid, plist in players_map.items():
        if tid == user_team_id or not isinstance(plist, list):
            continue
        to_team = teams_by_id.get(tid, {}).get("name", tid)
        for p in plist:
            if not isinstance(p, dict) or p.get("loanFromTeamId") != user_team_id:
                continue
            rating = p.get("rating")
            start_r = p.get("loanStartRating")
            delta = (
                rating - start_r
                if isinstance(rating, (int, float)) and isinstance(start_r, (int, float))
                else None
            )
            avg_r = p.get("averageRating")
            mins = p.get("seasonMinutes") or 0
            recall = bool(p.get("loanRecall"))
            role = role_code(p)
            row = {
                "id": p.get("id"),
                "name": p.get("name"),
                "age": p.get("age"),
                "role": role,
                "roleGroup": role_group(role),
                "rating": rating,
                "potential": p.get("potential"),
                "loanStartRating": start_r,
                "ratingDelta": delta,
                "toTeam": to_team,
                "loanRole": p.get("loanRole"),
                "loanEnd": p.get("loanEnd"),
                "loanRecall": recall,
                "loanParentPays": p.get("loanParentPays") or 0,
                "apps": p.get("matchesPlayed") or 0,
                "mins": mins,
                "avgRating": round(avg_r, 2) if isinstance(avg_r, (int, float)) else None,
            }
            loaned_out.append(row)
            if curr_round >= 4 and mins < 180 and recall:
                msg = (
                    f"Starved Loanee (Recallable): {row['name']} ({row['age']}yo, "
                    f"{rating}/{row['potential']}) has {mins} mins at {to_team} — recall and re-loan"
                )
                loan_flags.append(msg)
                structured_actions.append({
                    "id": f"dev:loan-starved:{slugify(row['name'] or '')}",
                    "tag": "Growth",
                    "severity": "warn",
                    "title": msg,
                    "desc": "Recall this loaned-out prospect and find a club offering regular starts.",
                })

    for p in squad_raw:
        if not (p.get("isLoan") or p.get("loanFromTeamId")):
            continue
        from_id = p.get("loanFromTeamId")
        from_team = teams_by_id.get(from_id, {}).get("name", from_id) if from_id else None
        role = role_code(p)
        rating = p.get("rating")
        loan_end = p.get("loanEnd")
        row_in = {
            "id": p.get("id"),
            "name": p.get("name"),
            "age": p.get("age"),
            "role": role,
            "roleGroup": role_group(role),
            "rating": rating,
            "potential": p.get("potential"),
            "fromTeam": from_team,
            "loanRole": p.get("loanRole"),
            "loanEnd": loan_end,
            "loanFeePaid": p.get("loanFeePaid") or 0,
            "loanParentPays": p.get("loanParentPays") or 0,
            "loanRecall": bool(p.get("loanRecall")),
            "apps": p.get("matchesPlayed") or 0,
            "mins": p.get("seasonMinutes") or 0,
        }
        loaned_in.append(row_in)
        if (
            isinstance(rating, (int, float))
            and rating >= xi_avg - 2
            and is_expiring_contract(loan_end, calendar_date, season_year)
        ):
            msg = f"Key Loan Ending: {row_in['name']} ({role}, OVR {rating}) returns to {from_team or 'parent club'} on {loan_end}"
            loan_flags.append(msg)
            structured_actions.append({
                "id": f"mkt:loan-ending:{slugify(row_in['name'] or '')}",
                "tag": "Market",
                "severity": "warn",
                "title": msg,
                "desc": "Scout a permanent replacement or negotiate a loan extension before the summer window.",
            })

    loaned_out.sort(key=lambda x: (-(x.get("rating") or 0), x.get("name") or ""))
    loaned_in.sort(key=lambda x: (-(x.get("rating") or 0), x.get("name") or ""))
    return {
        "loanedOut": loaned_out,
        "loanedIn": loaned_in,
        "flags": loan_flags,
    }, structured_actions


def analyze_economy(
    career: dict[str, Any],
    team: dict[str, Any],
    total_wages_yearly: int,
    inbox_cutoff: str,
    teams_by_id: dict[str, dict[str, Any]] | None = None,
    global_players: dict[str, tuple[dict[str, Any], str]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    seasons = _safe_dict(team, "growth").get("seasons") or []
    # Pick the most recent season with played home matches so pre-season empty rows don't hide attendance
    played_seasons = [s for s in seasons if isinstance(s, dict) and (s.get("homeMatches") or 0) > 0]
    last_season_growth = played_seasons[-1] if played_seasons else {}
    home_matches = last_season_growth.get("homeMatches") or 0
    avg_fill_pct = (
        round((last_season_growth.get("fillTotal", 0) / home_matches) * 100, 1)
        if home_matches
        else None
    )

    season_tickets = _safe_dict(team, "seasonTickets")
    annual_rev_est = round(
        (team.get("commercialWeekly") or 0) * 52
        + (team.get("broadcastWeekly") or 0) * 52
        + (team.get("broadcastVariableYearly") or 0)
        + (season_tickets.get("holders", 0) * season_tickets.get("price", 0))
    )
    wage_to_rev_pct = round((total_wages_yearly / annual_rev_est) * 100, 1) if annual_rev_est else None
    payables = team.get("payables") or []
    owed_total = sum(p.get("remaining") or 0 for p in payables)

    cash = round(team.get("budget") or 0)
    cash_buffer_target = round((total_wages_yearly / 52) * CASH_BUFFER_WEEKS)
    low_cash_buffer = cash < cash_buffer_target
    high_wage_ratio = wage_to_rev_pct is not None and wage_to_rev_pct > WAGE_RATIO_WARN_PCT

    economy_flags: list[str] = []
    structured_actions: list[dict[str, str]] = []

    if high_wage_ratio:
        msg = f"High Wage Ratio: {wage_to_rev_pct}% of est. revenue — trim wages or raise commercial/gate income"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:high-wage-ratio",
            "tag": "Economy",
            "severity": "alert",
            "title": msg,
            "desc": "Offload high-wage surplus players or grow commercial/gate revenue.",
        })
    if low_cash_buffer:
        msg = f"Low Cash Reserve: {cash:,} € < {CASH_BUFFER_WEEKS}-week wage buffer ({cash_buffer_target:,} €)"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:low-cash-reserve",
            "tag": "Economy",
            "severity": "alert",
            "title": msg,
            "desc": "Avoid upfront transfer fees until cash exceeds 8 weeks of payroll.",
        })
    if owed_total > 0:
        next_due = min((p.get("next") for p in payables if p.get("next")), default=None)
        msg = f"Transfer Instalments Owed: {round(owed_total):,} € remaining (next due {next_due})"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:transfer-instalments",
            "tag": "Economy",
            "severity": "warn",
            "title": msg,
            "desc": "Keep cash reserved for upcoming scheduled transfer instalments.",
        })
    raw_teams = career.get("teams")
    all_teams = list(raw_teams.values()) if isinstance(raw_teams, dict) else (raw_teams or [])
    peer_prices = sorted(
        t.get("ticketPrice")
        for t in all_teams
        if isinstance(t, dict)
        and t.get("id") != team.get("id")
        and t.get("leagueId") == team.get("leagueId")
        and (t.get("ticketPrice") or 0) > 0
    )
    peer_median_price = round(statistics.median(peer_prices)) if peer_prices else None
    ticket_price = team.get("ticketPrice")
    sellouts = last_season_growth.get("sellouts") or 0
    overpriced_vs_peers = (
        ticket_price is not None
        and peer_median_price is not None
        and ticket_price > peer_median_price * 1.10
        and sellouts == 0
    )
    capacity_constrained = (
        avg_fill_pct is not None
        and avg_fill_pct >= 82
        and (sellouts >= 3 or avg_fill_pct >= 96)
        and not overpriced_vs_peers
    )

    if overpriced_vs_peers:
        msg = (
            f"Ticket Price Above League Peers ({ticket_price} € vs {peer_median_price} € median, "
            f"0 sellouts): check lowering in Stadium -> Pricing"
        )
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:ticket-price-above-peers",
            "tag": "Economy",
            "severity": "info",
            "title": msg,
            "desc": "Check WLF's live per-match revenue preview — lowering closer to league peers can boost crowd and gate income.",
        })
    elif capacity_constrained:
        msg = (
            f"High Stadium Fill ({avg_fill_pct}% avg, {sellouts} sellouts, peak "
            f"{last_season_growth.get('homeBest')}/{team.get('stadiumCapacity')}): "
            f"test raising ticket price ({ticket_price} €)"
        )
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:ticket-price-high-fill",
            "tag": "Economy",
            "severity": "info",
            "title": msg,
            "desc": "Test +1 € steps in Stadium -> Pricing and confirm the live per-match revenue preview increases.",
        })
    if avg_fill_pct is not None and avg_fill_pct < 55:
        msg = (
            f"Low Stadium Fill ({avg_fill_pct}% avg): "
            f"test lowering ticket price ({team.get('ticketPrice')} €) for crowd & gate balance"
        )
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:ticket-price-low-fill",
            "tag": "Economy",
            "severity": "warn",
            "title": msg,
            "desc": "Test lowering ticket price in Stadium -> Pricing to boost attendance.",
        })
    if not (team.get("stadiumSponsors") or {}):
        msg = "Empty Stadium Sponsor Slot: check Stadium / Sponsors tab for naming or stand revenue"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:empty-stadium-sponsor",
            "tag": "Economy",
            "severity": "info",
            "title": msg,
            "desc": "Open Sponsors -> Stadium to sign available naming/stand deals.",
        })
    if team.get("autoSponsors"):
        msg = "Auto-Sponsors Active: watch out for long multi-year board deals (e.g. 5-10 yrs) before promotion"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:auto-sponsors",
            "tag": "Economy",
            "severity": "warn",
            "title": msg,
            "desc": "Disable auto-sponsors if you expect promotion or rapid reputation growth.",
        })
    for message in career.get("inboxMessages", []):
        if message.get("kind") == "BOARD_SPONSORS" and (
            not inbox_cutoff or (message.get("date") or "") >= inbox_cutoff
        ):
            for line in message.get("lines") or []:
                params = _safe_dict(line, "params")
                years = params.get("years") or 0
                if years >= 5:
                    fee = params.get("fee")
                    fee_txt = f"{fee:,} €/yr" if isinstance(fee, (int, float)) else "unknown fee"
                    sponsor_name = params.get("sponsor") or "Sponsor"
                    msg = f"Long Sponsor Offer: {sponsor_name} ({years} yrs, {fee_txt}) — avoid locking long term"
                    economy_flags.append(msg)
                    structured_actions.append({
                        "id": f"econ:long-sponsor:{slugify(str(sponsor_name))}",
                        "tag": "Economy",
                        "severity": "warn",
                        "title": msg,
                        "desc": "Prefer shorter 1-3 year deals before moving up a division.",
                    })
    if (team.get("bankLoan") or 0) > 0:
        msg = f"Bank Debt: {round(team.get('bankLoan') or 0):,} € (paying {team.get('loanWeeklyPayment') or 0:,} €/wk)"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:bank-debt",
            "tag": "Economy",
            "severity": "warn",
            "title": msg,
            "desc": "Track weekly repayments and consider early payoff once cash reserve is safe.",
        })

    # Weekly cash-flow burn rate, runway & monthly cashBook summary
    fin_src = _safe_dict(career, "weekInProgress") or _safe_dict(career, "lastFinancialSummary")
    cash_flow: dict[str, Any] | None = None
    if fin_src and (
        isinstance(fin_src.get("netProfit"), (int, float))
        or isinstance(fin_src.get("totalExpense"), (int, float))
    ):
        wk_inc = round(fin_src.get("totalIncome") or 0)
        wk_exp = round(fin_src.get("totalExpense") or 0)
        wk_net = round(fin_src.get("netProfit")) if isinstance(fin_src.get("netProfit"), (int, float)) else (wk_inc - wk_exp)
        runway_weeks: int | None = None
        if wk_net < 0:
            runway_weeks = round(cash / abs(wk_net)) if cash > 0 else 0
            if runway_weeks < 26:
                msg = f"Cash Runway Tight: losing {abs(wk_net):,} €/wk (~{runway_weeks} weeks runway at current burn)"
                economy_flags.append(msg)
                structured_actions.append({
                    "id": "econ:cash-runway",
                    "tag": "Economy",
                    "severity": "alert",
                    "title": msg,
                    "desc": "Cut weekly operating/wage costs or raise cash via player sales before reserves run dry.",
                })
        cash_book_months: list[dict[str, Any]] = []
        raw_months = _safe_dict(team, "cashBook").get("m") or []
        for m_row in raw_months[-6:]:
            if isinstance(m_row, list) and len(m_row) >= 4 and isinstance(m_row[3], dict):
                entry = m_row[3]
                m_net = round(sum(v for v in entry.values() if isinstance(v, (int, float))))
                cash_book_months.append({
                    "month": m_row[0],
                    "net": m_net,
                    "wages": round(entry.get("w") or 0),
                    "gate": round(entry.get("g") or 0),
                    "transfersNet": round((entry.get("ti") or 0) + (entry.get("to") or 0)),
                })
        cash_flow = {
            "weeklyIncome": wk_inc,
            "weeklyExpense": wk_exp,
            "weeklyNet": wk_net,
            "operatingCosts": round(fin_src.get("operatingCosts") or 0),
            "playerWages": round(fin_src.get("playerWages") or 0),
            "loanPayment": round(fin_src.get("loanPayment") or 0),
            "merchandiseRevenue": round(fin_src.get("merchandiseRevenue") or 0),
            "tvAndSponsorRevenue": round(fin_src.get("tvAndSponsorRevenue") or 0),
            "runwayWeeks": runway_weeks,
            "monthlyHistory": cash_book_months,
        }

    # Parachute payment cliff check
    parachute_weekly = team.get("parachuteWeekly") or 0
    parachute_seasons = team.get("parachuteSeasons") or 0
    if parachute_weekly > 0 and parachute_seasons <= 1:
        msg = f"Parachute Payment Cliff: {round(parachute_weekly):,} €/wk ends after this season — prepare wage reductions"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:parachute-cliff",
            "tag": "Economy",
            "severity": "warn",
            "title": msg,
            "desc": "Plan wage cuts or promotion before parachute payments expire.",
        })

    # Active sell-on clauses (incoming windfalls & outgoing sale cuts)
    user_tid = team.get("id")
    sell_ons_in: list[dict[str, Any]] = []
    sell_ons_out: list[dict[str, Any]] = []
    gp = global_players or {}
    tmap = teams_by_id or {}
    for s in career.get("sellOns") or []:
        if not isinstance(s, dict):
            continue
        share = s.get("share") or 0
        pid = s.get("playerId")
        if not pid or share <= 0:
            continue
        p_entry = gp.get(pid)
        p_obj = p_entry[0] if p_entry else {}
        p_name = p_obj.get("name") or pid
        p_val = p_obj.get("value") or 0
        if s.get("holder") == user_tid:
            club_id = s.get("club")
            club_name = p_entry[1] if p_entry else tmap.get(club_id, {}).get("name", club_id)
            sell_ons_in.append({
                "playerId": pid,
                "playerName": p_name,
                "club": club_name,
                "value": p_val,
                "sharePct": round(share * 100, 1),
                "estWindfall": round(p_val * share),
            })
        elif s.get("club") == user_tid:
            holder_id = s.get("holder")
            holder_name = tmap.get(holder_id, {}).get("name", holder_id)
            sell_ons_out.append({
                "playerId": pid,
                "playerName": p_name,
                "holderClub": holder_name,
                "value": p_val,
                "sharePct": round(share * 100, 1),
            })
    sell_ons_in.sort(key=lambda x: (-x["estWindfall"], x["playerName"] or ""))
    sell_ons_out.sort(key=lambda x: (-x["sharePct"], x["playerName"] or ""))

    # Granular commercial & sponsor expiry audit
    empty_extra_slots: list[str] = []
    expiring_deals: list[dict[str, Any]] = []
    raw_extra = team.get("extraSponsors")
    if isinstance(raw_extra, dict):
        for slot_k in ("back", "sleeve", "shorts", "training", "travel"):
            deal = raw_extra.get(slot_k)
            if not deal:
                empty_extra_slots.append(slot_k)
            elif isinstance(deal, dict):
                yrs = deal.get("years")
                if isinstance(yrs, (int, float)) and yrs <= 1:
                    expiring_deals.append({"slot": slot_k, "name": deal.get("name") or slot_k, "years": yrs})
    act_sp = team.get("activeSponsor")
    if isinstance(act_sp, dict):
        yrs = act_sp.get("durationYears") if "durationYears" in act_sp else act_sp.get("years")
        if isinstance(yrs, (int, float)) and yrs <= 1:
            expiring_deals.append({"slot": "main", "name": act_sp.get("name") or "Main", "years": yrs})
    st_name_deal = team.get("stadiumNameDeal")
    if isinstance(st_name_deal, dict):
        yrs = st_name_deal.get("years")
        if isinstance(yrs, (int, float)) and yrs <= 1:
            expiring_deals.append({"slot": "naming", "name": st_name_deal.get("id") or "Naming", "years": yrs})
    raw_stands = team.get("standDeals")
    if isinstance(raw_stands, dict):
        for st_k in sorted(raw_stands.keys()):
            deal = raw_stands.get(st_k)
            if isinstance(deal, dict):
                yrs = deal.get("years")
                if isinstance(yrs, (int, float)) and yrs <= 1:
                    expiring_deals.append({"slot": st_k, "name": deal.get("id") or st_k, "years": yrs})
    kit_mk = team.get("kitMaker")
    if isinstance(kit_mk, dict):
        yrs = kit_mk.get("years")
        if isinstance(yrs, (int, float)) and yrs <= 1:
            expiring_deals.append({"slot": "kitMaker", "name": kit_mk.get("id") or "Kit", "years": yrs})

    if empty_extra_slots:
        msg = f"Empty Commercial Slots: {', '.join(empty_extra_slots)} — check Sponsors tab"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:empty-commercial-slots",
            "tag": "Economy",
            "severity": "info",
            "title": msg,
            "desc": "Fill open kit/training/travel sponsor slots for extra weekly commercial income.",
        })
    if len(expiring_deals) >= 2:
        slots_preview = ", ".join(d["slot"] for d in expiring_deals[:4])
        msg = f"Sponsors Expiring Soon: {len(expiring_deals)} deal(s) in final year ({slots_preview})"
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:expiring-sponsors",
            "tag": "Economy",
            "severity": "info",
            "title": msg,
            "desc": "Plan commercial renewals and avoid multi-year locks if promotion is likely.",
        })

    # Active facility & stadium expansion projects
    fac_obj = _safe_dict(team, "facilities")
    raw_fac_proj = fac_obj.get("project")
    fac_project = (
        {
            "kind": raw_fac_proj.get("kind"),
            "level": raw_fac_proj.get("level"),
            "ready": raw_fac_proj.get("ready"),
        }
        if isinstance(raw_fac_proj, dict) and raw_fac_proj.get("kind")
        else None
    )
    raw_stad_proj = _safe_dict(team, "growth").get("project")
    stad_project = (
        {
            "kind": raw_stad_proj.get("kind"),
            "seats": raw_stad_proj.get("seats") or 0,
            "closed": raw_stad_proj.get("closed") or 0,
            "ready": raw_stad_proj.get("ready"),
        }
        if isinstance(raw_stad_proj, dict) and raw_stad_proj.get("kind")
        else None
    )
    if stad_project and stad_project["closed"] > 0:
        msg = (
            f"Stadium Works: {stad_project['closed']:,} seats closed until {stad_project['ready']} "
            f"(+{stad_project['seats']:,} seats on completion)"
        )
        economy_flags.append(msg)
        structured_actions.append({
            "id": "econ:stadium-closed-seats",
            "tag": "Economy",
            "severity": "info",
            "title": msg,
            "desc": "Temporary capacity drop during stand construction will lower home gate receipts until completion.",
        })

    finances = {
        "cash": cash,
        "transferBudget": _resolve_transfer_budget(team),
        "planCredit": team.get("planCredit"),
        "bankLoan": round(team.get("bankLoan") or 0),
        "loanWeeklyPayment": team.get("loanWeeklyPayment") or 0,
        "wageBillYearly": total_wages_yearly,
        "estAnnualRevenue": annual_rev_est,
        "wageToRevenuePct": wage_to_rev_pct,
        "lowCashBuffer": low_cash_buffer,
        "highWageRatio": high_wage_ratio,
        "payables": payables,
        "owedTotal": round(owed_total),
        "commercialWeekly": team.get("commercialWeekly") or 0,
        "broadcastWeekly": team.get("broadcastWeekly") or 0,
        "broadcastVariableYearly": team.get("broadcastVariableYearly") or 0,
        "operatingWeekly": team.get("operatingWeekly") or 0,
        "parachuteWeekly": parachute_weekly,
        "parachuteSeasons": parachute_seasons,
        "budgetSplit": team.get("budgetSplit"),
        "ticketPrice": team.get("ticketPrice"),
        "seasonTicketPrice": team.get("seasonTicketPrice"),
        "seasonTickets": season_tickets or None,
        "lastSeasonAttendance": {
            "season": last_season_growth.get("season"),
            "homeMatches": home_matches,
            "avgFillPct": avg_fill_pct,
            "homeBest": last_season_growth.get("homeBest"),
            "sellouts": last_season_growth.get("sellouts"),
            "capacity": team.get("stadiumCapacity"),
        },
        "stadiumName": team.get("stadiumName"),
        "stadiumCapacity": team.get("stadiumCapacity"),
        "activeSponsor": team.get("activeSponsor"),
        "extraSponsors": team.get("extraSponsors"),
        "stadiumSponsors": team.get("stadiumSponsors"),
        "kitMaker": team.get("kitMaker"),
        "autoSponsors": team.get("autoSponsors"),
        "facilities": team.get("facilities"),
        "lastFinancialSummary": career.get("lastFinancialSummary"),
        "cashFlow": cash_flow,
        "sellOns": {"incoming": sell_ons_in, "outgoing": sell_ons_out},
        "sponsorAudit": {"emptyExtraSlots": empty_extra_slots, "expiringDeals": expiring_deals},
        "projects": {
            "facility": fac_project,
            "stadium": stad_project,
            "facilitiesFund": fac_obj.get("fund"),
        },
        "economyFlags": economy_flags,
    }
    return finances, structured_actions


def analyze_club_climate(
    career: dict[str, Any], team: dict[str, Any], user_team_id: str, season_year: int
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    sup = _safe_dict(team, "supporters")
    fed = _safe_dict(team, "federation")
    pending = [
        c
        for c in (career.get("crowdPending") or [])
        if isinstance(c, dict) and c.get("teamId") == user_team_id
    ]
    records = fed.get("records") or []
    season_prefix = f"{season_year}-" if season_year else ""
    season_fines = sum(
        (r.get("fine") or 0)
        for r in records
        if isinstance(r, dict) and (not season_prefix or str(r.get("date") or "").startswith(season_prefix))
    )

    anger = sup.get("anger")
    winless = sup.get("winless") or 0
    reports = fed.get("reports") or 0
    closed_stand = fed.get("closedStand") or 0
    closed_doors = fed.get("closedDoors") or 0

    flags: list[str] = []
    structured_actions: list[dict[str, str]] = []

    if (isinstance(anger, (int, float)) and anger >= 75) or winless >= 5:
        anger_txt = f"{round(anger)}%" if isinstance(anger, (int, float)) else "n/a"
        msg = f"Supporter Pressure High: anger {anger_txt} ({winless} winless, form {sup.get('form') or 'n/a'})"
        flags.append(msg)
        structured_actions.append({
            "id": "club:fan-anger",
            "tag": "Club",
            "severity": "warn",
            "title": msg,
            "desc": "Stabilize results, use measured press responses, and consider a team meeting.",
        })

    if closed_stand > 0 or closed_doors > 0 or reports >= 3 or pending:
        sev = "alert" if (closed_stand > 0 or closed_doors > 0 or pending) else "warn"
        msg = (
            f"Federation Sanctions Risk: {reports} report(s), {len(pending)} pending case(s), "
            f"closed stands/doors {closed_stand}/{closed_doors}"
        )
        flags.append(msg)
        structured_actions.append({
            "id": "club:federation-sanction",
            "tag": "Club",
            "severity": sev,
            "title": msg,
            "desc": "Crowd incidents risk fines or stadium/stand closures — watch federation hearings.",
        })

    return {
        "supporters": {
            "anger": round(anger, 1) if isinstance(anger, (int, float)) else None,
            "board": round(sup["board"], 1) if isinstance(sup.get("board"), (int, float)) else None,
            "manager": round(sup["manager"], 1) if isinstance(sup.get("manager"), (int, float)) else None,
            "winless": winless,
            "form": sup.get("form"),
        } if sup else None,
        "federation": {
            "reports": reports,
            "closedStand": closed_stand,
            "closedDoors": closed_doors,
            "seasonFines": round(season_fines),
            "pendingCases": len(pending),
        } if (fed or pending) else None,
        "flags": flags,
    }, structured_actions


def analyze_market(
    squad: list[dict[str, Any]], lineup_summary: list[dict[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    pos_buckets: dict[str, list[dict[str, Any]]] = {}
    for player in squad:
        pos_buckets.setdefault(player["role"], []).append(player)

    role_depth: list[dict[str, Any]] = []
    for role_key, plist in sorted(pos_buckets.items()):
        plist_sorted = sorted(plist, key=lambda x: -(x.get("rating") or 0))
        role_depth.append({
            "role": role_key,
            "roleGroup": role_group(role_key),
            "count": len(plist_sorted),
            "best": plist_sorted[0].get("rating"),
            "bestName": plist_sorted[0].get("name"),
            "second": plist_sorted[1].get("rating") if len(plist_sorted) > 1 else None,
        })

    starter_ovrs = [x.get("rating") for x in lineup_summary if isinstance(x.get("rating"), (int, float))]
    xi_avg = round(sum(starter_ovrs) / len(starter_ovrs), 1) if starter_ovrs else 0.0

    starter_roles = {x.get("naturalRole") for x in lineup_summary}
    market_needs: list[str] = []
    needed_slots_set: set[str] = set()
    structured_actions: list[dict[str, str]] = []

    for depth in role_depth:
        if (
            isinstance(depth["best"], (int, float))
            and depth["best"] <= xi_avg - 5
            and depth["role"] in starter_roles
        ):
            needed_slots_set.add(depth["role"])
            msg = f"Upgrade {depth['role']}: best is {depth['bestName']} ({depth['best']} vs XI avg {xi_avg})"
            market_needs.append(msg)
            structured_actions.append({
                "id": f"mkt:upgrade:{slugify(depth['role'])}",
                "tag": "Market",
                "severity": "info",
                "title": msg,
                "desc": "Assign scouts or review free agents to raise starter quality here.",
            })

    for slot in sorted({x.get("slot") for x in lineup_summary if x.get("slot")}):
        accepted = SLOT_TO_ROLES.get(slot, set())
        nat_count = sum(1 for p in squad if ({p["role"]} | set(p["altRoles"])) & accepted)
        if nat_count < 2:
            needed_slots_set.add(slot)
            msg = f"Thin Depth at {slot}: only {nat_count} natural player(s) in first team"
            market_needs.append(msg)
            structured_actions.append({
                "id": f"mkt:depth:{slugify(slot)}",
                "tag": "Market",
                "severity": "warn",
                "title": msg,
                "desc": "Promote a reserve prospect or sign cover for this formation slot.",
            })

    non_zero_wages = [p["wageYearly"] for p in squad if (p.get("wageYearly") or 0) > 0]
    surplus_wage_floor = (statistics.median(non_zero_wages) * 0.5) if non_zero_wages else 0

    sell_candidates: list[dict[str, Any]] = []
    for player in squad:
        if player["isUnhappyOrListed"]:
            sell_candidates.append(_player_brief(player, reason="unhappy/transfer-listed"))
        elif (
            (player.get("age") or 0) >= 26
            and isinstance(player.get("rating"), (int, float))
            and player["rating"] <= xi_avg - 7
            and (player.get("wageYearly") or 0) >= surplus_wage_floor
        ):
            sell_candidates.append(_player_brief(player, reason="surplus/high-wage depth"))

    goalkeepers = sorted(
        [p for p in squad if p["role"].upper() in GK_ROLES],
        key=lambda x: -(x.get("rating") or 0),
    )
    if len(goalkeepers) >= 3:
        existing_names = {sc["name"] for sc in sell_candidates}
        for extra_gk in goalkeepers[2:]:
            if extra_gk["name"] not in existing_names:
                sell_candidates.append(_player_brief(extra_gk, reason="surplus GK (3+ in first team)"))

    return {
        "xiAvgRating": xi_avg,
        "roleDepth": role_depth,
        "neededSlots": sorted(needed_slots_set),
        "marketNeeds": market_needs,
        "sellCandidates": sell_candidates,
    }, structured_actions


MARKET_CHANNELS: tuple[str, ...] = (
    "shortlist",
    "scouted",
    "transfer_listed",
    "free_agent",
    "bosman",
    "loan",
    "release_clause",
    "open_market",
)


def _accepted_roles_for_slot(slot: str) -> set[str]:
    if slot in SLOT_TO_ROLES:
        return SLOT_TO_ROLES[slot]
    for roles in SLOT_TO_ROLES.values():
        if slot in roles:
            return roles
    return {slot}


def _potential_band_midpoint(band: Any) -> float | None:
    if isinstance(band, list) and len(band) == 2:
        lo, hi = band[0], band[1]
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
            return (lo + hi) / 2.0
    if isinstance(band, str) and "-" in band:
        parts = band.split("-", 1)
        try:
            return (float(parts[0].strip()) + float(parts[1].strip())) / 2.0
        except ValueError:
            return None
    return None


def _scout_source_for_player(
    pid: str, known_map: dict[str, Any], assignment_pids: set[str]
) -> str | None:
    if pid not in known_map:
        return None
    kinfo = known_map.get(pid)
    if isinstance(kinfo, dict):
        if kinfo.get("report"):
            return "report"
        if kinfo.get("missionKnow") or pid in assignment_pids:
            return "mission"
        if kinfo.get("met"):
            return "met"
        return "known"
    return "mission" if pid in assignment_pids else "known"


def _action_hint_for_candidate(
    is_known: bool,
    in_shortlist: bool,
    is_fa: bool,
    is_exp: bool,
    is_tlisted: bool,
    is_distressed: bool,
    is_llisted: bool,
    is_loan_opp: bool,
    has_affordable_clause: bool,
) -> str:
    if not is_known:
        if in_shortlist:
            return "Scout shortlisted target"
        if is_fa:
            return "Scout free agent"
        if is_exp:
            return "Scout for Bosman"
        if is_tlisted or is_distressed:
            return "Scout listed target"
        if is_llisted or is_loan_opp:
            return "Scout for loan"
        if has_affordable_clause:
            return "Scout (clause target)"
        return "Add to scout observation"
    if is_fa:
        return "Approach free agent"
    if is_exp:
        return "Approach pre-contract"
    if is_tlisted or is_distressed:
        return "Bid (listed target)"
    if is_llisted or is_loan_opp:
        return "Loan enquiry"
    if has_affordable_clause:
        return "Check release clause"
    if in_shortlist:
        return "Shortlisted — ready"
    return "Scouted — shortlist/bid"


def scan_markets(
    career: dict[str, Any],
    user_team_id: str,
    team: dict[str, Any],
    teams_by_id: dict[str, dict[str, Any]],
    league_map: dict[str, dict[str, Any]],
    players_map: dict[str, Any],
    xi_avg: float,
    needed_slots: list[str],
    agent_by_pid: dict[str, dict[str, Any]],
    calendar_date: str,
    season_year: int,
    include_spoilers: bool = False,
    per_market_limit: int = 20,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Scan all player markets (scouting lists + open markets) with strict fog-of-war safety.

    Unscouted players never expose or rank by hidden rating, potential, value, or wage
    unless `include_spoilers=True`.
    """
    scouting = _safe_dict(career, "scouting")
    known_map = _safe_dict(scouting, "known")
    assignments = scouting.get("assignments") or []
    assignment_pids: set[str] = set()
    for a in assignments:
        if not isinstance(a, dict):
            continue
        for pid in a.get("scannedIds") or []:
            if isinstance(pid, str):
                assignment_pids.add(pid)
        for hl in a.get("highlights") or []:
            if isinstance(hl, dict) and isinstance(hl.get("playerId"), str):
                assignment_pids.add(hl["playerId"])

    shortlist_set: set[str] = {
        pid for pid in (career.get("shortlist") or []) if isinstance(pid, str)
    }
    watchlists_by_pid: dict[str, list[str]] = {}
    for wl in career.get("watchLists") or []:
        if not isinstance(wl, dict):
            continue
        wl_name = str(wl.get("name") or "Watchlist")
        for pid in wl.get("ids") or []:
            if isinstance(pid, str):
                wl_list = watchlists_by_pid.setdefault(pid, [])
                if wl_name not in wl_list:
                    wl_list.append(wl_name)

    needed_slot_roles: list[tuple[str, set[str]]] = [
        (slot, _accepted_roles_for_slot(slot)) for slot in needed_slots
    ]
    needed_groups = sorted({role_group(slot) for slot in needed_slots})

    user_rep_raw = team.get("reputation")
    user_rep = float(user_rep_raw) if isinstance(user_rep_raw, (int, float)) else None
    cash_raw = team.get("budget")
    cash = round(cash_raw) if isinstance(cash_raw, (int, float)) else 0
    tb_raw = _resolve_transfer_budget(team)
    tb_pos = float(tb_raw) if isinstance(tb_raw, (int, float)) and tb_raw > 0 else 0.0
    max_clause_fee = round(max(tb_pos, cash * 0.6 if cash > 0 else 0.0, 1_500_000.0))
    afford_ref = max(tb_pos, float(cash) if cash > 0 else 0.0)

    counts: dict[str, int] = {
        "scannedTotal": 0,
        "shortlist": 0,
        "scouted": 0,
        "transferListed": 0,
        "freeAgents": 0,
        "bosman": 0,
        "loanMarket": 0,
        "releaseClause": 0,
        "openMarket": 0,
    }

    # Each bucket stores (score, name_sort, pid, record_builder_tuple)
    buckets: dict[str, list[tuple[float, str, str, dict[str, Any]]]] = {
        ch: [] for ch in MARKET_CHANNELS
    }

    def evaluate_player(
        p: dict[str, Any],
        is_fa: bool,
        tid: str | None,
        club_name: str,
        league_display: str | None,
        club_country: str | None,
        crep: float | None,
    ) -> None:
        pid = p.get("id")
        if not isinstance(pid, str) or not pid:
            return
        if not is_fa and p.get("loanFromTeamId") == user_team_id:
            return

        counts["scannedTotal"] += 1

        is_known = pid in known_map
        in_shortlist = (pid in shortlist_set) or (pid in watchlists_by_pid)
        is_tlisted = bool(p.get("isTransferListed"))
        is_llisted = bool(p.get("isLoanListed"))
        is_distressed = bool(p.get("transferRequest") or p.get("unsettled"))
        is_on_loan = bool(p.get("isLoan"))
        c_end = None if is_fa else p.get("contractEnd")
        has_pre_contract = bool(p.get("preContract"))
        is_exp = (
            (not is_fa)
            and (not is_on_loan)
            and (not has_pre_contract)
            and is_expiring_contract(c_end, calendar_date, season_year)
        )
        rc_obj = _safe_dict(p, "releaseClause")
        rc_raw = rc_obj.get("fee") if not is_fa else None
        rc_fee = round(rc_raw) if isinstance(rc_raw, (int, float)) and rc_raw > 0 else None
        has_affordable_clause = rc_fee is not None and rc_fee <= max_clause_fee

        age_raw = p.get("age")
        age = age_raw if isinstance(age_raw, (int, float)) else None
        prep_raw = p.get("reputation")
        prep = float(prep_raw) if isinstance(prep_raw, (int, float)) else None
        apps = p.get("matchesPlayed") or 0
        mins = p.get("seasonMinutes") or 0
        goals = p.get("goals") or 0
        assists = p.get("assists") or 0
        avg_raw = p.get("averageRating")
        avg_r = float(avg_raw) if isinstance(avg_raw, (int, float)) else None
        caps = p.get("caps") or 0

        is_loan_opp = (
            (not is_fa)
            and (not is_on_loan)
            and (not is_tlisted)
            and (age is not None and age <= 22)
            and mins <= 300
            and crep is not None
            and user_rep is not None
            and crep >= user_rep + 4.0
            and (prep is None or prep >= user_rep - 12.0)
        )

        # Open-market universe counts (full save scale)
        if in_shortlist:
            counts["shortlist"] += 1
        if is_known:
            counts["scouted"] += 1
        if is_tlisted or is_distressed:
            counts["transferListed"] += 1
        if is_fa:
            counts["freeAgents"] += 1
        if is_exp:
            counts["bosman"] += 1
        if is_llisted or is_loan_opp:
            counts["loanMarket"] += 1
        if has_affordable_clause:
            counts["releaseClause"] += 1

        # Determine realistic channel membership for candidate buckets
        rep_gated = (user_rep is not None) and (prep is not None)
        matched_channels: list[str] = []

        if in_shortlist:
            matched_channels.append("shortlist")
        if is_known:
            matched_channels.append("scouted")

        if (is_tlisted or is_distressed) and (age is None or age <= 33):
            if not rep_gated or (
                (user_rep - 14.0 <= prep <= user_rep + 10.0)
                or (is_known and prep <= user_rep + 14.0)
            ):
                matched_channels.append("transfer_listed")

        if is_fa and (age is None or age <= 34):
            if not rep_gated or prep >= user_rep - 18.0 or is_known:
                matched_channels.append("free_agent")

        if is_exp and (age is None or age <= 32):
            has_activity = is_known or mins >= 270 or caps >= 5 or (not rep_gated)
            if has_activity and (not rep_gated or (user_rep - 12.0 <= prep <= user_rep + 10.0)):
                matched_channels.append("bosman")

        if is_llisted and (not rep_gated or prep <= user_rep + 14.0):
            matched_channels.append("loan")
        elif is_loan_opp:
            matched_channels.append("loan")

        if has_affordable_clause and (age is None or age <= 30):
            if not rep_gated or (user_rep - 12.0 <= prep <= user_rep + 12.0):
                matched_channels.append("release_clause")

        is_open_lead = (
            (not is_known)
            and (not is_fa)
            and (not is_tlisted)
            and (not is_distressed)
            and (not is_llisted)
            and (not is_exp)
            and (not is_on_loan)
            and (avg_r is not None and avg_r >= 7.0)
            and (
                (
                    rep_gated
                    and (user_rep - 10.0 <= prep <= user_rep + 8.0)
                    and (age is None or age <= 29)
                    and mins >= 450
                )
                or ((not rep_gated) and mins >= 270)
            )
        )
        if is_open_lead:
            counts["openMarket"] += 1
            matched_channels.append("open_market")

        if not matched_channels:
            return

        role = role_code(p)
        alt_roles = [r for r in (p.get("altRoles") or []) if isinstance(r, str)]
        p_roles = {role} | set(alt_roles)
        matched_needs = [slot for slot, acc in needed_slot_roles if p_roles & acc]
        fits_need = len(matched_needs) > 0

        can_see_stats = is_known or include_spoilers

        if can_see_stats:
            raw_rating = p.get("rating")
            rating_num = float(raw_rating) if isinstance(raw_rating, (int, float)) else xi_avg
            score = 50.0 + (rating_num - xi_avg) * 3.0
            if include_spoilers and isinstance(p.get("potential"), (int, float)):
                score += max(0.0, float(p["potential"]) - rating_num) * 0.8
            else:
                pb_mid = _potential_band_midpoint(p.get("potentialBand"))
                if pb_mid is not None:
                    score += max(0.0, pb_mid - rating_num) * 0.6
            if fits_need:
                score += 12.0
            if is_exp:
                score += 4.0
            if is_tlisted or is_distressed:
                score += 3.5
            if is_fa:
                score += 3.0
            if in_shortlist:
                score += 2.5
            if is_llisted or is_loan_opp:
                score += 2.0
            if age is not None:
                if age <= 23:
                    score += 2.5
                elif age > 29:
                    score -= (age - 29) * 1.5
            val_num = p.get("value")
            if (
                isinstance(val_num, (int, float))
                and afford_ref > 0
                and val_num > afford_ref * 1.5
                and not is_exp
                and not is_fa
            ):
                score -= 6.0
        else:
            # Strict fog-of-war: score ONLY using public open-market metadata & match stats
            if prep is not None:
                if user_rep is not None:
                    delta = min(10.0, max(-18.0, prep - user_rep))
                    score = 50.0 + delta * 1.4
                else:
                    score = prep * 0.7
            else:
                score = 45.0

            min_weight = min(1.0, mins / 450.0)
            if avg_r is not None:
                score += (avg_r - 6.5) * 8.0 * min_weight
            if goals > 0 or assists > 0:
                score += min(6.0, (goals + assists * 0.8) * 0.45) * min_weight
            if caps > 0:
                score += min(5.0, caps * 0.15)
            if fits_need:
                score += 12.0
            if is_distressed:
                score += 4.0
            if is_tlisted:
                score += 2.5
            if is_exp:
                score += 2.5
            if is_llisted:
                score += 2.5
            if is_loan_opp:
                rep_gap = max(0.0, (crep or 0.0) - (user_rep or 0.0))
                score += 4.0 + min(6.0, rep_gap * 0.35)
            if has_affordable_clause and rc_fee is not None:
                score += max(0.0, 4.0 * (1.0 - rc_fee / max(1, max_clause_fee)))
            if age is not None:
                if age <= 23:
                    score += 3.0
                elif age <= 27:
                    score += 1.0
                elif age > 29:
                    score -= (age - 29) * 1.5

        scan_score = round(score, 1)
        scout_source = _scout_source_for_player(pid, known_map, assignment_pids)

        if can_see_stats:
            rating_out = p.get("rating")
            pot_out = p.get("potential") if include_spoilers else p.get("potentialBand")
            val_out = p.get("value") or 0
            wage_out = round((p.get("wage") or 0) * 52)
        else:
            rating_out = None
            pot_out = None
            val_out = None
            wage_out = None

        row: dict[str, Any] = {
            "id": pid,
            "name": p.get("name"),
            "club": club_name,
            "clubId": tid,
            "league": league_display,
            "country": club_country or p.get("nationality"),
            "nationality": p.get("nationality"),
            "age": age,
            "role": role,
            "roleGroup": role_group(role),
            "altRoles": alt_roles,
            "foot": p.get("foot"),
            "scouted": is_known,
            "needsScouting": not is_known,
            "scoutSource": scout_source,
            "inShortlist": in_shortlist,
            "watchLists": watchlists_by_pid.get(pid) or [],
            "markets": matched_channels,
            "primaryMarket": matched_channels[0],
            "isTransferListed": is_tlisted,
            "isLoanListed": is_llisted,
            "isLoanOpportunity": is_loan_opp,
            "isDistressed": is_distressed,
            "isExpiring": is_exp,
            "isFreeAgent": is_fa,
            "contractEnd": c_end,
            "freeSince": p.get("freeSince") if is_fa else None,
            "releaseClauseFee": rc_fee,
            "reputation": round(prep, 1) if prep is not None else None,
            "clubReputation": round(crep, 1) if crep is not None else None,
            "caps": caps,
            "apps": apps,
            "mins": mins,
            "goals": goals,
            "assists": assists,
            "avgRating": round(avg_r, 2) if avg_r is not None else None,
            "rating": rating_out,
            "potential": pot_out,
            "value": val_out,
            "wageYearly": wage_out,
            "fitsNeed": fits_need,
            "matchedNeeds": matched_needs,
            "agentTalk": agent_by_pid.get(pid),
            "scanScore": scan_score,
            "actionHint": _action_hint_for_candidate(
                is_known,
                in_shortlist,
                is_fa,
                is_exp,
                is_tlisted,
                is_distressed,
                is_llisted,
                is_loan_opp,
                has_affordable_clause,
            ),
        }

        name_sort = str(p.get("name") or "")
        for ch in matched_channels:
            buckets[ch].append((scan_score, name_sort, pid, row))

    # Single O(N) pass across all other clubs + free agents
    for tid, plist in players_map.items():
        if tid == user_team_id or not isinstance(plist, list):
            continue
        club_obj = teams_by_id.get(tid) or {}
        club_name = club_obj.get("name") or tid
        lg = league_map.get(club_obj.get("leagueId")) or {}
        lg_display = lg.get("name") or lg.get("shortName") or club_obj.get("leagueId") or None
        club_country = club_obj.get("country")
        crep_raw = club_obj.get("reputation")
        crep = float(crep_raw) if isinstance(crep_raw, (int, float)) else None
        for p in plist:
            if isinstance(p, dict):
                evaluate_player(p, False, tid, club_name, lg_display, club_country, crep)

    for p in career.get("freeAgents") or []:
        if isinstance(p, dict):
            evaluate_player(p, True, None, "Free Agent", None, None, None)

    limit = max(1, int(per_market_limit))
    selected_by_id: dict[str, dict[str, Any]] = {}
    for ch in MARKET_CHANNELS:
        items = buckets[ch]
        items.sort(key=lambda x: (-x[0], x[1], x[2]))
        for _, _, pid, row in items[:limit]:
            if pid not in selected_by_id:
                selected_by_id[pid] = row

    candidates = list(selected_by_id.values())
    candidates.sort(key=lambda x: (-x["scanScore"], str(x.get("name") or ""), str(x.get("id") or "")))

    needs_scouting_count = sum(1 for c in candidates if c["needsScouting"])
    need_fit_open = [c for c in candidates if c["needsScouting"] and c["fitsNeed"]]
    need_fit_scouted = [c for c in candidates if c["scouted"] and c["fitsNeed"]]

    counts["candidatesTotal"] = len(candidates)
    counts["needsScoutingCount"] = needs_scouting_count
    counts["scoutedCandidatesCount"] = len(candidates) - needs_scouting_count

    structured_actions: list[dict[str, str]] = []
    if need_fit_open:
        top_names = ", ".join(f"{c['name']} ({c['role']})" for c in need_fit_open[:3])
        slots_txt = ", ".join(needed_slots)
        structured_actions.append({
            "id": "mkt:scout-observations",
            "tag": "Market",
            "severity": "info",
            "title": f"Scout Observation Leads: {len(need_fit_open)} open-market target(s) fit {slots_txt}",
            "desc": f"Top leads to put under scout observation: {top_names}. Open Market Scanner to filter by market.",
        })

    return {
        "neededSlots": list(needed_slots),
        "neededRoleGroups": needed_groups,
        "clubContext": {
            "reputation": round(user_rep, 1) if user_rep is not None else None,
            "xiAvgRating": xi_avg,
            "cash": cash,
            "transferBudget": round(tb_raw) if isinstance(tb_raw, (int, float)) else None,
            "maxClauseFee": max_clause_fee,
            "scoutPackage": team.get("scoutPackage"),
        },
        "counts": counts,
        "summary": {
            "needFitOpenCount": len(need_fit_open),
            "needFitScoutedCount": len(need_fit_scouted),
        },
        "candidates": candidates,
    }, structured_actions


def extract_digest(
    save_candidates: list[SaveSpec] | Path,
    include_spoilers: bool = False,
    max_free_agents: int = 25,
    redact: bool = False,
    market_limit: int = 20,
) -> dict[str, Any]:
    if isinstance(save_candidates, Path):
        kind = "cloud" if save_candidates.suffix == ".wlf" else "indexeddb-live"
        specs = [SaveSpec(path=save_candidates, source_kind=kind, explicit=True)]
    else:
        specs = save_candidates

    root, active_spec = load_career_root(specs)
    career = root["career"]
    user_team_id = career["userTeamId"]
    teams_by_id = {t["id"]: t for t in career.get("teams", [])}
    team = teams_by_id[user_team_id]
    players_map = career.get("playersMap", {})
    squad_raw = players_map.get(user_team_id, [])

    league_map = {league["id"]: league for league in career.get("leagues", [])}
    league = league_map.get(team.get("leagueId"), {})
    calendar_date = career.get("calendarDate", "")
    season_year = career.get("seasonYear") or 0
    inbox_cutoff = recent_date_cutoff(calendar_date, days=90)

    # Squad & expiring contracts (calendar-agnostic 365-day window; net loan wages)
    squad = [player_stats_row(p, include_spoilers=True) for p in squad_raw]
    squad.sort(key=lambda x: (-(x.get("rating") or 0), -(x.get("potential") or 0)))
    loaned_out_wage_weekly = sum(
        (p.get("loanParentPays") or 0)
        for tid, plist in players_map.items()
        if tid != user_team_id and isinstance(plist, list)
        for p in plist
        if isinstance(p, dict) and p.get("loanFromTeamId") == user_team_id
    )
    total_wages_yearly = round(
        (sum(p["clubWageWeekly"] for p in squad) + loaned_out_wage_weekly) * 52
    )
    expiring = [
        p
        for p in squad
        if not p["isLoan"] and is_expiring_contract(p.get("contractEnd"), calendar_date, season_year)
    ]
    unhappy = [p for p in squad if p["isUnhappyOrListed"] or p.get("morale", 100) < 55]

    # Youth intake & club squads
    academy = _safe_dict(team, "academy")
    intake = _safe_dict(academy, "intake")
    intake_boys = summarize_youth_list(
        intake.get("boys") or [],
        include_spoilers=include_spoilers,
        season_year=season_year,
        pool_label="Intake",
        mask_without_band=True,
    )
    academy_boys = summarize_youth_list(
        academy.get("boys") or [],
        include_spoilers=include_spoilers,
        season_year=season_year,
        pool_label="Academy",
    )
    reserve_squad = summarize_youth_list(
        team.get("reserveSquad") or [],
        include_spoilers=include_spoilers,
        season_year=season_year,
        pool_label="Reserve",
    )
    academy_squad = summarize_youth_list(
        team.get("academySquad") or [],
        include_spoilers=include_spoilers,
        season_year=season_year,
        pool_label="U19",
    )

    # Preseason friendly offers (fog-of-war safe: omit unscouted opponentAvgOVR unless --spoilers)
    preseason = _safe_dict(career, "preseason")
    friendly_offers = []
    for offer in preseason.get("offers") or []:
        opp = teams_by_id.get(offer.get("opponentId"), {})
        avg_ovr = None
        if include_spoilers:
            opp_players = players_map.get(offer.get("opponentId"), [])
            if opp_players:
                avg_ovr = round(sum(p.get("rating", 0) for p in opp_players) / len(opp_players), 1)
        friendly_offers.append({
            "date": offer.get("date"),
            "home": bool(offer.get("home")),
            "opponent": opp.get("name") or offer.get("opponentId"),
            "opponentAvgOVR": avg_ovr,
            "opponentRep": opp.get("reputation"),
        })

    # Build global player index once (reused for sell-ons, shortlist & agent talks)
    global_players: dict[str, tuple[dict[str, Any], str]] = {}
    for tid, plist in players_map.items():
        if not isinstance(plist, list):
            continue
        cname = teams_by_id.get(tid, {}).get("name", tid)
        for p in plist:
            if isinstance(p, dict) and p.get("id"):
                global_players[p["id"]] = (p, cname)
    for p in career.get("freeAgents") or []:
        if isinstance(p, dict) and p.get("id") and p["id"] not in global_players:
            global_players[p["id"]] = (p, "Free Agent")

    # Domain section builders
    league_standings, recent_results, upcoming, next_match_preview = build_standings_and_fixtures(
        career, user_team_id, team.get("leagueId"), teams_by_id, players_map
    )
    season_diagnostics, perf_actions = analyze_season_performance(
        career, user_team_id, team.get("leagueId"), teams_by_id, players_map
    )
    next_opponent_id = upcoming[0].get("opponentId") if upcoming else None
    tactics_digest, tac_actions = analyze_tactics(
        career,
        team,
        squad_raw,
        teams_by_id=teams_by_id,
        players_map=players_map,
        next_opponent_id=next_opponent_id,
        next_match_preview=next_match_preview,
    )
    growth_digest, dev_actions = analyze_growth(
        career, squad_raw, team=team, next_match_preview=next_match_preview
    )
    finances_digest, econ_actions = analyze_economy(
        career,
        team,
        total_wages_yearly,
        inbox_cutoff,
        teams_by_id=teams_by_id,
        global_players=global_players,
    )
    club_climate_digest, climate_actions = analyze_club_climate(
        career, team, user_team_id, season_year
    )
    market_digest, mkt_actions = analyze_market(squad, tactics_digest["lineup"])
    loans_digest, loan_actions = analyze_loans(
        career,
        user_team_id,
        squad_raw,
        players_map,
        teams_by_id,
        market_digest["xiAvgRating"],
        calendar_date,
        season_year,
    )

    # Free agents, fog-of-war-safe shortlist resolution, idle scouts & agent talks
    scouting = _safe_dict(career, "scouting")
    known_ids = set(_safe_dict(scouting, "known").keys())
    fa_candidates = []
    for player in career.get("freeAgents") or []:
        is_known = player.get("id") in known_ids
        if not include_spoilers and not is_known:
            continue
        fa_candidates.append({
            **player_stats_row(player, include_spoilers=include_spoilers),
            "scouted": is_known,
        })
    fa_candidates.sort(key=lambda x: (-(x.get("rating") or 0), x.get("wageWeekly") or 0))
    fa_candidates = fa_candidates[:max_free_agents]

    raw_agent_talks = _safe_dict(career, "agentTalks")
    agent_by_pid: dict[str, dict[str, Any]] = {}
    agent_talks_summary: list[dict[str, Any]] = []
    for talk in raw_agent_talks.values():
        if not isinstance(talk, dict):
            continue
        pid = talk.get("playerId")
        if not pid:
            continue
        pl_entry = global_players.get(pid)
        pl_name = pl_entry[0].get("name") if pl_entry else pid
        item = {
            "playerId": pid,
            "playerName": pl_name,
            "matter": talk.get("matter"),
            "locked": bool(talk.get("locked")),
            "day": talk.get("day"),
            "quotes": talk.get("quotes"),
        }
        agent_by_pid[pid] = item
        agent_talks_summary.append(item)
    agent_talks_summary.sort(key=lambda x: (x.get("day") or "", x.get("playerId") or ""), reverse=True)

    target_ids: list[str] = []
    seen_targets: set[str] = set()
    for pid in career.get("shortlist") or []:
        if isinstance(pid, str) and pid not in seen_targets:
            seen_targets.add(pid)
            target_ids.append(pid)
    for wl in career.get("watchLists") or []:
        if isinstance(wl, dict):
            for pid in wl.get("ids") or []:
                if isinstance(pid, str) and pid not in seen_targets:
                    seen_targets.add(pid)
                    target_ids.append(pid)

    shortlist_resolved: list[dict[str, Any]] = []
    for pid in target_ids:
        entry = global_players.get(pid)
        if not entry:
            continue
        p, club_name = entry
        is_known = pid in known_ids
        role = role_code(p)
        if is_known or include_spoilers:
            pot_val = p.get("potential") if include_spoilers else p.get("potentialBand")
            c_end = p.get("contractEnd")
            shortlist_resolved.append({
                "id": pid,
                "name": p.get("name"),
                "club": club_name,
                "age": p.get("age"),
                "role": role,
                "roleGroup": role_group(role),
                "rating": p.get("rating"),
                "potential": pot_val,
                "wageYearly": round((p.get("wage") or 0) * 52),
                "value": p.get("value") or 0,
                "contractEnd": c_end,
                "isExpiring": is_expiring_contract(c_end, calendar_date, season_year),
                "scouted": is_known,
                "agentTalk": agent_by_pid.get(pid),
            })
        else:
            shortlist_resolved.append({
                "id": pid,
                "name": p.get("name"),
                "club": club_name,
                "age": p.get("age"),
                "role": role,
                "roleGroup": role_group(role),
                "rating": None,
                "potential": None,
                "wageYearly": None,
                "value": None,
                "contractEnd": None,
                "isExpiring": False,
                "scouted": False,
                "agentTalk": agent_by_pid.get(pid),
            })
    shortlist_resolved.sort(
        key=lambda x: (not x["scouted"], -(x.get("rating") or 0), x.get("name") or "")
    )

    assignments = scouting.get("assignments") or []
    active_assignments_count = sum(
        1
        for a in assignments
        if isinstance(a, dict)
        and not a.get("done")
        and (not calendar_date or (a.get("endsOn") or "") > calendar_date)
    )
    completed_assignments_count = len(assignments) - active_assignments_count
    if len(assignments) > 0 and active_assignments_count == 0:
        msg = f"Scouting Idle: all {len(assignments)} assignment(s) finished — send scouts out"
        market_digest["marketNeeds"].append(msg)
        mkt_actions.append({
            "id": "mkt:scouting-idle",
            "tag": "Market",
            "severity": "info",
            "title": msg,
            "desc": "Open Scouting -> Assignments to dispatch scouts to target leagues or regions.",
        })

    market_scanner_digest, scanner_actions = scan_markets(
        career=career,
        user_team_id=user_team_id,
        team=team,
        teams_by_id=teams_by_id,
        league_map=league_map,
        players_map=players_map,
        xi_avg=market_digest["xiAvgRating"],
        needed_slots=market_digest["neededSlots"],
        agent_by_pid=agent_by_pid,
        calendar_date=calendar_date,
        season_year=season_year,
        include_spoilers=include_spoilers,
        per_market_limit=market_limit,
    )

    # Release clause poaching risk for own non-loan players
    clause_actions: list[dict[str, str]] = []
    for p in squad:
        fee = p.get("releaseClauseFee")
        val = p.get("value") or 0
        if not p["isLoan"] and isinstance(fee, (int, float)) and fee > 0 and val > 0 and fee <= val * 1.25:
            msg = f"Release Clause Risk: {p['name']} clause {round(fee):,} € is close to market value ({round(val):,} €)"
            clause_actions.append({
                "id": f"contract:release-clause:{slugify(p['name'])}",
                "tag": "Contract",
                "severity": "warn",
                "title": msg,
                "desc": "Renegotiate contract to raise or remove the release clause before clubs trigger it.",
            })

    # Active promises from career.contacts.promises
    active_promises = [
        {
            "kind": pr.get("kind"),
            "given": pr.get("given"),
            "to": pr.get("to"),
            "fixtureId": pr.get("fixtureId"),
        }
        for pr in (_safe_dict(career, "contacts").get("promises") or [])
        if isinstance(pr, dict) and not pr.get("settled") and pr.get("state") == "RUNS"
    ]
    active_promises.sort(key=lambda x: (x.get("given") or "", x.get("kind") or ""), reverse=True)

    raw_negotiations = career.get("negotiations")
    if isinstance(raw_negotiations, list):
        negotiations_list = raw_negotiations
    elif isinstance(raw_negotiations, dict):
        negotiations_list = list(raw_negotiations.values())
    else:
        negotiations_list = []

    # Manager contract, abilities, crew seats, courses & personal
    manager = _safe_dict(career, "manager")
    skills = _safe_dict(manager, "skills")
    earned_pts = sum(e.get("points", 0) for e in (skills.get("earned") or []))
    taken_nodes = skills.get("nodes") or []
    remaining_skill_slots = max(0, MAX_MANAGER_SKILLS - len(taken_nodes))
    free_points = min(max(0, earned_pts - len(taken_nodes)), remaining_skill_slots)

    crew_raw = _safe_dict(manager, "crew")
    crew_seats = _safe_dict(crew_raw, "seats")
    crew_earned = sum(
        (e.get("points") or 0) for e in (crew_raw.get("earned") or []) if isinstance(e, dict)
    )
    crew_used = sum(int(v) for v in crew_seats.values() if isinstance(v, (int, float)))
    free_crew_points = max(0, crew_earned - crew_used)

    courses_raw = _safe_dict(manager, "courses")
    courses_done = courses_raw.get("done") or []
    courses_running = courses_raw.get("running") or []
    licence_level = _safe_dict(manager, "licence").get("level")

    academy_deep_raw = _safe_dict(academy, "deep")
    academy_partners = academy.get("partners") or []
    academy_deep = (
        {
            "prestige": academy_deep_raw.get("prestige"),
            "school": academy_deep_raw.get("school"),
            "specialistsCount": len(academy_deep_raw.get("specialists") or []),
            "activeArcsCount": len(academy_deep_raw.get("activeArcs") or []),
            "satellitePartnersCount": len(academy_partners),
        }
        if (academy_deep_raw or academy_partners)
        else None
    )

    # Recent high-priority / unread inbox alerts (calendar-agnostic 90-day window)
    inbox_alerts = [
        {
            "date": msg.get("date"),
            "category": msg.get("category"),
            "kind": msg.get("kind"),
            "priority": msg.get("priority"),
            "read": bool(msg.get("read")),
            "params": msg.get("params"),
            "lines": msg.get("lines"),
        }
        for msg in career.get("inboxMessages", [])
        if (msg.get("priority") == "HIGH" or not msg.get("read"))
        and (not inbox_cutoff or (msg.get("date") or "") >= inbox_cutoff)
    ]
    inbox_alerts.sort(key=lambda x: x.get("date") or "", reverse=True)

    renewal_priorities = [
        _player_brief(p, contractEnd=p["contractEnd"])
        for p in sorted(expiring, key=lambda p: (-(p.get("potential") or 0), -(p.get("rating") or 0)))
    ]

    # Stable, content-addressed action checklist items (single source of truth for HTML & agents)
    action_items: list[dict[str, str]] = []
    if free_points > 0:
        action_items.append({
            "id": "mgr:free-skill-points",
            "tag": "Manager",
            "severity": "gold",
            "title": f"Spend {free_points} unspent manager ability point(s)",
            "desc": "Open Manager -> Skills and allocate your free points.",
        })
    if free_crew_points > 0:
        action_items.append({
            "id": "mgr:free-crew-points",
            "tag": "Manager",
            "severity": "gold",
            "title": f"Allocate {free_crew_points} unspent backroom crew seat(s)",
            "desc": "Open Manager -> Crew and assign earned backroom specialist seats.",
        })
    if courses_raw and len(courses_running) == 0 and (licence_level != "PRO" or len(courses_done) < 5):
        action_items.append({
            "id": "mgr:idle-course",
            "tag": "Manager",
            "severity": "info",
            "title": f"Manager Study Slot Free: no course running (licence {licence_level or 'none'}, {len(courses_done)} completed)",
            "desc": "Start a coaching licence or specialist course in Manager -> Courses.",
        })
    action_items.extend(tac_actions)
    action_items.extend(perf_actions)
    action_items.extend(dev_actions)
    action_items.extend(loan_actions)
    action_items.extend(econ_actions)
    action_items.extend(climate_actions)
    action_items.extend(clause_actions)
    for player in renewal_priorities[:4]:
        action_items.append({
            "id": f"contract:{slugify(player['name'])}:{player['contractEnd'] or ''}",
            "tag": "Contract",
            "severity": "info",
            "title": f"Contract decision: {player['name']} ({player['role']}, {player['rating']}/{player['potential']})",
            "desc": f"Expires {player['contractEnd']} · {player['wageYearly']:,} €/yr",
        })
    action_items.extend(mkt_actions[:5])
    action_items.extend(scanner_actions)

    league_display = league.get("name") or league.get("shortName") or team.get("leagueId")
    league_total_rounds = league.get("totalRounds") or career.get("totalRounds")

    return {
        "meta": {
            "savePath": active_spec.path.name if redact else str(active_spec.path),
            "sourceKind": active_spec.source_kind,
            "savedAt": root.get("savedAt"),
            "gameVersion": root.get("game"),
            "schema": root.get("schema"),
            "attributeMasking": career.get("attributeMasking"),
            "spoilersIncluded": include_spoilers,
        },
        "club": {
            "id": user_team_id,
            "name": team.get("name"),
            "country": team.get("country"),
            "leagueId": team.get("leagueId"),
            "leagueName": league_display,
            "leagueTeams": len(league.get("teams") or []),
            "leagueTotalRounds": league_total_rounds,
            "leagueBroadcastPool": league.get("broadcastPool"),
            "leagueTitleSponsor": league.get("titleSponsor"),
            "calendarDate": calendar_date,
            "seasonYear": season_year,
            "currentRound": career.get("currentRound"),
            "totalRounds": league_total_rounds,
            "boardTarget": team.get("boardTarget"),
            "boardExpectedRank": team.get("boardExpectedRank"),
            "reputation": team.get("reputation"),
            "fanMood": team.get("fanMood"),
            "payLevel": team.get("payLevel"),
        },
        "manager": {
            "name": "Manager" if redact else manager.get("name"),
            "reputation": manager.get("reputation"),
            "boardConfidence": manager.get("boardConfidence"),
            "record": {
                "managed": manager.get("matchesManaged"),
                "W": manager.get("wins"),
                "D": manager.get("draws"),
                "L": manager.get("losses"),
            },
            "trophies": manager.get("trophies"),
            "contract": manager.get("contract"),
            "renewalSeason": manager.get("renewalSeason"),
            "skills": {
                "earnedPoints": earned_pts,
                "takenNodes": taken_nodes,
                "freePoints": free_points,
                "earnedLog": skills.get("earned"),
            },
            "crew": {
                "earnedPoints": crew_earned,
                "allocatedSeats": crew_used,
                "freeCrewPoints": free_crew_points,
                "seats": crew_seats,
            },
            "courses": {
                "licenceLevel": licence_level,
                "doneCount": len(courses_done),
                "running": courses_running,
            },
            "personal": {
                "sponsorDeal": _safe_dict(manager, "personalSponsor").get("deal"),
                "sideJobOffersCount": len(_safe_dict(manager, "sideJobs").get("offers") or []),
                "jobOffersCount": len(manager.get("jobOffers") or []),
            },
            "activePromises": active_promises,
        },
        "actionItems": action_items,
        "seasonReview": career.get("seasonReview"),
        "finances": finances_digest,
        "clubClimate": club_climate_digest,
        "tactics": tactics_digest,
        "training": team.get("training"),
        "growthAndDev": growth_digest,
        "loans": loans_digest,
        "preseason": {
            "season": preseason.get("season"),
            "camp": preseason.get("camp"),
            "friendlyOffers": friendly_offers,
        },
        "leagueStandings": league_standings,
        "seasonDiagnostics": season_diagnostics,
        "recentResults": recent_results,
        "upcomingFixtures": upcoming,
        "nextMatchPreview": next_match_preview,
        "squadSummary": {
            "count": len(squad),
            "avgAge": round(sum(p.get("age") or 0 for p in squad) / len(squad), 1) if squad else 0,
            "totalWagesYearly": total_wages_yearly,
            "totalValue": sum(p.get("value") or 0 for p in squad),
            "expiringCount": len(expiring),
            "expiringNextSummerCount": len(expiring),
            "unhappyCount": len(unhappy),
            "injuredCount": sum(1 for p in squad if p.get("injuredWeeks", 0) > 0),
        },
        "squad": squad,
        "expiringContracts": expiring,
        "renewalPriorities": renewal_priorities,
        "unhappyOrListed": [
            p for p in squad if p in unhappy or p["isTransferListed"] or p["isLoanListed"]
        ],
        "marketAudit": market_digest,
        "youth": {
            "intakeMeta": {k: intake.get(k) for k in ("day", "until", "pick") if k in intake},
            "intakeBoys": intake_boys,
            "academyBoys": academy_boys,
            "academyDirector": academy.get("director"),
            "academyDeep": academy_deep,
            "reserveSquadCount": len(reserve_squad),
            "topReserveProspects": reserve_squad[:15],
            "academySquadCount": len(academy_squad),
            "topAcademyProspects": academy_squad[:10],
        },
        "scouting": {
            "knownCount": len(known_ids),
            "assignments": assignments,
            "activeAssignmentsCount": active_assignments_count,
            "completedAssignmentsCount": completed_assignments_count,
            "watchLists": career.get("watchLists") or [],
            "shortlist": career.get("shortlist") or [],
            "shortlistResolved": shortlist_resolved,
            "agentTalks": agent_talks_summary,
            "incomingOffers": career.get("incomingOffers") or [],
            "negotiations": negotiations_list,
        },
        "marketScanner": market_scanner_digest,
        "freeAgentHighlights": fa_candidates,
        "recentInboxAlerts": inbox_alerts[:30],
    }


MARKET_CHANNEL_LABELS: dict[str, str] = {
    "shortlist": "Shortlist & Watchlists",
    "scouted": "Scouted / Known Pool",
    "transfer_listed": "Transfer Listed & Distressed",
    "free_agent": "Free Agents",
    "bosman": "Expiring / Bosman",
    "loan": "Loan Market & Youth Loan Leads",
    "release_clause": "Affordable Release Clauses",
    "open_market": "Open-Market Standouts (Scout Observation)",
}


def format_market_scan_report(
    digest: dict[str, Any],
    role_filter: str | None = None,
    max_age: int | None = None,
    per_section: int = 8,
) -> str:
    """Format a Markdown Market Scanner report covering scouted lists and open markets."""
    club = digest["club"]
    scanner = digest.get("marketScanner") or {}
    counts = scanner.get("counts") or {}
    ctx = scanner.get("clubContext") or {}
    needed = scanner.get("neededSlots") or []
    candidates = list(scanner.get("candidates") or [])

    role_filter_up = role_filter.strip().upper() if role_filter else None
    if role_filter_up:
        accepted = (
            _accepted_roles_for_slot(role_filter_up)
            if role_filter_up not in {"GK", "DEF", "MID", "ATT"}
            else None
        )
        filtered = []
        for c in candidates:
            if accepted is None:
                if (c.get("roleGroup") or "").upper() == role_filter_up:
                    filtered.append(c)
            else:
                p_roles = {str(c.get("role") or "").upper()} | {
                    str(r).upper() for r in (c.get("altRoles") or [])
                }
                if p_roles & accepted or role_filter_up in p_roles:
                    filtered.append(c)
        candidates = filtered

    if max_age is not None:
        candidates = [
            c for c in candidates if isinstance(c.get("age"), (int, float)) and c["age"] <= max_age
        ]

    spoilers = bool((digest.get("meta") or {}).get("spoilersIncluded"))
    lines = [
        f"# {club.get('name', 'Club')} — Market Scanner Report",
        f"- **Date:** {club.get('calendarDate')} · **League:** {club.get('leagueName')} · **Club Rep:** {ctx.get('reputation') or 'n/a'} · **XI Avg OVR:** {ctx.get('xiAvgRating')}",
        f"- **Scanned Universe:** {counts.get('scannedTotal', 0):,} players ({counts.get('scouted', 0):,} scouted, {counts.get('transferListed', 0):,} transfer-listed, {counts.get('freeAgents', 0):,} free agents, {counts.get('bosman', 0):,} expiring, {counts.get('loanMarket', 0):,} loan leads, {counts.get('releaseClause', 0):,} affordable clauses, {counts.get('openMarket', 0):,} open-market standouts)",
        f"- **Squad Needs:** {', '.join(needed) if needed else 'None flagged'} · **Fog-of-War:** {'Spoilers ON' if spoilers else 'Safe (unscouted OVR/POT masked)'}",
    ]
    if role_filter_up or max_age is not None:
        f_parts = []
        if role_filter_up:
            f_parts.append(f"role={role_filter_up}")
        if max_age is not None:
            f_parts.append(f"maxAge<={max_age}")
        lines.append(f"- **Active Filters:** {', '.join(f_parts)} ({len(candidates)} matching candidates)")

    def _fmt_row(c: dict[str, Any]) -> str:
        need_tag = " **[NEEDS FIT]**" if c.get("fitsNeed") else ""
        club_txt = c.get("club") or "Free Agent"
        if c.get("league"):
            club_txt = f"{club_txt} ({c['league']})"
        if c.get("scouted") or spoilers:
            pot_txt = f"/{c['potential']}" if c.get("potential") is not None else ""
            val_txt = f" · val {c['value']:,} €" if isinstance(c.get("value"), (int, float)) and c["value"] > 0 else ""
            stat_txt = f"OVR {c.get('rating')}{pot_txt}{val_txt}"
        else:
            pub_bits = []
            if c.get("reputation") is not None:
                pub_bits.append(f"Rep {c['reputation']}")
            if c.get("avgRating") is not None:
                pub_bits.append(f"Avg {c['avgRating']} ({c.get('mins', 0)}m)")
            elif c.get("mins"):
                pub_bits.append(f"{c['mins']}m")
            if c.get("caps"):
                pub_bits.append(f"{c['caps']} caps")
            stat_txt = f"Unscouted ({', '.join(pub_bits) or 'public profile'})"
        extra_bits = []
        if c.get("contractEnd"):
            extra_bits.append(f"ends {c['contractEnd']}")
        if c.get("releaseClauseFee"):
            extra_bits.append(f"clause {c['releaseClauseFee']:,} €")
        extra_txt = f" · {' · '.join(extra_bits)}" if extra_bits else ""
        return (
            f"- **{c['name']}** ({c['role']}, {c.get('age') or '?'}yo) @ {club_txt}{need_tag} — "
            f"{stat_txt}{extra_txt} → _{c.get('actionHint')}_"
        )

    for ch in MARKET_CHANNELS:
        ch_rows = [c for c in candidates if ch in (c.get("markets") or [])]
        if not ch_rows:
            continue
        label = MARKET_CHANNEL_LABELS.get(ch, ch)
        lines.append(f"\n## {label} ({len(ch_rows)} surfaced)")
        for c in ch_rows[:per_section]:
            lines.append(_fmt_row(c))

    if len(candidates) == 0:
        lines.append("\n_No market candidates match the active filters._")

    return "\n".join(lines) + "\n"


def format_markdown_summary(digest: dict[str, Any]) -> str:
    """Format a concise terminal/Markdown summary directly from a digest (no LLM required)."""
    club = digest["club"]
    fin = digest["finances"]
    tac = digest["tactics"]
    mgr = digest["manager"]
    stand = digest["leagueStandings"].get("userRow")
    total_rounds = club.get("leagueTotalRounds") or club.get("totalRounds") or "?"

    lines = [
        f"# {club.get('name', 'Club')} — WLF Manager Pulse",
        f"- **Date:** {club.get('calendarDate')} (Round {club.get('currentRound')}/{total_rounds}) · **League:** {club.get('leagueName')}",
        f"- **Source:** `{digest['meta']['sourceKind']}` (savedAt `{digest['meta']['savedAt']}`)",
    ]
    if stand:
        lines.append(
            f"- **Standing:** #{stand['rank']} ({stand['PTS']} pts · {stand['W']}W-{stand['D']}D-{stand['L']}L · GD {stand['GD']:+d}) · **Target:** {club.get('boardTarget') or club.get('boardExpectedRank')}"
        )
    else:
        lines.append(
            f"- **Board Target:** {club.get('boardTarget') or club.get('boardExpectedRank')} (pre-season / no league games played)"
        )
    lines.append(
        f"- **Finances:** Cash {fin['cash']:,} € · Wages {fin['wageBillYearly']:,} €/yr ({fin.get('wageToRevenuePct') or '?'}% of est. rev) · XI Avg OVR {digest['marketAudit']['xiAvgRating']}"
    )
    free_pts = (mgr.get("skills") or {}).get("freePoints", 0)
    if free_pts:
        lines.append(f"- **Manager Ability Points:** {free_pts} unspent point(s)!")

    def add_flag_section(title: str, items: list[str]) -> None:
        lines.append(f"\n## {title}")
        if not items:
            lines.append("- None flagged.")
        else:
            for item in items:
                lines.append(f"- {item}")

    add_flag_section("Tactical Flags", tac.get("tacticalFlags") or [])
    sdiag = digest.get("seasonDiagnostics")
    if isinstance(sdiag, dict) and sdiag.get("played"):
        ss = sdiag.get("shotStopping") or {}
        st = sdiag.get("streaks") or {}
        ha = sdiag.get("homeAway") or {}
        h_rec, a_rec = ha.get("home") or {}, ha.get("away") or {}
        lines.append("\n## Season Performance Diagnostics")
        xg_txt = (
            f"xGD #{sdiag['xgdRank']}/{sdiag['leagueSize']} ({sdiag['xGD']:+.1f}) · GA-xGA {sdiag['gaDiff']:+.1f}"
            if sdiag.get("xgdRank") is not None
            else f"GF {sdiag['gf']} / GA {sdiag['ga']}"
        )
        sr_txt = (
            f" · Save% {ss['saveRatePct']}% vs {ss['leagueAvgSaveRatePct']}% avg (#{ss['saveRateRank']}/{ss['saveRateLeagueSize']})"
            if ss.get("saveRatePct") is not None
            else ""
        )
        lines.append(f"- **Underlying:** Actual #{sdiag['actualRank']}/{sdiag['leagueSize']} vs {xg_txt}{sr_txt}")
        lines.append(
            f"- **Splits & Streaks:** Home {h_rec.get('W', 0)}W-{h_rec.get('D', 0)}D-{h_rec.get('L', 0)}L ({h_rec.get('ppg', 0)} PPG) · "
            f"Away {a_rec.get('W', 0)}W-{a_rec.get('D', 0)}D-{a_rec.get('L', 0)}L ({a_rec.get('ppg', 0)} PPG) · "
            f"Max Win {st.get('longestWin', 0)} / Winless {st.get('longestWinless', 0)} · Blown Leads {st.get('blownLeads', 0)}"
        )
        for fl in sdiag.get("flags") or []:
            lines.append(f"- {fl}")
    add_flag_section("Growth & Development Flags", digest["growthAndDev"].get("flags") or [])
    add_flag_section("Economy Flags", fin.get("economyFlags") or [])
    add_flag_section("Market & Squad Needs", digest["marketAudit"].get("marketNeeds") or [])

    renewals = digest.get("renewalPriorities") or []
    lines.append(f"\n## Expiring Contracts ({len(renewals)})")
    for p in renewals[:8]:
        lines.append(
            f"- **{p['name']}** ({p['role']}, {p['age']}yo) — OVR {p['rating']}/POT {p['potential']} · {p['wageYearly']:,} €/yr · ends {p['contractEnd']}"
        )
    if not renewals:
        lines.append("- None expiring within 12 months.")

    sells = digest["marketAudit"].get("sellCandidates") or []
    lines.append(f"\n## Sell / Offload Candidates ({len(sells)})")
    for p in sells[:8]:
        lines.append(
            f"- **{p['name']}** ({p['role']}, {p['age']}yo, {p['rating']}/{p['potential']}) — {p['wageYearly']:,} €/yr · {p['reason']}"
        )
    if not sells:
        lines.append("- None flagged.")

    scanner = digest.get("marketScanner") or {}
    sc_counts = scanner.get("counts") or {}
    sc_cands = scanner.get("candidates") or []
    if sc_cands:
        lines.append(
            f"\n## Market Scanner ({sc_counts.get('candidatesTotal', len(sc_cands))} surfaced: "
            f"{sc_counts.get('scoutedCandidatesCount', 0)} scouted, "
            f"{sc_counts.get('needsScoutingCount', 0)} for scout observation)"
        )
        for c in sc_cands[:6]:
            need_txt = " [NEED]" if c.get("fitsNeed") else ""
            stat = f"OVR {c['rating']}" if c.get("rating") is not None else f"Rep {c.get('reputation') or '?'}"
            lines.append(
                f"- **{c['name']}** ({c['role']}, {c.get('age') or '?'}yo) @ {c.get('club')}{need_txt} — {stat} · {', '.join(c.get('markets') or [])} → {c.get('actionHint')}"
            )

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    _configure_stdio_utf8()
    parser = argparse.ArgumentParser(
        description="Read-only World League Football (.wlf) career save analyzer & dashboard generator."
    )
    parser.add_argument("--save", help="Path to career.wlf or IndexedDB blob (auto-detected if omitted).")
    parser.add_argument("--out", help="Write JSON digest to file (default: stdout unless --html, --summary, or --scan-market is used).")
    parser.add_argument(
        "--html",
        nargs="?",
        const=_AUTO_HTML,
        help="Generate standalone HTML dashboard (optional path; defaults to local/reports/<club>-<season>-dashboard.html).",
    )
    parser.add_argument("--open", action="store_true", help="Open the generated HTML dashboard in your browser (implies --html).")
    parser.add_argument("--summary", action="store_true", help="Print a concise Markdown summary to stdout.")
    parser.add_argument("--scan-market", action="store_true", help="Print a full Markdown Market Scanner report (scouting lists + open markets) to stdout.")
    parser.add_argument("--market-role", help="Filter --scan-market output by role or role group (e.g. RB, CM, DEF, MID, ATT, GK).")
    parser.add_argument("--market-max-age", type=int, help="Filter --scan-market output by maximum player age.")
    parser.add_argument("--market-limit", type=int, default=20, help="Max top candidates retained per market channel in digest (default: 20).")
    parser.add_argument("--spoilers", action="store_true", help="Include unscouted free agents, opponent OVR, and hidden intake potential.")
    parser.add_argument("--redact", action="store_true", help="Mask local file paths and manager name in digest and console output.")
    parser.add_argument("--max-free-agents", type=int, default=25, help="Max free agents to include (default: 25).")
    args = parser.parse_args(argv)

    if args.open and args.html is None:
        args.html = _AUTO_HTML

    candidates = find_save_candidates(args.save)
    digest = extract_digest(
        candidates,
        include_spoilers=args.spoilers,
        max_free_agents=args.max_free_agents,
        redact=args.redact,
        market_limit=args.market_limit,
    )

    if args.out:
        out_path = Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(digest, ensure_ascii=False, indent=2)
        out_path.write_text(payload, encoding="utf-8")
        print(
            f"Wrote digest ({len(payload):,} bytes) to {out_path} from {digest['meta']['savePath']} (savedAt={digest['meta']['savedAt']})",
            file=sys.stderr if (args.summary or args.scan_market) else sys.stdout,
        )

    if args.html is not None:
        script_dir = Path(__file__).resolve().parent
        if str(script_dir) not in sys.path:
            sys.path.insert(0, str(script_dir))
        from render_dashboard import render_html

        if args.html is _AUTO_HTML:
            club_slug = slugify(digest["club"].get("name") or "club")
            season = digest["club"].get("seasonYear") or "season"
            html_path = Path("local/reports") / f"{club_slug}-{season}-dashboard.html"
        else:
            html_path = Path(args.html).expanduser()
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_text = render_html(digest)
        html_path.write_text(html_text, encoding="utf-8")
        print(
            f"Wrote HTML dashboard ({len(html_text):,} bytes) to {html_path}",
            file=sys.stderr if (args.summary or args.scan_market) else sys.stdout,
        )
        if args.open:
            webbrowser.open(html_path.resolve().as_uri())

    if args.summary:
        print(format_markdown_summary(digest))
    if args.scan_market:
        print(
            format_market_scan_report(
                digest,
                role_filter=args.market_role,
                max_age=args.market_max_age,
            )
        )
    if not args.summary and not args.scan_market and not args.out and args.html is None:
        print(json.dumps(digest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
