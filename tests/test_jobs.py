"""
Unit and integration tests for Cloud-First Job Dispatch & Queueing.
Confirms jobs queue safely or dispatch remotely without executing heavy
scientific workloads on local workstation hardware.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.jobs import JobManager
from app.main import app

client = TestClient(app)


def test_job_manager_queues_without_local_execution(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ENZYSOIL_REMOTE_WORKER_URL", raising=False)
    for var in ("K_SERVICE", "CLOUD_RUN_JOB", "CLOUD_BATCH_JOB_ID", "GAE_SERVICE", "ENZYSOIL_RUNTIME_ROLE"):
        monkeypatch.delenv(var, raising=False)

    jm = JobManager()
    executed_locally = False

    async def local_coro():
        nonlocal executed_locally
        executed_locally = True
        return {"status": "completed"}

    job_id = asyncio.run(jm.submit_job("de_novo_design", "Atrazine", coro_func=local_coro))
    assert job_id.startswith("job_")
    job = jm.get_job(job_id)
    assert job is not None
    assert job["status"] == "queued_cloud_unavailable"
    assert job["executed_locally"] is False
    assert executed_locally is False


def test_api_jobs_submit_remote_dispatch_and_poll(monkeypatch: pytest.MonkeyPatch):
    for var in ("K_SERVICE", "CLOUD_RUN_JOB", "CLOUD_BATCH_JOB_ID", "GAE_SERVICE", "ENZYSOIL_RUNTIME_ROLE"):
        monkeypatch.delenv(var, raising=False)

    # 1. Without remote worker URL -> queued safely with executed_locally=False
    monkeypatch.delenv("ENZYSOIL_REMOTE_WORKER_URL", raising=False)
    payload = {
        "job_type": "de_novo_design",
        "target_name": "Chlorpyrifos",
        "parameters": {},
    }
    queued_resp = client.post("/api/engine/jobs/submit", json=payload)
    assert queued_resp.status_code == 200
    q_data = queued_resp.json()
    assert q_data["status"] == "queued_cloud_unavailable"
    assert q_data["executed_locally"] is False

    # 2. With remote Cloud Run worker configured -> dispatched remotely and polled remotely
    monkeypatch.setenv("ENZYSOIL_REMOTE_WORKER_URL", "https://enzysoil-worker.example.run.app")

    class _FakeResp:
        def __init__(self, payload_dict):
            self.status_code = 200
            self.text = "{}"
            self._payload = payload_dict

        def json(self):
            return self._payload

    async def _fake_request(self, method, url, json=None, params=None, headers=None):
        if method == "POST" and url.endswith("/api/engine/jobs/submit"):
            return _FakeResp({"job_id": "remote_job_999", "status": "dispatched_remote"})
        return _FakeResp({
            "job_id": "remote_job_999",
            "status": "completed",
            "progress_percent": 100,
            "result": {"candidate": "remote_result"},
        })

    monkeypatch.setattr(httpx.AsyncClient, "request", _fake_request)

    submit_resp = client.post("/api/engine/jobs/submit", json=payload)
    assert submit_resp.status_code == 200
    job_info = submit_resp.json()
    assert job_info["status"] == "dispatched_remote"
    assert job_info["executed_locally"] is False

    poll_resp = client.get(f"/api/engine/jobs/{job_info['job_id']}")
    assert poll_resp.status_code == 200
    poll_data = poll_resp.json()
    assert poll_data["status"] == "completed"
    assert poll_data["progress_percent"] == 100
    assert poll_data["executed_locally"] is False


def test_api_jobs_list():
    resp = client.get("/api/engine/jobs?limit=10")
    assert resp.status_code == 200
    jobs = resp.json().get("jobs", [])
    assert isinstance(jobs, list)
    assert len(jobs) >= 1
