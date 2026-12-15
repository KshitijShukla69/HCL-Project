"""Cricsheet archive downloader and match-level metadata parser."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any
import urllib.request
import zipfile

from .config import (
    CRICSHEET_ZIP_URL,
    parse_season_year,
    standardize_team,
    standardize_venue,
)


def fetch_cricsheet_archive(raw_dir: Path, force: bool = False) -> Path:
    """Download and unpack the official Cricsheet IPL CSV2 zip archive."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    archive_path = raw_dir / "ipl_male_csv2.zip"

    if force or not archive_path.exists():
        print(f"Downloading Cricsheet IPL archive from {CRICSHEET_ZIP_URL} ...")
        req = urllib.request.Request(
            CRICSHEET_ZIP_URL,
            headers={"User-Agent": "IPL-Pulse-Analytics/2.0"},
        )
        with urllib.request.urlopen(req, timeout=90) as resp, archive_path.open("wb") as out:
            while chunk := resp.read(256 * 1024):
                out.write(chunk)
        size_mb = archive_path.stat().st_size / (1024 * 1024)
        print(f"Saved {archive_path} ({size_mb:.2f} MB)")
    else:
        print(f"Using cached archive at {archive_path}")

    with zipfile.ZipFile(archive_path, "r") as zf:
        zf.extractall(raw_dir)
        print(f"Extracted {len(zf.namelist())} files into {raw_dir}")

    return raw_dir


def parse_match_metadata(raw_dir: Path) -> list[dict[str, Any]]:
    """Parse all `<match_id>_info.csv` files into normalized match metadata dicts."""
    matches: list[dict[str, Any]] = []
    for info_file in sorted(raw_dir.glob("*_info.csv")):
        match_id = int(info_file.stem.replace("_info", ""))
        teams: list[str] = []
        rec: dict[str, Any] = {
            "match_id": match_id,
            "season_label": None,
            "season_year": None,
            "match_date": None,
            "city": None,
            "venue": None,
            "team1": None,
            "team2": None,
            "toss_winner": None,
            "toss_decision": None,
            "winner": None,
            "result_type": "normal",
            "win_margin": None,
            "player_of_match": None,
            "is_no_result": 0,
        }

        with info_file.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.reader(fh):
                if len(row) < 3 or row[0] != "info":
                    continue
                key = row[1].strip()
                val = row[2].strip()
                if key == "team":
                    t = standardize_team(val)
                    if t:
                        teams.append(t)
                elif key == "season":
                    rec["season_label"] = val
                    rec["season_year"] = parse_season_year(val)
                elif key == "date":
                    rec["match_date"] = val.replace("/", "-")
                elif key == "city":
                    rec["city"] = val
                elif key == "venue":
                    rec["venue"] = standardize_venue(val)
                elif key == "toss_winner":
                    rec["toss_winner"] = standardize_team(val)
                elif key == "toss_decision":
                    rec["toss_decision"] = val
                elif key == "winner":
                    rec["winner"] = standardize_team(val)
                elif key == "winner_runs":
                    rec["result_type"] = "runs"
                    rec["win_margin"] = int(val)
                elif key == "winner_wickets":
                    rec["result_type"] = "wickets"
                    rec["win_margin"] = int(val)
                elif key == "outcome":
                    low = val.lower()
                    if low in {"no result", "abandoned"}:
                        rec["is_no_result"] = 1
                        rec["result_type"] = low
                    elif low == "tie":
                        rec["result_type"] = "tie"
                elif key == "eliminator":
                    rec["winner"] = standardize_team(val)
                    rec["result_type"] = "tie (super over)"
                elif key == "player_of_match":
                    rec["player_of_match"] = val

        rec["team1"] = teams[0] if len(teams) > 0 else None
        rec["team2"] = teams[1] if len(teams) > 1 else None
        matches.append(rec)

    matches.sort(key=lambda m: (m["match_date"] or "", m["match_id"]))
    return matches
