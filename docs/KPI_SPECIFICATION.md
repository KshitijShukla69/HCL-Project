# Official Cricket KPI Specification — IPL Pulse

## Batting KPIs (Regular Innings `is_super_over = 0`)
- **Innings**: Appearances as `striker`, `non_striker`, or dismissed player in regular innings.
- **Not Outs**: Innings without dismissal, including `retired hurt`. (`retired out` counts as a dismissal.)
- **Runs**: Sum of `runs_off_bat` (excludes extras).
- **Balls Faced**: Deliveries as `striker` where `wides = 0` (no-balls count).
- **Batting Average**: `runs / NULLIF(dismissals, 0)` — returns `NULL` (`N/A`) for undefeated career batters.
- **Strike Rate**: `(runs * 100.0) / NULLIF(balls_faced, 0)` — guards 0-ball appearances and diamond ducks.
- **Boundaries (`4s` / `6s`)**: Deliveries where `runs_off_bat IN (4, 6)` and `non_boundary = 0`.

## Bowling KPIs (Regular Innings `is_super_over = 0`)
- **Legal Balls**: Deliveries where `wides = 0 AND noballs = 0`.
- **Runs Conceded**: `runs_off_bat + wides + noballs` (excludes byes, legbyes, penalties).
- **Wickets**: Deliveries with `wicket_type IN ('bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket')`.
- **Economy / Average / Strike Rate**: Guarded with `NULLIF(legal_balls, 0)` and `NULLIF(wickets_taken, 0)`.

## Ranking & Tie-Breaking
- **Orange Cap**: `RANK()` ordered by `runs DESC, strike_rate DESC`; `DENSE_RANK()` ordered by `runs DESC`.
- **Purple Cap**: `RANK()` ordered by `wickets DESC, economy_rate ASC`; `DENSE_RANK()` ordered by `wickets DESC`.
