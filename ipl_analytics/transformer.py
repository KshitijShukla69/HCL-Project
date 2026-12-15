"""Pure-Python Cricsheet delivery cleaner and Star Schema builder."""

from __future__ import annotations

from collections import defaultdict
import csv
import json
from pathlib import Path
from typing import Any, Iterable

from .config import (
    BOWLER_WICKET_KINDS,
    TEAM_SHORT_CODES,
    classify_phase,
    parse_season_year,
    resolve_franchise,
    standardize_team,
    standardize_venue,
)
from .ingestion import parse_match_metadata

EXTRA_COLUMNS = ("wides", "noballs", "byes", "legbyes", "penalty", "non_boundary")


def _safe_int(val: Any, default: int = 0) -> tuple[int, bool]:
    """Convert raw CSV numeric strings (including '1.0' or empty) to int, returning (value, was_null)."""
    if val is None:
        return default, True
    if isinstance(val, bool):
        return int(val), False
    if isinstance(val, (int, float)):
        if val != val:  # NaN check
            return default, True
        return int(val), False
    text = str(val).strip()
    low = text.lower()
    if not text or low in {"na", "nan", "none", "null"}:
        return default, True
    if low == "true":
        return 1, False
    if low == "false":
        return 0, False
    try:
        return int(float(text)), False
    except ValueError:
        return default, True


def _clean_text(val: Any) -> str | None:
    if val is None:
        return None
    text = str(val).strip()
    if not text or text.lower() in {"nan", "none", "null"}:
        return None
    return text


def clean_delivery_rows(
    raw_rows: Iterable[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Clean raw Cricsheet delivery rows and compute data quality audit metrics."""
    raw_count = 0
    raw_matches: set[int] = set()
    raw_venues: set[str] = set()
    raw_teams: set[str] = set()
    raw_seasons: set[str] = set()
    seen_keys: set[tuple[Any, ...]] = set()
    duplicate_count = 0
    null_counts = {col: 0 for col in EXTRA_COLUMNS}

    cleaned: list[dict[str, Any]] = []
    clean_venues: set[str] = set()
    clean_teams: set[str] = set()
    super_over_count = 0
    non_boundary_count = 0
    retired_hurt_count = 0
    retired_out_count = 0
    negative_runs_count = 0

    for row in raw_rows:
        raw_count += 1
        match_id, _ = _safe_int(row.get("match_id"))
        season_raw = str(row.get("season", "")).strip()
        venue_raw = str(row.get("venue", "")).strip()
        bat_team_raw = str(row.get("batting_team", "")).strip()
        bowl_team_raw = str(row.get("bowling_team", "")).strip()
        innings_val, _ = _safe_int(row.get("innings"))
        ball_raw = str(row.get("ball", "0.0")).strip()
        striker = str(row.get("striker", "")).strip()
        non_striker = str(row.get("non_striker", "")).strip()
        bowler = str(row.get("bowler", "")).strip()
        runs_off_bat, _ = _safe_int(row.get("runs_off_bat"))
        extras, _ = _safe_int(row.get("extras"))

        raw_matches.add(match_id)
        if venue_raw:
            raw_venues.add(venue_raw)
        if bat_team_raw:
            raw_teams.add(bat_team_raw)
        if season_raw:
            raw_seasons.add(season_raw)

        dedup_key = (match_id, innings_val, ball_raw, striker, bowler, runs_off_bat, extras)
        if dedup_key in seen_keys:
            duplicate_count += 1
            continue
        seen_keys.add(dedup_key)

        extras_parsed: dict[str, int] = {}
        for col in EXTRA_COLUMNS:
            val_int, was_null = _safe_int(row.get(col), 0)
            if was_null:
                null_counts[col] += 1
            extras_parsed[col] = val_int

        if "." in ball_raw:
            over_part, ball_part = ball_raw.split(".", maxsplit=1)
            over_num = int(over_part)
            ball_in_over = int(ball_part)
        else:
            over_num = int(ball_raw)
            ball_in_over = 0

        batting_team = standardize_team(bat_team_raw) or ""
        bowling_team = standardize_team(bowl_team_raw) or ""
        venue = standardize_venue(venue_raw)
        season_year = parse_season_year(season_raw)

        is_super_over = 1 if innings_val > 2 else 0
        match_phase = classify_phase(over_num, innings_val)
        is_legal_ball = 1 if (extras_parsed["wides"] == 0 and extras_parsed["noballs"] == 0) else 0
        is_batter_ball = 1 if extras_parsed["wides"] == 0 else 0

        wicket_type = _clean_text(row.get("wicket_type"))
        player_dismissed = _clean_text(row.get("player_dismissed"))
        is_bowler_wicket = 1 if (wicket_type in BOWLER_WICKET_KINDS) else 0

        super_over_count += is_super_over
        non_boundary_count += extras_parsed["non_boundary"]
        if wicket_type == "retired hurt":
            retired_hurt_count += 1
        elif wicket_type == "retired out":
            retired_out_count += 1
        if runs_off_bat < 0:
            negative_runs_count += 1

        clean_venues.add(venue)
        clean_teams.add(batting_team)

        cleaned.append(
            {
                "delivery_id": len(cleaned) + 1,
                "match_id": match_id,
                "season_label": season_raw,
                "season_year": season_year,
                "inning": innings_val,
                "over_num": over_num,
                "ball_in_over": ball_in_over,
                "match_phase": match_phase,
                "is_super_over": is_super_over,
                "venue": venue,
                "batting_team": batting_team,
                "bowling_team": bowling_team,
                "striker": striker,
                "non_striker": non_striker,
                "bowler": bowler,
                "runs_off_bat": runs_off_bat,
                "extras": extras,
                "wides": extras_parsed["wides"],
                "noballs": extras_parsed["noballs"],
                "byes": extras_parsed["byes"],
                "legbyes": extras_parsed["legbyes"],
                "penalty": extras_parsed["penalty"],
                "non_boundary": extras_parsed["non_boundary"],
                "is_legal_ball": is_legal_ball,
                "is_batter_ball": is_batter_ball,
                "is_bowler_wicket": is_bowler_wicket,
                "wicket_type": wicket_type,
                "player_dismissed": player_dismissed,
            }
        )

    qa = {
        "raw_delivery_rows": raw_count,
        "raw_match_count": len(raw_matches),
        "raw_venue_count": len(raw_venues),
        "raw_team_count": len(raw_teams),
        "raw_season_labels": sorted(raw_seasons),
        "duplicate_delivery_rows_found": duplicate_count,
        "null_counts_coerced_to_zero": null_counts,
        "clean_delivery_rows": len(cleaned),
        "super_over_deliveries": super_over_count,
        "clean_venue_count": len(clean_venues),
        "clean_team_count": len(clean_teams),
        "non_boundary_fours_or_sixes": non_boundary_count,
        "retired_hurt_events": retired_hurt_count,
        "retired_out_events": retired_out_count,
        "negative_runs_found": negative_runs_count,
    }
    return cleaned, qa


def build_star_schema(
    matches: list[dict[str, Any]],
    deliveries: list[dict[str, Any]],
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Construct all 5 dimension tables and 3 fact tables with surrogate keys."""
    # 1. DIM_SEASON
    season_counts: dict[tuple[str, int], int] = defaultdict(int)
    for m in matches:
        season_counts[(m["season_label"], m["season_year"])] += 1
    sorted_seasons = sorted(season_counts.keys(), key=lambda x: (x[1], x[0]))
    dim_season = [
        {
            "season_key": idx,
            "season_label": label,
            "season_year": year,
            "match_count": season_counts[(label, year)],
        }
        for idx, (label, year) in enumerate(sorted_seasons, start=1)
    ]
    season_map = {row["season_label"]: row["season_key"] for row in dim_season}

    # 2. DIM_VENUE
    venue_city: dict[str, str | None] = {}
    for m in matches:
        v = m["venue"]
        if v and v not in venue_city:
            venue_city[v] = m["city"]
    dim_venue = [
        {
            "venue_key": idx,
            "venue_name": v,
            "city": venue_city[v],
        }
        for idx, v in enumerate(sorted(venue_city.keys()), start=1)
    ]
    venue_map = {row["venue_name"]: row["venue_key"] for row in dim_venue}

    # 3. DIM_TEAM
    team_names: set[str] = set()
    for d in deliveries:
        team_names.add(d["batting_team"])
        team_names.add(d["bowling_team"])
    for m in matches:
        if m["team1"]:
            team_names.add(m["team1"])
        if m["team2"]:
            team_names.add(m["team2"])
    dim_team = [
        {
            "team_key": idx,
            "team_name": name,
            "team_short_code": TEAM_SHORT_CODES.get(name, name[:3].upper()),
            "canonical_franchise": resolve_franchise(name),
        }
        for idx, name in enumerate(sorted(team_names), start=1)
    ]
    team_map = {row["team_name"]: row["team_key"] for row in dim_team}

    # 4. DIM_PLAYER
    bat_balls: dict[str, int] = defaultdict(int)
    bowl_balls: dict[str, int] = defaultdict(int)
    debut_year: dict[str, int] = {}
    last_year: dict[str, int] = {}

    for d in deliveries:
        yr = d["season_year"]
        for p in (d["striker"], d["non_striker"], d["bowler"]):
            if p not in debut_year or yr < debut_year[p]:
                debut_year[p] = yr
            if p not in last_year or yr > last_year[p]:
                last_year[p] = yr
        if d["is_super_over"] == 0:
            bat_balls[d["striker"]] += d["is_batter_ball"]
            bowl_balls[d["bowler"]] += d["is_legal_ball"]

    def _infer_role(player_name: str) -> str:
        bf = bat_balls.get(player_name, 0)
        bb = bowl_balls.get(player_name, 0)
        if bf >= 240 and bb >= 240 and (min(bf, bb) / max(bf, bb)) >= 0.20:
            return "All-Rounder"
        if bb > bf:
            return "Bowler"
        return "Batter"

    dim_player = [
        {
            "player_key": idx,
            "player_name": name,
            "primary_role": _infer_role(name),
            "debut_season": debut_year[name],
            "last_season": last_year[name],
        }
        for idx, name in enumerate(sorted(debut_year.keys()), start=1)
    ]
    player_map = {row["player_name"]: row["player_key"] for row in dim_player}

    # 5. DIM_MATCH
    dim_match = [
        {
            "match_id": m["match_id"],
            "season_key": season_map[m["season_label"]],
            "venue_key": venue_map[m["venue"]],
            "match_date": m["match_date"],
            "team1_key": team_map[m["team1"]],
            "team2_key": team_map[m["team2"]],
            "toss_winner_key": team_map.get(m["toss_winner"]) if m["toss_winner"] else None,
            "toss_decision": m["toss_decision"],
            "winner_key": team_map.get(m["winner"]) if m["winner"] else None,
            "result_type": m["result_type"],
            "win_margin": m["win_margin"],
            "player_of_match": m["player_of_match"],
            "is_no_result": m["is_no_result"],
        }
        for m in matches
    ]

    # 6. FACT_DELIVERIES + aggregate regular innings stats for Batting & Bowling Facts
    fact_deliveries: list[dict[str, Any]] = []
    # Keys: (match_id, season_key, inning, bat_team_key, bowl_team_key, player_key)
    first_seen: dict[tuple[int, int, int, int, int, int], int] = {}
    bat_stats: dict[tuple[int, int, int], list[int]] = defaultdict(lambda: [0, 0, 0, 0, 0])
    dismissed_set: set[tuple[int, int, int]] = set()
    # Bowling key: (match_id, season_key, inning, bowl_team_key, bat_team_key, player_key)
    bowl_stats: dict[tuple[int, int, int, int, int, int], list[int]] = defaultdict(
        lambda: [0, 0, 0, 0, 0, 0]
    )

    for d in deliveries:
        s_key = season_map[d["season_label"]]
        bat_t_key = team_map[d["batting_team"]]
        bowl_t_key = team_map[d["bowling_team"]]
        striker_k = player_map[d["striker"]]
        non_striker_k = player_map[d["non_striker"]]
        bowler_k = player_map[d["bowler"]]
        dismissed_k = player_map.get(d["player_dismissed"]) if d["player_dismissed"] else None

        fact_deliveries.append(
            {
                "delivery_id": d["delivery_id"],
                "match_id": d["match_id"],
                "season_key": s_key,
                "inning": d["inning"],
                "over_num": d["over_num"],
                "ball_in_over": d["ball_in_over"],
                "match_phase": d["match_phase"],
                "is_super_over": d["is_super_over"],
                "batting_team_key": bat_t_key,
                "bowling_team_key": bowl_t_key,
                "striker_key": striker_k,
                "non_striker_key": non_striker_k,
                "bowler_key": bowler_k,
                "runs_off_bat": d["runs_off_bat"],
                "extras": d["extras"],
                "wides": d["wides"],
                "noballs": d["noballs"],
                "byes": d["byes"],
                "legbyes": d["legbyes"],
                "penalty": d["penalty"],
                "is_legal_ball": d["is_legal_ball"],
                "is_batter_ball": d["is_batter_ball"],
                "is_bowler_wicket": d["is_bowler_wicket"],
                "wicket_type": d["wicket_type"],
                "dismissed_player_key": dismissed_k,
            }
        )

        if d["is_super_over"] == 1:
            continue

        mid = d["match_id"]
        inn = d["inning"]
        did = d["delivery_id"]

        for p_key in (striker_k, non_striker_k):
            app_key = (mid, s_key, inn, bat_t_key, bowl_t_key, p_key)
            if app_key not in first_seen:
                first_seen[app_key] = did

        bs = bat_stats[(mid, inn, striker_k)]
        runs = d["runs_off_bat"]
        is_nb = d["non_boundary"]
        is_bb = d["is_batter_ball"]
        bs[0] += runs
        bs[1] += is_bb
        if runs == 4 and is_nb == 0:
            bs[2] += 1
        if runs == 6 and is_nb == 0:
            bs[3] += 1
        if runs == 0 and is_bb == 1:
            bs[4] += 1

        if dismissed_k is not None and d["wicket_type"] != "retired hurt":
            dismissed_set.add((mid, inn, dismissed_k))

        conceded = runs + d["wides"] + d["noballs"]
        bw = bowl_stats[(mid, s_key, inn, bowl_t_key, bat_t_key, bowler_k)]
        bw[0] += d["is_legal_ball"]
        bw[1] += conceded
        bw[2] += d["is_bowler_wicket"]
        if d["is_legal_ball"] == 1 and conceded == 0:
            bw[3] += 1
        if d["wides"] > 0:
            bw[4] += 1
        if d["noballs"] > 0:
            bw[5] += 1

    # 7. FACT_MATCH_BATTING
    ordered_appearances = sorted(first_seen.items(), key=lambda item: (item[0][0], item[0][2], item[1]))
    pos_counter: dict[tuple[int, int], int] = defaultdict(int)
    fact_match_batting: list[dict[str, Any]] = []
    undefeated_tracker: dict[int, bool] = {}

    for idx, (app_key, _) in enumerate(ordered_appearances, start=1):
        mid, s_key, inn, bat_t_key, bowl_t_key, p_key = app_key
        pos_counter[(mid, inn)] += 1
        runs_scored, balls_faced, fours, sixes, dot_balls = bat_stats.get((mid, inn, p_key), [0, 0, 0, 0, 0])
        is_not_out = 0 if (mid, inn, p_key) in dismissed_set else 1

        if p_key not in undefeated_tracker:
            undefeated_tracker[p_key] = bool(is_not_out)
        else:
            undefeated_tracker[p_key] = undefeated_tracker[p_key] and bool(is_not_out)

        fact_match_batting.append(
            {
                "match_bat_id": idx,
                "match_id": mid,
                "season_key": s_key,
                "inning": inn,
                "batting_team_key": bat_t_key,
                "bowling_team_key": bowl_t_key,
                "player_key": p_key,
                "batting_position": pos_counter[(mid, inn)],
                "runs_scored": runs_scored,
                "balls_faced": balls_faced,
                "fours": fours,
                "sixes": sixes,
                "dot_balls": dot_balls,
                "is_not_out": is_not_out,
                "is_fifty": 1 if 50 <= runs_scored < 100 else 0,
                "is_hundred": 1 if runs_scored >= 100 else 0,
            }
        )

    # 8. FACT_MATCH_BOWLING
    sorted_bowling = sorted(
        bowl_stats.items(),
        key=lambda item: (item[0][0], item[0][2], -item[1][2], item[1][1]),
    )
    fact_match_bowling: list[dict[str, Any]] = []
    for idx, (bw_key, vals) in enumerate(sorted_bowling, start=1):
        mid, s_key, inn, bowl_t_key, bat_t_key, p_key = bw_key
        legal_balls, runs_conceded, wickets_taken, dot_balls_bowled, wides_c, noballs_c = vals
        fact_match_bowling.append(
            {
                "match_bowl_id": idx,
                "match_id": mid,
                "season_key": s_key,
                "inning": inn,
                "bowling_team_key": bowl_t_key,
                "batting_team_key": bat_t_key,
                "player_key": p_key,
                "legal_balls": legal_balls,
                "runs_conceded": runs_conceded,
                "wickets_taken": wickets_taken,
                "dot_balls_bowled": dot_balls_bowled,
                "wides_conceded": wides_c,
                "noballs_conceded": noballs_c,
                "is_four_wickets": 1 if wickets_taken == 4 else 0,
                "is_five_wickets": 1 if wickets_taken >= 5 else 0,
            }
        )

    edge_metrics = {
        "zero_balls_faced_innings": sum(1 for r in fact_match_batting if r["balls_faced"] == 0),
        "zero_balls_dismissed_diamond_ducks": sum(
            1 for r in fact_match_batting if r["balls_faced"] == 0 and r["is_not_out"] == 0
        ),
        "total_not_out_innings": sum(1 for r in fact_match_batting if r["is_not_out"] == 1),
        "undefeated_career_batters": sum(1 for v in undefeated_tracker.values() if v),
        "zero_legal_balls_bowled_innings": sum(
            1 for r in fact_match_bowling if r["legal_balls"] == 0
        ),
        "fact_match_batting_rows": len(fact_match_batting),
        "fact_match_bowling_rows": len(fact_match_bowling),
        "dim_player_count": len(dim_player),
    }

    tables = {
        "dim_season": dim_season,
        "dim_venue": dim_venue,
        "dim_team": dim_team,
        "dim_player": dim_player,
        "dim_match": dim_match,
        "fact_deliveries": fact_deliveries,
        "fact_match_batting": fact_match_batting,
        "fact_match_bowling": fact_match_bowling,
    }
    return tables, edge_metrics


def _write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})


def execute_etl_pipeline(raw_dir: Path, warehouse_dir: Path) -> dict[str, Any]:
    """Run full ETL from raw Cricsheet CSVs into Star Schema CSVs + QA metrics JSON."""
    warehouse_dir.mkdir(parents=True, exist_ok=True)
    all_matches_csv = raw_dir / "all_matches.csv"
    if not all_matches_csv.exists():
        raise FileNotFoundError(
            f"Raw file not found: {all_matches_csv}. Run `python -m ipl_analytics fetch` first."
        )

    matches = parse_match_metadata(raw_dir)
    with all_matches_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        deliveries, qa = clean_delivery_rows(reader)

    tables, edge_metrics = build_star_schema(matches, deliveries)
    qa.update(edge_metrics)

    deliv_runs = sum(r["runs_off_bat"] for r in tables["fact_deliveries"] if r["is_super_over"] == 0)
    bat_runs = sum(r["runs_scored"] for r in tables["fact_match_batting"])
    if deliv_runs != bat_runs:
        raise AssertionError(f"Reconciliation failure: deliveries={deliv_runs} != batting={bat_runs}")
    qa["total_bat_runs_reconciled"] = bat_runs

    for name, rows in tables.items():
        _write_csv(rows, warehouse_dir / f"{name}.csv")

    (warehouse_dir / "data_quality_metrics.json").write_text(
        json.dumps(qa, indent=2), encoding="utf-8"
    )
    return qa
