"""Automated unit & integration tests for IPL Pulse Analytics."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import unittest

from ipl_analytics.config import (
    classify_phase,
    parse_season_year,
    resolve_franchise,
    standardize_team,
    standardize_venue,
)
from ipl_analytics.transformer import clean_delivery_rows

WAREHOUSE_DIR = Path("data/warehouse")
DB_PATH = WAREHOUSE_DIR / "ipl_pulse.db"


class TestNormalizationAndCleaning(unittest.TestCase):
    def test_season_team_and_venue_normalization(self) -> None:
        self.assertEqual(parse_season_year("2007/08"), 2008)
        self.assertEqual(parse_season_year("2009/10"), 2010)
        self.assertEqual(parse_season_year("2020/21"), 2020)
        self.assertEqual(parse_season_year("2024"), 2024)

        self.assertEqual(standardize_team("Rising Pune Supergiants"), "Rising Pune Supergiant")
        self.assertEqual(resolve_franchise("Delhi Daredevils"), "Delhi Capitals")
        self.assertEqual(resolve_franchise("Kings XI Punjab"), "Punjab Kings")
        self.assertEqual(resolve_franchise("Royal Challengers Bangalore"), "Royal Challengers Bengaluru")
        self.assertEqual(standardize_venue("M.Chinnaswamy Stadium"), "M Chinnaswamy Stadium")

    def test_phase_classification(self) -> None:
        self.assertEqual(classify_phase(0, 1), "Powerplay")
        self.assertEqual(classify_phase(5, 2), "Powerplay")
        self.assertEqual(classify_phase(6, 1), "Middle")
        self.assertEqual(classify_phase(14, 2), "Middle")
        self.assertEqual(classify_phase(15, 1), "Death")
        self.assertEqual(classify_phase(19, 2), "Death")
        self.assertEqual(classify_phase(0, 3), "Super Over")

    def test_cleaning_deduplicates_and_coerces_nulls(self) -> None:
        sample_row = {
            "match_id": "1",
            "season": "2007/08",
            "venue": "M.Chinnaswamy Stadium",
            "innings": "1",
            "ball": "0.1",
            "batting_team": "Royal Challengers Bangalore",
            "bowling_team": "Kolkata Knight Riders",
            "striker": "SC Ganguly",
            "non_striker": "BB McCullum",
            "bowler": "P Kumar",
            "runs_off_bat": "0",
            "extras": "1",
            "wides": "1.0",
            "noballs": "",
            "byes": "",
            "legbyes": "",
            "penalty": "",
            "non_boundary": "",
            "wicket_type": "",
            "player_dismissed": "",
        }
        cleaned, qa = clean_delivery_rows([sample_row, dict(sample_row)])
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(qa["duplicate_delivery_rows_found"], 1)
        self.assertEqual(cleaned[0]["is_batter_ball"], 0)
        self.assertEqual(cleaned[0]["is_legal_ball"], 0)
        self.assertEqual(cleaned[0]["noballs"], 0)

    def test_ball_1_10_not_collapsed_and_true_non_boundary(self) -> None:
        base = {
            "match_id": "99",
            "season": "2024",
            "venue": "Wankhede Stadium",
            "innings": "1",
            "ball": "1.1",
            "batting_team": "Mumbai Indians",
            "bowling_team": "Chennai Super Kings",
            "striker": "RG Sharma",
            "non_striker": "Ishan Kishan",
            "bowler": "DL Chahar",
            "runs_off_bat": "4",
            "extras": "0",
            "wides": "",
            "noballs": "",
            "byes": "",
            "legbyes": "",
            "penalty": "",
            "non_boundary": "true",
            "wicket_type": "",
            "player_dismissed": "",
        }
        tenth = dict(base, ball="1.10")
        cleaned, qa = clean_delivery_rows([base, tenth])
        self.assertEqual(len(cleaned), 2)
        self.assertEqual(cleaned[1]["ball_in_over"], 10)
        self.assertEqual(qa["non_boundary_fours_or_sixes"], 2)


class TestWarehouseReconciliation(unittest.TestCase):
    @unittest.skipUnless(DB_PATH.exists(), "SQLite warehouse not built yet")
    def test_reconciliation_and_edge_cases(self) -> None:
        qa = json.loads((WAREHOUSE_DIR / "data_quality_metrics.json").read_text(encoding="utf-8"))
        with sqlite3.connect(DB_PATH) as conn:
            deliv_runs = conn.execute(
                "SELECT SUM(runs_off_bat) FROM fact_deliveries WHERE is_super_over = 0"
            ).fetchone()[0]
            bat_runs = conn.execute("SELECT SUM(runs_scored) FROM fact_match_batting").fetchone()[0]
            self.assertEqual(deliv_runs, bat_runs)
            self.assertEqual(bat_runs, qa["total_bat_runs_reconciled"])

            undefeated = conn.execute(
                "SELECT COUNT(*) FROM vw_player_batting_career WHERE dismissals = 0 AND batting_average IS NULL"
            ).fetchone()[0]
            self.assertEqual(undefeated, qa["undefeated_career_batters"])
            self.assertGreater(undefeated, 0)

            zero_ball_null_sr = conn.execute(
                "SELECT COUNT(*) FROM vw_player_batting_career WHERE balls_faced = 0 AND strike_rate IS NULL"
            ).fetchone()[0]
            self.assertGreater(zero_ball_null_sr, 0)

            ties_2024 = conn.execute(
                """
                SELECT player_name, wickets, season_wicket_rank, season_wicket_dense_rank
                FROM vw_player_season_bowling
                WHERE season_year = 2024 AND wickets = 19
                ORDER BY season_wicket_rank
                """
            ).fetchall()
            self.assertEqual(len(ties_2024), 5)
            self.assertTrue(all(r[3] == 4 for r in ties_2024))
            self.assertEqual([r[2] for r in ties_2024], [4, 5, 6, 7, 8])

    @unittest.skipUnless(DB_PATH.exists(), "SQLite warehouse not built yet")
    def test_five_benchmark_players(self) -> None:
        with sqlite3.connect(DB_PATH) as conn:
            rows = conn.execute(
                """
                SELECT player_name, bat_runs, bat_innings, bat_not_outs, bat_average, bat_strike_rate, bowl_wickets
                FROM vw_player_cards
                WHERE player_name IN ('V Kohli', 'RG Sharma', 'DA Warner', 'MS Dhoni', 'JJ Bumrah')
                """
            ).fetchall()
        by_name = {r[0]: r for r in rows}
        self.assertEqual(
            set(by_name.keys()),
            {"V Kohli", "RG Sharma", "DA Warner", "MS Dhoni", "JJ Bumrah"},
        )
        for name, runs, inn, no, avg, sr, _wkts in rows:
            dismissals = inn - no
            expected_avg = round(runs / dismissals, 2)
            self.assertLessEqual(abs(avg - expected_avg), 0.01, f"{name}: {avg} != {expected_avg}")
            self.assertGreater(sr, 0)


if __name__ == "__main__":
    unittest.main()
