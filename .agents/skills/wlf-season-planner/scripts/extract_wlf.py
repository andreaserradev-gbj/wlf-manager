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


def find_newest_indexeddb_blob(wlf_root: Path) -> Path | None:
    """Locate the newest large wlfRawDeflateUtf8 career blob inside Electron IndexedDB."""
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
                head = fh.read(64)
            if b"wlfRawDeflateUtf8" in head:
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
    roots = candidate_wlf_roots(platform_name=platform_name)
    for root in roots:
        cloud = root / "cloud/career.wlf"
        if cloud.is_file():
            try:
                found.append((cloud.stat().st_mtime, SaveSpec(path=cloud, source_kind="cloud")))
            except OSError:
                pass
        blob = find_newest_indexeddb_blob(root)
        if blob is not None:
            try:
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


def _decode_single_save(spec: SaveSpec) -> tuple[dict[str, Any], SaveSpec]:
    """Decode one save file (gzip .wlf, live IndexedDB raw-deflate blob, or plain JSON)."""
    path = spec.path
    if spec.source_kind == "cloud" and path.suffix == ".wlf":
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh), spec

    buf = path.read_bytes()
    marker = b"\x22\x04data\x42"
    idx = buf.find(marker)
    if idx == -1:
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

    pos = idx + len(marker)
    shift = 0
    length = 0
    while True:
        byte = buf[pos]
        pos += 1
        length |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            break
        shift += 7
    raw = zlib.decompress(buf[pos : pos + length], -15)
    payload = json.loads(raw)
    if isinstance(payload, dict) and "career" in payload and "format" in payload:
        return payload, SaveSpec(path=path, source_kind="gzip-json", explicit=spec.explicit)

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
        SaveSpec(path=path, source_kind="indexeddb-live", explicit=spec.explicit),
    )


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
        "wageYearly": round((player.get("wage") or 0) * 52),
        "wageWeekly": player.get("wage") or 0,
        "value": player.get("value") or 0,
        "contractEnd": player.get("contractEnd"),
        "contractYears": player.get("contractYears"),
        "morale": round(player.get("morale") or 0),
        "energy": round(player.get("energy")) if player.get("energy") is not None else None,
        "injuredWeeks": player.get("injuredWeeks") or 0,
        "unsettled": bool(player.get("unsettled")),
        "unsettledReason": player.get("unsettledReason"),
        "transferRequest": bool(player.get("transferRequest")),
        "isTransferListed": bool(player.get("isTransferListed")),
        "isLoanListed": bool(player.get("isLoanListed")),
        "isLoan": bool(player.get("isLoan")),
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


def build_standings_and_fixtures(
    career: dict[str, Any],
    user_team_id: str,
    user_league_id: str | None,
    teams_by_id: dict[str, dict[str, Any]],
    players_map: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    calendar_date = career.get("calendarDate", "")
    all_player_names = {
        p["id"]: p.get("name", p["id"])
        for plist in players_map.values()
        for p in plist
        if isinstance(p, dict) and "id" in p
    }
    standings_acc: dict[str, dict[str, Any]] = {}
    recent_results: list[dict[str, Any]] = []
    upcoming: list[dict[str, Any]] = []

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
                gf, ga = (home_score, away_score) if is_home else (away_score, home_score)
                xg_for, xg_ag = (home_xg, away_xg) if is_home else (away_xg, home_xg)
                result = "W" if gf > ga else ("D" if gf == ga else "L")
                recent_results.append({
                    "date": fx.get("date"),
                    "matchday": fx.get("matchday"),
                    "leagueId": fx.get("leagueId"),
                    "home": is_home,
                    "opponent": teams_by_id.get(opp_id, {}).get("name", opp_id),
                    "score": f"{gf}-{ga}",
                    "result": result,
                    "xG": f"{xg_for}-{xg_ag}" if xg_for is not None and xg_ag is not None else None,
                    "attendance": fx.get("attendance"),
                    "gate": fx.get("gate"),
                    "manOfMatch": all_player_names.get(fx.get("manOfMatch"), fx.get("manOfMatch")),
                })
            elif (fx.get("date") or "") >= calendar_date:
                upcoming.append({
                    "date": fx.get("date"),
                    "matchday": fx.get("matchday"),
                    "round": fx.get("round"),
                    "home": is_home,
                    "opponent": teams_by_id.get(opp_id, {}).get("name", opp_id),
                    "leagueId": fx.get("leagueId"),
                })

    upcoming.sort(key=lambda x: x.get("date") or "")
    recent_results.sort(key=lambda x: x.get("date") or "", reverse=True)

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
    return league_standings, recent_results[:10], upcoming[:6]


def analyze_tactics(
    career: dict[str, Any], team: dict[str, Any], squad_raw: list[dict[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    tactics = _safe_dict(career, "tactics")
    pid_to_player = {p["id"]: p for p in squad_raw}
    pid_to_name = {p["id"]: p["name"] for p in squad_raw}
    slots = tactics.get("slots") or []
    slot_roles = tactics.get("slotRoles") or []

    lineup_summary: list[dict[str, Any]] = []
    tactical_flags: list[str] = []
    structured_actions: list[dict[str, str]] = []

    for i, pid in enumerate(tactics.get("lineup") or []):
        slot_obj = slots[i] if i < len(slots) and isinstance(slots[i], dict) else {}
        slot_pos = slot_obj.get("role")
        slot_inst = slot_roles[i] if i < len(slot_roles) else None
        player = pid_to_player.get(pid)
        row_info: dict[str, Any] = {
            "slot": slot_pos,
            "slotInstruction": slot_inst,
            "slotX": slot_obj.get("x"),
            "slotY": slot_obj.get("y"),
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
            row_info.update({
                "naturalRole": player.get("role"),
                "altRoles": player.get("altRoles") or [],
                "foot": player.get("foot"),
                "weakFoot": player.get("weakFoot"),
                "rating": player.get("rating"),
                "potential": player.get("potential"),
                "energy": energy_val,
                "isNaturalFit": is_natural,
                "isFatigued": is_fatigued,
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

    tactics_digest = {
        "formation": tactics.get("formation"),
        "mentality": tactics.get("mentality"),
        "aggression": tactics.get("aggression"),
        "attackPlan": tactics.get("attackPlan"),
        "buildUp": tactics.get("buildUp"),
        "tempo": tactics.get("tempo"),
        "line": tactics.get("line"),
        "pressing": tactics.get("pressing"),
        "captain": pid_to_name.get(tactics.get("captainId"), tactics.get("captainId")),
        "familiarity": team.get("familiarity"),
        "styleFit": team.get("styleFit"),
        "lineup": lineup_summary,
        "tacticalFlags": tactical_flags,
        "bench": [pid_to_name.get(pid, pid) for pid in (tactics.get("bench") or [])],
        "plansCount": len(tactics.get("plans") or []),
    }
    return tactics_digest, structured_actions


def analyze_growth(
    career: dict[str, Any], squad_raw: list[dict[str, Any]]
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

    growth_rows.sort(key=lambda x: (-x["potGap"], -x["rating"]))
    return {
        "flags": dev_flags,
        "activeFocusCount": active_focus_count,
        "players": growth_rows,
    }, structured_actions


def analyze_economy(
    career: dict[str, Any],
    team: dict[str, Any],
    total_wages_yearly: int,
    inbox_cutoff: str,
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

    finances = {
        "cash": cash,
        "transferBudget": team.get("transferBudget"),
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
        "economyFlags": economy_flags,
    }
    return finances, structured_actions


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
    structured_actions: list[dict[str, str]] = []

    for depth in role_depth:
        if (
            isinstance(depth["best"], (int, float))
            and depth["best"] <= xi_avg - 5
            and depth["role"] in starter_roles
        ):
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
        "marketNeeds": market_needs,
        "sellCandidates": sell_candidates,
    }, structured_actions


def extract_digest(
    save_candidates: list[SaveSpec] | Path,
    include_spoilers: bool = False,
    max_free_agents: int = 25,
    redact: bool = False,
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

    # Squad & expiring contracts (calendar-agnostic 365-day window)
    squad = [player_stats_row(p, include_spoilers=True) for p in squad_raw]
    squad.sort(key=lambda x: (-(x.get("rating") or 0), -(x.get("potential") or 0)))
    total_wages_yearly = sum(p["wageYearly"] for p in squad)
    expiring = [
        p for p in squad if is_expiring_contract(p.get("contractEnd"), calendar_date, season_year)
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

    # Domain section builders
    league_standings, recent_results, upcoming = build_standings_and_fixtures(
        career, user_team_id, team.get("leagueId"), teams_by_id, players_map
    )
    tactics_digest, tac_actions = analyze_tactics(career, team, squad_raw)
    growth_digest, dev_actions = analyze_growth(career, squad_raw)
    finances_digest, econ_actions = analyze_economy(career, team, total_wages_yearly, inbox_cutoff)
    market_digest, mkt_actions = analyze_market(squad, tactics_digest["lineup"])

    # Free agents (fog-of-war safe unless --spoilers)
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

    # Manager contract & abilities
    manager = _safe_dict(career, "manager")
    skills = _safe_dict(manager, "skills")
    earned_pts = sum(e.get("points", 0) for e in (skills.get("earned") or []))
    taken_nodes = skills.get("nodes") or []
    remaining_skill_slots = max(0, MAX_MANAGER_SKILLS - len(taken_nodes))
    free_points = min(max(0, earned_pts - len(taken_nodes)), remaining_skill_slots)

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
    action_items.extend(tac_actions)
    action_items.extend(dev_actions)
    action_items.extend(econ_actions)
    for player in renewal_priorities[:4]:
        action_items.append({
            "id": f"contract:{slugify(player['name'])}:{player['contractEnd'] or ''}",
            "tag": "Contract",
            "severity": "info",
            "title": f"Contract decision: {player['name']} ({player['role']}, {player['rating']}/{player['potential']})",
            "desc": f"Expires {player['contractEnd']} · {player['wageYearly']:,} €/yr",
        })
    action_items.extend(mkt_actions[:4])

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
        },
        "actionItems": action_items,
        "seasonReview": career.get("seasonReview"),
        "finances": finances_digest,
        "tactics": tactics_digest,
        "training": team.get("training"),
        "growthAndDev": growth_digest,
        "preseason": {
            "season": preseason.get("season"),
            "camp": preseason.get("camp"),
            "friendlyOffers": friendly_offers,
        },
        "leagueStandings": league_standings,
        "recentResults": recent_results,
        "upcomingFixtures": upcoming,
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
            "reserveSquadCount": len(reserve_squad),
            "topReserveProspects": reserve_squad[:15],
            "academySquadCount": len(academy_squad),
            "topAcademyProspects": academy_squad[:10],
        },
        "scouting": {
            "knownCount": len(known_ids),
            "assignments": scouting.get("assignments") or [],
            "watchLists": career.get("watchLists") or [],
            "shortlist": career.get("shortlist") or [],
            "incomingOffers": career.get("incomingOffers") or [],
            "negotiations": career.get("negotiations") or [],
        },
        "freeAgentHighlights": fa_candidates,
        "recentInboxAlerts": inbox_alerts[:30],
    }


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

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    _configure_stdio_utf8()
    parser = argparse.ArgumentParser(
        description="Read-only World League Football (.wlf) career save analyzer & dashboard generator."
    )
    parser.add_argument("--save", help="Path to career.wlf or IndexedDB blob (auto-detected if omitted).")
    parser.add_argument("--out", help="Write JSON digest to file (default: stdout unless --html or --summary is used).")
    parser.add_argument(
        "--html",
        nargs="?",
        const=_AUTO_HTML,
        help="Generate standalone HTML dashboard (optional path; defaults to local/reports/<club>-<season>-dashboard.html).",
    )
    parser.add_argument("--open", action="store_true", help="Open the generated HTML dashboard in your browser (implies --html).")
    parser.add_argument("--summary", action="store_true", help="Print a concise Markdown summary to stdout.")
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
    )

    if args.out:
        out_path = Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(digest, ensure_ascii=False, indent=2)
        out_path.write_text(payload, encoding="utf-8")
        print(
            f"Wrote digest ({len(payload):,} bytes) to {out_path} from {digest['meta']['savePath']} (savedAt={digest['meta']['savedAt']})",
            file=sys.stderr if args.summary else sys.stdout,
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
            file=sys.stderr if args.summary else sys.stdout,
        )
        if args.open:
            webbrowser.open(html_path.resolve().as_uri())

    if args.summary:
        print(format_markdown_summary(digest))
    elif not args.out and args.html is None:
        print(json.dumps(digest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
