"""
EnzySoil Historical Run Revalidation Service (Phase 11)

Re-runs existing database research runs through the Universal Evidence
Anti-Fabrication Gate and writes audit records without touching original rows.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .evidence_gate import validate_report, EvidenceStatus

logger = logging.getLogger(__name__)

# Runs known to require special attention
FLAGGED_RUN_IDS = {489, 497, 499, 501, 508}
FLAGGED_RUN_NAMES = {
    489: "Dicamba",
    497: "Aminopyralid",
    499: "Aminopyralid",
    501: "Mancozeb",
    508: "Acetochlor",
}

# Audit table DDL
_AUDIT_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS historical_revalidation_audits (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    original_run_id       INTEGER NOT NULL,
    revalidation_timestamp TEXT NOT NULL,
    issues_found          TEXT,     -- JSON
    new_evidence_status   TEXT,
    corrective_action_taken TEXT,
    created_at            TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _ensure_audit_table(conn: sqlite3.Connection) -> None:
    conn.execute(_AUDIT_TABLE_DDL)
    conn.commit()


def _load_runs(
    conn: sqlite3.Connection,
    run_ids: Optional[List[int]],
) -> List[Dict[str, Any]]:
    """Return run rows as dicts."""
    # Discover columns
    cur = conn.execute("PRAGMA table_info(research_runs)")
    cols = [row[1] for row in cur.fetchall()]
    if not cols:
        logger.warning("No research_runs table found — nothing to revalidate.")
        return []

    if run_ids is not None:
        placeholders = ",".join("?" * len(run_ids))
        query = f"SELECT * FROM research_runs WHERE id IN ({placeholders}) ORDER BY id ASC"
        rows = conn.execute(query, run_ids).fetchall()
    else:
        # Load all historical runs in order
        query = "SELECT * FROM research_runs ORDER BY id ASC"
        rows = conn.execute(query).fetchall()

    return [dict(zip(cols, row)) for row in rows]


def _extract_run_data(row: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract a run_data dict from a research_runs row.
    The result JSON may be stored in various columns.
    """
    for col in ("result_json", "result", "data", "payload"):
        raw = row.get(col)
        if raw:
            if isinstance(raw, str):
                try:
                    return json.loads(raw)
                except (json.JSONDecodeError, ValueError):
                    pass
            elif isinstance(raw, dict):
                return raw

    # Fall back: use the row itself as run_data
    return {
        "run_id": row.get("id"),
        "compound_name": row.get("pesticide") or row.get("compound") or "Unknown",
    }


def _insert_audit(
    conn: sqlite3.Connection,
    original_run_id: int,
    compound_name: str,
    issues: List[str],
    new_evidence_status: str,
    corrective_action: str,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO historical_revalidation_audits
            (run_id, audit_date, original_pesticide, audit_status,
             detected_violations_json, remediation_notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            original_run_id,
            now,
            compound_name,
            new_evidence_status,
            json.dumps(issues),
            corrective_action,
        ),
    )
    conn.commit()


def revalidate_historical_runs(
    db_path: str,
    run_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Connect to SQLite at *db_path*, revalidate the specified runs (or all
    REJECTED / flagged runs when run_ids is None), write audit records, and
    return a summary.

    Original research_runs rows are NEVER modified.

    Parameters
    ----------
    db_path : str
        Absolute path to the EnzySoil SQLite database.
    run_ids : list of int, optional
        Explicit list of run IDs to revalidate.  Pass None to auto-select.

    Returns
    -------
    dict
        {total_revalidated, runs_flagged, runs_approved, issues_found_total}
    """
    conn = sqlite3.connect(db_path)
    try:
        _ensure_audit_table(conn)
        rows = _load_runs(conn, run_ids)

        total_revalidated = 0
        runs_flagged = 0
        runs_approved = 0
        issues_found_total = 0

        for row in rows:
            original_run_id = row.get("id")
            if original_run_id is None:
                continue

            run_data = _extract_run_data(row)
            run_data.setdefault("run_id", original_run_id)

            # Special compound name injection for known flagged runs
            if original_run_id in FLAGGED_RUN_NAMES:
                run_data.setdefault("compound_name", FLAGGED_RUN_NAMES[original_run_id])

            c_name = run_data.get("compound_name") or row.get("pesticide") or "Unknown"

            try:
                result = validate_report(run_data)
            except Exception as exc:  # noqa: BLE001
                logger.error("Revalidation failed for run %s: %s", original_run_id, exc)
                _insert_audit(
                    conn,
                    original_run_id,
                    c_name,
                    [f"Revalidation exception: {exc}"],
                    EvidenceStatus.UNKNOWN.value,
                    "Revalidation failed — manual review required",
                )
                runs_flagged += 1
                total_revalidated += 1
                continue

            issues: List[str] = []
            for bc in result.blocked_claims:
                issues.append(bc.block_reason or bc.claim_text)
            for rc in result.fabrication_risks:
                issues.append("; ".join(rc.fabrication_flags))

            issues_found_total += len(issues)

            if result.report_approved:
                new_status = EvidenceStatus.LITERATURE_SUPPORTED.value
                action = "No new issues found — run approved under new gate."
                runs_approved += 1
            else:
                new_status = EvidenceStatus.INVALID.value
                action = (
                    f"Run flagged with {len(result.blocked_claims)} blocked claim(s). "
                    "Original run preserved; audit record inserted. "
                    "Downstream reports must not display blocked claims."
                )
                runs_flagged += 1
                logger.warning(
                    "Run #%s (%s) flagged: %s",
                    original_run_id,
                    c_name,
                    result.approval_reason,
                )

            _insert_audit(conn, original_run_id, c_name, issues, new_status, action)
            total_revalidated += 1

        return {
            "total_revalidated": total_revalidated,
            "runs_flagged": runs_flagged,
            "runs_approved": runs_approved,
            "issues_found_total": issues_found_total,
        }

    finally:
        conn.close()
