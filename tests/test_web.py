#!/usr/bin/env python3
"""Zero-dependency Node parity and browser extractor tests for WLF Manager web app."""

from __future__ import annotations

import base64
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / ".agents/skills/wlf-season-planner/scripts"
ASSETS_DIR = SCRIPTS_DIR / "assets"
WEB_DIR = REPO_ROOT / "web"

for p in (SCRIPTS_DIR, REPO_ROOT / "tests", REPO_ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_pages  # noqa: E402
import extract_wlf  # noqa: E402
from test_mvp import make_sample_save  # noqa: E402


def _encode_leb128(value: int) -> bytes:
    out = bytearray()
    n = value
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            break
    return bytes(out)


def _make_indexeddb_blob(payload_dict: dict) -> bytes:
    raw = json.dumps(payload_dict, ensure_ascii=False).encode("utf-8")
    compressor = zlib.compressobj(level=6, method=zlib.DEFLATED, wbits=-15)
    compressed = compressor.compress(raw) + compressor.flush()
    header = b"\x00wlfRawDeflateUtf8\x00\x22\x04data\x42" + _encode_leb128(len(compressed))
    return header + compressed + b"\x00\x00"


def _make_snappy_wlfjson_blob(payload_dict: dict) -> bytes:
    raw_json = json.dumps(payload_dict, ensure_ascii=False).encode("utf-8")
    v8_buf = b'\xff\x15\xfe\x00\xff\x10o"\x07wlfJson"' + _encode_leb128(len(raw_json)) + raw_json + b"{\x01"
    snappy = bytearray(_encode_leb128(len(v8_buf)))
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
    return b"\xff\x11\x02" + bytes(snappy)


class TestWlfWebExtractor(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.node_path = shutil.which("node")
        if not cls.node_path:
            if os.environ.get("CI", "").lower() == "true":
                raise AssertionError("Node.js is required in CI to run web parity tests.")
            raise unittest.SkipTest("Node.js not installed locally; skipping JS parity tests.")

    def _run_node(self, script: str, payload: dict | str) -> subprocess.CompletedProcess[str]:
        stdin_text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        return subprocess.run(
            [self.node_path, "-e", script],
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def _run_js_extract(
        self,
        raw_bytes: bytes,
        *,
        decode_options: dict | None = None,
        extract_options: dict | None = None,
    ) -> dict:
        runner = f"""
const fs = require('fs');
const ext = require({json.dumps(str(WEB_DIR / "wlf-extractor.js"))});
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
(async () => {{
  try {{
    const buf = Buffer.from(input.b64, 'base64');
    const decoded = await ext.decodeSaveBuffer(buf, input.decodeOptions || {{}});
    if (decoded.isDigest) {{
      process.stdout.write(JSON.stringify({{ ok: true, isDigest: true, sourceKind: decoded.sourceKind, digest: decoded.digest }}));
      return;
    }}
    const opts = Object.assign({{ sourceKind: decoded.sourceKind }}, input.extractOptions || {{}});
    const digest = ext.extractDigestFromRoot(decoded.root, opts);
    process.stdout.write(JSON.stringify({{ ok: true, isDigest: false, sourceKind: decoded.sourceKind, digest }}));
  }} catch (err) {{
    process.stdout.write(JSON.stringify({{ ok: false, error: err && err.message ? err.message : String(err) }}));
  }}
}})();
"""
        proc = self._run_node(
            runner,
            {
                "b64": base64.b64encode(raw_bytes).decode("ascii"),
                "decodeOptions": decode_options or {},
                "extractOptions": extract_options or {},
            },
        )
        self.assertEqual(proc.returncode, 0, msg=f"Node execution failed: {proc.stderr}")
        return json.loads(proc.stdout)

    def test_js_syntax_valid(self) -> None:
        for js_path in (ASSETS_DIR / "dashboard.js", WEB_DIR / "wlf-extractor.js", WEB_DIR / "app.js"):
            src = js_path.read_text(encoding="utf-8")
            proc = self._run_node("new Function(require('fs').readFileSync(0, 'utf8'));", src)
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"JS syntax error in {js_path}: {proc.stderr}",
            )

    def test_parity_gzip_wlf_spoiler_free_and_redacted(self) -> None:
        sample = make_sample_save()
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "career.wlf"
            raw_gz = gzip.compress(json.dumps(sample, ensure_ascii=False).encode("utf-8"))
            save_path.write_bytes(raw_gz)

            py_digest = extract_wlf.extract_digest(save_path, include_spoilers=False, redact=False)
            js_res = self._run_js_extract(
                raw_gz,
                extract_options={"includeSpoilers": False, "redact": False, "savePath": str(save_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertFalse(js_res["isDigest"])
            self.assertEqual(js_res["sourceKind"], "cloud")
            self.assertEqual(js_res["digest"], py_digest)

            # Spot-check key invariants on JS digest too
            js_digest = js_res["digest"]
            self.assertEqual([p["name"] for p in js_digest["freeAgentHighlights"]], ["Scouted Free"])
            self.assertEqual(js_digest["youth"]["intakeBoys"][0]["potential"], "78-88")
            self.assertIsNone(js_digest["preseason"]["friendlyOffers"][0]["opponentAvgOVR"])
            self.assertIn("Fatigue: Chris Center at 0% energy", "\n".join(js_digest["tactics"]["tacticalFlags"]))
            self.assertIn("Third Portiere", {s["name"] for s in js_digest["marketAudit"]["sellCandidates"]})
            self.assertEqual(js_digest["finances"]["lastSeasonAttendance"]["season"], 2025)

            # Redacted parity
            py_redacted = extract_wlf.extract_digest(save_path, include_spoilers=False, redact=True)
            js_redacted = self._run_js_extract(
                raw_gz,
                extract_options={"includeSpoilers": False, "redact": True, "savePath": str(save_path)},
            )
            self.assertTrue(js_redacted["ok"], msg=js_redacted)
            self.assertEqual(js_redacted["digest"], py_redacted)
            self.assertEqual(js_redacted["digest"]["manager"]["name"], "Manager")
            self.assertEqual(js_redacted["digest"]["meta"]["savePath"], "career.wlf")

    def test_parity_plain_json_save(self) -> None:
        sample = make_sample_save()
        raw_json = json.dumps(sample, ensure_ascii=False).encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "career.json"
            json_path.write_bytes(raw_json)

            py_digest = extract_wlf.extract_digest(json_path, include_spoilers=False)
            js_res = self._run_js_extract(
                raw_json,
                extract_options={"includeSpoilers": False, "savePath": str(json_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["sourceKind"], "json")
            self.assertEqual(js_res["digest"], py_digest)

    def test_parity_indexeddb_raw_deflate_blob(self) -> None:
        sample = make_sample_save()
        career_only = dict(sample["career"])
        career_only["schemaVersion"] = 1
        blob_bytes = _make_indexeddb_blob(career_only)
        with tempfile.TemporaryDirectory() as tmp:
            blob_path = Path(tmp) / "12"
            blob_path.write_bytes(blob_bytes)
            # Set exact integer mtime so Python isoformat() and JS formatUtcIso() match identically
            mtime_sec = 1760529600  # 2025-10-15T12:00:00+00:00
            os.utime(blob_path, (mtime_sec, mtime_sec))

            py_digest = extract_wlf.extract_digest(blob_path, include_spoilers=False)
            js_res = self._run_js_extract(
                blob_bytes,
                decode_options={"lastModified": mtime_sec * 1000},
                extract_options={"includeSpoilers": False, "savePath": str(blob_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["sourceKind"], "indexeddb-live")
            self.assertEqual(js_res["digest"], py_digest)

        # Also test IndexedDB blob wrapping a full {format, career} object
        wrapped_blob = _make_indexeddb_blob(sample)
        with tempfile.TemporaryDirectory() as tmp:
            blob_path = Path(tmp) / "13"
            blob_path.write_bytes(wrapped_blob)
            py_digest = extract_wlf.extract_digest(blob_path, include_spoilers=False)
            js_res = self._run_js_extract(
                wrapped_blob,
                extract_options={"includeSpoilers": False, "savePath": str(blob_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["sourceKind"], "gzip-json")
            self.assertEqual(js_res["digest"], py_digest)

    def test_parity_snappy_wlfjson_cups_and_new_tactical_flags(self) -> None:
        sample = make_sample_save()
        career = sample["career"]
        career["schemaVersion"] = 63
        career["teams"].append({"id": "t3", "name": "Old Opponent FC", "country": "ENG", "leagueId": "lg1"})
        career["playersMap"]["t3"] = [{"id": "old_opp_1", "name": "Stale Target", "rating": 70}]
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
                        "events": [{"minute": 62, "type": "GOAL", "teamId": "t3"}],
                        "playerRatings": {"p1": 5.7, "p10": 6.8},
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
        career["teams"][0]["styleFit"] = {"style": "PRESS", "fit": 0.225, "planBStyle": "POSSESSION", "planBFit": 0.88}
        career["playersMap"]["t1"][4]["morale"] = 45
        career["tactics"]["slots"][0] = {"role": "GK", "width": 0.5, "depth": 0.02}
        career["tactics"]["slots"][7] = {"role": "LW", "width": 0.14, "depth": 0.40}
        career["tactics"]["outSlots"] = [dict(s) for s in career["tactics"]["slots"]]
        career["tactics"]["outSlots"][7] = {"role": "RW", "width": 0.86, "depth": 0.40}
        career["tactics"]["captainId"] = "p14"
        career["tactics"]["opposition"] = {"old_opp_1": {"mark": "TIGHT"}}

        blob_bytes = _make_snappy_wlfjson_blob(career)
        with tempfile.TemporaryDirectory() as tmp:
            blob_path = Path(tmp) / "da2"
            blob_path.write_bytes(blob_bytes)
            mtime_sec = 1760529600
            os.utime(blob_path, (mtime_sec, mtime_sec))

            py_digest = extract_wlf.extract_digest(blob_path, include_spoilers=False)
            js_res = self._run_js_extract(
                blob_bytes,
                decode_options={"lastModified": mtime_sec * 1000},
                extract_options={"includeSpoilers": False, "savePath": str(blob_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["sourceKind"], "indexeddb-live")
            self.assertEqual(js_res["digest"], py_digest)

        # Incremental careerBook delta blobs are rejected cleanly instead of crashing
        delta_blob = _make_snappy_wlfjson_blob({
            "careerBook": "book:1",
            "userTeamId": "t1",
            "teams": ["t1", "t2"],
            "careerDelta": {"teams": {}},
        })
        delta_res = self._run_js_extract(delta_blob)
        self.assertFalse(delta_res["ok"])
        self.assertIn("careerBook", delta_res["error"])

    def test_parity_wave1_matchday_loans_setpieces_and_training(self) -> None:
        sample = make_sample_save()
        career = sample["career"]
        team = career["teams"][0]
        squad = career["playersMap"]["t1"]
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
        squad[1]["isLoan"] = True
        squad[1]["loanFromTeamId"] = "t2"
        squad[1]["loanParentPays"] = 200
        squad[1]["loanEnd"] = "2027-06-30"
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
        squad[2]["energy"] = 95
        squad[2]["injuredWeeks"] = 3
        squad[2]["injury"] = {"type": "hamstring", "until": "2026-11-05", "weeksRemaining": 3, "reinjury": False}
        squad[3]["suspendedMatches"] = 2
        squad[4]["discipline"] = {"lg1": {"yellows": 4, "matchesLeft": 0}}
        squad[5]["abilityProfile"] = {"values": {"crossing": 55, "freeKick": 50, "penalty": 52}}
        squad[6]["abilityProfile"] = {"values": {"crossing": 84, "freeKick": 82, "penalty": 80}}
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

        raw_gz = gzip.compress(json.dumps(sample, ensure_ascii=False).encode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "wave1.wlf"
            save_path.write_bytes(raw_gz)
            py_digest = extract_wlf.extract_digest(save_path, include_spoilers=False)
            js_res = self._run_js_extract(
                raw_gz,
                extract_options={"includeSpoilers": False, "savePath": str(save_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["digest"], py_digest)

    def test_parity_wave2_loans_shortlist_scouting_and_promises(self) -> None:
        sample = make_sample_save()
        career = sample["career"]
        squad = career["playersMap"]["t1"]
        squad[9]["isLoan"] = True
        squad[9]["loanFromTeamId"] = "t2"
        squad[9]["loanEnd"] = "2027-06-30"
        squad[9]["loanRole"] = "KEY"
        squad[9]["loanFeePaid"] = 250_000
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
        squad[11]["contractClauses"] = {"rolePromise": "STARTER", "appearanceFee": 5000}
        squad[6]["releaseClause"] = {"fee": 800_000}
        squad[7]["settled"] = 68.4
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
            ]
        }

        raw_gz = gzip.compress(json.dumps(sample, ensure_ascii=False).encode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "wave2.wlf"
            save_path.write_bytes(raw_gz)
            py_digest = extract_wlf.extract_digest(save_path, include_spoilers=False)
            js_res = self._run_js_extract(
                raw_gz,
                extract_options={"includeSpoilers": False, "savePath": str(save_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["digest"], py_digest)

    def test_parity_wave3_cashflow_sellons_climate_and_manager(self) -> None:
        sample = make_sample_save()
        career = sample["career"]
        team = career["teams"][0]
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
        career["sellOns"] = [
            {"id": "so1", "holder": "t1", "club": "t2", "playerId": "opp1", "share": 0.2},
            {"id": "so2", "holder": "t2", "club": "t1", "playerId": "p10", "share": 0.15},
        ]
        career["playersMap"]["t2"][0]["value"] = 2_000_000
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
        team["supporters"] = {"anger": 84.6, "board": -20.0, "manager": 45.2, "winless": 6, "form": "LLLLD"}
        team["federation"] = {
            "reports": 3,
            "closedStand": 0,
            "closedDoors": 0,
            "records": [{"date": "2026-09-10", "fine": 6500}],
        }
        career["crowdPending"] = [{"teamId": "t1", "date": "2026-10-14", "level": "A"}]
        career["manager"]["crew"] = {
            "earned": [{"reason": "START", "points": 3}, {"reason": "LICENCE_C", "points": 1}],
            "seats": {"FITNESS": 2, "ANALYSIS": 1},
        }
        career["manager"]["courses"] = {"done": [{"id": "MEDIA"}], "running": []}
        career["manager"]["licence"] = {"level": "A"}
        team["academy"]["deep"] = {"prestige": 65, "school": {"id": "HYBRID", "level": 3}, "specialists": [{"role": "TECH"}], "activeArcs": []}
        team["academy"]["partners"] = [{"town": "123", "since": 2025}]

        raw_gz = gzip.compress(json.dumps(sample, ensure_ascii=False).encode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "wave3.wlf"
            save_path.write_bytes(raw_gz)
            py_digest = extract_wlf.extract_digest(save_path, include_spoilers=False)
            js_res = self._run_js_extract(
                raw_gz,
                extract_options={"includeSpoilers": False, "savePath": str(save_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["digest"], py_digest)

    def test_parity_market_scanner_all_markets_and_fog_of_war(self) -> None:
        sample = make_sample_save()
        career = sample["career"]
        career["teams"][0]["reputation"] = 70.0
        career["teams"][0]["scoutPackage"] = "WORLD"
        career["teams"].append(
            {"id": "t3", "name": "Giant FC", "country": "ENG", "leagueId": "lg1", "reputation": 85.0}
        )
        career["playersMap"]["t2"] = [
            {
                "id": "m_scouted",
                "name": "Scouted RB",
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
            {
                "id": "m_tlisted",
                "name": "Listed RB",
                "age": 25,
                "role": "RB",
                "rating": 78,
                "potential": 83,
                "wage": 700,
                "value": 1_100_000,
                "reputation": 73.0,
                "isTransferListed": True,
                "transferRequest": True,
                "contractEnd": "2027-06-30",
                "matchesPlayed": 8,
                "seasonMinutes": 620,
                "averageRating": 7.2,
            },
            {
                "id": "m_clause_open",
                "name": "Clause Mid",
                "age": 23,
                "role": "CM",
                "rating": 74,
                "potential": 80,
                "wage": 450,
                "value": 1_500_000,
                "reputation": 71.5,
                "releaseClause": {"fee": 1_100_000},
                "contractEnd": "2029-06-30",
                "matchesPlayed": 9,
                "seasonMinutes": 780,
                "averageRating": 7.35,
            },
            {
                "id": "m_open_gem",
                "name": "Open Gem",
                "age": 22,
                "role": "DC",
                "altRoles": ["RB"],
                "rating": 74,
                "potential": 82,
                "wage": 400,
                "value": 1_300_000,
                "reputation": 72.0,
                "contractEnd": "2029-06-30",
                "matchesPlayed": 10,
                "seasonMinutes": 900,
                "goals": 2,
                "assists": 3,
                "averageRating": 7.5,
            },
        ]
        career["playersMap"]["t3"] = [
            {
                "id": "m_loan_opp",
                "name": "Loan Prospect",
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
            }
        ]
        career["shortlist"] = ["m_tlisted"]
        career["watchLists"] = [{"name": "Priority", "ids": ["m_scouted"]}]
        career["scouting"] = {
            "known": {
                "fa1": True,
                "m_scouted": {"since": "2026-09-01", "report": True, "reportedOn": "2026-09-10"},
            },
            "assignments": [{"id": "a1", "country": "ENG", "done": True, "scannedIds": ["m_scouted"]}],
        }
        career["freeAgents"][0]["reputation"] = 69.0
        career["freeAgents"][1]["reputation"] = 70.5
        career["freeAgents"][1]["caps"] = 10

        raw_gz = gzip.compress(json.dumps(sample, ensure_ascii=False).encode("utf-8"))
        for include_spoilers in (False, True):
            with self.subTest(include_spoilers=include_spoilers):
                with tempfile.TemporaryDirectory() as tmp:
                    p = Path(tmp) / "market_scan.wlf"
                    p.write_bytes(raw_gz)
                    py_digest = extract_wlf.extract_digest(
                        p, include_spoilers=include_spoilers, redact=False
                    )
                    js_res = self._run_js_extract(
                        raw_gz,
                        extract_options={
                            "includeSpoilers": include_spoilers,
                            "redact": False,
                            "savePath": str(p),
                        },
                    )
                    self.assertTrue(js_res["ok"], msg=js_res)
                    self.assertEqual(js_res["digest"], py_digest)
                    self.assertGreaterEqual(len(js_res["digest"]["marketScanner"]["candidates"]), 6)

    def test_digest_json_passthrough_and_default_browser_source(self) -> None:
        sample = make_sample_save()
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "career.wlf"
            save_path.write_bytes(gzip.compress(json.dumps(sample).encode("utf-8")))
            py_digest = extract_wlf.extract_digest(save_path, include_spoilers=False)

        digest_bytes = json.dumps(py_digest, ensure_ascii=False).encode("utf-8")
        js_res = self._run_js_extract(digest_bytes)
        self.assertTrue(js_res["ok"], msg=js_res)
        self.assertTrue(js_res["isDigest"])
        self.assertEqual(js_res["digest"], py_digest)

        # Verify default sourceKind in extractDigestFromRoot is "browser-file"
        script = f"""
const ext = require({json.dumps(str(WEB_DIR / "wlf-extractor.js"))});
const root = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const d = ext.extractDigestFromRoot(root);
process.stdout.write(JSON.stringify({{
  sourceKind: d.meta.sourceKind,
  spoilersIncluded: d.meta.spoilersIncluded,
  r1: ext.pyRound(2.5),
  r2: ext.pyRound(3.5),
  r3: ext.pyRound(1.25, 1),
  r4: ext.pyRound(1.35, 1),
}}));
"""
        proc = self._run_node(script, sample)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        res = json.loads(proc.stdout)
        self.assertEqual(res["sourceKind"], "browser-file")
        self.assertFalse(res["spoilersIncluded"])
        self.assertEqual(res["r1"], 2)
        self.assertEqual(res["r2"], 4)
        self.assertEqual(res["r3"], 1.2)
        self.assertEqual(res["r4"], 1.4)

    def test_corrupt_and_unrecognized_file_errors(self) -> None:
        cases = [
            ("empty", b""),
            ("garbage", b"\x00\x01\x02not a wlf save\xff\xfe"),
            ("bad_gzip", b"\x1f\x8b\x08\x00corrupt-gzip-data"),
            ("truncated_idb", b"\x22\x04data\x42\x7fshort"),
            ("wrong_json", json.dumps({"hello": "world"}).encode("utf-8")),
        ]
        for label, raw in cases:
            with self.subTest(case=label):
                res = self._run_js_extract(raw)
                self.assertFalse(res["ok"], msg=f"Expected failure for {label}, got {res}")
                self.assertTrue(len(res["error"]) > 10)

    def test_build_pages_site_and_demo_save(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "_site"
            built = build_pages.build_site(out_dir)
            self.assertEqual(built, out_dir.resolve())

            # Required static outputs exist
            self.assertTrue((out_dir / ".nojekyll").is_file())
            self.assertTrue((out_dir / "index.html").is_file())
            self.assertTrue((out_dir / "demo-save.json").is_file())

            # Canonical skill assets copied byte-for-byte
            for asset_name in ("dashboard.css", "dashboard.js"):
                canonical_bytes = (ASSETS_DIR / asset_name).read_bytes()
                built_bytes = (out_dir / "assets" / asset_name).read_bytes()
                self.assertEqual(
                    built_bytes,
                    canonical_bytes,
                    msg=f"Built asset mismatch for {asset_name}",
                )

            # All local <link href=...> and <script src=...> references resolve & zero external CDNs
            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            asset_refs = re.findall(r"""(?:<link[^>]+href|<script[^>]+src)=["']([^"']+)["']""", html_text)
            self.assertTrue(len(asset_refs) >= 5, msg=f"Unexpected asset refs: {asset_refs}")
            for ref in asset_refs:
                self.assertTrue(ref.startswith("./"), msg=f"Asset reference must be relative './...': {ref}")
                target = (out_dir / ref[2:]).resolve()
                self.assertTrue(target.is_file(), msg=f"Missing referenced asset {ref} -> {target}")

            # Public web UI stays strictly spoiler-free (no spoilers toggle)
            self.assertNotIn("spoilers-toggle", html_text.lower())
            self.assertNotIn("includespoilers: true", (out_dir / "app.js").read_text(encoding="utf-8").lower())

            # Generated demo-save.json extracts cleanly via web/wlf-extractor.js (spoiler-free)
            demo_bytes = (out_dir / "demo-save.json").read_bytes()
            js_res = self._run_js_extract(
                demo_bytes,
                extract_options={"includeSpoilers": False, "savePath": "demo-save.json"},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["digest"]["club"]["name"], "Demo United FC")
            self.assertFalse(js_res["digest"]["meta"]["spoilersIncluded"])
            self.assertEqual(
                [p["name"] for p in js_res["digest"]["freeAgentHighlights"]],
                ["Scouted Free"],
            )

            # Landing page shares dark tactical workbench theme tokens from dashboard.css
            app_css = (out_dir / "app.css").read_text(encoding="utf-8")
            self.assertIn("var(--bg-base)", app_css)
            self.assertIn("var(--bg-surface)", app_css)
            self.assertIn("var(--accent)", app_css)
            self.assertNotIn("--lp-paper", app_css)

    def test_parity_season_diagnostics_and_tactical_contradictions(self) -> None:
        sample = make_sample_save()
        career = sample["career"]
        team = career["teams"][0]
        career["teams"].extend(
            {"id": f"t{i}", "name": f"Club {i}", "country": "ENG", "leagueId": "lg1", "reputation": 70 - i}
            for i in range(3, 7)
        )
        career["leagues"][0]["teams"] = [f"t{i}" for i in range(1, 7)]
        team["styleFit"] = {"style": "PRESS", "fit": 0.95, "planBStyle": "POSSESSION", "planBFit": 0.80}
        career["tactics"]["line"] = "HIGH"
        career["tactics"]["defencePlan"] = "HIGH_BLOCK"
        career["tactics"]["pressing"] = "MID"
        career["tactics"]["tempo"] = "SLOW"
        career["tactics"]["buildUp"] = "SHORT"
        career["tactics"]["attackPlan"] = "POSITIONAL"
        career["tactics"]["slotRoles"][1] = "fullBack.attack"
        career["tactics"]["slotRoles"][4] = "overlapping.attack"

        fixtures = []
        shapes_seq = ["4-3-3", "3-4-1-2", "4-3-3", "4-2-3-1", "3-4-1-2", "4-3-3", "4-2-3-1", "3-4-1-2"]
        opponents = ["t2", "t3", "t4", "t5", "t6", "t2", "t3", "t4"]
        for idx in range(8):
            is_home = idx < 4
            opp = opponents[idx]
            shape = shapes_seq[idx]
            day = f"2026-09-{10 + idx * 2:02d}"
            if is_home:
                fixtures.append({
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
                })
            else:
                fixtures.append({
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
                })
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

        raw_gz = gzip.compress(json.dumps(sample, ensure_ascii=False).encode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "career.wlf"
            save_path.write_bytes(raw_gz)
            py_digest = extract_wlf.extract_digest(save_path, include_spoilers=False)
            js_res = self._run_js_extract(
                raw_gz,
                extract_options={"includeSpoilers": False, "savePath": str(save_path)},
            )
            self.assertTrue(js_res["ok"], msg=js_res)
            self.assertEqual(js_res["digest"], py_digest)
            self.assertEqual(len(js_res["digest"]["seasonDiagnostics"]["flags"]), 3)


if __name__ == "__main__":
    unittest.main()
