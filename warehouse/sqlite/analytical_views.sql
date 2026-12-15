-- IPL Pulse Analytics: SQLite Warehouse Analytical Views

DROP VIEW IF EXISTS vw_player_cards;
DROP VIEW IF EXISTS vw_player_phase_splits;
DROP VIEW IF EXISTS vw_player_season_bowling;
DROP VIEW IF EXISTS vw_player_season_batting;
DROP VIEW IF EXISTS vw_player_bowling_career;
DROP VIEW IF EXISTS vw_player_batting_career;
DROP VIEW IF EXISTS vw_season_summary;
DROP VIEW IF EXISTS vw_franchise_summary;

CREATE VIEW vw_player_batting_career AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    p.debut_season,
    p.last_season,
    COUNT(DISTINCT f.match_id) AS matches_batted,
    COUNT(*) AS innings,
    SUM(f.is_not_out) AS not_outs,
    SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END) AS dismissals,
    SUM(f.runs_scored) AS runs,
    SUM(f.balls_faced) AS balls_faced,
    MAX(f.runs_scored) AS highest_score,
    SUM(f.fours) AS fours,
    SUM(f.sixes) AS sixes,
    SUM(f.dot_balls) AS dot_balls,
    SUM(f.is_fifty) AS fifties,
    SUM(f.is_hundred) AS hundreds,
    ROUND(
        CAST(SUM(f.runs_scored) AS REAL) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0),
        2
    ) AS batting_average,
    ROUND(
        (CAST(SUM(f.runs_scored) AS REAL) * 100.0) / NULLIF(SUM(f.balls_faced), 0),
        2
    ) AS strike_rate,
    ROUND(
        (CAST(SUM(f.fours) * 4 + SUM(f.sixes) * 6 AS REAL) * 100.0) / NULLIF(SUM(f.runs_scored), 0),
        2
    ) AS boundary_pct,
    ROUND(
        (CAST(SUM(f.dot_balls) AS REAL) * 100.0) / NULLIF(SUM(f.balls_faced), 0),
        2
    ) AS bat_dot_pct
FROM fact_match_batting f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY p.player_key, p.player_name, p.primary_role, p.debut_season, p.last_season;

CREATE VIEW vw_player_bowling_career AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    COUNT(DISTINCT f.match_id) AS matches_bowled,
    COUNT(*) AS innings_bowled,
    SUM(f.legal_balls) AS legal_balls,
    CAST(SUM(f.legal_balls) / 6 AS TEXT) || '.' || CAST(SUM(f.legal_balls) % 6 AS TEXT) AS overs_display,
    ROUND(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 2) AS overs_decimal,
    SUM(f.runs_conceded) AS runs_conceded,
    SUM(f.wickets_taken) AS wickets,
    SUM(f.dot_balls_bowled) AS dot_balls_bowled,
    SUM(f.wides_conceded) AS wides,
    SUM(f.noballs_conceded) AS noballs,
    SUM(f.is_four_wickets) AS four_wickets,
    SUM(f.is_five_wickets) AS five_wickets,
    ROUND(
        CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 0),
        2
    ) AS economy_rate,
    ROUND(
        CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(SUM(f.wickets_taken), 0),
        2
    ) AS bowling_average,
    ROUND(
        CAST(SUM(f.legal_balls) AS REAL) / NULLIF(SUM(f.wickets_taken), 0),
        2
    ) AS bowling_strike_rate,
    ROUND(
        (CAST(SUM(f.dot_balls_bowled) AS REAL) * 100.0) / NULLIF(SUM(f.legal_balls), 0),
        2
    ) AS dot_ball_pct
FROM fact_match_bowling f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY p.player_key, p.player_name, p.primary_role;

CREATE VIEW vw_player_season_batting AS
WITH season_agg AS (
    SELECT
        s.season_key,
        s.season_year,
        s.season_label,
        p.player_key,
        p.player_name,
        MAX(t.canonical_franchise) AS primary_franchise,
        COUNT(*) AS innings,
        SUM(f.is_not_out) AS not_outs,
        SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END) AS dismissals,
        SUM(f.runs_scored) AS runs,
        SUM(f.balls_faced) AS balls_faced,
        MAX(f.runs_scored) AS highest_score,
        SUM(f.fours) AS fours,
        SUM(f.sixes) AS sixes,
        SUM(f.is_fifty) AS fifties,
        SUM(f.is_hundred) AS hundreds,
        ROUND(
            CAST(SUM(f.runs_scored) AS REAL) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0),
            2
        ) AS batting_average,
        ROUND(
            (CAST(SUM(f.runs_scored) AS REAL) * 100.0) / NULLIF(SUM(f.balls_faced), 0),
            2
        ) AS strike_rate
    FROM fact_match_batting f
    JOIN dim_season s ON f.season_key = s.season_key
    JOIN dim_player p ON f.player_key = p.player_key
    JOIN dim_team t ON f.batting_team_key = t.team_key
    GROUP BY s.season_key, s.season_year, s.season_label, p.player_key, p.player_name
)
SELECT
    sa.*,
    RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.runs DESC, COALESCE(sa.strike_rate, 0) DESC
    ) AS season_run_rank,
    DENSE_RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.runs DESC
    ) AS season_run_dense_rank
FROM season_agg sa;

CREATE VIEW vw_player_season_bowling AS
WITH season_agg AS (
    SELECT
        s.season_key,
        s.season_year,
        s.season_label,
        p.player_key,
        p.player_name,
        MAX(t.canonical_franchise) AS primary_franchise,
        COUNT(*) AS innings_bowled,
        SUM(f.legal_balls) AS legal_balls,
        ROUND(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 2) AS overs_decimal,
        SUM(f.runs_conceded) AS runs_conceded,
        SUM(f.wickets_taken) AS wickets,
        SUM(f.dot_balls_bowled) AS dot_balls_bowled,
        ROUND(
            CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 0),
            2
        ) AS economy_rate,
        ROUND(
            CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(SUM(f.wickets_taken), 0),
            2
        ) AS bowling_average,
        ROUND(
            CAST(SUM(f.legal_balls) AS REAL) / NULLIF(SUM(f.wickets_taken), 0),
            2
        ) AS bowling_strike_rate
    FROM fact_match_bowling f
    JOIN dim_season s ON f.season_key = s.season_key
    JOIN dim_player p ON f.player_key = p.player_key
    JOIN dim_team t ON f.bowling_team_key = t.team_key
    GROUP BY s.season_key, s.season_year, s.season_label, p.player_key, p.player_name
)
SELECT
    sa.*,
    RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.wickets DESC, COALESCE(sa.economy_rate, 999) ASC
    ) AS season_wicket_rank,
    DENSE_RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.wickets DESC
    ) AS season_wicket_dense_rank
FROM season_agg sa;

CREATE VIEW vw_player_phase_splits AS
SELECT
    p.player_key,
    p.player_name,
    d.match_phase,
    COUNT(CASE WHEN d.is_batter_ball = 1 THEN 1 END) AS balls_faced,
    SUM(d.runs_off_bat) AS runs_scored,
    SUM(CASE WHEN d.runs_off_bat = 4 THEN 1 ELSE 0 END) AS fours,
    SUM(CASE WHEN d.runs_off_bat = 6 THEN 1 ELSE 0 END) AS sixes,
    ROUND(
        (CAST(SUM(d.runs_off_bat) AS REAL) * 100.0) / NULLIF(COUNT(CASE WHEN d.is_batter_ball = 1 THEN 1 END), 0),
        2
    ) AS strike_rate
FROM fact_deliveries d
JOIN dim_player p ON d.striker_key = p.player_key
WHERE d.is_super_over = 0
GROUP BY p.player_key, p.player_name, d.match_phase;

CREATE VIEW vw_player_cards AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    p.debut_season,
    p.last_season,
    COALESCE(bat.innings, 0) AS bat_innings,
    COALESCE(bat.not_outs, 0) AS bat_not_outs,
    COALESCE(bat.runs, 0) AS bat_runs,
    COALESCE(bat.balls_faced, 0) AS bat_balls_faced,
    COALESCE(bat.highest_score, 0) AS bat_highest_score,
    bat.batting_average AS bat_average,
    bat.strike_rate AS bat_strike_rate,
    bat.boundary_pct AS bat_boundary_pct,
    bat.bat_dot_pct AS bat_dot_pct,
    COALESCE(bat.fours, 0) AS bat_fours,
    COALESCE(bat.sixes, 0) AS bat_sixes,
    COALESCE(bat.fifties, 0) AS bat_fifties,
    COALESCE(bat.hundreds, 0) AS bat_hundreds,
    COALESCE(bowl.innings_bowled, 0) AS bowl_innings,
    COALESCE(bowl.legal_balls, 0) AS bowl_legal_balls,
    bowl.overs_display AS bowl_overs,
    COALESCE(bowl.runs_conceded, 0) AS bowl_runs_conceded,
    COALESCE(bowl.wickets, 0) AS bowl_wickets,
    bowl.economy_rate AS bowl_economy,
    bowl.bowling_average AS bowl_average,
    bowl.bowling_strike_rate AS bowl_strike_rate,
    bowl.dot_ball_pct AS bowl_dot_pct,
    COALESCE(bowl.four_wickets, 0) AS bowl_4w,
    COALESCE(bowl.five_wickets, 0) AS bowl_5w
FROM dim_player p
LEFT JOIN vw_player_batting_career bat ON p.player_key = bat.player_key
LEFT JOIN vw_player_bowling_career bowl ON p.player_key = bowl.player_key;

CREATE VIEW vw_season_summary AS
SELECT
    s.season_key,
    s.season_year,
    s.season_label,
    s.match_count,
    COALESCE(b.total_runs, 0) AS total_runs,
    COALESCE(b.total_fours, 0) AS total_fours,
    COALESCE(b.total_sixes, 0) AS total_sixes,
    COALESCE(w.total_wickets, 0) AS total_wickets,
    ROUND(
        CAST(COALESCE(b.total_runs, 0) AS REAL) / NULLIF(CAST(COALESCE(b.total_balls, 0) AS REAL) / 6.0, 0),
        2
    ) AS avg_run_rate
FROM dim_season s
LEFT JOIN (
    SELECT
        season_key,
        SUM(runs_scored) AS total_runs,
        SUM(balls_faced) AS total_balls,
        SUM(fours) AS total_fours,
        SUM(sixes) AS total_sixes
    FROM fact_match_batting
    GROUP BY season_key
) b ON s.season_key = b.season_key
LEFT JOIN (
    SELECT
        season_key,
        SUM(wickets_taken) AS total_wickets
    FROM fact_match_bowling
    GROUP BY season_key
) w ON s.season_key = w.season_key;

CREATE VIEW vw_franchise_summary AS
SELECT
    t.canonical_franchise,
    COUNT(DISTINCT CASE WHEN m.team1_key = t.team_key OR m.team2_key = t.team_key THEN m.match_id END) AS matches_played,
    COUNT(DISTINCT CASE WHEN m.winner_key = t.team_key THEN m.match_id END) AS wins,
    ROUND(
        CAST(COUNT(DISTINCT CASE WHEN m.winner_key = t.team_key THEN m.match_id END) AS REAL) * 100.0
        / NULLIF(COUNT(DISTINCT CASE WHEN (m.team1_key = t.team_key OR m.team2_key = t.team_key) AND m.is_no_result = 0 THEN m.match_id END), 0),
        2
    ) AS win_pct
FROM dim_team t
LEFT JOIN dim_match m ON m.team1_key = t.team_key OR m.team2_key = t.team_key
GROUP BY t.canonical_franchise;
