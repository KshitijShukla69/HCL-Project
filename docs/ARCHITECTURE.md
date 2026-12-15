# Architecture — IPL Pulse Analytics

## 1. System Overview

IPL Pulse replaces ad-hoc scripts with a cohesive four-stage analytics pipeline:

1. **Ingestion (`ipl_analytics.ingestion`)**: Streams the official Cricsheet IPL CSV2 zip archive and parses match-level `<match_id>_info.csv` files into normalized match metadata.
2. **Transformation & Star Schema (`ipl_analytics.transformer`)**: Deduplicates deliveries, standardizes season/franchise/venue names, coerces sparse extras to `0`, enforces cricket-law batting and bowling rules, and outputs 8 Star Schema CSVs plus `data_quality_metrics.json`.
3. **Analytical Warehouse (`ipl_analytics.warehouse`)**: Loads the Star Schema into SQLite (`data/warehouse/ipl_pulse.db`) with explicit indexes and materializes analytical views (`warehouse/sqlite/analytical_views.sql`). Exports `web_app/data/analytics_bundle.json` and `.js`. Oracle Database deployments use `warehouse/oracle/*.sql` and `ipl_analytics.oracle_loader`.
4. **Presentation & Reporting (`web_app/` & `ipl_analytics.report_builder`)**: Renders a standalone 5-view Match-Centre web application plus Markdown audit/insights docs and headless-browser PDF reports.

## 2. Star Schema Tables

- **Dimensions**: `dim_season`, `dim_venue`, `dim_team`, `dim_player`, `dim_match`
- **Facts**: `fact_deliveries`, `fact_match_batting`, `fact_match_bowling`
