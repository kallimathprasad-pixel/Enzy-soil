"""
EnzySoil AI — Persistent Research Memory & Continuous Learning System (v3.0)
Retains hypotheses, evidence records, mutation evaluations, user corrections,
and historical findings to inform future research without duplicative work.
"""

from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from .db import connect, log_audit

class ResearchMemoryManager:
    """Manages cross-investigation scientific memory and provenance."""

    def __init__(self):
        pass

    def record_investigation(
        self,
        query_type: str,
        query_text: str,
        evidence_summary: str,
        key_entities: Optional[Dict[str, Any]] = None,
        outcome: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None
    ) -> int:
        with connect() as conn:
            cur = conn.execute('''
                INSERT INTO research_memory (session_id, query_type, query_text, evidence_summary, key_entities_json, outcome_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                session_id or f"sess_{int(datetime.now(timezone.utc).timestamp())}",
                query_type,
                query_text,
                evidence_summary,
                json.dumps(key_entities or {}),
                json.dumps(outcome or {}),
                datetime.now(timezone.utc).isoformat()
            ))
            conn.commit()
            mem_id = int(cur.lastrowid)
            log_audit("ResearchMemoryManager", "RECORD_MEMORY", {"memory_id": mem_id, "query_type": query_type, "query": query_text})
            return mem_id

    def get_relevant_prior_knowledge(self, compound_name: str) -> Dict[str, Any]:
        """Searches past runs and candidate designs for accumulated intelligence on this pesticide."""
        c_clean = compound_name.strip().lower()
        with connect() as conn:
            # 1. Past candidate designs
            designs_rows = conn.execute(
                "SELECT * FROM candidate_designs WHERE LOWER(compound_name)=LOWER(?) ORDER BY composite_score DESC LIMIT 5",
                (c_clean,)
            ).fetchall()
            prior_designs = []
            for r in designs_rows:
                d = dict(r)
                d["mutations"] = json.loads(d.pop("mutations_json", "[]"))
                d["scores"] = json.loads(d.pop("scores_json", "{}"))
                prior_designs.append(d)

            # 2. Past hypotheses
            hyp_rows = conn.execute(
                "SELECT * FROM hypotheses_records WHERE LOWER(compound_name)=LOWER(?) ORDER BY id DESC LIMIT 6",
                (c_clean,)
            ).fetchall()
            prior_hypotheses = [dict(r) for r in hyp_rows]

            # 3. Prior research runs
            run_rows = conn.execute(
                "SELECT id, created_at, pesticide FROM research_runs WHERE LOWER(pesticide) LIKE ? ORDER BY id DESC LIMIT 5",
                (f"%{c_clean}%",)
            ).fetchall()
            prior_runs = [dict(r) for r in run_rows]

            # 4. Prior memory investigations
            mem_rows = conn.execute(
                "SELECT id, query_type, query_text, evidence_summary, created_at FROM research_memory WHERE LOWER(query_text) LIKE ? ORDER BY id DESC LIMIT 5",
                (f"%{c_clean}%",)
            ).fetchall()
            prior_memories = [dict(r) for r in mem_rows]

        has_prior_knowledge = bool(prior_designs or prior_hypotheses or prior_runs or prior_memories)

        return {
            "compound_name": compound_name,
            "has_prior_knowledge": has_prior_knowledge,
            "prior_candidate_designs_count": len(prior_designs),
            "prior_candidate_designs": prior_designs,
            "prior_hypotheses": prior_hypotheses,
            "prior_research_runs": prior_runs,
            "prior_investigations": prior_memories,
            "reusability_status": "Reusing validated prior knowledge to accelerate discovery" if has_prior_knowledge else "Initiating fresh investigation pipeline"
        }

    def record_hypothesis(
        self,
        compound_name: str,
        title: str,
        statement: str,
        rationale: str,
        confidence_score: float,
        critic_feedback: str = "",
        suggested_test: str = "",
        run_id: Optional[int] = None
    ) -> int:
        with connect() as conn:
            cur = conn.execute('''
                INSERT INTO hypotheses_records (run_id, compound_name, title, statement, rationale, confidence_score, status, critic_feedback, suggested_test, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)
            ''', (
                run_id, compound_name, title, statement, rationale, confidence_score,
                critic_feedback, suggested_test, datetime.now(timezone.utc).isoformat()
            ))
            conn.commit()
            return int(cur.lastrowid)

    def record_user_feedback(self, run_id: int, rating: int, comments: str = ""):
        with connect() as conn:
            conn.execute('''
                INSERT INTO system_audit_log (timestamp, actor, action, details_json)
                VALUES (?, 'USER', 'SUBMIT_FEEDBACK', ?)
            ''', (
                datetime.now(timezone.utc).isoformat(),
                json.dumps({"run_id": run_id, "rating": rating, "comments": comments})
            ))
            conn.commit()

    def search(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        q = f"%{query.strip().lower()}%"
        with connect() as conn:
            rows = conn.execute('''
                SELECT id, query_type, query_text, evidence_summary, key_entities_json, created_at
                FROM research_memory
                WHERE LOWER(query_text) LIKE ? OR LOWER(evidence_summary) LIKE ?
                ORDER BY id DESC LIMIT ?
            ''', (q, q, limit)).fetchall()
            results = []
            for r in rows:
                d = dict(r)
                d["key_entities"] = json.loads(d.pop("key_entities_json", "{}"))
                results.append(d)
            return results

memory = ResearchMemoryManager()

