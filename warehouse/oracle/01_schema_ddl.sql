-- =============================================================================
-- IPL Pulse Analytics — Oracle 19c / 21c / 23ai Star Schema DDL
-- =============================================================================

BEGIN
    FOR t IN (
        SELECT table_name
        FROM user_tables
        WHERE table_name IN (
            'FACT_MATCH_BOWLING', 'FACT_MATCH_BATTING', 'FACT_DELIVERIES',
            'DIM_MATCH', 'DIM_PLAYER', 'DIM_TEAM', 'DIM_VENUE', 'DIM_SEASON'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

CREATE TABLE dim_season (
    season_key    NUMBER(6)    NOT NULL,
    season_label  VARCHAR2(20) NOT NULL,
    season_year   NUMBER(4)    NOT NULL,
    match_count   NUMBER(5)    DEFAULT 0 NOT NULL,
    CONSTRAINT pk_dim_season PRIMARY KEY (season_key),
    CONSTRAINT uk_dim_season_label UNIQUE (season_label)
);

CREATE TABLE dim_venue (
    venue_key     NUMBER(6)     NOT NULL,
    venue_name    VARCHAR2(250) NOT NULL,
    city          VARCHAR2(100),
    CONSTRAINT pk_dim_venue PRIMARY KEY (venue_key),
    CONSTRAINT uk_dim_venue_name UNIQUE (venue_name)
);

CREATE TABLE dim_team (
    team_key             NUMBER(6)     NOT NULL,
    team_name            VARCHAR2(100) NOT NULL,
    team_short_code      VARCHAR2(10)  NOT NULL,
    canonical_franchise  VARCHAR2(100) NOT NULL,
    CONSTRAINT pk_dim_team PRIMARY KEY (team_key),
    CONSTRAINT uk_dim_team_name UNIQUE (team_name)
);

CREATE TABLE dim_player (
    player_key    NUMBER(8)     NOT NULL,
    player_name   VARCHAR2(120) NOT NULL,
    primary_role  VARCHAR2(30)  NOT NULL,
    debut_season  NUMBER(4),
    last_season   NUMBER(4),
    CONSTRAINT pk_dim_player PRIMARY KEY (player_key),
    CONSTRAINT uk_dim_player_name UNIQUE (player_name),
    CONSTRAINT chk_dim_player_role CHECK (primary_role IN ('Batter', 'Bowler', 'All-Rounder'))
);

CREATE TABLE dim_match (
    match_id         NUMBER(12)    NOT NULL,
    season_key       NUMBER(6)     NOT NULL,
    venue_key        NUMBER(6)     NOT NULL,
    match_date       VARCHAR2(20)  NOT NULL,
    team1_key        NUMBER(6)     NOT NULL,
    team2_key        NUMBER(6)     NOT NULL,
    toss_winner_key  NUMBER(6),
    toss_decision    VARCHAR2(20),
    winner_key       NUMBER(6),
    result_type      VARCHAR2(30),
    win_margin       NUMBER(5),
    player_of_match  VARCHAR2(120),
    is_no_result     NUMBER(1)     DEFAULT 0 NOT NULL,
    CONSTRAINT pk_dim_match PRIMARY KEY (match_id),
    CONSTRAINT fk_match_season FOREIGN KEY (season_key) REFERENCES dim_season (season_key),
    CONSTRAINT fk_match_venue FOREIGN KEY (venue_key) REFERENCES dim_venue (venue_key),
    CONSTRAINT fk_match_team1 FOREIGN KEY (team1_key) REFERENCES dim_team (team_key),
    CONSTRAINT fk_match_team2 FOREIGN KEY (team2_key) REFERENCES dim_team (team_key)
);

CREATE TABLE fact_deliveries (
    delivery_id           NUMBER(12)   NOT NULL,
    match_id              NUMBER(12)   NOT NULL,
    season_key            NUMBER(6)    NOT NULL,
    inning                NUMBER(2)    NOT NULL,
    over_num              NUMBER(3)    NOT NULL,
    ball_in_over          NUMBER(3)    NOT NULL,
    match_phase           VARCHAR2(20) NOT NULL,
    is_super_over         NUMBER(1)    NOT NULL,
    batting_team_key      NUMBER(6)    NOT NULL,
    bowling_team_key      NUMBER(6)    NOT NULL,
    striker_key           NUMBER(8)    NOT NULL,
    non_striker_key       NUMBER(8)    NOT NULL,
    bowler_key            NUMBER(8)    NOT NULL,
    runs_off_bat          NUMBER(3)    NOT NULL,
    extras                NUMBER(3)    NOT NULL,
    wides                 NUMBER(3)    NOT NULL,
    noballs               NUMBER(3)    NOT NULL,
    byes                  NUMBER(3)    NOT NULL,
    legbyes               NUMBER(3)    NOT NULL,
    penalty               NUMBER(3)    NOT NULL,
    is_legal_ball         NUMBER(1)    NOT NULL,
    is_batter_ball        NUMBER(1)    NOT NULL,
    is_bowler_wicket      NUMBER(1)    NOT NULL,
    wicket_type           VARCHAR2(50),
    dismissed_player_key  NUMBER(8),
    CONSTRAINT pk_fact_deliveries PRIMARY KEY (delivery_id),
    CONSTRAINT fk_del_match FOREIGN KEY (match_id) REFERENCES dim_match (match_id),
    CONSTRAINT fk_del_striker FOREIGN KEY (striker_key) REFERENCES dim_player (player_key),
    CONSTRAINT fk_del_bowler FOREIGN KEY (bowler_key) REFERENCES dim_player (player_key)
);

CREATE TABLE fact_match_batting (
    match_bat_id      NUMBER(12) NOT NULL,
    match_id          NUMBER(12) NOT NULL,
    season_key        NUMBER(6)  NOT NULL,
    inning            NUMBER(2)  NOT NULL,
    batting_team_key  NUMBER(6)  NOT NULL,
    bowling_team_key  NUMBER(6)  NOT NULL,
    player_key        NUMBER(8)  NOT NULL,
    batting_position  NUMBER(2)  NOT NULL,
    runs_scored       NUMBER(4)  NOT NULL,
    balls_faced       NUMBER(4)  NOT NULL,
    fours             NUMBER(3)  NOT NULL,
    sixes             NUMBER(3)  NOT NULL,
    dot_balls         NUMBER(4)  NOT NULL,
    is_not_out        NUMBER(1)  NOT NULL,
    is_fifty          NUMBER(1)  NOT NULL,
    is_hundred        NUMBER(1)  NOT NULL,
    CONSTRAINT pk_fact_match_batting PRIMARY KEY (match_bat_id),
    CONSTRAINT fk_bat_match FOREIGN KEY (match_id) REFERENCES dim_match (match_id),
    CONSTRAINT fk_bat_player FOREIGN KEY (player_key) REFERENCES dim_player (player_key)
);

CREATE TABLE fact_match_bowling (
    match_bowl_id     NUMBER(12) NOT NULL,
    match_id          NUMBER(12) NOT NULL,
    season_key        NUMBER(6)  NOT NULL,
    inning            NUMBER(2)  NOT NULL,
    bowling_team_key  NUMBER(6)  NOT NULL,
    batting_team_key  NUMBER(6)  NOT NULL,
    player_key        NUMBER(8)  NOT NULL,
    legal_balls       NUMBER(4)  NOT NULL,
    runs_conceded     NUMBER(4)  NOT NULL,
    wickets_taken     NUMBER(2)  NOT NULL,
    dot_balls_bowled  NUMBER(4)  NOT NULL,
    wides_conceded    NUMBER(3)  NOT NULL,
    noballs_conceded  NUMBER(3)  NOT NULL,
    is_four_wickets   NUMBER(1)  NOT NULL,
    is_five_wickets   NUMBER(1)  NOT NULL,
    CONSTRAINT pk_fact_match_bowling PRIMARY KEY (match_bowl_id),
    CONSTRAINT fk_bowl_match FOREIGN KEY (match_id) REFERENCES dim_match (match_id),
    CONSTRAINT fk_bowl_player FOREIGN KEY (player_key) REFERENCES dim_player (player_key)
);

CREATE INDEX idx_ora_bat_player ON fact_match_batting (player_key, season_key);
CREATE INDEX idx_ora_bowl_player ON fact_match_bowling (player_key, season_key);
CREATE INDEX idx_ora_del_match ON fact_deliveries (match_id, inning);
