// =============================================================================
// IPL Pulse Analytics — Power Query M Loader for Power BI Desktop
// Configure DataFolderPath or switch SourceMode to "ORACLE" for live DB import.
// =============================================================================
let
    DataFolderPath = "C:\\path\\to\\hcl project\\data\\warehouse\\",
    LoadTable = (TableName as text, TypeMap as list) as table =>
        let
            RawCsv = Csv.Document(
                File.Contents(DataFolderPath & TableName & ".csv"),
                [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
            ),
            Promoted = Table.PromoteHeaders(RawCsv, [PromoteAllScalars = true]),
            Typed = Table.TransformColumnTypes(Promoted, TypeMap)
        in
            Typed,

    dim_season = LoadTable("dim_season", {
        {"season_key", Int64.Type}, {"season_label", type text},
        {"season_year", Int64.Type}, {"match_count", Int64.Type}
    }),
    dim_player = LoadTable("dim_player", {
        {"player_key", Int64.Type}, {"player_name", type text},
        {"primary_role", type text}, {"debut_season", Int64.Type}, {"last_season", Int64.Type}
    }),
    dim_team = LoadTable("dim_team", {
        {"team_key", Int64.Type}, {"team_name", type text},
        {"team_short_code", type text}, {"canonical_franchise", type text}
    }),
    dim_venue = LoadTable("dim_venue", {
        {"venue_key", Int64.Type}, {"venue_name", type text}, {"city", type text}
    }),
    fact_match_batting = LoadTable("fact_match_batting", {
        {"match_bat_id", Int64.Type}, {"match_id", Int64.Type}, {"season_key", Int64.Type},
        {"inning", Int64.Type}, {"batting_team_key", Int64.Type}, {"bowling_team_key", Int64.Type},
        {"player_key", Int64.Type}, {"batting_position", Int64.Type}, {"runs_scored", Int64.Type},
        {"balls_faced", Int64.Type}, {"fours", Int64.Type}, {"sixes", Int64.Type},
        {"dot_balls", Int64.Type}, {"is_not_out", Int64.Type},
        {"is_fifty", Int64.Type}, {"is_hundred", Int64.Type}
    }),
    fact_match_bowling = LoadTable("fact_match_bowling", {
        {"match_bowl_id", Int64.Type}, {"match_id", Int64.Type}, {"season_key", Int64.Type},
        {"inning", Int64.Type}, {"bowling_team_key", Int64.Type}, {"batting_team_key", Int64.Type},
        {"player_key", Int64.Type}, {"legal_balls", Int64.Type}, {"runs_conceded", Int64.Type},
        {"wickets_taken", Int64.Type}, {"dot_balls_bowled", Int64.Type},
        {"wides_conceded", Int64.Type}, {"noballs_conceded", Int64.Type},
        {"is_four_wickets", Int64.Type}, {"is_five_wickets", Int64.Type}
    })
in
    [
        dim_season = dim_season,
        dim_player = dim_player,
        dim_team = dim_team,
        dim_venue = dim_venue,
        fact_match_batting = fact_match_batting,
        fact_match_bowling = fact_match_bowling
    ]
