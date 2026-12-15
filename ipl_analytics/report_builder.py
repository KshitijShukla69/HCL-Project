"""Generate Markdown documentation and executive PDF reports from verified SQLite outputs."""

from __future__ import annotations

import html
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
from typing import Any

from .config import AUTHOR_NAME, AUTHOR_ROLL_NO, CRICSHEET_ZIP_URL, PROJECT_REPO_URL

BROWSER_CANDIDATES = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
)


def _find_browser() -> Path | None:
    for candidate in BROWSER_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


def _render_pdf(html_path: Path, pdf_path: Path) -> bool:
    browser = _find_browser()
    if browser is None:
        return False
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        html_path.resolve().as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return proc.returncode == 0 and pdf_path.exists()


def _fmt_int(val: Any) -> str:
    return "N/A" if val is None else f"{int(val):,}"


def _fmt_dec(val: Any) -> str:
    return "N/A" if val is None else f"{float(val):.2f}"


def _esc(val: Any) -> str:
    return html.escape(str(val)) if val is not None else ""


def write_markdown_reports(
    warehouse_dir: Path,
    docs_dir: Path,
) -> None:
    """Emit DATA_QUALITY_AUDIT.md and ANALYTICAL_INSIGHTS.md from verified pipeline results."""
    docs_dir.mkdir(parents=True, exist_ok=True)
    qa = json.loads((warehouse_dir / "data_quality_metrics.json").read_text(encoding="utf-8"))
    nulls = qa["null_counts_coerced_to_zero"]

    qa_md = [
        "# Data Quality Audit — IPL Pulse Analytics",
        "",
        "Generated automatically by `ipl_analytics.report_builder` from verified Star Schema outputs.",
        "",
        "## 1. Ingestion & Completeness",
        "",
        "| Check | Observed | Resolution |",
        "| :--- | ---: | :--- |",
        f"| Raw deliveries | {qa['raw_delivery_rows']:,} | Parsed from `all_matches.csv` |",
        f"| Clean deliveries | {qa['clean_delivery_rows']:,} | Deduplicated & standardized |",
        f"| Duplicate rows removed | {qa['duplicate_delivery_rows_found']:,} | Composite key `(match_id, innings, ball, striker, bowler, runs_off_bat, extras)` |",
        f"| Matches parsed | {qa['raw_match_count']:,} | Enriched from `*_info.csv` metadata |",
        f"| Super Over deliveries | {qa['super_over_deliveries']:,} | Flagged `is_super_over = 1`; excluded from standard batting/bowling facts |",
        f"| Negative runs anomalies | {qa['negative_runs_found']:,} | Validated non-negative domain invariant |",
        "",
        "## 2. Standardization",
        "",
        f"- **Seasons**: Normalized {len(qa['raw_season_labels'])} seasons (`{qa['raw_season_labels'][0]}` to `{qa['raw_season_labels'][-1]}`), mapping `2007/08 -> 2008`, `2009/10 -> 2010`, `2020/21 -> 2020`.",
        f"- **Teams**: Merged `Rising Pune Supergiants` into `Rising Pune Supergiant` (`{qa['raw_team_count']}` -> `{qa['clean_team_count']}` teams) and mapped franchise rebrands in `dim_team.canonical_franchise`.",
        f"- **Venues**: Consolidated `{qa['raw_venue_count']}` raw stadium names into `{qa['clean_venue_count']}` canonical venues.",
        "",
        "## 3. Null Coercion & Cricket Edge Cases",
        "",
        f"- Coerced sparse nulls to `0`: `wides={nulls['wides']:,}`, `noballs={nulls['noballs']:,}`, `byes={nulls['byes']:,}`, `legbyes={nulls['legbyes']:,}`, `penalty={nulls['penalty']:,}`, `non_boundary={nulls['non_boundary']:,}`.",
        f"- Non-boundary 4s/6s (all-run / overthrows): **{qa['non_boundary_fours_or_sixes']}** excluded from boundary counts.",
        f"- Not-out innings: **{qa['total_not_out_innings']:,}** (including **{qa['retired_hurt_events']}** `retired hurt` treated as not-out; **{qa['retired_out_events']}** `retired out` counted as dismissals).",
        f"- Undefeated career batters (`dismissals = 0`): **{qa['undefeated_career_batters']}** (`batting_average = NULL` via `NULLIF`).",
        f"- Zero-ball batting appearances: **{qa['zero_balls_faced_innings']:,}** (including **{qa['zero_balls_dismissed_diamond_ducks']}** diamond ducks).",
        f"- Zero legal-ball bowling spells: **{qa['zero_legal_balls_bowled_innings']}** (`economy_rate = NULL` via `NULLIF`).",
        "",
        "## 4. Reconciliation",
        "",
        f"- Regular-innings `fact_deliveries.runs_off_bat` == `fact_match_batting.runs_scored` == **{qa['total_bat_runs_reconciled']:,}** (diff = `0`).",
        "",
    ]
    (docs_dir / "DATA_QUALITY_AUDIT.md").write_text("\n".join(qa_md), encoding="utf-8")

    with sqlite3.connect(warehouse_dir / "ipl_pulse.db") as conn:
        bench = conn.execute(
            """
            SELECT player_name, primary_role, bat_innings, bat_not_outs, bat_runs,
                   bat_balls_faced, bat_average, bat_strike_rate, bat_fifties, bat_hundreds,
                   bowl_innings, bowl_wickets, bowl_economy
            FROM vw_player_cards
            WHERE player_name IN ('V Kohli', 'RG Sharma', 'DA Warner', 'MS Dhoni', 'JJ Bumrah')
            ORDER BY bat_runs DESC
            """
        ).fetchall()
        top_bat = conn.execute(
            "SELECT player_name, runs, batting_average, strike_rate, hundreds, fifties FROM vw_player_batting_career ORDER BY runs DESC LIMIT 5"
        ).fetchall()
        top_bowl = conn.execute(
            "SELECT player_name, wickets, economy_rate, bowling_average, bowling_strike_rate FROM vw_player_bowling_career ORDER BY wickets DESC LIMIT 5"
        ).fetchall()
        caps = conn.execute(
            """
            SELECT s.season_year,
                   b.player_name AS oc_player, b.runs AS oc_runs, b.strike_rate AS oc_sr,
                   w.player_name AS pc_player, w.wickets AS pc_wkts, w.economy_rate AS pc_econ
            FROM dim_season s
            LEFT JOIN vw_player_season_batting b ON s.season_year = b.season_year AND b.season_run_rank = 1
            LEFT JOIN vw_player_season_bowling w ON s.season_year = w.season_year AND w.season_wicket_rank = 1
            ORDER BY s.season_year DESC
            LIMIT 5
            """
        ).fetchall()

    ins_md = [
        "# Analytical Insights — IPL Pulse",
        "",
        f"Computed from **{qa['raw_match_count']:,} matches**, **{qa['clean_delivery_rows']:,} clean deliveries**, **{qa['dim_player_count']:,} players**, and **{qa['total_bat_runs_reconciled']:,} regular-innings runs**.",
        "",
        "## 1. Five-Player Benchmark Verification",
        "",
        "| Player | Role | Bat Inn | NO | Runs | BF | Avg | SR | 50/100 | Bowl Inn | Wkts | Econ |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: |",
    ]
    for r in bench:
        ins_md.append(
            f"| **{r[0]}** | {r[1]} | {r[2]} | {r[3]} | {r[4]:,} | {r[5]:,} | {_fmt_dec(r[6])} | {_fmt_dec(r[7])} | {r[8]}/{r[9]} | {r[10]} | {r[11]} | {_fmt_dec(r[12])} |"
        )
    ins_md.extend(["", "## 2. All-Time Career Leaders", "", "### Top 5 Run Scorers"])
    for idx, r in enumerate(top_bat, start=1):
        ins_md.append(
            f"{idx}. **{r[0]}** — {r[1]:,} runs (Avg {_fmt_dec(r[2])}, SR {_fmt_dec(r[3])}, {r[4]} 100s, {r[5]} 50s)"
        )
    ins_md.extend(["", "### Top 5 Wicket Takers"])
    for idx, r in enumerate(top_bowl, start=1):
        ins_md.append(
            f"{idx}. **{r[0]}** — {r[1]:,} wickets (Econ {_fmt_dec(r[2])}, Avg {_fmt_dec(r[3])}, SR {_fmt_dec(r[4])})"
        )
    ins_md.extend(
        [
            "",
            "## 3. Recent Orange & Purple Cap Champions",
            "",
            "| Season | Orange Cap | Runs | SR | Purple Cap | Wickets | Econ |",
            "| :---: | :--- | ---: | ---: | :--- | ---: | ---: |",
        ]
    )
    for r in caps:
        ins_md.append(
            f"| {r[0]} | {r[1]} | {r[2]:,} | {_fmt_dec(r[3])} | {r[4]} | {r[5]} | {_fmt_dec(r[6])} |"
        )
    ins_md.append("")
    (docs_dir / "ANALYTICAL_INSIGHTS.md").write_text("\n".join(ins_md), encoding="utf-8")


def _pdf_shell(
    title: str,
    subtitle: str,
    body_html: str,
    author_name: str = AUTHOR_NAME,
    roll_no: str = AUTHOR_ROLL_NO,
) -> str:
    """Wrap report content in a print-safe layout with fixed running header & footer on EVERY page."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>{_esc(title)}</title>
<style>
  @page {{
    size: A4;
    margin: 10mm 12mm 10mm 12mm;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    color: #1C1917;
    background: #FFFFFF;
    margin: 0;
    font-size: 9.2pt;
    line-height: 1.42;
  }}

  /* Fixed Running Header & Footer repeated on EVERY printed page */
  .running-header {{
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    height: 12mm;
    border-bottom: 1.5px solid #0F3D2E;
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #FFFFFF;
    font-size: 8pt;
    color: #44403C;
    padding-bottom: 2mm;
  }}
  .running-header .rh-left {{
    font-weight: 700;
    color: #0F3D2E;
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }}
  .running-header .rh-right {{
    font-weight: 600;
    color: #C2410C;
  }}

  .running-footer {{
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    height: 10mm;
    border-top: 1px solid #D6D3CD;
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #FFFFFF;
    font-size: 8pt;
    color: #57534E;
    padding-top: 2mm;
  }}
  .running-footer strong {{ color: #1C1917; }}

  /* Table-based page spacer ensures fixed header & footer NEVER overlap content on any page */
  table.page-frame {{
    width: 100%;
    border-collapse: collapse;
  }}
  table.page-frame > thead {{ display: table-header-group; }}
  table.page-frame > tfoot {{ display: table-footer-group; }}
  table.page-frame > thead td,
  table.page-frame > tfoot td {{ border: none; padding: 0; background: transparent; }}
  .header-spacer {{ height: 15mm; }}
  .footer-spacer {{ height: 13mm; }}
  .page-content {{ padding: 0; border: none; }}

  .hero-banner {{
    background: #F7F5F0;
    border: 1px solid #E2DDD5;
    border-left: 5px solid #0F3D2E;
    border-radius: 6px;
    padding: 12px 15px;
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 12px;
  }}
  .hero-kicker {{
    font-size: 7.8pt;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #C2410C;
    font-weight: 700;
  }}
  .hero-banner h1 {{
    margin: 2px 0 3px;
    font-size: 16.5pt;
    color: #0F3D2E;
    line-height: 1.2;
  }}
  .hero-sub {{ font-size: 9pt; color: #57534E; }}
  .hero-student {{
    text-align: right;
    font-size: 8.5pt;
    color: #1C1917;
    background: #FFFFFF;
    border: 1px solid #E2DDD5;
    border-radius: 5px;
    padding: 6px 10px;
    white-space: nowrap;
  }}

  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 9px;
    margin-bottom: 14px;
    break-inside: avoid;
  }}
  .kpi-row-5 {{
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 8px;
    margin-bottom: 14px;
    break-inside: avoid;
  }}
  .kpi {{
    background: #F7F5F0;
    border: 1px solid #E2DDD5;
    border-top: 3px solid #0F3D2E;
    padding: 8px 10px;
    border-radius: 5px;
  }}
  .kpi.accent {{ border-top-color: #C2410C; }}
  .kpi.teal {{ border-top-color: #0284C7; }}
  .kpi.purple {{ border-top-color: #6D28D9; }}
  .kpi .k {{ font-size: 7pt; text-transform: uppercase; color: #78716C; font-weight: 700; }}
  .kpi .v {{ font-size: 13pt; font-weight: 800; color: #0F3D2E; margin-top: 2px; font-variant-numeric: tabular-nums; }}
  .kpi .s {{ font-size: 7.2pt; color: #57534E; margin-top: 1px; }}

  h2 {{
    font-size: 11pt;
    color: #0F3D2E;
    border-bottom: 1.5px solid #E2DDD5;
    padding-bottom: 3px;
    margin: 14px 0 8px;
    break-after: avoid;
  }}
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    break-inside: avoid;
  }}
  .panel {{
    background: #FFFFFF;
    border: 1px solid #E2DDD5;
    border-radius: 6px;
    padding: 10px 12px;
    break-inside: avoid;
  }}
  .panel h3 {{
    margin: 0 0 8px;
    font-size: 9.5pt;
    color: #0F3D2E;
  }}

  table.data-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8.1pt;
    margin-bottom: 10px;
  }}
  table.data-table th, table.data-table td {{
    padding: 5px 6px;
    border-bottom: 1px solid #E7E5E4;
    text-align: left;
    vertical-align: top;
  }}
  table.data-table th {{
    background: #F7F5F0;
    color: #44403C;
    font-size: 7.3pt;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }}
  table.data-table tr {{ break-inside: avoid; }}
  table.data-table td.num, table.data-table th.num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  code {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 7.6pt;
    background: #F5F5F4;
    padding: 1px 3px;
    border-radius: 3px;
  }}
  .callout {{
    background: #FFF7ED;
    border: 1px solid #FED7AA;
    border-left: 4px solid #C2410C;
    padding: 8px 11px;
    border-radius: 5px;
    font-size: 8.5pt;
    margin: 8px 0 12px;
    break-inside: avoid;
  }}
  .repo-card {{
    background: #F7F5F0;
    border: 1.5px solid #0F3D2E;
    border-left: 5px solid #0F3D2E;
    border-radius: 6px;
    padding: 11px 14px;
    margin-top: 16px;
    break-inside: avoid;
  }}
  .repo-card-title {{
    font-size: 8.5pt;
    font-weight: 800;
    color: #0F3D2E;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 4px;
  }}
  .repo-card a {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 9.5pt;
    font-weight: 700;
    color: #C2410C;
    text-decoration: underline;
    word-break: break-all;
  }}
  .page-break {{ break-before: page; page-break-before: always; }}
  svg {{ width: 100%; height: auto; display: block; }}
</style>
</head>
<body>
  <div class="running-header">
    <span class="rh-left">IPL Pulse Analytics &bull; {_esc(title)}</span>
    <span class="rh-right">Name: {_esc(author_name)} &nbsp;|&nbsp; Roll No: {_esc(roll_no)}</span>
  </div>
  <div class="running-footer">
    <span><strong>Submitted By:</strong> {_esc(author_name)} &nbsp;&bull;&nbsp; <strong>Roll No:</strong> {_esc(roll_no)}</span>
    <span>IPL Player Performance Analytics (Cricsheet Star Schema Warehouse)</span>
  </div>

  <table class="page-frame">
    <thead><tr><td><div class="header-spacer"></div></td></tr></thead>
    <tfoot><tr><td><div class="footer-spacer"></div></td></tr></tfoot>
    <tbody>
      <tr>
        <td class="page-content">
          <div class="hero-banner">
            <div>
              <div class="hero-kicker">IPL Pulse &bull; Match-Centre Report</div>
              <h1>{_esc(title)}</h1>
              <div class="hero-sub">{_esc(subtitle)}</div>
            </div>
            <div class="hero-student">
              <div><strong>Name:</strong> {_esc(author_name)}</div>
              <div><strong>Roll No:</strong> {_esc(roll_no)}</div>
            </div>
          </div>
          {body_html}
        </td>
      </tr>
    </tbody>
  </table>
</body>
</html>"""


def _svg_season_runs_chart(seasons_asc: list[tuple[Any, ...]]) -> str:
    if not seasons_asc:
        return ""
    w, h, pad_l, pad_r, pad_t, pad_b = 640, 175, 44, 20, 18, 28
    max_runs = max((r[2] for r in seasons_asc), default=1) or 1
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    bar_w = max(plot_w / len(seasons_asc) - 6, 8)
    bars = []
    for i, row in enumerate(seasons_asc):
        yr, _matches, runs, *_ = row
        cx = pad_l + (i + 0.5) * (plot_w / len(seasons_asc))
        bh = (runs / max_runs) * plot_h
        y = pad_t + plot_h - bh
        bars.append(
            f'<rect x="{cx - bar_w / 2:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="2.5" fill="#0F3D2E" opacity="0.88" />'
            f'<text x="{cx:.1f}" y="{y - 3:.1f}" text-anchor="middle" fill="#44403C" font-size="7.5">{runs // 1000}k</text>'
            f'<text x="{cx:.1f}" y="{h - 10}" text-anchor="middle" fill="#57534E" font-size="8.5">{str(yr)[-2:]}</text>'
        )
    return (
        f'<svg viewBox="0 0 {w} {h}">'
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" stroke="#D6D3CD" />'
        + "".join(bars)
        + "</svg>"
    )


def _svg_horiz_bars(items: list[tuple[str, int]], fill: str) -> str:
    if not items:
        return ""
    w, row_h = 340, 20
    h = len(items) * row_h + 6
    max_v = max((v for _, v in items), default=1) or 1
    rows = []
    for i, (label, val) in enumerate(items):
        y = i * row_h + 3
        bw = max((val / max_v) * 165, 4)
        rows.append(
            f'<text x="0" y="{y + 12}" fill="#1C1917" font-size="9.2" font-weight="600">{_esc(label)}</text>'
            f'<rect x="115" y="{y + 2}" width="{bw:.1f}" height="12" rx="3" fill="{fill}" />'
            f'<text x="{120 + bw:.1f}" y="{y + 12}" fill="#1C1917" font-size="9" font-weight="700">{val:,}</text>'
        )
    return f'<svg viewBox="0 0 {w} {h}">{"".join(rows)}</svg>'


def generate_pdf_reports(
    warehouse_dir: Path,
    reports_dir: Path,
    web_exports_dir: Path,
    raw_dir: Path | None = None,
) -> list[Path]:
    """Build HTML & PDF Dataset Proof/Metadata and IPL Performance Dashboard reports."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    web_exports_dir.mkdir(parents=True, exist_ok=True)
    scratch_dir = reports_dir / "_tmp"
    scratch_dir.mkdir(parents=True, exist_ok=True)

    resolved_raw = raw_dir or Path("data/raw")
    zip_path = resolved_raw / "ipl_male_csv2.zip"
    zip_mb = f"{zip_path.stat().st_size / (1024 * 1024):.2f} MB" if zip_path.exists() else "N/A"
    raw_csv_path = resolved_raw / "all_matches.csv"
    raw_csv_mb = (
        f"{raw_csv_path.stat().st_size / (1024 * 1024):.2f} MB"
        if raw_csv_path.exists()
        else "N/A"
    )
    info_csv_count = len(list(resolved_raw.glob("*_info.csv"))) if resolved_raw.exists() else 0

    qa = json.loads((warehouse_dir / "data_quality_metrics.json").read_text(encoding="utf-8"))
    nulls = qa["null_counts_coerced_to_zero"]

    table_descriptions = {
        "dim_season": ("season_key", "IPL season year, Cricsheet label & match count"),
        "dim_venue": ("venue_key", "Consolidated canonical stadiums & cities"),
        "dim_team": ("team_key", "Era team names, short codes & canonical franchises"),
        "dim_player": ("player_key", "Player registry, inferred role & career span"),
        "dim_match": ("match_id", "Match date, venue, teams, toss, winner & PoM"),
        "fact_deliveries": ("delivery_id", "Ball-by-ball deliveries with phase & extras flags"),
        "fact_match_batting": ("match_bat_id", "Match-inning-batter summary (excl. Super Overs)"),
        "fact_match_bowling": ("match_bowl_id", "Match-inning-bowler summary (excl. Super Overs)"),
    }

    with sqlite3.connect(warehouse_dir / "ipl_pulse.db") as conn:
        table_inventory = []
        for tbl, (pk, desc) in table_descriptions.items():
            cnt = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            table_inventory.append((tbl, pk, len(cols), cnt, ", ".join(cols[:6]) + ("..." if len(cols) > 6 else ""), desc))

        seasons_asc = conn.execute(
            """
            SELECT s.season_year, s.match_count, s.total_runs, s.total_wickets, s.avg_run_rate, s.season_label
            FROM vw_season_summary s
            ORDER BY s.season_year ASC
            """
        ).fetchall()

        teams_rows = conn.execute(
            "SELECT team_name, team_short_code, canonical_franchise FROM dim_team ORDER BY team_name"
        ).fetchall()

        kpis = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM dim_match),
                (SELECT COUNT(*) FROM dim_player),
                (SELECT COUNT(*) FROM fact_deliveries),
                (SELECT SUM(runs_scored) FROM fact_match_batting),
                (SELECT SUM(wickets_taken) FROM fact_match_bowling),
                (SELECT SUM(fours) FROM fact_match_batting),
                (SELECT SUM(sixes) FROM fact_match_batting),
                (SELECT COUNT(*) FROM dim_season),
                (SELECT COUNT(*) FROM dim_venue)
            """
        ).fetchone()

        bench = conn.execute(
            """
            SELECT player_name, primary_role, bat_innings, bat_not_outs, bat_runs,
                   bat_balls_faced, bat_average, bat_strike_rate, bat_fifties, bat_hundreds,
                   bowl_innings, bowl_wickets, bowl_economy
            FROM vw_player_cards
            WHERE player_name IN ('V Kohli', 'RG Sharma', 'DA Warner', 'MS Dhoni', 'JJ Bumrah')
            ORDER BY bat_runs DESC
            """
        ).fetchall()

        top_batters = conn.execute(
            """
            SELECT player_name, primary_role, innings, not_outs, runs, highest_score,
                   batting_average, strike_rate, hundreds, fifties
            FROM vw_player_batting_career
            ORDER BY runs DESC
            LIMIT 10
            """
        ).fetchall()

        top_bowlers = conn.execute(
            """
            SELECT player_name, innings_bowled, overs_display, runs_conceded, wickets,
                   economy_rate, bowling_average, bowling_strike_rate
            FROM vw_player_bowling_career
            ORDER BY wickets DESC
            LIMIT 10
            """
        ).fetchall()

        franchises = conn.execute(
            """
            SELECT fs.canonical_franchise, fs.matches_played, fs.wins, fs.win_pct,
                   COALESCE(b.runs_scored, 0), COALESCE(w.wickets_taken, 0)
            FROM vw_franchise_summary fs
            LEFT JOIN (
                SELECT t.canonical_franchise, SUM(f.runs_scored) AS runs_scored
                FROM fact_match_batting f JOIN dim_team t ON f.batting_team_key = t.team_key
                GROUP BY t.canonical_franchise
            ) b ON fs.canonical_franchise = b.canonical_franchise
            LEFT JOIN (
                SELECT t.canonical_franchise, SUM(f.wickets_taken) AS wickets_taken
                FROM fact_match_bowling f JOIN dim_team t ON f.bowling_team_key = t.team_key
                GROUP BY t.canonical_franchise
            ) w ON fs.canonical_franchise = w.canonical_franchise
            ORDER BY fs.wins DESC, fs.matches_played DESC
            """
        ).fetchall()

        season_caps = conn.execute(
            """
            SELECT s.season_year, s.match_count, s.total_runs, s.total_wickets,
                   b.player_name, b.runs, b.strike_rate,
                   w.player_name, w.wickets, w.economy_rate
            FROM vw_season_summary s
            LEFT JOIN vw_player_season_batting b ON s.season_year = b.season_year AND b.season_run_rank = 1
            LEFT JOIN vw_player_season_bowling w ON s.season_year = w.season_year AND w.season_wicket_rank = 1
            ORDER BY s.season_year DESC
            """
        ).fetchall()

        ties_2024 = conn.execute(
            """
            SELECT player_name, primary_franchise, wickets, economy_rate,
                   season_wicket_rank, season_wicket_dense_rank
            FROM vw_player_season_bowling
            WHERE season_year = 2024 AND wickets = 19
            ORDER BY season_wicket_rank
            """
        ).fetchall()

    # -------------------------------------------------------------------------
    # PDF 1: DATASET PROOF & METADATA REPORT
    # -------------------------------------------------------------------------
    proof_body = f"""
    <div class="kpi-row">
      <div class="kpi"><div class="k">Matches Parsed</div><div class="v">{qa['raw_match_count']:,}</div><div class="s">{len(qa['raw_season_labels'])} IPL Seasons</div></div>
      <div class="kpi accent"><div class="k">Clean Deliveries</div><div class="v">{qa['clean_delivery_rows']:,}</div><div class="s">Super Overs: {qa['super_over_deliveries']:,}</div></div>
      <div class="kpi teal"><div class="k">Unique Players</div><div class="v">{qa['dim_player_count']:,}</div><div class="s">{qa['clean_venue_count']} Canonical Venues</div></div>
      <div class="kpi purple"><div class="k">Reconciled Runs</div><div class="v">{qa['total_bat_runs_reconciled']:,}</div><div class="s">0-Run Discrepancy</div></div>
    </div>

    <h2>1. Raw Source Provenance &amp; Archive Metadata</h2>
    <table class="data-table">
      <thead><tr><th>Metadata Field</th><th>Verified Value</th><th>Notes</th></tr></thead>
      <tbody>
        <tr><td><strong>Dataset Source</strong></td><td><code>{CRICSHEET_ZIP_URL}</code></td><td>Official Cricsheet IPL Male CSV2 Archive</td></tr>
        <tr><td><strong>Archive File</strong></td><td><code>data/raw/ipl_male_csv2.zip</code> ({zip_mb})</td><td>Extracted into {info_csv_count:,} match <code>*_info.csv</code> files + <code>all_matches.csv</code> ({raw_csv_mb})</td></tr>
        <tr><td><strong>Season Range</strong></td><td>{qa['raw_season_labels'][0]} &ndash; {qa['raw_season_labels'][-1]}</td><td>Normalized split-year labels (`2007/08 &rarr; 2008`, `2009/10 &rarr; 2010`, `2020/21 &rarr; 2020`)</td></tr>
        <tr><td><strong>Warehouse Engine</strong></td><td><code>data/warehouse/ipl_pulse.db</code></td><td>Indexed SQLite Star Schema + Oracle 19c/21c/23ai DDL &amp; PL/SQL package</td></tr>
      </tbody>
    </table>

    <h2>2. Star Schema Table Inventory &amp; Row Counts</h2>
    <table class="data-table">
      <thead><tr><th>Table Name</th><th>Primary Key</th><th class="num">Cols</th><th class="num">Row Count</th><th>Sample Columns</th><th>Purpose</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td><code>{t}</code></td><td><code>{pk}</code></td><td class='num'>{ncols}</td><td class='num'><strong>{cnt:,}</strong></td><td><code>{_esc(scols)}</code></td><td>{_esc(desc)}</td></tr>" for t, pk, ncols, cnt, scols, desc in table_inventory)}
      </tbody>
    </table>

    <h2>3. Data Quality, Null Coercion &amp; Cricket-Law Edge Cases</h2>
    <table class="data-table">
      <thead><tr><th>Check / Cricket Law Rule</th><th class="num">Observed Count</th><th>Handling in ETL, SQL &amp; DAX</th></tr></thead>
      <tbody>
        <tr><td>Sparse extras nulls coerced to <code>0</code></td><td class="num">wides: {nulls['wides']:,} &bull; noballs: {nulls['noballs']:,}</td><td>Byes ({nulls['byes']:,}), legbyes ({nulls['legbyes']:,}), penalty ({nulls['penalty']:,}), non_boundary ({nulls['non_boundary']:,}) coerced to <code>0</code></td></tr>
        <tr><td>Non-boundary 4s &amp; 6s (all-run / overthrows)</td><td class="num">{qa['non_boundary_fours_or_sixes']}</td><td><code>non_boundary = "true"</code> parsed cleanly; excluded from boundary counts</td></tr>
        <tr><td>Duplicate delivery check</td><td class="num">{qa['duplicate_delivery_rows_found']}</td><td>Composite key preserves string <code>ball</code> (e.g. <code>1.10</code> vs <code>1.1</code> not collapsed)</td></tr>
        <tr><td>Super Over deliveries (<code>inning &gt; 2</code>)</td><td class="num">{qa['super_over_deliveries']:,}</td><td>Flagged <code>is_super_over = 1</code>; excluded from standard batting/bowling career facts</td></tr>
        <tr><td>Not-out innings &amp; <code>retired hurt</code></td><td class="num">{qa['total_not_out_innings']:,}</td><td>Includes {qa['retired_hurt_events']} <code>retired hurt</code> (not-out); {qa['retired_out_events']} <code>retired out</code> counted as dismissals</td></tr>
        <tr><td>Undefeated career batters (0 dismissals)</td><td class="num">{qa['undefeated_career_batters']}</td><td><code>NULLIF(dismissals, 0)</code> returns <code>NULL</code> / <code>N/A</code> instead of divide-by-zero</td></tr>
        <tr><td>Zero-ball batting appearances</td><td class="num">{qa['zero_balls_faced_innings']:,}</td><td>Includes {qa['zero_balls_dismissed_diamond_ducks']} diamond ducks; <code>NULLIF(balls_faced, 0)</code> protects strike rate</td></tr>
        <tr><td>Zero legal-ball bowling spells</td><td class="num">{qa['zero_legal_balls_bowled_innings']}</td><td><code>NULLIF(legal_balls, 0)</code> protects bowling economy &amp; strike rate</td></tr>
        <tr><td>Venue &amp; team standardization</td><td class="num">{qa['raw_venue_count']} &rarr; {qa['clean_venue_count']} venues</td><td>Teams consolidated ({qa['raw_team_count']} &rarr; {qa['clean_team_count']}); rebrands mapped in <code>dim_team.canonical_franchise</code></td></tr>
      </tbody>
    </table>

    <div class="callout">
      <strong>Reconciliation Proof:</strong> Sum of regular-innings <code>runs_off_bat</code> in <code>fact_deliveries</code> equals sum of <code>runs_scored</code> in <code>fact_match_batting</code>: <strong>{qa['total_bat_runs_reconciled']:,} runs</strong> (discrepancy = <strong>0</strong>).
    </div>

    <div class="page-break"></div>

    <h2>4. Team &amp; Canonical Franchise Registry (<code>dim_team</code>)</h2>
    <table class="data-table">
      <thead><tr><th>Historical / Era Team Name</th><th>Code</th><th>Canonical Franchise</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td>{_esc(t[0])}</td><td><code>{_esc(t[1])}</code></td><td><strong>{_esc(t[2])}</strong></td></tr>" for t in teams_rows)}
      </tbody>
    </table>

    <h2>5. Season Coverage Metadata (<code>dim_season</code>)</h2>
    <table class="data-table">
      <thead><tr><th>Season Year</th><th>Raw Label</th><th class="num">Matches</th><th class="num">Total Runs</th><th class="num">Wickets</th><th class="num">Avg Run Rate</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td><strong>{s[0]}</strong></td><td><code>{_esc(s[5])}</code></td><td class='num'>{s[1]}</td><td class='num'>{s[2]:,}</td><td class='num'>{s[3]:,}</td><td class='num'>{_fmt_dec(s[4])}</td></tr>" for s in seasons_asc)}
      </tbody>
    </table>

    <div class="repo-card">
      <div class="repo-card-title">GIT REPO LINK OF THE PROJECT</div>
      <a href="{_esc(PROJECT_REPO_URL)}">{_esc(PROJECT_REPO_URL)}</a>
    </div>
    """
    proof_html = scratch_dir / "dataset_proof_and_metadata.html"
    proof_html.write_text(
        _pdf_shell(
            "IPL Dataset Proof & Metadata Report",
            f"Cricsheet Source Provenance, Star Schema Inventory & Reconciliation ({qa['raw_season_labels'][0]}–{qa['raw_season_labels'][-1]})",
            proof_body,
        ),
        encoding="utf-8",
    )

    # -------------------------------------------------------------------------
    # PDF 2: IPL PERFORMANCE DASHBOARD REPORT
    # -------------------------------------------------------------------------
    season_chart_svg = _svg_season_runs_chart(seasons_asc)
    bat_chart_svg = _svg_horiz_bars([(r[0], r[4]) for r in top_batters[:8]], "#0F3D2E")
    bowl_chart_svg = _svg_horiz_bars([(r[0], r[4]) for r in top_bowlers[:8]], "#C2410C")

    dash_body = f"""
    <div class="kpi-row-5">
      <div class="kpi"><div class="k">Matches</div><div class="v">{kpis[0]:,}</div><div class="s">{kpis[7]} Seasons &bull; {kpis[8]} Venues</div></div>
      <div class="kpi accent"><div class="k">Players</div><div class="v">{kpis[1]:,}</div><div class="s">{kpis[2]:,} Deliveries</div></div>
      <div class="kpi teal"><div class="k">Total Runs</div><div class="v">{kpis[3]:,}</div><div class="s">Regular Innings</div></div>
      <div class="kpi purple"><div class="k">Bowler Wkts</div><div class="v">{kpis[4]:,}</div><div class="s">Excl. Run Outs</div></div>
      <div class="kpi"><div class="k">4s / 6s</div><div class="v">{kpis[5]:,} / {kpis[6]:,}</div><div class="s">True Boundaries</div></div>
    </div>

    <div class="panel" style="margin-bottom: 12px;">
      <h3>Season-by-Season Scoring Evolution (Total Runs per IPL Season)</h3>
      {season_chart_svg}
    </div>

    <div class="grid-2" style="margin-bottom: 12px;">
      <div class="panel">
        <h3>Top 8 All-Time Run Scorers</h3>
        {bat_chart_svg}
      </div>
      <div class="panel">
        <h3>Top 8 All-Time Wicket Takers</h3>
        {bowl_chart_svg}
      </div>
    </div>

    <h2>1. Five-Player Benchmark Verification</h2>
    <table class="data-table">
      <thead><tr><th>Player</th><th>Role</th><th class="num">Bat Inn</th><th class="num">NO</th><th class="num">Runs</th><th class="num">Balls</th><th class="num">Avg</th><th class="num">SR</th><th class="num">50/100</th><th class="num">Wkts</th><th class="num">Econ</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td><strong>{_esc(r[0])}</strong></td><td>{_esc(r[1])}</td><td class='num'>{r[2]}</td><td class='num'>{r[3]}</td><td class='num'><strong>{r[4]:,}</strong></td><td class='num'>{r[5]:,}</td><td class='num'>{_fmt_dec(r[6])}</td><td class='num'>{_fmt_dec(r[7])}</td><td class='num'>{r[8]}/{r[9]}</td><td class='num'>{r[11]}</td><td class='num'>{_fmt_dec(r[12])}</td></tr>" for r in bench)}
      </tbody>
    </table>

    <div class="page-break"></div>

    <h2>2. All-Time Career Batting Top 10</h2>
    <table class="data-table">
      <thead><tr><th>#</th><th>Player</th><th>Role</th><th class="num">Inn</th><th class="num">NO</th><th class="num">Runs</th><th class="num">HS</th><th class="num">Avg</th><th class="num">SR</th><th class="num">100s / 50s</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td>{i}</td><td><strong>{_esc(r[0])}</strong></td><td>{_esc(r[1])}</td><td class='num'>{r[2]}</td><td class='num'>{r[3]}</td><td class='num'><strong>{r[4]:,}</strong></td><td class='num'>{r[5]}</td><td class='num'>{_fmt_dec(r[6])}</td><td class='num'>{_fmt_dec(r[7])}</td><td class='num'>{r[8]} / {r[9]}</td></tr>" for i, r in enumerate(top_batters, 1))}
      </tbody>
    </table>

    <h2>3. All-Time Career Bowling Top 10</h2>
    <table class="data-table">
      <thead><tr><th>#</th><th>Player</th><th class="num">Inn</th><th class="num">Overs</th><th class="num">Runs</th><th class="num">Wickets</th><th class="num">Economy</th><th class="num">Avg</th><th class="num">SR</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td>{i}</td><td><strong>{_esc(r[0])}</strong></td><td class='num'>{r[1]}</td><td class='num'>{_esc(r[2])}</td><td class='num'>{r[3]:,}</td><td class='num'><strong>{r[4]}</strong></td><td class='num'>{_fmt_dec(r[5])}</td><td class='num'>{_fmt_dec(r[6])}</td><td class='num'>{_fmt_dec(r[7])}</td></tr>" for i, r in enumerate(top_bowlers, 1))}
      </tbody>
    </table>

    <h2>4. Canonical Franchise Dominance Matrix</h2>
    <table class="data-table">
      <thead><tr><th>Franchise</th><th class="num">Matches</th><th class="num">Wins</th><th class="num">Win %</th><th class="num">Total Runs</th><th class="num">Wickets Taken</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td><strong>{_esc(f[0])}</strong></td><td class='num'>{f[1]}</td><td class='num'>{f[2]}</td><td class='num'><strong>{_fmt_dec(f[3])}%</strong></td><td class='num'>{f[4]:,}</td><td class='num'>{f[5]:,}</td></tr>" for f in franchises)}
      </tbody>
    </table>

    <div class="page-break"></div>

    <h2>5. Season Honours History (Orange Cap &amp; Purple Cap)</h2>
    <table class="data-table">
      <thead><tr><th>Season</th><th class="num">Matches</th><th class="num">Total Runs</th><th>Orange Cap</th><th class="num">Runs (SR)</th><th>Purple Cap</th><th class="num">Wkts (Econ)</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td><strong>{s[0]}</strong></td><td class='num'>{s[1]}</td><td class='num'>{s[2]:,}</td><td><strong>{_esc(s[4])}</strong></td><td class='num'>{s[5]:,} ({_fmt_dec(s[6])})</td><td><strong>{_esc(s[7])}</strong></td><td class='num'>{s[8]} ({_fmt_dec(s[9])})</td></tr>" for s in season_caps)}
      </tbody>
    </table>

    <h2>6. Ranking Tie-Break Verification (IPL 2024 Five-Way 19-Wicket Tie)</h2>
    <table class="data-table">
      <thead><tr><th>Bowler</th><th>Franchise</th><th class="num">Wickets</th><th class="num">Economy</th><th class="num">RANK()</th><th class="num">DENSE_RANK()</th></tr></thead>
      <tbody>
        {"".join(f"<tr><td><strong>{_esc(t[0])}</strong></td><td>{_esc(t[1])}</td><td class='num'>{t[2]}</td><td class='num'>{_fmt_dec(t[3])}</td><td class='num'>#{t[4]}</td><td class='num'>#{t[5]}</td></tr>" for t in ties_2024)}
      </tbody>
    </table>

    <div class="repo-card">
      <div class="repo-card-title">GIT REPO LINK OF THE PROJECT</div>
      <a href="{_esc(PROJECT_REPO_URL)}">{_esc(PROJECT_REPO_URL)}</a>
    </div>
    """
    dash_html = scratch_dir / "ipl_performance_dashboard.html"
    dash_html.write_text(
        _pdf_shell(
            "IPL Performance Dashboard Report",
            "Executive KPIs, Career Leaderboards, Franchise Dominance & Season Cap Champions",
            dash_body,
        ),
        encoding="utf-8",
    )

    created: list[Path] = []
    pairs = [
        (proof_html, reports_dir / "IPL_Dataset_Proof_and_Metadata_Report.pdf"),
        (dash_html, reports_dir / "IPL_Performance_Dashboard_Report.pdf"),
    ]
    for html_file, pdf_file in pairs:
        if _render_pdf(html_file, pdf_file):
            shutil.copy2(pdf_file, web_exports_dir / pdf_file.name)
            created.append(pdf_file)

    shutil.rmtree(scratch_dir, ignore_errors=True)
    return created
