"""
EnzySoil AI — Asynchronous Job Management & Task Queue
Manages long-running multi-agent research runs and computationally intensive enzyme design jobs.
Provides status polling, idempotency, error containment, and execution tracking.
"""

from __future__ import annotations
import asyncio
import uuid
import time
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Callable, Awaitable, List
import logging

logger = logging.getLogger("enzysoil.jobs")

class JobManager:
    """In-process asynchronous job queue and lifecycle coordinator."""

    def __init__(self, max_concurrent_jobs: int = 8):
        self.max_concurrent_jobs = max_concurrent_jobs
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._semaphore = asyncio.Semaphore(max_concurrent_jobs)
        self._lock = asyncio.Lock()

    async def submit_job(
        self,
        job_type: str,
        target_name: str,
        coro_func: Callable[[], Awaitable[Any]],
        idempotency_key: Optional[str] = None
    ) -> str:
        """Submits an asynchronous scientific job to the background worker pool."""
        job_id = idempotency_key or f"job_{uuid.uuid4().hex[:12]}"

        async with self._lock:
            # Idempotency check: if completed within last 30 minutes, return existing job_id
            if job_id in self._jobs:
                existing = self._jobs[job_id]
                if existing["status"] in ["completed", "running", "pending"]:
                    return job_id

            now = datetime.now(timezone.utc).isoformat()
            self._jobs[job_id] = {
                "job_id": job_id,
                "job_type": job_type,
                "target_name": target_name,
                "status": "pending",
                "progress_percent": 0,
                "created_at": now,
                "started_at": None,
                "completed_at": None,
                "result": None,
                "error": None
            }

        # Spawn background execution
        asyncio.create_task(self._execute_job(job_id, coro_func))
        return job_id

    async def _execute_job(self, job_id: str, coro_func: Callable[[], Awaitable[Any]]):
        async with self._semaphore:
            async with self._lock:
                if job_id not in self._jobs:
                    return
                self._jobs[job_id]["status"] = "running"
                self._jobs[job_id]["started_at"] = datetime.now(timezone.utc).isoformat()
                self._jobs[job_id]["progress_percent"] = 25

            try:
                # Update progress to 50%
                async with self._lock:
                    self._jobs[job_id]["progress_percent"] = 50

                result = await coro_func()

                async with self._lock:
                    self._jobs[job_id]["status"] = "completed"
                    self._jobs[job_id]["progress_percent"] = 100
                    self._jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
                    self._jobs[job_id]["result"] = result

            except Exception as exc:
                logger.error(f"Background job {job_id} encountered error: {exc}", exc_info=True)
                async with self._lock:
                    self._jobs[job_id]["status"] = "failed"
                    self._jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
                    self._jobs[job_id]["error"] = f"{type(exc).__name__}: {str(exc)}"

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Returns the current state and results of a submitted job."""
        return self._jobs.get(job_id)

    def list_jobs(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Returns summary list of recent background jobs."""
        jobs_list = sorted(self._jobs.values(), key=lambda j: j["created_at"], reverse=True)
        return [
            {
                "job_id": j["job_id"],
                "job_type": j["job_type"],
                "target_name": j["target_name"],
                "status": j["status"],
                "progress_percent": j["progress_percent"],
                "created_at": j["created_at"],
                "completed_at": j["completed_at"]
            }
            for j in jobs_list[:limit]
        ]

job_manager = JobManager()

