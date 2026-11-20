"""
Test suite for EnzySoil AI Research Intelligence Engine Integration
Verifies endpoints, connector evidence grounding, non-fabrication guarantee,
FASTA validation, tool availability inspection, and SQLite persistence.
"""

import pytest
from fastapi.testclient import TestClient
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

def test_intelligence_research_run_with_connectors():
    """Verifies that research runs collect real evidence, do not crash without keys, and persist to DB."""
    resp = client.post("/api/intelligence/research/run", json={
        "target_name": "Atrazine",
        "research_goal": "Investigate triazine chlorohydrolase enzymes",
        "max_reasoning_cycles": 1,
        "max_model_calls": 6
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["request"]["target_name"] == "Atrazine"
    assert "evidence" in data
    assert len(data["evidence"]) > 0
    # PPDB or curated library evidence must be present
    sources = [e["source"] for e in data["evidence"]]
    assert any("PPDB" in s or "EnzySoil" in s for s in sources)
    assert "research_plan" in data
    assert "hypotheses" in data
    assert "critique" in data
    assert "next_actions" in data
    assert "run_id" in data

    run_id = data["run_id"]
    get_resp = client.get(f"/api/intelligence/research/run/{run_id}")
    assert get_resp.status_code == 200
    saved = get_resp.json()
    assert saved["target_name"] == "Atrazine"
    assert saved["id"] == run_id

def test_intelligence_research_runs_list():
    resp = client.get("/api/intelligence/research/runs?limit=10")
    assert resp.status_code == 200
    runs = resp.json()
    assert isinstance(runs, list)
    assert len(runs) >= 1
