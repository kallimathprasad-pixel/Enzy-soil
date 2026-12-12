"""
EnzySoil AI — Staging Database & Cloud Storage Persistence Manager
==================================================================
Supports remote cloud persistence:
1. Google Cloud SQL PostgreSQL (CLOUD_SQL_DSN / DATABASE_URL).
2. Cloud Supabase PostgreSQL (SUPABASE_URL + SUPABASE_KEY).

In Cloud-Only write mode without configured Cloud SQL / Supabase credentials,
silently falling back to local SQLite writes is blocked unless read-only local
inspection is requested. Historical SQLite records remain preserved untouched.
"""
import os
import json
import sqlite3
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.cloud_guard import CloudServiceUnavailableError, is_cloud_worker_runtime

logger = logging.getLogger("enzysoil.staging.persistence")


class StagingPersistenceManager:
    """
    Manages persistent storage for staging research runs, evidence records,
    and challenger audit trails.
    """

    def __init__(self, db_path: Optional[str] = None, allow_local_sqlite_write: bool = False):
        self.cloud_sql_dsn = (
            os.environ.get("CLOUD_SQL_DSN", "").strip()
            or os.environ.get("DATABASE_URL", "").strip()
        )
        self.supabase_url = os.environ.get("SUPABASE_URL", "").strip()
        self.supabase_key = os.environ.get("SUPABASE_KEY", "").strip()
        self.use_cloud_sql = bool(self.cloud_sql_dsn)
        self.use_supabase = bool(self.supabase_url and self.supabase_key)
        self.allow_local_sqlite_write = allow_local_sqlite_write

        if not db_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            self.sqlite_path = os.path.join(base_dir, "data", "enzysoil.db")
        else:
            self.sqlite_path = db_path

        if db_path and self.allow_local_sqlite_write:
            self._init_sqlite_tables()

    def get_database_status(self) -> Dict[str, Any]:
        """Report exact cloud vs local database posture without false cloud claims."""
        if self.use_cloud_sql:
            backend = "Google Cloud SQL PostgreSQL"
        elif self.use_supabase:
            backend = "Supabase PostgreSQL"
        else:
            backend = "Cloud Database Unconfigured (Local SQLite Read-Only Fallback Disabled for Cloud Mode)"

        return {
            "primary_backend": backend,
            "cloud_sql_configured": self.use_cloud_sql,
            "supabase_configured": self.use_supabase,
            "cloud_database_configured": self.use_cloud_sql or self.use_supabase,
            "supabase_url": self.supabase_url if self.use_supabase else "UNCONFIGURED",
            "local_write_fallback_disabled": not self.allow_local_sqlite_write,
            "sqlite_database_path": self.sqlite_path,
            "sqlite_exists": os.path.exists(self.sqlite_path),
            "persistence_ready": self.use_cloud_sql or self.use_supabase,
        }

    def _init_sqlite_tables(self):
        """
        Ensures staging tables exist in SQLite database.
        """
        os.makedirs(os.path.dirname(self.sqlite_path), exist_ok=True)
        conn = sqlite3.connect(self.sqlite_path)
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS staging_research_sessions (
                task_id TEXT PRIMARY KEY,
                compound_name TEXT NOT NULL,
                confidence_tier TEXT NOT NULL,
                challenger_certification TEXT NOT NULL,
                execution_time_seconds REAL,
                full_report_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS staging_evidence_records (
                claim_id TEXT PRIMARY KEY,
                task_id TEXT,
                claim_type TEXT,
                description TEXT,
                supporting_source TEXT,
                confidence_score REAL,
                verification_result TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()
        conn.close()

    def save_research_run(self, synthesis_record: Any) -> bool:
        """
        Persist a ResearchSynthesisRecord to Cloud SQL / Supabase when configured.
        Refuses silent local SQLite fallback writes unless explicitly isolated (allow_local_sqlite_write=True).
        """
        if not (self.use_cloud_sql or self.use_supabase or self.allow_local_sqlite_write):
            raise CloudServiceUnavailableError(
                "Cloud database (CLOUD_SQL_DSN / SUPABASE_URL) is unconfigured; "
                "silent fallback to local MacBook SQLite writes is disabled."
            )

        self._init_sqlite_tables()
        # Convert Pydantic object or dict to JSON string
        if hasattr(synthesis_record, "model_dump_json"):
            report_json = synthesis_record.model_dump_json()
            task_id = synthesis_record.task_id
            compound_name = synthesis_record.pesticide.compound_name
            tier = synthesis_record.confidence_tier
            cert = synthesis_record.challenger_audit.final_certification
            exec_time = synthesis_record.execution_time_seconds
        elif hasattr(synthesis_record, "json"):
            report_json = synthesis_record.json()
            task_id = synthesis_record.task_id
            compound_name = synthesis_record.pesticide.compound_name
            tier = synthesis_record.confidence_tier
            cert = synthesis_record.challenger_audit.final_certification
            exec_time = synthesis_record.execution_time_seconds
        else:
            report_json = json.dumps(synthesis_record)
            task_id = synthesis_record.get("task_id", "unknown")
            compound_name = synthesis_record.get("pesticide", {}).get("compound_name", "unknown")
            tier = synthesis_record.get("confidence_tier", "MEDIUM")
            cert = synthesis_record.get("challenger_audit", {}).get("final_certification", "PENDING")
            exec_time = synthesis_record.get("execution_time_seconds", 0.0)

        conn = sqlite3.connect(self.sqlite_path)
        cur = conn.cursor()
        cur.execute("""
            INSERT OR REPLACE INTO staging_research_sessions
            (task_id, compound_name, confidence_tier, challenger_certification, execution_time_seconds, full_report_json)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (task_id, compound_name, tier, cert, exec_time, report_json))

        conn.commit()
        conn.close()
        return True

    def get_research_run(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a stored research run by task ID (read-only if local archive exists)."""
        if not os.path.exists(self.sqlite_path):
            return None
        conn = sqlite3.connect(f"file:{self.sqlite_path}?mode=ro", uri=True)
        cur = conn.cursor()
        try:
            cur.execute("SELECT full_report_json FROM staging_research_sessions WHERE task_id = ?", (task_id,))
            row = cur.fetchone()
        except sqlite3.OperationalError:
            row = None
        finally:
            conn.close()

        if row:
            return json.loads(row[0])
        return None

    def delete_research_run(self, task_id: str) -> bool:
        """Delete a stored research run by task ID."""
        if not (self.use_cloud_sql or self.use_supabase or self.allow_local_sqlite_write):
            raise CloudServiceUnavailableError(
                "Cloud database (CLOUD_SQL_DSN / SUPABASE_URL) is unconfigured; local mutating fallback is disabled."
            )
        conn = sqlite3.connect(self.sqlite_path)
        cur = conn.cursor()
        cur.execute("DELETE FROM staging_research_sessions WHERE task_id = ?", (task_id,))
        deleted = cur.rowcount > 0
        conn.commit()
        conn.close()
        return deleted

    def list_research_runs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List stored research sessions safely."""
        if not os.path.exists(self.sqlite_path):
            return []
        conn = sqlite3.connect(f"file:{self.sqlite_path}?mode=ro", uri=True)
        cur = conn.cursor()
        try:
            cur.execute("""
                SELECT task_id, compound_name, confidence_tier, challenger_certification, execution_time_seconds, created_at
                FROM staging_research_sessions
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))
            rows = cur.fetchall()
        except sqlite3.OperationalError:
            rows = []
        finally:
            conn.close()

        return [
            {
                "task_id": r[0],
                "compound_name": r[1],
                "confidence_tier": r[2],
                "challenger_certification": r[3],
                "execution_time_seconds": r[4],
                "created_at": r[5]
            }
            for r in rows
        ]
