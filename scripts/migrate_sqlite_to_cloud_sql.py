#!/usr/bin/env python3
"""
Non-Destructive Historical SQLite -> Cloud SQL PostgreSQL Export / Migration Helper
==================================================================================
Reads EnzySoil AI's local SQLite database (`data/enzysoil.db`) strictly in
read-only URI mode (`mode=ro`) without modifying or deleting any local records,
and either prints an inventory summary (--dry-run) or loads historical runs and
revalidation audits into a remote Cloud SQL PostgreSQL DSN (`CLOUD_SQL_DSN`).
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "enzysoil.db"


def inspect_sqlite_readonly(db_path: Path) -> dict:
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite archive not found: {db_path}")

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cur = conn.cursor()
    tables = [
        row[0]
        for row in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    ]
    counts = {}
    for table in tables:
        counts[table] = cur.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    conn.close()
    return {"database_path": str(db_path), "tables": counts}


def migrate_to_cloud_sql(db_path: Path, pg_dsn: str) -> dict:
    try:
        import psycopg  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Install psycopg[binary] in your cloud migration job container to push to Cloud SQL."
        ) from exc

    sq = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    sq.row_factory = sqlite3.Row
    migrated = {"research_runs": 0, "staging_research_sessions": 0}

    with psycopg.connect(pg_dsn) as pg:
        with pg.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS legacy_research_runs (
                    id INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    pesticide TEXT NOT NULL,
                    request_json JSONB NOT NULL,
                    result_json JSONB NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS staging_research_sessions (
                    task_id TEXT PRIMARY KEY,
                    compound_name TEXT NOT NULL,
                    confidence_tier TEXT NOT NULL,
                    challenger_certification TEXT NOT NULL,
                    execution_time_seconds DOUBLE PRECISION,
                    full_report_json JSONB NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

            try:
                for row in sq.execute(
                    "SELECT id, created_at, pesticide, request_json, result_json FROM research_runs"
                ):
                    cur.execute(
                        """
                        INSERT INTO legacy_research_runs (id, created_at, pesticide, request_json, result_json)
                        VALUES (%s, %s, %s, %s::jsonb, %s::jsonb)
                        ON CONFLICT (id) DO NOTHING
                        """,
                        (
                            row["id"],
                            row["created_at"],
                            row["pesticide"],
                            row["request_json"],
                            row["result_json"],
                        ),
                    )
                    migrated["research_runs"] += 1
            except sqlite3.OperationalError:
                pass

            try:
                for row in sq.execute(
                    """
                    SELECT task_id, compound_name, confidence_tier,
                           challenger_certification, execution_time_seconds, full_report_json
                    FROM staging_research_sessions
                    """
                ):
                    cur.execute(
                        """
                        INSERT INTO staging_research_sessions (
                            task_id, compound_name, confidence_tier,
                            challenger_certification, execution_time_seconds, full_report_json
                        )
                        VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                        ON CONFLICT (task_id) DO NOTHING
                        """,
                        (
                            row["task_id"],
                            row["compound_name"],
                            row["confidence_tier"],
                            row["challenger_certification"],
                            row["execution_time_seconds"],
                            row["full_report_json"],
                        ),
                    )
                    migrated["staging_research_sessions"] += 1
            except sqlite3.OperationalError:
                pass

        pg.commit()
    sq.close()
    return migrated


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect and migrate EnzySoil SQLite to Cloud SQL PostgreSQL.")
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--dry-run", action="store_true", help="Inspect SQLite table counts without writing to PostgreSQL.")
    args = parser.parse_args()

    inventory = inspect_sqlite_readonly(args.db_path)
    if args.dry_run:
        print(json.dumps({"mode": "dry_run", **inventory}, indent=2))
        return

    pg_dsn = os.getenv("CLOUD_SQL_DSN", "").strip() or os.getenv("DATABASE_URL", "").strip()
    if not pg_dsn:
        raise SystemExit("CLOUD_SQL_DSN or DATABASE_URL must be set unless --dry-run is used.")

    result = migrate_to_cloud_sql(args.db_path, pg_dsn)
    print(json.dumps({"mode": "migrated", **inventory, "migrated": result}, indent=2))


if __name__ == "__main__":
    main()
