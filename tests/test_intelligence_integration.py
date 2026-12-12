"""
Test suite for EnzySoil AI Research Intelligence Engine Integration
Verifies endpoints, connector evidence grounding, non-fabrication guarantee,
FASTA validation, tool availability inspection, and SQLite persistence.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.main import app

client = TestClient(app)

def test_intelligence_tools_status():
    resp = client.get("/api/intelligence/tools/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "tools" in data
    assert isinstance(data["tools"], list)
    tool_names = [t["name"] for t in data["tools"]]
    assert "blastp" in tool_names
    assert "vina" in tool_names
    assert "rosetta" in tool_names
    for t in data["tools"]:
        assert "available" in t
        assert "executable" in t
        assert "note" in t

def test_intelligence_sequence_validate_valid():
    resp = client.post("/api/intelligence/sequence/validate", json={
        "sequence": "MKTIIALSYIFCLVFA" * 3
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["valid"] is True
    assert data["format"] == "raw_sequence"
    assert data["qc"]["length"] == 48

def test_intelligence_sequence_validate_invalid():
    resp = client.post("/api/intelligence/sequence/validate", json={
        "sequence": "MKTIIALSYIF1234$#@!"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["valid"] is False
    assert len(data["qc"]["invalid_symbols"]) > 0

def test_intelligence_sequence_validate_fasta():
    fasta_text = ">test_seq_1\nMKTIIALSYIFCLVFA\n>test_seq_2\nMNKPLLISVLGV\n"
    resp = client.post("/api/intelligence/sequence/validate", json={
        "sequence": fasta_text,
        "is_fasta": True
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["format"] == "fasta"
    assert len(data["records"]) == 2
    assert data["records"][0]["header"] == "test_seq_1"

def test_intelligence_design_propose_unconfigured_honest_rejection():
    """Confirms the engine never fabricates fake protein sequences when backend is unconfigured."""
    resp = client.post("/api/intelligence/design/propose", json={
        "target_name": "Chlorpyrifos",
        "design_strategy": "scaffold_based",
        "scaffold_accession": "P0A434"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "blocked_backend_unavailable"
    assert data["sequence"] is None
    assert "warnings" in data
    assert any("configured" in w.lower() for w in data["warnings"])
    assert "proposal_id" in data

def test_intelligence_research_run_fails_closed_locally_and_proxies_remotely(monkeypatch: pytest.MonkeyPatch):
    """Confirms local compute is blocked (503) without ENZYSOIL_REMOTE_WORKER_URL and proxies remotely when set."""
    import httpx

    monkeypatch.delenv("ENZYSOIL_REMOTE_WORKER_URL", raising=False)
    for var in ("K_SERVICE", "CLOUD_RUN_JOB", "CLOUD_BATCH_JOB_ID", "GAE_SERVICE", "ENZYSOIL_RUNTIME_ROLE"):
        monkeypatch.delenv(var, raising=False)

    payload = {
        "target_name": "Atrazine",
        "research_goal": "Investigate triazine chlorohydrolase enzymes",
        "max_reasoning_cycles": 1,
        "max_model_calls": 6
    }
    resp = client.post("/api/intelligence/research/run", json=payload)
    assert resp.status_code == 503
    assert resp.json()["detail"]["error"] == "cloud_compute_unavailable"
    assert resp.json()["detail"]["executed_locally"] is False

    monkeypatch.setenv("ENZYSOIL_REMOTE_WORKER_URL", "https://enzysoil-worker.example.run.app")

    class _FakeResp:
        status_code = 200
        text = "{}"

        def json(self):
            return {
                "request": {"target_name": "Atrazine"},
                "evidence": [{"source": "EnzySoil Cloud Worker"}],
                "research_plan": [{"step": "cloud_step"}],
                "hypotheses": [],
                "critique": [],
                "next_actions": [],
                "model_mode": "vertex_ai_gemini",
                "run_id": 1,
            }

    async def _fake_request(self, method, url, json=None, params=None, headers=None):
        return _FakeResp()

    monkeypatch.setattr(httpx.AsyncClient, "request", _fake_request)
    proxy_resp = client.post("/api/intelligence/research/run", json=payload)
    assert proxy_resp.status_code == 200
    data = proxy_resp.json()
    assert data["request"]["target_name"] == "Atrazine"
    assert data["executed_locally"] is False
    assert data["model_mode"] == "vertex_ai_gemini"

def test_intelligence_research_runs_list():
    resp = client.get("/api/intelligence/research/runs?limit=10")
    assert resp.status_code == 200
    runs = resp.json()
    assert isinstance(runs, list)
