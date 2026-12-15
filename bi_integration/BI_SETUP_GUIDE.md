# Power BI Desktop Assembly Guide — IPL Pulse

1. **Generate Warehouse CSVs**: Run `python -m ipl_analytics run-all` so `data/warehouse/` contains all Star Schema CSVs.
2. **Import Theme**: In Power BI Desktop, go to **View -> Themes -> Browse for themes** and select `bi_integration/theme_editorial_cricket.json`.
3. **Load Data via Power Query**: Open **Transform Data -> New Source -> Blank Query -> Advanced Editor**, paste `bi_integration/power_query_star_schema.m`, update `DataFolderPath`, and expand each table.
4. **Configure Star Schema Relationships**:
   - `dim_player[player_key]` (1) -> `fact_match_batting[player_key]` (*)
   - `dim_player[player_key]` (1) -> `fact_match_bowling[player_key]` (*)
   - `dim_season[season_key]` (1) -> `fact_match_batting[season_key]` (*) and `fact_match_bowling[season_key]` (*)
   - `dim_team[team_key]` (1) -> `fact_match_batting[batting_team_key]` (*) and `fact_match_bowling[bowling_team_key]` (*)
5. **Create DAX Measures**: Add a calculated measures table and paste measures from `bi_integration/dax_kpi_library.dax`.
6. **Build 4 Report Pages**:
   - **Overview & Franchise Hub**: Global KPIs, season runs/wickets trend, franchise win % matrix.
   - **Player Explorer**: Role/Franchise slicers, sortable player cards, drill-through dossier.
   - **Season Honours**: Season slicer, Orange Cap & Purple Cap tables using `Season Batting Rank` and `Season Bowling Rank`.
   - **Head-to-Head Duel**: Disconnected `dim_player_compare` slicer for side-by-side player comparison.
