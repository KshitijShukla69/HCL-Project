# Data Quality Audit — IPL Pulse Analytics

Generated automatically by `ipl_analytics.report_builder` from verified Star Schema outputs.

## 1. Ingestion & Completeness

| Check | Observed | Resolution |
| :--- | ---: | :--- |
| Raw deliveries | 295,732 | Parsed from `all_matches.csv` |
| Clean deliveries | 295,732 | Deduplicated & standardized |
| Duplicate rows removed | 0 | Composite key `(match_id, innings, ball, striker, bowler, runs_off_bat, extras)` |
| Matches parsed | 1,243 | Enriched from `*_info.csv` metadata |
| Super Over deliveries | 175 | Flagged `is_super_over = 1`; excluded from standard batting/bowling facts |
| Negative runs anomalies | 0 | Validated non-negative domain invariant |

## 2. Standardization

- **Seasons**: Normalized 19 seasons (`2007/08` to `2026`), mapping `2007/08 -> 2008`, `2009/10 -> 2010`, `2020/21 -> 2020`.
- **Teams**: Merged `Rising Pune Supergiants` into `Rising Pune Supergiant` (`19` -> `18` teams) and mapped franchise rebrands in `dim_team.canonical_franchise`.
- **Venues**: Consolidated `60` raw stadium names into `42` canonical venues.

## 3. Null Coercion & Cricket Edge Cases

- Coerced sparse nulls to `0`: `wides=285,856`, `noballs=294,506`, `byes=294,987`, `legbyes=291,326`, `penalty=295,730`, `non_boundary=295,703`.
- Non-boundary 4s/6s (all-run / overthrows): **29** excluded from boundary counts.
- Not-out innings: **4,456** (including **19** `retired hurt` treated as not-out; **6** `retired out` counted as dismissals).
- Undefeated career batters (`dismissals = 0`): **57** (`batting_average = NULL` via `NULLIF`).
- Zero-ball batting appearances: **348** (including **55** diamond ducks).
- Zero legal-ball bowling spells: **1** (`economy_rate = NULL` via `NULLIF`).

## 4. Reconciliation

- Regular-innings `fact_deliveries.runs_off_bat` == `fact_match_batting.runs_scored` == **381,235** (diff = `0`).
