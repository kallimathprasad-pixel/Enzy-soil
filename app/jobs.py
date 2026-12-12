"""
EnzySoil AI — Cloud-First Job Dispatch & Queue Coordinator
==========================================================
Dispatches long-running multi-agent research runs and computationally intensive
enzyme design workloads to remote Google Cloud infrastructure (Cloud Run /
Cloud Tasks / Cloud Batch).

Strict Cloud-Only Policy:
Never executes heavy background compute on the developer workstation (MacBook).
If remote cloud execution is unavailable, jobs are persisted as queued
(status="queued_cloud_unavailable", executed_locally=False) rather than running
locally via asyncio tasks or worker threads.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from .cloud_guard import (
    CloudServiceUnavailableError,
    LocalComputeBlockedError,
    forward_to_remote_worker,
    get_remote_worker_url,
    is_cloud_worker_runtime,
)

logger = logging.getLogger("enzysoil.jobs")


class JobManager:
    """Cloud-dispatched job queue; blocks local background compute execution."""

    def __init__(self, max_concurrent_jobs: int = 8):
        self.max_concurrent_jobs = max_concurrent_jobs
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._semaphore = asyncio.Semaphore(max_concurrent_jobs)
        self._lock = asyncio.Lock()

    async def submit_job(
        self,
        job_type: str,
        target_name: str,
        coro_func: Optional[Callable[[], Awaitable[Any]]] = None,
        idempotency_key: Optional[str] = None,
        remote_payload: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Submit a scientific compute job:
        - On local workstation / thin client: dispatch remotely if ENZYSOIL_REMOTE_WORKER_URL
          is configured, otherwise queue safely without executing locally.
        - Inside a remote cloud worker container: execute within the container semaphore.
        """
        job_id = idempotency_key or f"job_{uuid.uuid4().hex[:12]}"
        payload = remote_payload or {
            "job_type": job_type,
            "target_name": target_name,
            "parameters": {},
        }

        async with self._lock:
            if job_id in self._jobs:
                existing = self._jobs[job_id]
                if existing["status"] in (
                    "completed",
                    "running",
                    "pending",
                    "dispatched_remote",
                    "queued_cloud_unavailable",
                ):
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
                "executed_locally": False,
                "execution_location": "cloud_worker" if is_cloud_worker_runtime() else "remote_dispatch",
                "remote_job_id": None,
                "remote_worker_url": None,
                "cloud_error": None,
                "result": None,
                "error": None,
            }

        if not is_cloud_worker_runtime():
            remote_url: Optional[str] = None
            try:
                remote_url = get_remote_worker_url()
            except (LocalComputeBlockedError, CloudServiceUnavailableError) as exc:
                async with self._lock:
                    self._jobs[job_id]["status"] = "queued_cloud_unavailable"
                    self._jobs[job_id]["cloud_error"] = str(exc)
                    self._jobs[job_id]["execution_location"] = "queued_awaiting_cloud_worker"
                return job_id

            if not remote_url:
                async with self._lock:
                    self._jobs[job_id]["status"] = "queued_cloud_unavailable"
                    self._jobs[job_id]["cloud_error"] = (
                        "ENZYSOIL_REMOTE_WORKER_URL is unconfigured; queued without local execution."
                    )
                    self._jobs[job_id]["execution_location"] = "queued_awaiting_cloud_worker"
                return job_id

            try:
                remote_resp = await forward_to_remote_worker(
                    "POST",
                    "/api/engine/jobs/submit",
                    json_payload=payload,
                    timeout=30.0,
                )
                async with self._lock:
                    self._jobs[job_id]["status"] = remote_resp.get("status", "dispatched_remote")
                    self._jobs[job_id]["remote_job_id"] = remote_resp.get("job_id")
                    self._jobs[job_id]["remote_worker_url"] = remote_url
                    self._jobs[job_id]["execution_location"] = "remote_cloud_worker"
                    self._jobs[job_id]["progress_percent"] = 10
                return job_id
            except (CloudServiceUnavailableError, LocalComputeBlockedError) as exc:
                logger.warning("Remote worker dispatch failed for %s: %s", job_id, exc)
                async with self._lock:
                    self._jobs[job_id]["status"] = "queued_cloud_unavailable"
                    self._jobs[job_id]["remote_worker_url"] = remote_url
                    self._jobs[job_id]["cloud_error"] = str(exc)
                    self._jobs[job_id]["execution_location"] = "queued_awaiting_cloud_worker"
                return job_id

        if coro_func is None:
            raise CloudServiceUnavailableError(f"Job '{job_id}' missing worker coroutine inside cloud runtime.")

        asyncio.create_task(self._execute_job(job_id, coro_func))
        return job_id

    async def _execute_job(self, job_id: str, coro_func: Callable[[], Awaitable[Any]]):
        """Execute job strictly inside a remote cloud worker runtime."""
        if not is_cloud_worker_runtime():
            async with self._lock:
                if job_id in self._jobs:
                    self._jobs[job_id]["status"] = "queued_cloud_unavailable"
                    self._jobs[job_id]["executed_locally"] = False
                    self._jobs[job_id]["error"] = "Local compute execution blocked."
            return

        async with self._semaphore:
            async with self._lock:
                if job_id not in self._jobs:
                    return
                self._jobs[job_id]["status"] = "running"
                self._jobs[job_id]["started_at"] = datetime.now(timezone.utc).isoformat()
                self._jobs[job_id]["progress_percent"] = 25

            try:
                async with self._lock:
                    self._jobs[job_id]["progress_percent"] = 50

                result = await coro_func()

                async with self._lock:
                    self._jobs[job_id]["status"] = "completed"
                    self._jobs[job_id]["progress_percent"] = 100
                    self._jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
                    self._jobs[job_id]["result"] = result

            except Exception as exc:
                logger.error("Cloud worker job %s encountered error: %s", job_id, exc, exc_info=True)
                async with self._lock:
                    self._jobs[job_id]["status"] = "failed"
                    self._jobs[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
                    self._jobs[job_id]["error"] = f"{type(exc).__name__}: {str(exc)}"

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Return locally tracked metadata or queued state for a submitted job."""
        return self._jobs.get(job_id)

    async def get_job_async(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Fetch latest status from remote cloud worker when dispatched remotely."""
        job = self._jobs.get(job_id)
        if not job:
            return None
        remote_id = job.get("remote_job_id")
        if remote_id and not is_cloud_worker_runtime():
            try:
                remote_state = await forward_to_remote_worker(
                    "GET", f"/api/engine/jobs/{remote_id}", timeout=15.0
                )
                merged = dict(job)
                for key in ("status", "progress_percent", "started_at", "completed_at", "result", "error"):
                    if key in remote_state:
                        merged[key] = remote_state[key]
                merged["executed_locally"] = False
                return merged
            except (CloudServiceUnavailableError, LocalComputeBlockedError) as exc:
                merged = dict(job)
                merged["cloud_error"] = str(exc)
                return merged
        return job

    def list_jobs(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Return summary list of tracked jobs."""
        jobs_list = sorted(self._jobs.values(), key=lambda j: j["created_at"], reverse=True)
        return [
            {
                "job_id": j["job_id"],
                "job_type": j["job_type"],
                "target_name": j["target_name"],
                "status": j["status"],
                "progress_percent": j["progress_percent"],
                "executed_locally": j.get("executed_locally", False),
                "execution_location": j.get("execution_location"),
                "created_at": j["created_at"],
                "completed_at": j["completed_at"],
            }
            for j in jobs_list[:limit]
        ]


job_manager = JobManager()
