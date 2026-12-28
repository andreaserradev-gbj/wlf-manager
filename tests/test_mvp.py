#!/usr/bin/env python3
"""Zero-dependency unit tests for WLF Manager MVP extractor and HTML dashboard."""

from __future__ import annotations

import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / ".agents/skills/wlf-season-planner/scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import extract_wlf  # noqa: E402
import render_dashboard  # noqa: E402


def make_sample_save() -> dict:
    """Create a synthetic, anonymized WLF save structure covering key diagnostics & edge cases."""
    squad = [
        {"id": "p1", "name": "Alex Keeper", "age": 27, "role": "GK", "foot": "R", "weakFoot": 2, "rating": 72, "potential": 73, "wage": 500, "value": 400000, "contractEnd": "2028-06-30", "energy": 95, "morale": 80, "matchesPlayed": 10, "seasonMinutes": 900},
        {"id": "p2", "name": "Sam Leftback", "age": 24, "role": "LB", "foot": "L", "weakFoot": 2, "rating": 70, "potential": 74, "wage": 450, "value": 350000, "contractEnd": "2026-12-31", "energy": 90, "morale": 75, "matchesPlayed": 10, "seasonMinutes": 900},
        {"id": "p3", "name": "Chris Center", "age": 29, "role": "CB", "foot": "R", "weakFoot": 3, "rating": 74, "potential": 74, "wage": 600, "value": 500000, "contractEnd": "2028-06-30", "energy": 0, "morale": 70, "matchesPlayed": 10, "seasonMinutes": 900, "goal": {"group": "defending", "progress": 50}},
        {"id": "p4", "name": "Pat Stopper", "age": 23, "role": "CB", "foot": "R", "weakFoot": 3, "rating": 71, "potential": 78, "wage": 420, "value": 450000, "contractEnd": "2029-06-30", "energy": 92, "morale": 82, "matchesPlayed": 10, "seasonMinutes": 900},
        {"id": "p5", "name": "Jamie Right", "age": 25, "role": "CM", "foot": "R", "weakFoot": 3, "rating": 71, "potential": 74, "wage": 480, "value": 420000, "contractEnd": "2028-06-30", "energy": 88, "morale": 74, "matchesPlayed": 10, "seasonMinutes": 880},
        {"id": "p6", "name": "Jordan Mid", "age": 26, "role": "CM", "foot": "R", "weakFoot": 3, "rating": 73, "potential": 74, "wage": 550, "value": 520000, "contractEnd": "2028-06-30", "energy": 90, "morale": 78, "matchesPlayed": 10, "seasonMinutes": 900},
        {"id": "p7", "name": "Taylor Play", "age": 22, "role": "CM", "foot": "L", "weakFoot": 3, "rating": 72, "potential": 81, "wage": 400, "value": 700000, "contractEnd": "2027-06-30", "energy": 91, "morale": 84, "matchesPlayed": 10, "seasonMinutes": 850},
        {"id": "p8", "name": "Morgan WingL", "age": 21, "role": "LW", "foot": "L", "weakFoot": 2, "rating": 70, "potential": 79, "wage": 380, "value": 600000, "contractEnd": "2029-06-30", "energy": 89, "morale": 80, "matchesPlayed": 9, "seasonMinutes": 720},
        {"id": "p9", "name": "Casey WingR", "age": 24, "role": "RW", "foot": "L", "weakFoot": 3, "rating": 73, "potential": 76, "wage": 520, "value": 620000, "contractEnd": "2028-06-30", "energy": 87, "morale": 79, "matchesPlayed": 10, "seasonMinutes": 860},
        {"id": "p10", "name": "Drew Striker", "age": 25, "role": "ST", "foot": "R", "weakFoot": 4, "rating": 75, "potential": 77, "wage": 650, "value": 800000, "contractEnd": "2028-06-30", "energy": 93, "morale": 86, "matchesPlayed": 10, "seasonMinutes": 900, "goals": 8, "assists": 2},
        {"id": "p11", "name": "Robin Ten", "age": 23, "role": "CAM", "foot": "R", "weakFoot": 3, "rating": 72, "potential": 78, "wage": 500, "value": 640000, "contractEnd": "2028-06-30", "energy": 90, "morale": 81, "matchesPlayed": 10, "seasonMinutes": 870},
        {"id": "p12", "name": "Leo Wonderkid", "age": 19, "role": "ST", "foot": "R", "weakFoot": 3, "rating": 65, "potential": 82, "wage": 200, "value": 550000, "contractEnd": "2030-06-30", "energy": 98, "morale": 72, "matchesPlayed": 1, "seasonMinutes": 45, "consecutiveBenchMatches": 5},
        {"id": "p13", "name": "Old Surplus", "age": 31, "role": "CB", "foot": "R", "weakFoot": 2, "rating": 61, "potential": 61, "wage": 400, "value": 80000, "contractEnd": "2027-06-30", "energy": 95, "morale": 50, "unsettled": True},
        {"id": "p14", "name": "Backup Keeper", "age": 24, "role": "GK", "foot": "R", "weakFoot": 2, "rating": 66, "potential": 69, "wage": 250, "value": 150000, "contractEnd": "2028-06-30", "energy": 100, "morale": 75},
        {"id": "p15", "name": "Third Portiere", "age": 28, "role": "POR", "foot": "R", "weakFoot": 2, "rating": 60, "potential": 60, "wage": 220, "value": 80000, "contractEnd": "2028-06-30", "energy": 100, "morale": 70},
        {"id": "p16", "name": "Unrated Trialist", "age": 18, "role": "DM", "foot": "R", "weakFoot": 2, "rating": None, "potential": 70, "wage": 100, "value": 10000, "contractEnd": "2029-06-30", "energy": 100, "morale": 70},
    ]
    return {
        "format": "wlf-career",
        "savedAt": "2026-10-15T12:00:00Z",
        "game": "1.0.0",
        "schema": 1,
        "career": {
            "userTeamId": "t1",
            "seasonYear": 2026,
            "calendarDate": "2026-10-15",
            "currentRound": 10,
            "totalRounds": 38,
            "attributeMasking": "FULL",
            "leagues": [
                {"id": "lg1", "name": "", "shortName": "PREM", "teams": ["t1", "t2"], "totalRounds": 30}
            ],
            "teams": [
                {
                    "id": "t1",
                    "name": "Demo United FC",
                    "country": "ENG",
                    "leagueId": "lg1",
                    "boardTarget": "Top 4",
                    "boardExpectedRank": 4,
                    "budget": 1_500_000,
                    "transferBudget": 400_000,
                    "commercialWeekly": 15000,
                    "broadcastWeekly": 20000,
                    "ticketPrice": 28,
                    "stadiumName": "Demo Park",
                    "stadiumCapacity": 18000,
                    "stadiumSponsors": {},
                    "autoSponsors": True,
                    "growth": {
                        "seasons": [
                            {"season": 2025, "homeMatches": 19, "fillTotal": 16.5, "homeBest": 17900, "sellouts": 7},
                            {"season": 2026, "homeMatches": 0, "fillTotal": 0, "homeBest": 0, "sellouts": 0},
                        ]
                    },
                    "academy": {
                        "intake": {"boys": [{"id": "y1", "name": "Young Gem", "age": 16, "role": "CM", "rating": 58, "potential": 86, "potentialBand": "78-88"}]},
                        "boys": [{"id": "ab1", "name": "Signed Kid", "age": 17, "role": "LB", "rating": 60, "potential": 79}],
                    },
                    "reserveSquad": [
                        {"id": "t1:r2008:11", "born": 2008, "position": "FW", "rating": 62, "potential": 77},
                    ],
                },
                {"id": "t2", "name": "Rival Athletic", "country": "ENG", "leagueId": "lg1", "reputation": 64},
            ],
            "playersMap": {
                "t1": squad,
                "t2": [{"id": "opp1", "name": "Opp Star", "rating": 78}],
            },
            "preseason": {
                "season": 2026,
                "offers": [{"date": "2026-07-20", "home": True, "opponentId": "t2"}],
            },
            "fixtures": [
                {"date": "2026-10-08", "matchday": 9, "leagueId": "lg1", "homeTeamId": "t1", "awayTeamId": "t2", "played": True, "homeScore": 2, "awayScore": 1, "xg": [185, 92], "manOfMatch": "p10"},
                {"date": "2026-10-01", "matchday": 8, "leagueId": "lg1", "homeTeamId": "t2", "awayTeamId": "t1", "played": True, "homeScore": 0, "awayScore": 0, "xg": [110]},
                {"date": "2026-10-22", "matchday": 11, "leagueId": "lg1", "homeTeamId": "t2", "awayTeamId": "t1", "played": False},
            ],
            "tactics": {
                "formation": "4-2-3-1",
                "mentality": "Balanced",
                "tempo": "High",
                "pressing": "High",
                "captainId": "p3",
                "slots": [
                    {"role": "GK"}, {"role": "LB"}, {"role": "CB"}, {"role": "CB"}, {"role": "RB"},
                    {"role": "CM"}, {"role": "CM"}, {"role": "LW"}, {"role": "CAM"}, {"role": "RW"}, {"role": "ST"},
                ],
                "slotRoles": [None, None, None, None, None, None, None, "insideForward", None, None, None],
                "lineup": ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p11", "p9", "p10"],
                "bench": ["p12", "p13"],
            },
            "manager": {
                "name": "Jane Doe",
                "reputation": 55,
                "boardConfidence": 82,
                "matchesManaged": 10,
                "wins": 7,
                "draws": 2,
                "losses": 1,
                "skills": {"earned": [{"points": 2}], "nodes": ["n1"]},
            },
            "scouting": {"known": {"fa1": True}},
            "freeAgents": [
                {"id": "fa1", "name": "Scouted Free", "age": 24, "role": "RB", "rating": 72, "potential": 75, "wage": 400},
                {"id": "fa2", "name": "Hidden Secret", "age": 20, "role": "ST", "rating": 80, "potential": 92, "wage": 300},
            ],
            "inboxMessages": [
                {"date": "2026-10-10", "category": "BOARD", "kind": "BOARD_OBJECTIVES", "priority": "HIGH", "read": False},
                {"date": "2026-10-09", "category": "BOARD", "kind": "BOARD_SPONSORS", "priority": "HIGH", "read": False, "lines": [{"params": {"sponsor": "NullFee Corp", "years": 6, "fee": None}}]},
                {"date": "2025-01-01", "category": "OLD", "kind": "OLD_ALERT", "priority": "HIGH", "read": False},
            ],
        },
    }


class TestWlfMvp(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.save_path = Path(self.tmpdir.name) / "career.wlf"
        with gzip.open(self.save_path, "wt", encoding="utf-8") as f:
            json.dump(make_sample_save(), f)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_extract_digest_flags_calendar_and_fog_of_war(self) -> None:
        digest = extract_wlf.extract_digest(self.save_path, include_spoilers=False)

        # League display name falls back to shortName, totalRounds uses leagueTotalRounds (30)
        self.assertEqual(digest["club"]["leagueName"], "PREM")
        self.assertEqual(digest["club"]["leagueTotalRounds"], 30)
        self.assertEqual(digest["club"]["totalRounds"], 30)

        # Fog-of-war: only scouted free agent, intake uses potentialBand, friendly opponentAvgOVR is hidden
        self.assertEqual([p["name"] for p in digest["freeAgentHighlights"]], ["Scouted Free"])
        self.assertEqual(digest["youth"]["intakeBoys"][0]["potential"], "78-88")
        self.assertIsNone(digest["preseason"]["friendlyOffers"][0]["opponentAvgOVR"])

        # Calendar-agnostic expiring contracts catch both Dec 2026 and Jun 2027
        expiring_names = {p["name"] for p in digest["expiringContracts"]}
        self.assertIn("Sam Leftback", expiring_names)
        self.assertIn("Taylor Play", expiring_names)

        # Tactical flags: OOP (CM at RB), falsy-zero fatigue (0%), footedness (L-ft insideForward on LW)
        tflags = "\n".join(digest["tactics"]["tacticalFlags"])
        self.assertIn("OOP: Jamie Right", tflags)
        self.assertIn("Fatigue: Chris Center at 0% energy", tflags)
        self.assertIn("Footedness: Morgan WingL", tflags)

        # Growth flags: capped focus, starved prospect, bench streak, open focus slots
        gflags = "\n".join(digest["growthAndDev"]["flags"])
        self.assertIn("Capped Focus: Chris Center", gflags)
        self.assertIn("Starved Prospect: Leo Wonderkid", gflags)
        self.assertIn("Bench Streak: Leo Wonderkid", gflags)
        self.assertIn("Open Focus Slots", gflags)

        # Economy: falls back to last played season (2025, 86.8% fill) instead of empty 2026
        att = digest["finances"]["lastSeasonAttendance"]
        self.assertEqual(att["season"], 2025)
        self.assertEqual(att["homeMatches"], 19)
        self.assertGreater(att["avgFillPct"], 85)
        eflags = "\n".join(digest["finances"]["economyFlags"])
        self.assertIn("High Stadium Fill", eflags)
        self.assertIn("NullFee Corp", eflags)
        self.assertIn("Stadium / Sponsors", eflags)
        self.assertNotIn("Stadio", eflags)

        # Surplus GK detects localized POR as 3rd keeper
        sell_names = {s["name"] for s in digest["marketAudit"]["sellCandidates"]}
        self.assertIn("Third Portiere", sell_names)

        # Unnamed reserve prospect gets fallback name and computed age (2026 - 2008 = 18)
        reserve = digest["youth"]["topReserveProspects"][0]
        self.assertEqual(reserve["name"], "Reserve #11 (b.2008)")
        self.assertEqual(reserve["age"], 18)

        # Stable content-addressed action IDs (not positional tac-0)
        action_ids = {item["id"] for item in digest["actionItems"]}
        self.assertIn("mgr:free-skill-points", action_ids)
        self.assertIn("tac:fatigue:chris-center", action_ids)
        self.assertIn("tac:oop:jamie-right:rb", action_ids)

        # Calendar-agnostic inbox window excludes stale 2025 message
        kinds = [m["kind"] for m in digest["recentInboxAlerts"]]
        self.assertEqual(kinds, ["BOARD_OBJECTIVES", "BOARD_SPONSORS"])

    def test_redact_and_spoilers(self) -> None:
        digest = extract_wlf.extract_digest(self.save_path, include_spoilers=True, redact=True)
        self.assertEqual(digest["meta"]["savePath"], "career.wlf")
        self.assertEqual(digest["manager"]["name"], "Manager")
        fa_names = [p["name"] for p in digest["freeAgentHighlights"]]
        self.assertEqual(set(fa_names), {"Scouted Free", "Hidden Secret"})
        self.assertEqual(digest["youth"]["intakeBoys"][0]["potential"], 86)
        self.assertEqual(digest["preseason"]["friendlyOffers"][0]["opponentAvgOVR"], 78.0)

    def test_windows_locked_indexeddb_fallback_and_os_roots(self) -> None:
        locked_blob = Path(self.tmpdir.name) / "locked_blob"
        locked_blob.write_bytes(b"wlfRawDeflateUtf8_locked")
        candidates = [
            extract_wlf.SaveSpec(path=locked_blob, source_kind="indexeddb-live"),
            extract_wlf.SaveSpec(path=self.save_path, source_kind="cloud"),
        ]
        orig_decode = extract_wlf._decode_single_save

        def side_effect(spec: extract_wlf.SaveSpec):
            if spec.path == locked_blob:
                raise PermissionError("file locked by game")
            return orig_decode(spec)

        with mock.patch.object(extract_wlf, "_decode_single_save", side_effect=side_effect):
            root, active = extract_wlf.load_career_root(candidates)
        self.assertEqual(active.source_kind, "cloud")
        self.assertEqual(root["career"]["userTeamId"], "t1")

        # OS-specific roots don't mix Linux paths into Windows
        win_roots = extract_wlf.candidate_wlf_roots(platform_name="win32")
        self.assertTrue(all("steamapps" not in str(p) for p in win_roots))
        mac_roots = extract_wlf.candidate_wlf_roots(platform_name="darwin")
        self.assertEqual(len(mac_roots), 1)
        self.assertIn("Application Support", str(mac_roots[0]))

    def test_render_html_summary_and_presets(self) -> None:
        digest = extract_wlf.extract_digest(self.save_path, include_spoilers=False)
        summary = extract_wlf.format_markdown_summary(digest)
        self.assertIn("Demo United FC", summary)
        self.assertIn("Round 10/30", summary)
        self.assertIn("OOP: Jamie Right", summary)

        html_out = render_dashboard.render_html(digest)
        self.assertIn("Demo United FC — Season 2026 WLF Command Center", html_out)
        self.assertIn("Priority Contract Renewals", html_out)
        self.assertIn("Positional Depth Audit", html_out)
        self.assertIn("Reserve #11 (b.2008)", html_out)

        # Validate embedded JS syntax with Node via stdin (avoids Windows 32 KB argv limit)
        m = re.search(r"<script>([\s\S]*)</script>", html_out)
        self.assertIsNotNone(m)
        if shutil.which("node"):
            proc = subprocess.run(
                ["node", "-e", "new Function(require('fs').readFileSync(0, 'utf8'));"],
                input=m.group(1),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"Invalid JS in HTML: {proc.stderr}")

        # Validate bundled starter training plan presets
        preset_files = sorted((REPO_ROOT / "presets/training-plans").glob("*.json"))
        self.assertEqual(len(preset_files), 2)
        for pfile in preset_files:
            data = json.loads(pfile.read_text(encoding="utf-8"))
            self.assertEqual(data.get("format"), "wlf-training")
            self.assertEqual(len(data["plan"]["days"]), 7)

    def test_manager_skill_cap_and_am_slot_mapping(self) -> None:
        # 1) Manager already at/above 10-ability cap should report 0 freePoints even with >10 earned points
        capped_save = make_sample_save()
        capped_save["career"]["manager"] = {
            "name": "Test Mgr",
            "skills": {
                "earned": [{"reason": "START", "points": 3}] + [{"reason": "TITLE", "points": 1} for _ in range(10)],
                "nodes": ["A1", "A2", "A3", "A4", "B1", "C1", "C2", "C3", "C4", "D1", "D2", "F1"],
            },
        }
        # Also verify WLF's "AM" slot recognizes natural AMC/CAM players in depth audit
        capped_save["career"]["tactics"]["slots"][8] = {"role": "AM"}
        capped_path = self.save_path.parent / "capped.wlf"
        with gzip.open(capped_path, "wt", encoding="utf-8") as fh:
            json.dump(capped_save, fh)
        d_capped = extract_wlf.extract_digest(capped_path)
        self.assertEqual(d_capped["manager"]["skills"]["earnedPoints"], 13)
        self.assertEqual(d_capped["manager"]["skills"]["freePoints"], 0)
        self.assertFalse(any(a["id"] == "mgr:free-skill-points" for a in d_capped["actionItems"]))
        self.assertIn("Thin Depth at AM: only 1 natural player(s) in first team", d_capped["marketAudit"]["marketNeeds"])

        # 2) Below cap with excess earned points clamps freePoints to remaining slots (10 - 9 = 1)
        near_cap = make_sample_save()
        near_cap["career"]["manager"] = {
            "name": "Test Mgr",
            "skills": {
                "earned": [{"reason": "START", "points": 12}],
                "nodes": ["A1", "A2", "A3", "A4", "B1", "C1", "C2", "C3", "D1"],
            },
        }
        near_path = self.save_path.parent / "near_cap.wlf"
        with gzip.open(near_path, "wt", encoding="utf-8") as fh:
            json.dump(near_cap, fh)
        d_near = extract_wlf.extract_digest(near_path)
        self.assertEqual(d_near["manager"]["skills"]["freePoints"], 1)

    def test_ticket_price_peer_elasticity_heuristic(self) -> None:
        # 1) Priced >10% above league peers with 0 sellouts (even at 93% fill) flags lowering, NOT raising
        over_save = make_sample_save()
        over_save["career"]["teams"][0]["ticketPrice"] = 19
        over_save["career"]["teams"][0]["growth"]["seasons"][0] = {
            "season": 2025,
            "homeMatches": 15,
            "fillTotal": 14.0,
            "homeBest": 2949,
            "sellouts": 0,
        }
        over_save["career"]["teams"][1]["ticketPrice"] = 16
        over_path = self.save_path.parent / "overpriced.wlf"
        with gzip.open(over_path, "wt", encoding="utf-8") as fh:
            json.dump(over_save, fh)
        d_over = extract_wlf.extract_digest(over_path)
        ids_over = {a["id"] for a in d_over["actionItems"]}
        self.assertIn("econ:ticket-price-above-peers", ids_over)
        self.assertNotIn("econ:ticket-price-high-fill", ids_over)

        # 2) Priced at/below league peers with 0 sellouts and 93% fill does NOT nag to raise
        opt_save = make_sample_save()
        opt_save["career"]["teams"][0]["ticketPrice"] = 13
        opt_save["career"]["teams"][0]["growth"]["seasons"][0] = {
            "season": 2025,
            "homeMatches": 15,
            "fillTotal": 14.0,
            "homeBest": 2860,
            "sellouts": 0,
        }
        opt_save["career"]["teams"][1]["ticketPrice"] = 16
        opt_path = self.save_path.parent / "optimal_price.wlf"
        with gzip.open(opt_path, "wt", encoding="utf-8") as fh:
            json.dump(opt_save, fh)
        d_opt = extract_wlf.extract_digest(opt_path)
        ids_opt = {a["id"] for a in d_opt["actionItems"]}
        self.assertNotIn("econ:ticket-price-above-peers", ids_opt)
        self.assertNotIn("econ:ticket-price-high-fill", ids_opt)

    def test_cups_postmortem_schema63_slots_and_new_tactical_flags(self) -> None:
        save = make_sample_save()
        career = save["career"]
        # Add 3rd club so stale opposition instructions can point to a non-upcoming club
        career["teams"].append({"id": "t3", "name": "Old Opponent FC", "country": "ENG", "leagueId": "lg1"})
        career["playersMap"]["t3"] = [{"id": "old_opp_1", "name": "Stale Target", "rating": 70}]

        # Add played + upcoming cup fixtures and match post-mortem details
        career["cups"] = [
            {
                "id": "eng_lcup",
                "fixtures": [
                    {
                        "id": "cup_m1",
                        "leagueId": "cup_eng_lcup",
                        "cupStage": "ROUND_1",
                        "date": "2026-10-12",
                        "homeTeamId": "t1",
                        "awayTeamId": "t3",
                        "played": True,
                        "homeScore": 0,
                        "awayScore": 3,
                        "xg": [111, 103],
                        "shapes": {"home": "3-4-1-2", "away": "4-2-3-1"},
                        "homeStats": {"possession": 58, "shots": 12, "shotsOnTarget": 4, "corners": 9},
                        "awayStats": {"possession": 42, "shots": 11, "shotsOnTarget": 4, "corners": 1},
                        "paper": {"half": [[0, 5, 2, 346], [0, 2, 1, 201]]},
                        "events": [
                            {"minute": 62, "type": "GOAL", "teamId": "t3"},
                            {"minute": 72, "type": "GOAL", "teamId": "t3"},
                            {"minute": 89, "type": "GOAL", "teamId": "t3"},
                        ],
                        "playerRatings": {"p1": 5.7, "p10": 6.8, "old_opp_1": 9.2},
                        "manOfMatch": "old_opp_1",
                    },
                    {
                        "id": "cup_m2",
                        "leagueId": "cup_eng_lcup",
                        "cupStage": "ROUND_2",
                        "date": "2026-10-18",
                        "homeTeamId": "t1",
                        "awayTeamId": "t2",
                        "played": False,
                    },
                ],
            }
        ]

        # Schema 63 width/depth slots + crossed outSlots + styleFit mismatch + captain omitted + unhappy starter + stale opp
        career["teams"][0]["styleFit"] = {"style": "PRESS", "fit": 0.225, "planBStyle": "POSSESSION", "planBFit": 0.88}
        career["playersMap"]["t1"][4]["morale"] = 45
        career["tactics"]["slots"][0] = {"role": "GK", "width": 0.5, "depth": 0.02}
        career["tactics"]["slots"][7] = {"role": "LW", "width": 0.14, "depth": 0.40}
        career["tactics"]["outSlots"] = [dict(s) for s in career["tactics"]["slots"]]
        career["tactics"]["outSlots"][7] = {"role": "RW", "width": 0.86, "depth": 0.40}
        career["tactics"]["captainId"] = "p14"  # healthy Backup Keeper omitted from lineup and bench
        career["tactics"]["opposition"] = {"old_opp_1": {"mark": "TIGHT"}}

        path = self.save_path.parent / "rich.wlf"
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(save, fh)

        d = extract_wlf.extract_digest(path)

        # Cup match appears first in recentResults & upcomingFixtures without affecting league standings
        self.assertEqual(d["leagueStandings"]["userRow"]["P"], 2)
        self.assertEqual(d["recentResults"][0]["competitionType"], "cup")
        self.assertEqual(d["recentResults"][0]["cupStage"], "ROUND_1")
        self.assertEqual(d["recentResults"][0]["shapes"], {"us": "3-4-1-2", "opp": "4-2-3-1"})
        self.assertEqual(d["recentResults"][0]["stats"]["possession"], 58)
        self.assertEqual(d["recentResults"][0]["firstHalf"], {"score": "0-0", "shots": "5-2", "xG": "0.35-0.2"})
        self.assertEqual(d["recentResults"][0]["goalMinutes"], ["62' opp", "72' opp", "89' opp"])
        self.assertEqual(d["recentResults"][0]["userRatings"]["best"], {"name": "Drew Striker", "rating": 6.8})
        self.assertEqual(d["recentResults"][0]["userRatings"]["worst"], {"name": "Alex Keeper", "rating": 5.7})
        self.assertEqual(d["upcomingFixtures"][0]["competitionType"], "cup")
        self.assertEqual(d["upcomingFixtures"][0]["date"], "2026-10-18")

        # Schema 63 width/depth mapped to slotX/slotY
        gk_slot = d["tactics"]["lineup"][0]
        self.assertEqual(gk_slot["slotX"], 0.5)
        self.assertEqual(gk_slot["slotY"], 0.878)

        # All 5 new tactical flags triggered
        tflags = "\n".join(d["tactics"]["tacticalFlags"])
        self.assertIn("Crossed Flanks: Morgan WingL shifts LW -> RW out of possession", tflags)
        self.assertIn("Style Fit Mismatch: PRESS at 22% (Plan B POSSESSION is 88%)", tflags)
        self.assertIn("Unhappy Starter: Jamie Right in XI (morale 45)", tflags)
        self.assertIn("Captain Omitted: Backup Keeper (GK) is healthy but not in matchday squad", tflags)
        self.assertIn("Stale Opposition Instructions: 1 player(s) targeted at Old Opponent FC", tflags)

    def test_snappy_wlfjson_indexeddb_blob_and_symlink_dedup(self) -> None:
        # Build a minimal valid Snappy-compressed V8 wlfJson blob (uncompressed literal stream + back-ref copy)
        sample = make_sample_save()
        career_json = json.dumps(sample["career"], ensure_ascii=False).encode("utf-8")
        len_varint = bytearray()
        n = len(career_json)
        while True:
            b = n & 0x7F
            n >>= 7
            len_varint.append(b | 0x80 if n else b)
            if not n:
                break
        v8_buf = b'\xff\x15\xfe\x00\xff\x10o"\x07wlfJson"' + bytes(len_varint) + career_json + b"{\x01"

        # Encode v8_buf into valid raw Snappy (varint ulen + chunked literals)
        snappy = bytearray()
        u = len(v8_buf)
        while True:
            b = u & 0x7F
            u >>= 7
            snappy.append(b | 0x80 if u else b)
            if not u:
                break
        pos = 0
        while pos < len(v8_buf):
            chunk = v8_buf[pos : pos + 4096]
            clen = len(chunk) - 1
            if clen < 60:
                snappy.append(clen << 2)
            elif clen < 256:
                snappy.append(60 << 2)
                snappy.append(clen)
            else:
                snappy.append(61 << 2)
                snappy.extend(clen.to_bytes(2, "little"))
            snappy.extend(chunk)
            pos += len(chunk)

        blob_bytes = b"\xff\x11\x02" + bytes(snappy)
        blob_path = self.save_path.parent / "snappy_blob"
        blob_path.write_bytes(blob_bytes)

        d = extract_wlf.extract_digest(blob_path)
        self.assertEqual(d["meta"]["sourceKind"], "indexeddb-live")
        self.assertEqual(d["club"]["name"], "Demo United FC")

        # Symlinked roots deduplicate identical cloud saves
        real_root = Path(self.tmpdir.name) / "real_wlf"
        (real_root / "cloud").mkdir(parents=True)
        shutil.copyfile(self.save_path, real_root / "cloud/career.wlf")
        link_root = Path(self.tmpdir.name) / "link_wlf"
        try:
            link_root.symlink_to(real_root, target_is_directory=True)
        except OSError:
            return
        with mock.patch.object(extract_wlf, "candidate_wlf_roots", return_value=[real_root, link_root]):
            cands = extract_wlf.find_save_candidates(None)
        self.assertEqual(len(cands), 1)

    def test_wave1_loan_wages_transfer_budget_matchday_setpieces_and_training(self) -> None:
        save = make_sample_save()
        career = save["career"]
        team = career["teams"][0]
        squad = career["playersMap"]["t1"]

        # Schema-63 dict transferBudget
        team["transferBudget"] = {"window": "2026-07", "own": 1_250_499.6}
        team["rivals"] = ["t2"]
        team["familiarity"] = {"F:4-2-3-1": 95, "F:3-5-2": 42}
        team["training"] = {
            "template": "RECOVERY",
            "focus": {
                "endurance": 0.80,
                "strength": 0.72,
                "speed": 0.65,
                "passing": 0.25,
                "finishing": 0.20,
                "crossing": 0.60,
            },
        }
        team["facilities"] = {"training": {"risk": 1.24}}

        # Loaned-in player with loanParentPays + expiring parent contract (must NOT appear in expiringContracts)
        squad[1]["isLoan"] = True
        squad[1]["loanFromTeamId"] = "t2"
        squad[1]["loanParentPays"] = 200
        squad[1]["loanEnd"] = "2027-06-30"
        # Loaned-out player at t2 where user club pays 100/wk
        career["playersMap"]["t2"].append({
            "id": "lo1",
            "name": "Loaned Out Kid",
            "age": 20,
            "role": "CM",
            "rating": 64,
            "potential": 76,
            "wage": 300,
            "loanFromTeamId": "t1",
            "loanParentPays": 100,
        })

        # Unavailable starters (injured + suspended), yellow risk, and set-piece abilityProfile
        squad[2]["energy"] = 95
        squad[2]["injuredWeeks"] = 3
        squad[2]["injury"] = {"type": "hamstring", "until": "2026-11-05", "weeksRemaining": 3, "reinjury": False}
        squad[3]["suspendedMatches"] = 2
        squad[4]["discipline"] = {"lg1": {"yellows": 4, "matchesLeft": 0}}
        squad[5]["abilityProfile"] = {"values": {"crossing": 55, "freeKick": 50, "penalty": 52}}
        squad[6]["abilityProfile"] = {"values": {"crossing": 84, "freeKick": 82, "penalty": 80}}

        # Continental cup + playoff fixtures + strict referee + worn pitch + 2-day congestion
        career["referees"] = [{"id": "ref_1", "name": "Strict Ref", "strictness": 0.85, "tolerance": 0.3, "advantage": 0.5}]
        career["fixtures"][2]["date"] = "2026-10-20"
        career["fixtures"][2]["weather"] = "rain"
        career["fixtures"][2]["temp"] = 12
        career["fixtures"][2]["pitch"] = 0.62
        career["fixtures"][2]["refereeId"] = "ref_1"
        career["cups"] = [
            {
                "id": "eur1",
                "continental": "EUR1",
                "fixtures": [
                    {
                        "id": "cont_1",
                        "leagueId": "cup_eur1",
                        "cupStage": "LEAGUE",
                        "date": "2026-10-22",
                        "homeTeamId": "t1",
                        "awayTeamId": "t2",
                        "played": False,
                    }
                ],
            }
        ]
        career["divisionPlayoffs"] = {
            "fixtures": [
                {
                    "id": "po_1",
                    "leagueId": "po_lg1",
                    "cupStage": "FINAL",
                    "date": "2026-10-12",
                    "homeTeamId": "t1",
                    "awayTeamId": "t2",
                    "played": True,
                    "homeScore": 1,
                    "awayScore": 0,
                }
            ]
        }

        career["tactics"]["aggression"] = "HARD"
        career["tactics"]["buildUp"] = "SHORT"
        career["tactics"]["planOpen"] = 0
        career["tactics"]["planB"] = 1
        career["tactics"]["plans"] = [
            {"formation": "4-2-3-1", "cornerTakerId": "p6", "freeKickTakerId": "p12", "penaltyTakerId": "p7"},
            {"formation": "3-5-2"},
        ]

        path = self.save_path.parent / "wave1.wlf"
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(save, fh)

        d = extract_wlf.extract_digest(path)

        # 1) Net loan wages & transferBudget.own
        expected_weekly = sum(p.get("wage", 0) for p in squad) - 200 + 100
        self.assertEqual(d["finances"]["wageBillYearly"], round(expected_weekly * 52))
        self.assertEqual(d["finances"]["transferBudget"], 1_250_500)
        self.assertNotIn("Sam Leftback", {p["name"] for p in d["expiringContracts"]})

        # 2) Playoff & continental fixtures + nextMatchPreview
        self.assertEqual(d["recentResults"][0]["competitionType"], "playoff")
        self.assertEqual(d["upcomingFixtures"][1]["competitionType"], "continental")
        preview = d["nextMatchPreview"]
        self.assertTrue(preview["isDerby"])
        self.assertEqual(preview["daysUntil"], 5)
        self.assertEqual(preview["daysToFollowing"], 2)
        self.assertEqual(preview["referee"]["name"], "Strict Ref")
        self.assertEqual(preview["pitchWear"], 0.62)

        # 3) Matchday & tactical diagnostics
        tflags = "\n".join(d["tactics"]["tacticalFlags"])
        self.assertIn("Unavailable Starter: Chris Center injured (hamstring, 3w)", tflags)
        self.assertIn("Unavailable Starter: Pat Stopper suspended (2 match(es))", tflags)
        self.assertIn("Yellow Card Risk: Jamie Right on 4 yellows (lg1)", tflags)
        self.assertIn("Strict Referee Risk: Strict Ref", tflags)
        self.assertIn("Heavy Pitch Wear (62%)", tflags)
        self.assertIn("Fixture Congestion: only 2 day(s)", tflags)
        self.assertIn("Suboptimal Corner Taker: Jordan Mid (55) vs Taylor Play (84)", tflags)
        self.assertIn("Set-Piece Taker Not in XI: Free Kick taker Leo Wonderkid", tflags)
        self.assertIn("Low Plan B Familiarity: 3-5-2 at 42%", tflags)

        # 4) Training load, neglected focus, and recovery template flags
        gflags = "\n".join(d["growthAndDev"]["flags"])
        self.assertIn("Neglected Training Focus: finishing, passing below 35%", gflags)
        self.assertIn("Elevated Training Injury Risk: load risk at 1.24x", gflags)
        self.assertIn("Recovery Training Active", gflags)
        self.assertEqual(d["growthAndDev"]["trainingAudit"]["risk"], 1.24)

    def test_wave2_loans_shortlist_scouting_promises_clauses_and_mentoring(self) -> None:
        save = make_sample_save()
        career = save["career"]
        squad = career["playersMap"]["t1"]

        # Loaned-in key starter ending soon
        squad[9]["isLoan"] = True
        squad[9]["loanFromTeamId"] = "t2"
        squad[9]["loanEnd"] = "2027-06-30"
        squad[9]["loanRole"] = "KEY"
        squad[9]["loanFeePaid"] = 250_000
        # Loaned-out starved recallable prospect at t2
        career["playersMap"]["t2"].append({
            "id": "lo_starved",
            "name": "Benched Loanee",
            "age": 20,
            "role": "ST",
            "rating": 62,
            "potential": 78,
            "loanStartRating": 61,
            "loanFromTeamId": "t1",
            "loanRole": "STARTER",
            "loanEnd": "2027-06-30",
            "loanRecall": True,
            "matchesPlayed": 1,
            "seasonMinutes": 40,
            "averageRating": 6.45,
        })
        # Role promise at risk + low release clause + adapting player
        squad[11]["contractClauses"] = {"rolePromise": "STARTER", "appearanceFee": 5000}
        squad[6]["releaseClause"] = {"fee": 800_000}  # value=700k -> <= 1.25x
        squad[7]["settled"] = 68.4

        # Shortlist with 1 scouted (expiring Bosman) and 1 unscouted (must remain fog-of-war masked)
        career["playersMap"]["t2"].append({
            "id": "sl_known",
            "name": "Bosman Target",
            "age": 25,
            "role": "RB",
            "rating": 74,
            "potential": 79,
            "potentialBand": "75-82",
            "wage": 600,
            "value": 900_000,
            "contractEnd": "2027-06-30",
        })
        career["playersMap"]["t2"].append({
            "id": "sl_hidden",
            "name": "Masked Target",
            "age": 21,
            "role": "ST",
            "rating": 82,
            "potential": 91,
            "wage": 900,
            "value": 5_000_000,
            "contractEnd": "2027-06-30",
        })
        career["scouting"]["known"]["sl_known"] = True
        career["scouting"]["assignments"] = [
            {"id": "a1", "country": "ENG", "done": True, "endsOn": "2026-09-30"}
        ]
        career["shortlist"] = ["sl_known"]
        career["watchLists"] = [{"id": "main", "ids": ["sl_known", "sl_hidden"]}]
        career["agentTalks"] = {
            "ag1": {"playerId": "sl_known", "matter": "TRANSFER", "locked": False, "day": "2026-10-10", "quotes": {"wage": 750}}
        }
        career["contacts"] = {
            "promises": [
                {"kind": "TITLE", "given": "2026-08-01", "to": "JOURNALIST:1", "state": "RUNS", "settled": False},
                {"kind": "OLD", "given": "2026-07-01", "to": "JOURNALIST:2", "state": "DONE", "settled": True},
            ]
        }

        path = self.save_path.parent / "wave2.wlf"
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(save, fh)

        d = extract_wlf.extract_digest(path, include_spoilers=False)

        # Loans
        self.assertEqual(len(d["loans"]["loanedOut"]), 1)
        self.assertEqual(d["loans"]["loanedOut"][0]["ratingDelta"], 1)
        self.assertEqual(len(d["loans"]["loanedIn"]), 1)
        lflags = "\n".join(d["loans"]["flags"])
        self.assertIn("Starved Loanee (Recallable): Benched Loanee", lflags)
        self.assertIn("Key Loan Ending: Drew Striker", lflags)

        # Shortlist fog-of-war safety & idle scouts
        sl = d["scouting"]["shortlistResolved"]
        self.assertEqual(len(sl), 2)
        known_row = next(r for r in sl if r["id"] == "sl_known")
        hidden_row = next(r for r in sl if r["id"] == "sl_hidden")
        self.assertTrue(known_row["scouted"])
        self.assertTrue(known_row["isExpiring"])
        self.assertEqual(known_row["potential"], "75-82")
        self.assertEqual(known_row["agentTalk"]["matter"], "TRANSFER")
        self.assertFalse(hidden_row["scouted"])
        self.assertIsNone(hidden_row["rating"])
        self.assertIsNone(hidden_row["potential"])
        self.assertIsNone(hidden_row["value"])
        self.assertEqual(d["scouting"]["activeAssignmentsCount"], 0)
        self.assertIn("Scouting Idle", "\n".join(d["marketAudit"]["marketNeeds"]))

        # Promises, release clause & mentoring
        gflags = "\n".join(d["growthAndDev"]["flags"])
        self.assertIn("Role Promise Risk: Leo Wonderkid promised STARTER", gflags)
        self.assertIn("Youth Mentoring Unused", gflags)
        action_ids = {a["id"] for a in d["actionItems"]}
        self.assertIn("contract:release-clause:taylor-play", action_ids)
        self.assertEqual(len(d["manager"]["activePromises"]), 1)
        self.assertEqual(d["manager"]["activePromises"][0]["kind"], "TITLE")

        # HTML renders Loan Army and Shortlist Tracker cleanly
        html_out = render_dashboard.render_html(d)
        self.assertIn("Loan Army", html_out)
        self.assertIn("Shortlist Tracker", html_out)

    def test_wave3_cashflow_sellons_sponsors_projects_climate_and_manager(self) -> None:
        save = make_sample_save()
        career = save["career"]
        team = career["teams"][0]

        # Tight weekly cash burn (cash=1.5M, netProfit=-100k/wk -> 15 weeks runway < 26)
        career["weekInProgress"] = {
            "totalIncome": 50_000,
            "totalExpense": 150_000,
            "netProfit": -100_000,
            "operatingCosts": 80_000,
            "playerWages": 50_000,
            "loanPayment": 20_000,
            "merchandiseRevenue": 10_000,
            "tvAndSponsorRevenue": 40_000,
        }
        team["cashBook"] = {
            "m": [
                [202609, 1, 1, {"w": -200_000, "g": 120_000, "b": 100_000, "ti": 50_000, "to": -10_000}],
            ]
        }
        team["parachuteWeekly"] = 45_000
        team["parachuteSeasons"] = 1

        # Sell-on clauses: 1 incoming windfall (former player at t2), 1 outgoing cut owed on p10
        career["sellOns"] = [
            {"id": "so1", "holder": "t1", "club": "t2", "playerId": "opp1", "share": 0.2},
            {"id": "so2", "holder": "t2", "club": "t1", "playerId": "p10", "share": 0.15},
        ]
        career["playersMap"]["t2"][0]["value"] = 2_000_000

        # Granular commercial sponsors (1 empty slot + 2 deals expiring) & active projects
        team["extraSponsors"] = {
            "back": {"name": "BackCo", "years": 1},
            "sleeve": {"name": "SleeveCo", "years": 2},
            "shorts": None,
            "training": {"name": "TrainCo", "years": 1},
            "travel": {"name": "TravelCo", "years": 3},
        }
        team["facilities"] = {
            "levels": {"TRAINING": 4},
            "fund": 300_000,
            "project": {"kind": "TRAINING", "level": 5, "ready": "2026-12-15"},
        }
        team["growth"]["project"] = {"kind": "STAND", "seats": 3000, "closed": 2500, "ready": "2027-07-01"}

        # Club climate (supporter anger + federation reports + pending crowd case)
        team["supporters"] = {"anger": 84.6, "board": -20.0, "manager": 45.2, "winless": 6, "form": "LLLLD"}
        team["federation"] = {
            "reports": 3,
            "closedStand": 0,
            "closedDoors": 0,
            "records": [{"date": "2026-09-10", "fine": 6500}],
        }
        career["crowdPending"] = [{"teamId": "t1", "date": "2026-10-14", "level": "A"}]

        # Manager crew seats (1 unspent), idle course slot, academy deep
        career["manager"]["crew"] = {
            "earned": [{"reason": "START", "points": 3}, {"reason": "LICENCE_C", "points": 1}],
            "seats": {"FITNESS": 2, "ANALYSIS": 1},
        }
        career["manager"]["courses"] = {"done": [{"id": "MEDIA"}], "running": []}
        career["manager"]["licence"] = {"level": "A"}
        team["academy"]["deep"] = {"prestige": 65, "school": {"id": "HYBRID", "level": 3}, "specialists": [{"role": "TECH"}], "activeArcs": []}
        team["academy"]["partners"] = [{"town": "123", "since": 2025}]

        path = self.save_path.parent / "wave3.wlf"
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(save, fh)

        d = extract_wlf.extract_digest(path)

        # Cash flow & parachute
        self.assertEqual(d["finances"]["cashFlow"]["weeklyNet"], -100_000)
        self.assertEqual(d["finances"]["cashFlow"]["runwayWeeks"], 15)
        self.assertEqual(d["finances"]["cashFlow"]["monthlyHistory"][0]["net"], 60_000)
        eflags = "\n".join(d["finances"]["economyFlags"])
        self.assertIn("Cash Runway Tight", eflags)
        self.assertIn("Parachute Payment Cliff", eflags)
        self.assertIn("Empty Commercial Slots: shorts", eflags)
        self.assertIn("Sponsors Expiring Soon: 2 deal(s)", eflags)
        self.assertIn("Stadium Works: 2,500 seats closed", eflags)

        # Sell-ons & projects
        self.assertEqual(d["finances"]["sellOns"]["incoming"][0]["estWindfall"], 400_000)
        self.assertEqual(d["finances"]["sellOns"]["outgoing"][0]["sharePct"], 15.0)
        self.assertEqual(d["finances"]["projects"]["facility"]["kind"], "TRAINING")

        # Club climate
        cflags = "\n".join(d["clubClimate"]["flags"])
        self.assertIn("Supporter Pressure High: anger 85%", cflags)
        self.assertIn("Federation Sanctions Risk: 3 report(s), 1 pending case(s)", cflags)
        self.assertEqual(d["clubClimate"]["federation"]["seasonFines"], 6500)

        # Manager crew, courses & academy deep
        self.assertEqual(d["manager"]["crew"]["freeCrewPoints"], 1)
        action_ids = {a["id"] for a in d["actionItems"]}
        self.assertIn("mgr:free-crew-points", action_ids)
        self.assertIn("mgr:idle-course", action_ids)
        self.assertIn("club:fan-anger", action_ids)
        self.assertIn("club:federation-sanction", action_ids)
        self.assertEqual(d["youth"]["academyDeep"]["satellitePartnersCount"], 1)

        # HTML renders Sell-On Clauses and Active works cleanly
        html_out = render_dashboard.render_html(d)
        self.assertIn("Active Sell-On Clauses", html_out)
        self.assertIn("Weekly cash flow", html_out)

    def test_market_scanner_all_markets_fog_of_war_and_cli(self) -> None:
        save = make_sample_save()
        career = save["career"]
        career["teams"][0]["reputation"] = 70.0
        career["teams"][0]["scoutPackage"] = "WORLD"
        career["teams"].append(
            {"id": "t3", "name": "Giant FC", "country": "ENG", "leagueId": "lg1", "reputation": 85.0}
        )
        career["teams"].append(
            {"id": "t4", "name": "Midtable Town", "country": "ESP", "leagueId": "lg2", "reputation": 71.0}
        )
        career["leagues"].append({"id": "lg2", "name": "LaLiga", "shortName": "ESP", "teams": ["t4"]})

        # Demo United has 0 natural RB in squad -> RB is in neededSlots
        career["playersMap"]["t2"] = [
            # Scouted via full report (known pool)
            {
                "id": "m_scouted_rb",
                "name": "Scouted Rightback",
                "age": 24,
                "role": "DR",
                "rating": 75,
                "potential": 82,
                "potentialBand": [76, 84],
                "wage": 600,
                "value": 900_000,
                "reputation": 72.0,
                "contractEnd": "2028-06-30",
                "matchesPlayed": 10,
                "seasonMinutes": 880,
                "averageRating": 7.1,
            },
            # Unscouted transfer-listed + distressed
            {
                "id": "m_tlisted",
                "name": "Listed Fullback",
                "age": 25,
                "role": "RB",
                "rating": 79,
                "potential": 84,
                "wage": 700,
                "value": 1_200_000,
                "reputation": 73.0,
                "isTransferListed": True,
                "transferRequest": True,
                "contractEnd": "2028-06-30",
                "matchesPlayed": 8,
                "seasonMinutes": 620,
                "averageRating": 7.2,
            },
            # Unscouted Bosman (no preContract)
            {
                "id": "m_bosman",
                "name": "Expiring Mid",
                "age": 26,
                "role": "CM",
                "rating": 76,
                "potential": 76,
                "wage": 650,
                "value": 1_100_000,
                "reputation": 72.5,
                "contractEnd": "2027-06-30",
                "matchesPlayed": 10,
                "seasonMinutes": 850,
                "averageRating": 7.35,
            },
            # Expiring WITH preContract -> must NOT be in bosman
            {
                "id": "m_precon",
                "name": "Already Signed Away",
                "age": 27,
                "role": "CM",
                "rating": 77,
                "potential": 77,
                "wage": 650,
                "value": 1_000_000,
                "reputation": 73.0,
                "contractEnd": "2027-06-30",
                "preContract": {"teamId": "t3"},
                "matchesPlayed": 10,
                "seasonMinutes": 900,
                "averageRating": 6.6,
            },
            # Own loaned-out player -> must be excluded from external market scan
            {
                "id": "m_own_loan",
                "name": "Own Loanee",
                "age": 20,
                "role": "RB",
                "rating": 70,
                "potential": 82,
                "reputation": 71.0,
                "isLoan": True,
                "loanFromTeamId": "t1",
                "isTransferListed": True,
            },
        ]
        career["playersMap"]["t3"] = [
            # Unscouted young starved prospect at higher-rep club -> loan opportunity
            {
                "id": "m_loan_opp",
                "name": "Benched Wonderkid",
                "age": 20,
                "role": "RB",
                "rating": 73,
                "potential": 89,
                "wage": 800,
                "value": 4_000_000,
                "reputation": 74.0,
                "contractEnd": "2030-06-30",
                "matchesPlayed": 1,
                "seasonMinutes": 60,
            },
            # Explicitly loan-listed player
            {
                "id": "m_loan_listed",
                "name": "Loan Listed Kid",
                "age": 21,
                "role": "CM",
                "rating": 71,
                "potential": 81,
                "wage": 500,
                "value": 1_500_000,
                "reputation": 71.0,
                "isLoanListed": True,
                "contractEnd": "2029-06-30",
                "matchesPlayed": 2,
                "seasonMinutes": 120,
            },
        ]
        career["playersMap"]["t4"] = [
            # Affordable release clause (<= maxClauseFee 1.5M)
            {
                "id": "m_clause_ok",
                "name": "Clause Bargain",
                "age": 23,
                "role": "DR",
                "rating": 75,
                "potential": 81,
                "wage": 450,
                "value": 1_800_000,
                "reputation": 71.5,
                "releaseClause": {"fee": 1_200_000},
                "contractEnd": "2029-06-30",
                "matchesPlayed": 9,
                "seasonMinutes": 780,
                "averageRating": 7.15,
            },
            # Unaffordable release clause (90M) -> excluded from release_clause
            {
                "id": "m_clause_huge",
                "name": "Mega Clause Star",
                "age": 24,
                "role": "ST",
                "rating": 85,
                "potential": 90,
                "wage": 5000,
                "value": 60_000_000,
                "reputation": 72.0,
                "releaseClause": {"fee": 90_000_000},
                "contractEnd": "2029-06-30",
                "matchesPlayed": 10,
                "seasonMinutes": 900,
                "averageRating": 6.6,
            },
            # Open-market high-form standout (not listed, not expiring, unscouted)
            {
                "id": "m_open_lead",
                "name": "Open Market Gem",
                "age": 22,
                "role": "DC",
                "altRoles": ["RB"],
                "rating": 74,
                "potential": 83,
                "wage": 400,
                "value": 1_400_000,
                "reputation": 72.0,
                "contractEnd": "2029-06-30",
                "matchesPlayed": 10,
                "seasonMinutes": 900,
                "goals": 2,
                "assists": 3,
                "averageRating": 7.55,
            },
        ]
        career["shortlist"] = ["m_tlisted"]
        career["watchLists"] = [{"name": "Summer RBs", "ids": ["m_scouted_rb"]}]
        career["scouting"] = {
            "known": {
                "fa1": True,
                "m_scouted_rb": {"since": "2026-09-01", "report": True, "reportedOn": "2026-09-10"},
            },
            "assignments": [
                {"id": "a1", "country": "ENG", "done": True, "scannedIds": ["m_scouted_rb"], "highlights": []}
            ],
        }
        career["freeAgents"][0]["reputation"] = 69.0
        career["freeAgents"][1]["reputation"] = 70.5
        career["freeAgents"][1]["caps"] = 12

        path = self.save_path.parent / "market_scan.wlf"
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(save, fh)

        d = extract_wlf.extract_digest(path, include_spoilers=False)
        ms = d["marketScanner"]
        by_id = {c["id"]: c for c in ms["candidates"]}

        # Own loanee must never appear as an external market candidate
        self.assertNotIn("m_own_loan", by_id)
        # Pre-contract player must not appear in bosman
        self.assertNotIn("m_precon", by_id)
        # Unaffordable 90M clause player must not appear in release_clause
        self.assertNotIn("m_clause_huge", by_id)

        # All 8 market channels covered
        self.assertIn("scouted", by_id["m_scouted_rb"]["markets"])
        self.assertIn("shortlist", by_id["m_scouted_rb"]["markets"])
        self.assertEqual(by_id["m_scouted_rb"]["watchLists"], ["Summer RBs"])
        self.assertEqual(by_id["m_scouted_rb"]["scoutSource"], "report")
        self.assertEqual(by_id["m_scouted_rb"]["rating"], 75)
        self.assertEqual(by_id["m_scouted_rb"]["potential"], [76, 84])
        self.assertTrue(by_id["m_scouted_rb"]["fitsNeed"])

        self.assertIn("transfer_listed", by_id["m_tlisted"]["markets"])
        self.assertIn("shortlist", by_id["m_tlisted"]["markets"])
        self.assertTrue(by_id["m_tlisted"]["isDistressed"])
        self.assertIn("bosman", by_id["m_bosman"]["markets"])
        self.assertIn("loan", by_id["m_loan_opp"]["markets"])
        self.assertTrue(by_id["m_loan_opp"]["isLoanOpportunity"])
        self.assertIn("loan", by_id["m_loan_listed"]["markets"])
        self.assertTrue(by_id["m_loan_listed"]["isLoanListed"])
        self.assertIn("release_clause", by_id["m_clause_ok"]["markets"])
        self.assertEqual(by_id["m_clause_ok"]["releaseClauseFee"], 1_200_000)
        self.assertIn("open_market", by_id["m_open_lead"]["markets"])
        self.assertTrue(by_id["m_open_lead"]["fitsNeed"])  # matched via altRoles ["RB"]
        self.assertIn("free_agent", by_id["fa1"]["markets"])
        self.assertIn("free_agent", by_id["fa2"]["markets"])

        # Strict fog-of-war: EVERY unscouted candidate hides rating, potential, value, wageYearly
        for c in ms["candidates"]:
            if not c["scouted"]:
                self.assertTrue(c["needsScouting"])
                self.assertIsNone(c["rating"], msg=f"Leaked rating for {c['id']}")
                self.assertIsNone(c["potential"], msg=f"Leaked potential for {c['id']}")
                self.assertIsNone(c["value"], msg=f"Leaked value for {c['id']}")
                self.assertIsNone(c["wageYearly"], msg=f"Leaked wage for {c['id']}")

        # Zero implicit ranking leak: mutating hidden rating/potential of unscouted player
        # MUST NOT change scanScore when include_spoilers=False
        orig_score = by_id["m_open_lead"]["scanScore"]
        career["playersMap"]["t4"][2]["rating"] = 40
        career["playersMap"]["t4"][2]["potential"] = 41
        path_mut = self.save_path.parent / "market_scan_mut.wlf"
        with gzip.open(path_mut, "wt", encoding="utf-8") as fh:
            json.dump(save, fh)
        d_mut = extract_wlf.extract_digest(path_mut, include_spoilers=False)
        mut_row = next(c for c in d_mut["marketScanner"]["candidates"] if c["id"] == "m_open_lead")
        self.assertEqual(mut_row["scanScore"], orig_score)

        # Spoilers mode unlocks hidden attributes on unscouted candidates
        d_spoil = extract_wlf.extract_digest(path, include_spoilers=True)
        spoil_by_id = {c["id"]: c for c in d_spoil["marketScanner"]["candidates"]}
        self.assertEqual(spoil_by_id["m_tlisted"]["rating"], 79)
        self.assertEqual(spoil_by_id["m_tlisted"]["potential"], 84)
        self.assertEqual(spoil_by_id["fa2"]["rating"], 80)

        # Action Dispatch surfaces open-market scout observation leads for squad needs
        action_ids = {a["id"] for a in d["actionItems"]}
        self.assertIn("mkt:scout-observations", action_ids)

        # CLI Markdown report honors role & max-age filters and masks unscouted OVR
        md_all = extract_wlf.format_market_scan_report(d)
        self.assertIn("Market Scanner Report", md_all)
        self.assertIn("Scouted Rightback", md_all)
        self.assertIn("Open Market Gem", md_all)
        self.assertIn("Benched Wonderkid", md_all)
        self.assertIn("Hidden Secret", md_all)
        self.assertNotIn("OVR 79", md_all)  # m_tlisted is unscouted!

        md_filtered = extract_wlf.format_market_scan_report(d, role_filter="RB", max_age=22)
        self.assertIn("Open Market Gem", md_filtered)
        self.assertIn("Benched Wonderkid", md_filtered)
        self.assertNotIn("Expiring Mid", md_filtered)
        self.assertNotIn("Listed Fullback", md_filtered)

        # HTML dashboard embeds the Market Scanner section cleanly
        html_out = render_dashboard.render_html(d)
        self.assertIn('id="sec-scanner"', html_out)
        self.assertIn("Market Scanner", html_out)

    def test_season_diagnostics_and_tactical_contradictions(self) -> None:
        save = make_sample_save()
        career = save["career"]
        team = career["teams"][0]

        # Build a 6-team league so tier splits, save rate ranks, xGD ranks, home/away & formation churn all fire
        extra_teams = [
            {"id": f"t{i}", "name": f"Club {i}", "country": "ENG", "leagueId": "lg1", "reputation": 70 - i}
            for i in range(3, 7)
        ]
        career["teams"].extend(extra_teams)
        career["leagues"][0]["teams"] = [f"t{i}" for i in range(1, 7)]

        # Trigger all 3 tactical contradictions (HIGH line + MID pressing, both FBs attacking, PRESS + SLOW positional)
        team["styleFit"] = {"style": "PRESS", "fit": 0.95, "planBStyle": "POSSESSION", "planBFit": 0.80}
        career["tactics"]["line"] = "HIGH"
        career["tactics"]["defencePlan"] = "HIGH_BLOCK"
        career["tactics"]["pressing"] = "MID"
        career["tactics"]["tempo"] = "SLOW"
        career["tactics"]["buildUp"] = "SHORT"
        career["tactics"]["attackPlan"] = "POSITIONAL"
        career["tactics"]["slotRoles"][1] = "fullBack.attack"
        career["tactics"]["slotRoles"][4] = "overlapping.attack"

        # 8 played league matches for t1 (4 home wins, 4 away losses with heavy GA over xGA and 5 formation switches)
        fixtures = []
        shapes_seq = ["4-3-3", "3-4-1-2", "4-3-3", "4-2-3-1", "3-4-1-2", "4-3-3", "4-2-3-1", "3-4-1-2"]
        opponents = ["t2", "t3", "t4", "t5", "t6", "t2", "t3", "t4"]
        for idx in range(8):
            is_home = idx < 4
            opp = opponents[idx]
            shape = shapes_seq[idx]
            day = f"2026-09-{10 + idx * 2:02d}"
            if is_home:
                # 4 strong home wins (2-0 each, xG 1.8 - 0.8)
                fx = {
                    "id": f"fx_u_{idx}",
                    "date": day,
                    "matchday": idx + 1,
                    "leagueId": "lg1",
                    "homeTeamId": "t1",
                    "awayTeamId": opp,
                    "played": True,
                    "homeScore": 2,
                    "awayScore": 0,
                    "xg": [180, 80],
                    "homeStats": {"possession": 58, "shots": 14, "shotsOnTarget": 6},
                    "awayStats": {"possession": 42, "shots": 7, "shotsOnTarget": 3},
                    "openingBoard": {"home": {"withBall": shape}},
                    "playerRatings": {"p1": 7.4},
                    "events": [{"minute": 25, "type": "GOAL", "teamId": "t1"}, {"minute": 60, "type": "GOAL", "teamId": "t1"}],
                }
            else:
                # 4 away losses (1-3 each, user leads early then collapses with late goal & bad save rate)
                fx = {
                    "id": f"fx_u_{idx}",
                    "date": day,
                    "matchday": idx + 1,
                    "leagueId": "lg1",
                    "homeTeamId": opp,
                    "awayTeamId": "t1",
                    "played": True,
                    "homeScore": 3,
                    "awayScore": 1,
                    "xg": [110, 160],
                    "homeStats": {"possession": 46, "shots": 9, "shotsOnTarget": 4},
                    "awayStats": {"possession": 54, "shots": 13, "shotsOnTarget": 5},
                    "openingBoard": {"away": {"withBall": shape}},
                    "playerRatings": {"p1": 5.8},
                    "events": [
                        {"minute": 15, "type": "GOAL", "teamId": "t1"},
                        {"minute": 40, "type": "GOAL", "teamId": opp},
                        {"minute": 62, "type": "GOAL", "teamId": opp},
                        {"minute": 82, "type": "GOAL", "teamId": opp},
                    ],
                }
            fixtures.append(fx)

        # Peer matches so other teams have higher league-average save rates (~80%+)
        for m_idx, (h_id, a_id) in enumerate([("t2", "t3"), ("t4", "t5"), ("t6", "t2"), ("t3", "t4"), ("t5", "t6")]):
            fixtures.append({
                "id": f"fx_p_{m_idx}",
                "date": f"2026-09-{11 + m_idx * 2:02d}",
                "matchday": m_idx + 1,
                "leagueId": "lg1",
                "homeTeamId": h_id,
                "awayTeamId": a_id,
                "played": True,
                "homeScore": 1,
                "awayScore": 0,
                "xg": [100, 90],
                "homeStats": {"possession": 50, "shots": 10, "shotsOnTarget": 6},
                "awayStats": {"possession": 50, "shots": 9, "shotsOnTarget": 5},
            })
        career["fixtures"] = fixtures

        path = self.save_path.parent / "season_diag.wlf"
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(save, fh)

        d = extract_wlf.extract_digest(path, include_spoilers=False)

        # Tactical contradictions fire cleanly
        tflags = "\n".join(d["tactics"]["tacticalFlags"])
        self.assertIn("Tactical Exposure: HIGH line paired with MID pressing", tflags)
        self.assertIn("Flank Exposure: HIGH defensive line with both fullbacks on attack", tflags)
        self.assertIn("Style Clash: PRESS identity paired with SLOW positional build-up", tflags)
        self.assertEqual(d["tactics"]["defencePlan"], "HIGH_BLOCK")

        # Season diagnostics numbers
        sd = d["seasonDiagnostics"]
        self.assertIsNotNone(sd)
        self.assertEqual(sd["played"], 8)
        self.assertEqual(sd["leagueSize"], 6)
        self.assertEqual(sd["gf"], 12)
        self.assertEqual(sd["ga"], 12)
        self.assertAlmostEqual(sd["xGF"], 13.6, places=1)
        self.assertAlmostEqual(sd["xGA"], 7.6, places=1)
        self.assertAlmostEqual(sd["gaDiff"], 4.4, places=1)

        # Shot-stopping & GK breakdown
        ss = sd["shotStopping"]
        self.assertEqual(ss["sotAgainst"], 28)
        self.assertAlmostEqual(ss["saveRatePct"], 57.1, places=1)
        self.assertIsNotNone(ss["leagueAvgSaveRatePct"])
        self.assertGreater(ss["leagueAvgSaveRatePct"], ss["saveRatePct"] + 5.0)
        self.assertEqual(len(ss["goalkeepers"]), 1)
        self.assertEqual(ss["goalkeepers"][0]["name"], "Alex Keeper")
        self.assertEqual(ss["goalkeepers"][0]["matches"], 8)

        # Streaks, variance, splits & formation churn
        self.assertEqual(sd["streaks"]["longestWin"], 4)
        self.assertEqual(sd["streaks"]["longestWinless"], 4)
        self.assertEqual(sd["streaks"]["blownLeads"], 4)
        self.assertEqual(sd["streaks"]["wonXgNoWin"], 4)
        self.assertEqual(sd["streaks"]["wonXgLost"], 4)
        self.assertEqual(sd["streaks"]["lateGoalsConceded"], 4)
        self.assertEqual(sd["homeAway"]["home"]["ppg"], 3.0)
        self.assertEqual(sd["homeAway"]["away"]["ppg"], 0.0)
        self.assertIsNotNone(sd["vsTiers"])
        self.assertEqual(sd["formations"]["switchCount"], 7)
        self.assertEqual(len(sd["formations"]["breakdown"]), 3)

        # All 3 performance flags & action items fire
        pflags = "\n".join(sd["flags"])
        self.assertIn("Shot-Stopping Leak:", pflags)
        self.assertIn("Away Vulnerability:", pflags)
        self.assertIn("Formation Churn:", pflags)
        action_ids = {a["id"] for a in d["actionItems"]}
        self.assertIn("tac:high-line-mid-press", action_ids)
        self.assertIn("tac:high-line-attack-fbs", action_ids)
        self.assertIn("tac:style-slider-clash", action_ids)
        self.assertIn("perf:save-rate-leak", action_ids)
        self.assertIn("perf:away-collapse", action_ids)
        self.assertIn("perf:formation-churn", action_ids)

        # Summary & HTML include the new sections
        md = extract_wlf.format_markdown_summary(d)
        self.assertIn("## Season Performance Diagnostics", md)
        html_out = render_dashboard.render_html(d)
        self.assertIn('data-el="pulse-diagnostics"', html_out)
        self.assertIn("Formation Stability", html_out)

    def test_release_version_and_changelog_extraction(self) -> None:
        scripts_dir = REPO_ROOT / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        import extract_release_notes  # noqa: E402

        version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        notes = extract_release_notes.extract_notes(version, changelog)
        self.assertTrue(len(notes.strip()) > 0)
        self.assertIn("###", notes)

        title = extract_release_notes.extract_title(version, changelog)
        self.assertTrue(title.startswith(f"v{version}"))
        gh_notes = extract_release_notes.format_github_notes(version, changelog)
        self.assertIn("Web App (Drag & Drop)", gh_notes)
        self.assertIn("python3 wlf.py --out local/digest.json --html", gh_notes)
        prev_tag = extract_release_notes.find_previous_tag(version, changelog)
        if prev_tag:
            self.assertIn(f"{prev_tag}...v{version}", gh_notes)


if __name__ == "__main__":
    unittest.main()
