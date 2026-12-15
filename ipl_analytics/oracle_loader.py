"""Batch loader for Oracle Database (19c / 21c / 23ai) using python-oracledb."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any

from .warehouse import TABLE_LOAD_ORDER


def load_star_schema_to_oracle(
    user: str,
    password: str,
    dsn: str,
    warehouse_dir: Path,
    batch_size: int = 5000,
) -> dict[str, int]:
    """Load all Star Schema CSVs into Oracle Database in dependency order."""
    import oracledb  # Optional dependency for Oracle deployments

    loaded: dict[str, int] = {}
    with oracledb.connect(user=user, password=password, dsn=dsn) as conn:
        for table in TABLE_LOAD_ORDER:
            csv_path = warehouse_dir / f"{table}.csv"
            with csv_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.reader(fh)
                headers = next(reader)
                placeholders = ", ".join(f":{i + 1}" for i in range(len(headers)))
                sql = f"INSERT INTO {table} ({', '.join(headers)}) VALUES ({placeholders})"
                cur = conn.cursor()
                batch: list[list[Any]] = []
                total = 0
                for row in reader:
                    batch.append([None if c == "" else c for c in row])
                    if len(batch) >= batch_size:
                        cur.executemany(sql, batch)
                        total += len(batch)
                        batch.clear()
                if batch:
                    cur.executemany(sql, batch)
                    total += len(batch)
                conn.commit()
                cur.close()
                loaded[table] = total
    return loaded


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Star Schema CSVs into Oracle DB.")
    parser.add_argument("--user", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--warehouse-dir", type=Path, default=Path("data/warehouse"))
    args = parser.parse_args()

    counts = load_star_schema_to_oracle(args.user, args.password, args.dsn, args.warehouse_dir)
    for tbl, cnt in counts.items():
        print(f"Loaded {cnt:,} rows into {tbl.upper()}")


if __name__ == "__main__":
    main()
