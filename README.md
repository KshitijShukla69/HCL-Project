# IPL Pulse — Player Performance Analytics & Match-Centre

An end-to-end **IPL Cricket Analytics Platform** powered by a zero-bloat Python ETL & Star Schema engine, multi-dialect SQL warehouse views (SQLite & Oracle 19c/21c/23ai), Power BI semantic models, automated executive PDF reporting, and a multi-view interactive web dashboard.

---

## Core Capabilities

- **Official Cricsheet Ingestion**: Downloads and validates the official Cricsheet IPL CSV2 ball-by-ball archive (`all_matches.csv` + `*_info.csv`).
- **Cricket-Law Data Standardization**:
  - Normalizes split-year seasons (`2007/08` → `2008`, `2009/10` → `2010`, `2020/21` → `2020`).
  - Consolidates franchise rebrands (`Delhi Daredevils` → `Delhi Capitals`, `Kings XI Punjab` → `Punjab Kings`, `Royal Challengers Bangalore` → `Royal Challengers Bengaluru`, `Rising Pune Supergiants` → `Rising Pune Supergiant`) and stadium naming variants.
  - Coerces sparse extra columns (`wides`, `noballs`, `byes`, `legbyes`, `penalty`, `non_boundary`) safely to `0` and deduplicates delivery rows.
- **Star Schema Warehouse**:
  - **Dimensions**: `dim_season`, `dim_venue`, `dim_team`, `dim_player`, `dim_match`.
  - **Facts**: `fact_deliveries`, `fact_match_batting`, `fact_match_bowling`.
  - **Edge-Case Guarantees**:
    - `retired hurt` treated as **not-out** (`batting_average = runs / NULLIF(dismissals, 0)`).
    - Wides excluded from batter balls faced; no-balls included (`strike_rate = runs * 100 / NULLIF(balls_faced, 0)` protecting diamond ducks / 0-ball innings).
    - Wides & no-balls excluded from bowler legal balls; byes/legbyes/penalties excluded from bowler runs conceded; run-outs excluded from bowler wickets.
    - Deterministic tie-breaking via both `RANK()` and `DENSE_RANK()`.
    - Super Overs (`inning > 2`) flagged and excluded from standard career batting/bowling totals.
- **Interactive Web Dashboard (`web_app/index.html`)**:
  - **Overview & Franchise Hub**: Global KPIs, season-by-season scoring trends, franchise dominance, and benchmark player spotlight.
  - **Player Explorer**: Search, role & franchise filters, qualification toggles, Card/Table view switch, and a slide-over Player Dossier drawer.
  - **Season Honours**: Orange Cap & Purple Cap leaderboards with rank vs dense-rank tie indicators and interactive charts.
  - **Head-to-Head Duel**: Side-by-side comparison across career metrics, batting/bowling trajectories, and Powerplay/Middle/Death phase splits.
  - **Data Quality & Schema Proof**: Live reconciliation audit and Star Schema table verification + PDF report downloads.

---

## Project Layout

```text
├── ipl_analytics/              # Core Python ETL, SQLite warehouse & report engine
│   ├── cli.py                  # Unified CLI (`python -m ipl_analytics ...`)
│   ├── config.py               # Canonical mappings, constants & cricket rules
│   ├── ingestion.py            # Cricsheet archive downloader & match info parser
│   ├── transformer.py          # Delivery cleaner & Star Schema builder
│   ├── warehouse.py            # SQLite warehouse, view runner & JSON/JS bundler
│   ├── oracle_loader.py        # Batch Oracle DB loader (python-oracledb)
│   └── report_builder.py       # Executive PDF & Markdown audit report generator
├── warehouse/
│   ├── sqlite/analytical_views.sql
│   └── oracle/                 # Oracle DDL, views, rankings & PL/SQL package
├── bi_integration/             # Power BI M script, DAX library & theme JSON
├── web_app/                    # Standalone interactive Match-Centre dashboard
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── data/                   # Pre-built analytics_bundle.json & .js
│   └── exports/                # Generated PDF reports
├── data/
│   ├── raw/                    # Downloaded Cricsheet CSVs (gitignored)
│   └── warehouse/              # Star Schema CSVs, QA JSON & SQLite DB
├── docs/                       # Architecture, KPI specs, QA & Insights docs
├── reports/                    # Generated PDF reports
└── tests/                      # Automated unit & integration tests
```

---

## Quick Start

### 1. Run the Complete Pipeline (Zero External Dependencies Required for Core ETL)
```powershell
python -m ipl_analytics run-all
```
This downloads the Cricsheet dataset (if not already cached), builds the Star Schema CSVs and SQLite warehouse, exports the dashboard bundle, updates QA/insight docs, and renders PDF reports (using Microsoft Edge or Google Chrome if available).

### 2. Run Automated Tests
```powershell
python -m unittest discover -s tests -v
```
*(Also compatible with `pytest -v` if pytest is installed.)*

### 3. Open or Serve the Dashboard
- **Direct file preview**: Open `web_app/index.html` in any modern browser.
- **Local HTTP server**:
  ```powershell
  python -m ipl_analytics serve --port 8080
  ```
