from app.science import soil_interpretation

def test_soil_interpretation_flags_low_ph_and_dry_soil():
    result = soil_interpretation(4.8, 22, 10, None, "unknown")
    joined = " ".join(result["observations"]).lower()
    caution = " ".join(result["cautions"]).lower()
    assert "acidic" in joined
    assert "low moisture" in joined
    assert "organic matter" in caution
    assert "not a biodegradation-rate prediction" in caution

def test_soil_interpretation_handles_typical_values():
    result = soil_interpretation(7, 25, 50, 3, "loamy")
    assert result["observations"]
    assert result["cautions"]


def test_sequence_filter_accepts_clean_protein():
    from app.science import filter_sequence
    result = filter_sequence("M" + "ACDEFGHIKLMNPQRSTVWY" * 3, "protein", 30, 2)
    assert result["accepted"] is True

def test_sequence_filter_rejects_short_sequence():
    from app.science import filter_sequence
    result = filter_sequence("ACDEFG", "protein", 30, 2)
    assert result["accepted"] is False

def test_filter_records_deduplicates_and_labels_relevance():
    from app.science import filter_records
    records = [{"pmid": "1", "title": "Atrazine biodegradation"},
               {"pmid": "1", "title": "Atrazine biodegradation"},
               {"pmid": "2", "title": "General soil biology"}]
    kept, qc = filter_records(records, "atrazine", ("title",))
    assert len(kept) == 2
    assert qc["rejected_count"] == 1
    assert kept[0]["relevance_label"] == "direct term match"
