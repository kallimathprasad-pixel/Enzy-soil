import asyncio
import pytest
from app.agents.decision_agent import ResearchDecisionAgent
from app.staging_ai_engine.connectors.database_hub import StagingDatabaseHub
from app.staging_ai_engine.schemas.evidence import LiteratureEvidenceRecord
from app.staging_ai_engine.verification.verifiers import StagingFalseInformationFilter

@pytest.mark.parametrize("online,response,expected", [
    (False, {"exists": True, "title": "Registry title"}, False),
    (True, {"exists": False, "status": "NETWORK_UNAVAILABLE"}, False),
    (True, {"exists": True, "title": "Different title"}, False),
    (True, {"exists": True, "title": "Registry title"}, True),
])
def test_citation_metadata_only(monkeypatch, online, response, expected):
    monkeypatch.setattr(StagingDatabaseHub, "verify_doi_online", staticmethod(lambda doi: response))
    record = LiteratureEvidenceRecord(doi="10.1234/fixture", title="Registry title")
    valid, note = StagingFalseInformationFilter.verify_citation(record, check_online=online)
    assert valid is expected
    if valid:
        assert "claim support NOT verified" in note

def test_no_arbitrary_candidate_scores():
    result = asyncio.run(ResearchDecisionAgent().evaluate({"candidate_variants": [{"variant_id": "active-site"}]}))
    assert result["confidence_score"] is None
    assert result["confidence_status"] == "NOT_CALIBRATED"
    assert result["findings"][0]["composite_prioritization_score"] is None
    assert result["findings"][0]["rank"] is None

def test_no_invented_candidate():
    result = asyncio.run(ResearchDecisionAgent().evaluate({}))
    assert result["findings"] == []
