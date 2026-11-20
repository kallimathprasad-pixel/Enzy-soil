from app.quality import filter_records, validate_sequence
from app.reasoning import self_critique

def test_deduplicates_records_and_keeps_audit():
    rows = [{"pmid":"12","title":"Atrazine degradation"}, {"pmid":"12","title":"Atrazine degradation"}]
    result = filter_records(rows, "atrazine", "PubMed")
    assert result["kept_count"] == 1
    assert result["rejected_count"] == 1
    assert result["rejected"][0]["reason"] == "Duplicate record"

def test_sequence_qc_rejects_invalid_symbols():
    assert validate_sequence("MKWV1234", "protein")["valid"] is False

def test_sequence_qc_accepts_basic_valid_protein():
    assert validate_sequence("MKWVTFISLLFLFSSAYS", "protein")["valid"] is True

def test_sequence_qc_rejects_high_ambiguity():
    assert validate_sequence("BBBBBBBBBBBB", "protein")["valid"] is False

def test_critique_does_not_claim_enzyme_activity():
    result = self_critique("test compound", [], [], {})
    assert "insufficient" in result["critique"]
    assert "mass-balance" in " ".join(result["evidence_gaps"])
