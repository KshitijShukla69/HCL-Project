-- =============================================================================
-- IPL Pulse Analytics — Oracle Analytical Views (Not-Out Safe, Tie-Safe)
-- =============================================================================

CREATE OR REPLACE VIEW vw_player_batting_career AS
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
    ROUND(SUM(f.runs_scored) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0), 2) AS batting_average,
    ROUND((SUM(f.runs_scored) * 100) / NULLIF(SUM(f.balls_faced), 0), 2) AS strike_rate,
    ROUND(((SUM(f.fours) * 4 + SUM(f.sixes) * 6) * 100) / NULLIF(SUM(f.runs_scored), 0), 2) AS boundary_pct
FROM fact_match_batting f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY p.player_key, p.player_name, p.primary_role, p.debut_season, p.last_season;

CREATE OR REPLACE VIEW vw_player_bowling_career AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    COUNT(DISTINCT f.match_id) AS matches_bowled,
    COUNT(*) AS innings_bowled,
    SUM(f.legal_balls) AS legal_balls,
    TRUNC(SUM(f.legal_balls) / 6) || '.' || MOD(SUM(f.legal_balls), 6) AS overs_display,
    ROUND(SUM(f.legal_balls) / 6, 2) AS overs_decimal,
    SUM(f.runs_conceded) AS runs_conceded,
    SUM(f.wickets_taken) AS wickets,
    SUM(f.dot_balls_bowled) AS dot_balls_bowled,
    SUM(f.is_four_wickets) AS four_wickets,
    SUM(f.is_five_wickets) AS five_wickets,
    ROUND(SUM(f.runs_conceded) / NULLIF(SUM(f.legal_balls) / 6, 0), 2) AS economy_rate,
    ROUND(SUM(f.runs_conceded) / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_average,
    ROUND(SUM(f.legal_balls) / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_strike_rate
FROM fact_match_bowling f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY p.player_key, p.player_name, p.primary_role;

CREATE OR REPLACE VIEW vw_player_season_batting AS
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
        ROUND(SUM(f.runs_scored) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0), 2) AS batting_average,
        ROUND((SUM(f.runs_scored) * 100) / NULLIF(SUM(f.balls_faced), 0), 2) AS strike_rate
    FROM fact_match_batting f
    JOIN dim_season s ON f.season_key = s.season_key
    JOIN dim_player p ON f.player_key = p.player_key
    JOIN dim_team t   ON f.batting_team_key = t.team_key
    GROUP BY s.season_key, s.season_year, s.season_label, p.player_key, p.player_name
)
SELECT
    sa.*,
    RANK() OVER (PARTITION BY sa.season_year ORDER BY sa.runs DESC, NVL(sa.strike_rate, 0) DESC) AS season_run_rank,
    DENSE_RANK() OVER (PARTITION BY sa.season_year ORDER BY sa.runs DESC) AS season_run_dense_rank
FROM season_agg sa;

CREATE OR REPLACE VIEW vw_player_season_bowling AS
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
        SUM(f.runs_conceded) AS runs_conceded,
        SUM(f.wickets_taken) AS wickets,
        ROUND(SUM(f.runs_conceded) / NULLIF(SUM(f.legal_balls) / 6, 0), 2) AS economy_rate,
        ROUND(SUM(f.runs_conceded) / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_average
    FROM fact_match_bowling f
    JOIN dim_season s ON f.season_key = s.season_key
    JOIN dim_player p ON f.player_key = p.player_key
    JOIN dim_team t   ON f.bowling_team_key = t.team_key
    GROUP BY s.season_key, s.season_year, s.season_label, p.player_key, p.player_name
)
SELECT
    sa.*,
    RANK() OVER (PARTITION BY sa.season_year ORDER BY sa.wickets DESC, NVL(sa.economy_rate, 999) ASC) AS season_wicket_rank,
    DENSE_RANK() OVER (PARTITION BY sa.season_year ORDER BY sa.wickets DESC) AS season_wicket_dense_rank
FROM season_agg sa;
