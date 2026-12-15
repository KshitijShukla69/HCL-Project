"""SQLite Analytical Warehouse builder, SQL view executor & web bundle exporter."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sqlite3
from typing import Any

from .config import FRANCHISE_PALETTE

SQLITE_DDL = """
DROP TABLE IF EXISTS fact_match_bowling;
DROP TABLE IF EXISTS fact_match_batting;
DROP TABLE IF EXISTS fact_deliveries;
DROP TABLE IF EXISTS dim_match;
DROP TABLE IF EXISTS dim_player;
DROP TABLE IF EXISTS dim_team;
DROP TABLE IF EXISTS dim_venue;
DROP TABLE IF EXISTS dim_season;

CREATE TABLE dim_season (
    season_key INTEGER PRIMARY KEY,
    season_label TEXT NOT NULL UNIQUE,
    season_year INTEGER NOT NULL,
    match_count INTEGER NOT NULL
);

CREATE TABLE dim_venue (
    venue_key INTEGER PRIMARY KEY,
    venue_name TEXT NOT NULL UNIQUE,
    city TEXT
);

CREATE TABLE dim_team (
    team_key INTEGER PRIMARY KEY,
    team_name TEXT NOT NULL UNIQUE,
    team_short_code TEXT NOT NULL,
    canonical_franchise TEXT NOT NULL
);

CREATE TABLE dim_player (
    player_key INTEGER PRIMARY KEY,
    player_name TEXT NOT NULL UNIQUE,
    primary_role TEXT NOT NULL,
    debut_season INTEGER,
    last_season INTEGER
);

CREATE TABLE dim_match (
    match_id INTEGER PRIMARY KEY,
    season_key INTEGER NOT NULL,
    venue_key INTEGER NOT NULL,
    match_date TEXT NOT NULL,
    team1_key INTEGER NOT NULL,
    team2_key INTEGER NOT NULL,
    toss_winner_key INTEGER,
    toss_decision TEXT,
    winner_key INTEGER,
    result_type TEXT,
    win_margin INTEGER,
    player_of_match TEXT,
    is_no_result INTEGER NOT NULL
);

CREATE TABLE fact_deliveries (
    delivery_id INTEGER PRIMARY KEY,
    match_id INTEGER NOT NULL,
    season_key INTEGER NOT NULL,
    inning INTEGER NOT NULL,
    over_num INTEGER NOT NULL,
    ball_in_over INTEGER NOT NULL,
    match_phase TEXT NOT NULL,
    is_super_over INTEGER NOT NULL,
    batting_team_key INTEGER NOT NULL,
    bowling_team_key INTEGER NOT NULL,
    striker_key INTEGER NOT NULL,
    non_striker_key INTEGER NOT NULL,
    bowler_key INTEGER NOT NULL,
    runs_off_bat INTEGER NOT NULL,
    extras INTEGER NOT NULL,
    wides INTEGER NOT NULL,
    noballs INTEGER NOT NULL,
    byes INTEGER NOT NULL,
    legbyes INTEGER NOT NULL,
    penalty INTEGER NOT NULL,
    is_legal_ball INTEGER NOT NULL,
    is_batter_ball INTEGER NOT NULL,
    is_bowler_wicket INTEGER NOT NULL,
    wicket_type TEXT,
    dismissed_player_key INTEGER
);

CREATE TABLE fact_match_batting (
    match_bat_id INTEGER PRIMARY KEY,
    match_id INTEGER NOT NULL,
    season_key INTEGER NOT NULL,
    inning INTEGER NOT NULL,
    batting_team_key INTEGER NOT NULL,
    bowling_team_key INTEGER NOT NULL,
    player_key INTEGER NOT NULL,
    batting_position INTEGER NOT NULL,
    runs_scored INTEGER NOT NULL,
    balls_faced INTEGER NOT NULL,
    fours INTEGER NOT NULL,
    sixes INTEGER NOT NULL,
    dot_balls INTEGER NOT NULL,
    is_not_out INTEGER NOT NULL,
    is_fifty INTEGER NOT NULL,
    is_hundred INTEGER NOT NULL
);

CREATE TABLE fact_match_bowling (
    match_bowl_id INTEGER PRIMARY KEY,
    match_id INTEGER NOT NULL,
    season_key INTEGER NOT NULL,
    inning INTEGER NOT NULL,
    bowling_team_key INTEGER NOT NULL,
    batting_team_key INTEGER NOT NULL,
    player_key INTEGER NOT NULL,
    legal_balls INTEGER NOT NULL,
    runs_conceded INTEGER NOT NULL,
    wickets_taken INTEGER NOT NULL,
    dot_balls_bowled INTEGER NOT NULL,
    wides_conceded INTEGER NOT NULL,
    noballs_conceded INTEGER NOT NULL,
    is_four_wickets INTEGER NOT NULL,
    is_five_wickets INTEGER NOT NULL
);

CREATE INDEX idx_del_match ON fact_deliveries(match_id);
CREATE INDEX idx_del_striker ON fact_deliveries(striker_key);
CREATE INDEX idx_del_bowler ON fact_deliveries(bowler_key);
CREATE INDEX idx_bat_player ON fact_match_batting(player_key, season_key);
CREATE INDEX idx_bowl_player ON fact_match_bowling(player_key, season_key);
"""

TABLE_LOAD_ORDER = (
    "dim_season",
    "dim_venue",
    "dim_team",
    "dim_player",
    "dim_match",
    "fact_deliveries",
    "fact_match_batting",
    "fact_match_bowling",
)

INT_COLUMNS: dict[str, frozenset[str]] = {
    "dim_season": frozenset({"season_key", "season_year", "match_count"}),
    "dim_venue": frozenset({"venue_key"}),
    "dim_team": frozenset({"team_key"}),
    "dim_player": frozenset({"player_key", "debut_season", "last_season"}),
    "dim_match": frozenset(
        {
            "match_id",
            "season_key",
            "venue_key",
            "team1_key",
            "team2_key",
            "toss_winner_key",
            "winner_key",
            "win_margin",
            "is_no_result",
        }
    ),
    "fact_deliveries": frozenset(
        {
            "delivery_id",
            "match_id",
            "season_key",
            "inning",
            "over_num",
            "ball_in_over",
            "is_super_over",
            "batting_team_key",
            "bowling_team_key",
            "striker_key",
            "non_striker_key",
            "bowler_key",
            "runs_off_bat",
            "extras",
            "wides",
            "noballs",
            "byes",
            "legbyes",
            "penalty",
            "is_legal_ball",
            "is_batter_ball",
            "is_bowler_wicket",
            "dismissed_player_key",
        }
    ),
    "fact_match_batting": frozenset(
        {
            "match_bat_id",
            "match_id",
            "season_key",
            "inning",
            "batting_team_key",
            "bowling_team_key",
            "player_key",
            "batting_position",
            "runs_scored",
            "balls_faced",
            "fours",
            "sixes",
            "dot_balls",
            "is_not_out",
            "is_fifty",
            "is_hundred",
        }
    ),
    "fact_match_bowling": frozenset(
        {
            "match_bowl_id",
            "match_id",
            "season_key",
            "inning",
            "bowling_team_key",
            "batting_team_key",
            "player_key",
            "legal_balls",
            "runs_conceded",
            "wickets_taken",
            "dot_balls_bowled",
            "wides_conceded",
            "noballs_conceded",
            "is_four_wickets",
            "is_five_wickets",
        }
    ),
}


def _default_views_sql_path() -> Path:
    return Path(__file__).resolve().parent.parent / "warehouse" / "sqlite" / "analytical_views.sql"


def _load_csv_into_sqlite(conn: sqlite3.Connection, table: str, csv_path: Path) -> int:
    int_cols = INT_COLUMNS[table]
    total = 0
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        headers = next(reader)
        int_indices = {i for i, h in enumerate(headers) if h in int_cols}
        placeholders = ", ".join("?" for _ in headers)
        sql = f"INSERT INTO {table} ({', '.join(headers)}) VALUES ({placeholders})"

        batch: list[list[Any]] = []
        for raw_row in reader:
            converted: list[Any] = []
            for idx, val in enumerate(raw_row):
                if val == "":
                    converted.append(None)
                elif idx in int_indices:
                    converted.append(int(float(val)))
                else:
                    converted.append(val)
            batch.append(converted)
            if len(batch) >= 5000:
                conn.executemany(sql, batch)
                total += len(batch)
                batch.clear()
        if batch:
            conn.executemany(sql, batch)
            total += len(batch)
    return total


def build_sqlite_warehouse(
    warehouse_dir: Path,
    views_sql_path: Path | None = None,
) -> Path:
    """Create SQLite Star Schema warehouse and materialize analytical SQL views."""
    db_path = warehouse_dir / "ipl_pulse.db"
    if db_path.exists():
        db_path.unlink()

    sql_path = views_sql_path or _default_views_sql_path()
    views_sql = sql_path.read_text(encoding="utf-8")

    with sqlite3.connect(db_path) as conn:
        conn.executescript(SQLITE_DDL)
        for table in TABLE_LOAD_ORDER:
            _load_csv_into_sqlite(conn, table, warehouse_dir / f"{table}.csv")
        conn.executescript(views_sql)
        conn.commit()
    return db_path


def fetch_records(conn: sqlite3.Connection, sql: str) -> list[dict[str, Any]]:
    cur = conn.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def export_web_bundle(
    db_path: Path,
    warehouse_dir: Path,
    out_json_path: Path,
) -> dict[str, Any]:
    """Query analytical views and emit JSON + JS payloads for the web dashboard."""
    out_json_path.parent.mkdir(parents=True, exist_ok=True)
    qa_file = warehouse_dir / "data_quality_metrics.json"
    qa_metrics = json.loads(qa_file.read_text(encoding="utf-8")) if qa_file.exists() else {}

    with sqlite3.connect(db_path) as conn:
        kpis = fetch_records(
            conn,
            """
            SELECT
                (SELECT COUNT(*) FROM dim_match) AS total_matches,
                (SELECT COUNT(*) FROM dim_player) AS total_players,
                (SELECT COUNT(*) FROM dim_season) AS total_seasons,
                (SELECT COUNT(*) FROM dim_venue) AS total_venues,
                (SELECT COUNT(*) FROM fact_deliveries) AS total_deliveries,
                (SELECT SUM(runs_scored) FROM fact_match_batting) AS total_runs,
                (SELECT SUM(wickets_taken) FROM fact_match_bowling) AS total_wickets,
                (SELECT SUM(fours) FROM fact_match_batting) AS total_fours,
                (SELECT SUM(sixes) FROM fact_match_batting) AS total_sixes
            """,
        )[0]

        table_counts = [
            {
                "table_name": tbl,
                "row_count": conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0],
            }
            for tbl in TABLE_LOAD_ORDER
        ]

        seasons = fetch_records(
            conn,
            "SELECT * FROM vw_season_summary ORDER BY season_year ASC",
        )

        franchise_rows = fetch_records(
            conn,
            """
            SELECT
                fs.canonical_franchise,
                fs.matches_played,
                fs.wins,
                fs.win_pct,
                COALESCE(bat.runs_scored, 0) AS total_runs,
                COALESCE(bowl.wickets_taken, 0) AS total_wickets
            FROM vw_franchise_summary fs
            LEFT JOIN (
                SELECT t.canonical_franchise, SUM(f.runs_scored) AS runs_scored
                FROM fact_match_batting f
                JOIN dim_team t ON f.batting_team_key = t.team_key
                GROUP BY t.canonical_franchise
            ) bat ON fs.canonical_franchise = bat.canonical_franchise
            LEFT JOIN (
                SELECT t.canonical_franchise, SUM(f.wickets_taken) AS wickets_taken
                FROM fact_match_bowling f
                JOIN dim_team t ON f.bowling_team_key = t.team_key
                GROUP BY t.canonical_franchise
            ) bowl ON fs.canonical_franchise = bowl.canonical_franchise
            ORDER BY fs.wins DESC, fs.matches_played DESC
            """,
        )
        for row in franchise_rows:
            row["color"] = FRANCHISE_PALETTE.get(row["canonical_franchise"], "#0F766E")

        player_cards = fetch_records(
            conn,
            """
            SELECT
                c.*,
                (
                    SELECT t.canonical_franchise
                    FROM fact_match_batting fb
                    JOIN dim_team t ON fb.batting_team_key = t.team_key
                    WHERE fb.player_key = c.player_key
                    GROUP BY t.canonical_franchise
                    ORDER BY COUNT(*) DESC
                    LIMIT 1
                ) AS primary_bat_franchise,
                (
                    SELECT t.canonical_franchise
                    FROM fact_match_bowling fw
                    JOIN dim_team t ON fw.bowling_team_key = t.team_key
                    WHERE fw.player_key = c.player_key
                    GROUP BY t.canonical_franchise
                    ORDER BY COUNT(*) DESC
                    LIMIT 1
                ) AS primary_bowl_franchise
            FROM vw_player_cards c
            ORDER BY c.bat_runs DESC, c.bowl_wickets DESC
            """,
        )

        season_batting = fetch_records(
            conn,
            """
            SELECT * FROM vw_player_season_batting
            WHERE season_run_dense_rank <= 15
            ORDER BY season_year DESC, season_run_rank ASC
            """,
        )

        season_bowling = fetch_records(
            conn,
            """
            SELECT * FROM vw_player_season_bowling
            WHERE season_wicket_dense_rank <= 15
            ORDER BY season_year DESC, season_wicket_rank ASC
            """,
        )

        player_season_bat = fetch_records(
            conn,
            """
            SELECT sb.season_year, sb.player_name, sb.primary_franchise, sb.innings, sb.runs,
                   sb.batting_average, sb.strike_rate, sb.fours, sb.sixes, sb.fifties, sb.hundreds
            FROM vw_player_season_batting sb
            WHERE sb.player_key IN (
                SELECT player_key FROM vw_player_cards
                WHERE bat_runs >= 200 OR bowl_wickets >= 20
            )
            ORDER BY sb.player_name, sb.season_year
            """,
        )

        player_season_bowl = fetch_records(
            conn,
            """
            SELECT sw.season_year, sw.player_name, sw.primary_franchise, sw.innings_bowled,
                   sw.overs_decimal, sw.wickets, sw.economy_rate, sw.bowling_average
            FROM vw_player_season_bowling sw
            WHERE sw.player_key IN (
                SELECT player_key FROM vw_player_cards
                WHERE bat_runs >= 200 OR bowl_wickets >= 20
            )
            ORDER BY sw.player_name, sw.season_year
            """,
        )

        phase_splits = fetch_records(
            conn,
            """
            SELECT ps.*
            FROM vw_player_phase_splits ps
            WHERE ps.player_key IN (
                SELECT player_key FROM vw_player_cards
                WHERE bat_runs >= 200 OR bowl_wickets >= 20
            )
            """,
        )

        benchmark_5 = fetch_records(
            conn,
            """
            SELECT player_name, primary_role, bat_innings, bat_not_outs, bat_runs,
                   bat_balls_faced, bat_average, bat_strike_rate, bat_fifties, bat_hundreds,
                   bowl_innings, bowl_wickets, bowl_economy
            FROM vw_player_cards
            WHERE player_name IN ('V Kohli', 'RG Sharma', 'MS Dhoni', 'DA Warner', 'JJ Bumrah')
            ORDER BY bat_runs DESC
            """,
        )

    bundle = {
        "kpis": kpis,
        "seasons": seasons,
        "franchises": [r["canonical_franchise"] for r in sorted(franchise_rows, key=lambda x: x["canonical_franchise"])],
        "franchise_summary": franchise_rows,
        "player_cards": player_cards,
        "season_batting_top": season_batting,
        "season_bowling_top": season_bowling,
        "player_season_bat": player_season_bat,
        "player_season_bowl": player_season_bowl,
        "phase_splits": phase_splits,
        "benchmark_5": benchmark_5,
        "qa_metrics": qa_metrics,
        "table_counts": table_counts,
    }

    payload_str = json.dumps(bundle)
    out_json_path.write_text(payload_str, encoding="utf-8")
    out_js_path = out_json_path.with_suffix(".js")
    out_js_path.write_text(f"window.IPL_PULSE_DATA = {payload_str};\n", encoding="utf-8")
    return bundle
