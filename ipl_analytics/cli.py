"""Unified CLI entry point for IPL Pulse Analytics."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

from .config import (
    DEFAULT_DOCS_DIR,
    DEFAULT_RAW_DIR,
    DEFAULT_REPORTS_DIR,
    DEFAULT_WAREHOUSE_DIR,
    DEFAULT_WEB_DATA_DIR,
    DEFAULT_WEB_EXPORTS_DIR,
)
from .ingestion import fetch_cricsheet_archive
from .report_builder import generate_pdf_reports, write_markdown_reports
from .transformer import execute_etl_pipeline
from .warehouse import build_sqlite_warehouse, export_web_bundle


def _cmd_fetch(args: argparse.Namespace) -> None:
    fetch_cricsheet_archive(args.raw_dir, force=args.force)


def _cmd_etl(args: argparse.Namespace) -> None:
    qa = execute_etl_pipeline(args.raw_dir, args.warehouse_dir)
    print(
        f"ETL complete: {qa['clean_delivery_rows']:,} deliveries, "
        f"{qa['raw_match_count']:,} matches, {qa['dim_player_count']:,} players, "
        f"reconciled runs = {qa['total_bat_runs_reconciled']:,}"
    )


def _cmd_warehouse(args: argparse.Namespace) -> None:
    db_path = build_sqlite_warehouse(args.warehouse_dir)
    bundle = export_web_bundle(db_path, args.warehouse_dir, args.web_json)
    print(f"SQLite warehouse built: {db_path}")
    print(f"Web bundle exported: {args.web_json} ({len(bundle['player_cards'])} players)")


def _cmd_reports(args: argparse.Namespace) -> None:
    write_markdown_reports(args.warehouse_dir, args.docs_dir)
    pdfs = generate_pdf_reports(args.warehouse_dir, args.reports_dir, args.web_exports_dir)
    print(f"Updated Markdown docs in {args.docs_dir}")
    print(f"Generated {len(pdfs)} PDF reports in {args.reports_dir}")


def _cmd_serve(args: argparse.Namespace) -> None:
    web_dir = Path("web_app").resolve()
    handler = partial(SimpleHTTPRequestHandler, directory=str(web_dir))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/index.html"
    print(f"Serving IPL Pulse Match-Centre at {url} (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


def _cmd_run_all(args: argparse.Namespace) -> None:
    _cmd_fetch(args)
    _cmd_etl(args)
    _cmd_warehouse(args)
    _cmd_reports(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m ipl_analytics",
        description="IPL Pulse Analytics — ETL, Star Schema Warehouse & Match-Centre CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="Download official Cricsheet IPL CSV2 archive")
    p_fetch.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    p_fetch.add_argument("--force", action="store_true")
    p_fetch.set_defaults(func=_cmd_fetch)

    p_etl = sub.add_parser("etl", help="Clean raw CSVs and build Star Schema CSVs")
    p_etl.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    p_etl.add_argument("--warehouse-dir", type=Path, default=DEFAULT_WAREHOUSE_DIR)
    p_etl.set_defaults(func=_cmd_etl)

    p_wh = sub.add_parser("warehouse", help="Build SQLite warehouse and export web JSON/JS")
    p_wh.add_argument("--warehouse-dir", type=Path, default=DEFAULT_WAREHOUSE_DIR)
    p_wh.add_argument(
        "--web-json", type=Path, default=DEFAULT_WEB_DATA_DIR / "analytics_bundle.json"
    )
    p_wh.set_defaults(func=_cmd_warehouse)

    p_rep = sub.add_parser("reports", help="Generate Markdown docs and PDF reports")
    p_rep.add_argument("--warehouse-dir", type=Path, default=DEFAULT_WAREHOUSE_DIR)
    p_rep.add_argument("--docs-dir", type=Path, default=DEFAULT_DOCS_DIR)
    p_rep.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    p_rep.add_argument("--web-exports-dir", type=Path, default=DEFAULT_WEB_EXPORTS_DIR)
    p_rep.set_defaults(func=_cmd_reports)

    p_srv = sub.add_parser("serve", help="Serve the interactive web dashboard locally")
    p_srv.add_argument("--port", type=int, default=8080)
    p_srv.add_argument("--no-browser", action="store_true")
    p_srv.set_defaults(func=_cmd_serve)

    p_all = sub.add_parser("run-all", help="Execute fetch -> etl -> warehouse -> reports")
    p_all.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    p_all.add_argument("--warehouse-dir", type=Path, default=DEFAULT_WAREHOUSE_DIR)
    p_all.add_argument(
        "--web-json", type=Path, default=DEFAULT_WEB_DATA_DIR / "analytics_bundle.json"
    )
    p_all.add_argument("--docs-dir", type=Path, default=DEFAULT_DOCS_DIR)
    p_all.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    p_all.add_argument("--web-exports-dir", type=Path, default=DEFAULT_WEB_EXPORTS_DIR)
    p_all.add_argument("--force", action="store_true")
    p_all.set_defaults(func=_cmd_run_all)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)
