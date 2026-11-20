"""
Unit and integration tests for asynchronous background job queue and execution.
"""

import pytest
import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.jobs import job_manager

client = TestClient(app)

@pytest.mark.anyio
async def test_job_manager_direct_execution():
    call_flag = False

    async def mock_task():
        nonlocal call_flag
        await asyncio.sleep(0.01)
        call_flag = True
        return {"status": "success", "result_data": "sample_enzyme_output"}

    job_id = await job_manager.submit_job("test_job", "Atrazine", mock_task)
    assert job_id.startswith("job_")

    # Wait for completion
    for _ in range(50):
        job = job_manager.get_job(job_id)
        if job and job["status"] == "completed":
            break
        await asyncio.sleep(0.02)

    assert job["status"] == "completed"
    assert job["progress_percent"] == 100
    assert job["result"]["result_data"] == "sample_enzyme_output"
    assert call_flag is True

def test_api_jobs_submit_and_poll():
    # Submit job
    payload = {
        "job_type": "de_novo_design",
        "target_name": "Chlorpyrifos",
        "parameters": {}
    }
    submit_resp = client.post("/api/engine/jobs/submit", json=payload)
    assert submit_resp.status_code == 200
    job_info = submit_resp.json()
    assert "job_id" in job_info
    job_id = job_info["job_id"]

    # Poll status
    import time
    completed = False
    for _ in range(50):
        poll_resp = client.get(f"/api/engine/jobs/{job_id}")
        assert poll_resp.status_code == 200
        data = poll_resp.json()
        if data["status"] == "completed":
            completed = True
            break
        time.sleep(0.05)

    assert completed is True
    assert data["progress_percent"] == 100
    assert data["target_name"] == "Chlorpyrifos"
    assert "result" in data

def test_api_jobs_list():
    resp = client.get("/api/engine/jobs?limit=10")
    assert resp.status_code == 200
    jobs = resp.json().get("jobs", [])
    assert isinstance(jobs, list)
    assert len(jobs) >= 1

