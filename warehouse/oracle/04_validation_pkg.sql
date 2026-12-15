-- =============================================================================
-- IPL Pulse Analytics — PL/SQL Audit & Player Profile Package
-- =============================================================================

CREATE OR REPLACE PACKAGE pkg_ipl_pulse_audit AS
    PROCEDURE verify_run_reconciliation(p_status OUT VARCHAR2);
    PROCEDURE print_player_summary(p_player_name IN VARCHAR2);
END pkg_ipl_pulse_audit;
/

CREATE OR REPLACE PACKAGE BODY pkg_ipl_pulse_audit AS
    PROCEDURE verify_run_reconciliation(p_status OUT VARCHAR2) IS
        v_del_runs NUMBER;
        v_bat_runs NUMBER;
    BEGIN
        SELECT NVL(SUM(runs_off_bat), 0)
        INTO v_del_runs
        FROM fact_deliveries
        WHERE is_super_over = 0;

        SELECT NVL(SUM(runs_scored), 0)
        INTO v_bat_runs
        FROM fact_match_batting;

        IF v_del_runs = v_bat_runs THEN
            p_status := 'PASS: Reconciled ' || v_bat_runs || ' regular-innings runs.';
        ELSE
            p_status := 'FAIL: fact_deliveries=' || v_del_runs || ' vs fact_match_batting=' || v_bat_runs;
        END IF;
    END verify_run_reconciliation;

    PROCEDURE print_player_summary(p_player_name IN VARCHAR2) IS
        v_runs NUMBER := 0;
        v_avg  NUMBER;
        v_sr   NUMBER;
        v_wkts NUMBER := 0;
        v_econ NUMBER;
    BEGIN
        SELECT NVL(b.runs, 0), b.batting_average, b.strike_rate, NVL(w.wickets, 0), w.economy_rate
        INTO v_runs, v_avg, v_sr, v_wkts, v_econ
        FROM dim_player p
        LEFT JOIN vw_player_batting_career b ON p.player_key = b.player_key
        LEFT JOIN vw_player_bowling_career w ON p.player_key = w.player_key
        WHERE p.player_name = p_player_name;

        DBMS_OUTPUT.PUT_LINE(
            p_player_name || ' | Runs=' || v_runs ||
            ' | Avg=' || NVL(TO_CHAR(v_avg), 'N/A') ||
            ' | SR=' || NVL(TO_CHAR(v_sr), 'N/A') ||
            ' | Wkts=' || v_wkts ||
            ' | Econ=' || NVL(TO_CHAR(v_econ), 'N/A')
        );
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            DBMS_OUTPUT.PUT_LINE('Player not found: ' || p_player_name);
    END print_player_summary;
END pkg_ipl_pulse_audit;
/
