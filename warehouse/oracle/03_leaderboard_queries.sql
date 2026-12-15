-- =============================================================================
-- IPL Pulse Analytics — Leaderboard, Benchmark & Tie-Breaking Queries
-- =============================================================================

-- 1. Five-Player Benchmark Verification
SELECT
    p.player_name,
    p.primary_role,
    NVL(b.innings, 0) AS bat_innings,
    NVL(b.not_outs, 0) AS not_outs,
    NVL(b.runs, 0) AS runs,
    b.batting_average,
    b.strike_rate,
    NVL(w.wickets, 0) AS wickets,
    w.economy_rate
FROM dim_player p
LEFT JOIN vw_player_batting_career b ON p.player_key = b.player_key
LEFT JOIN vw_player_bowling_career w ON p.player_key = w.player_key
WHERE p.player_name IN ('V Kohli', 'RG Sharma', 'DA Warner', 'MS Dhoni', 'JJ Bumrah')
ORDER BY NVL(b.runs, 0) DESC;

-- 2. Season Orange Cap Winners (Rank = 1)
SELECT season_year, player_name, primary_franchise, innings, runs, batting_average, strike_rate
FROM vw_player_season_batting
WHERE season_run_rank = 1
ORDER BY season_year DESC;

-- 3. Season Purple Cap Winners (Rank = 1)
SELECT season_year, player_name, primary_franchise, innings_bowled, wickets, economy_rate, bowling_average
FROM vw_player_season_bowling
WHERE season_wicket_rank = 1
ORDER BY season_year DESC;

-- 4. Tie Demonstration: IPL 2024 Five-Way 19-Wicket Tie (RANK vs DENSE_RANK)
SELECT
    player_name,
    primary_franchise,
    wickets,
    economy_rate,
    season_wicket_rank,
    season_wicket_dense_rank
FROM vw_player_season_bowling
WHERE season_year = 2024 AND wickets = 19
ORDER BY season_wicket_rank;
