"""
EnzySoil AI — Unit & Integration Tests: Catalytic Residue Engine & Result Verification Laboratory
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.expanded_library import (
    get_all_submitted_pesticides,
    get_submitted_by_section,
    get_submitted_by_category,
    search_submitted_library,
    get_library_statistics
)
from app.catalytic_engine import catalytic_engine, EVIDENCE_LEVELS
from app.result_verifier import ResultVerificationLaboratory, VERDICTS

client = TestClient(app)

def test_submitted_pesticides_count_and_completeness():
    all_items = get_all_submitted_pesticides()
    assert len(all_items) == 784, f"Expected exactly 784 submitted pesticides, found {len(all_items)}"
    
    # Check boundary entries
    numbers = get_submitted_by_section("Numbers")
    assert len(numbers) >= 20, "Numbers section should contain >= 20 pesticides"
    
    # Check first item in Numbers
    first_item = all_items[0]
    assert "(E)-2-" in first_item["submitted_name"]
    
    # Check Zeta-cypermethrin (Z section)
    z_items = get_submitted_by_section("Z")
    assert any("zeta-cypermethrin" in p["submitted_name"].lower() for p in z_items)
    
    # Check 11 categories distribution
    stats = get_library_statistics()
    assert stats["total_records"] == 784
    assert len(stats["sections"]) >= 24
    assert "Pesticide active ingredient" in stats["categories"]

def test_submitted_library_search_filters():
    # Search by name: acephate (first in 'A' section of submitted library)
    results = search_submitted_library(query="acephate")
    assert len(results) >= 1
    assert any("acephate" in r["submitted_name"].lower() for r in results)
    
    # Search by category
    bio_results = search_submitted_library(category="Biopesticide microorganism")
    assert len(bio_results) >= 1

def test_catalytic_residue_profile_and_report():
    # PTE / OpdA profile (EC 3.1.8.1)
    pte_profile = catalytic_engine.get_curated_residues("EC 3.1.8.1")
    assert pte_profile is not None
    assert "Phosphotriesterase" in pte_profile["enzyme_name"]
    assert pte_profile["signal_peptide_length"] == 33
    
    # Verify catalytic triad / key residues
    residues = pte_profile["residues"]
    assert any(r["amino_acid_code"] == "K" and r["mature_seq_pos"] == 169 for r in residues)
    assert any(r["amino_acid_code"] == "H" and r["mature_seq_pos"] == 55 for r in residues)
    
    # Markdown report generation
    report = catalytic_engine.generate_catalytic_report("EC 3.1.8.1")
    assert report["found"] is True
    assert "| Position (Seq/PDB) | Amino acid | Role |" in report["markdown_table"]
    assert "Seq:202" in report["markdown_table"]
    assert "Lys" in report["markdown_table"]

def test_sequence_to_structure_residue_mapping():
    # Mature PTE sequence excerpt around Lys169
    # Lys169 in mature corresponds to Lys202 in precursor (offset +33)
    ref_seq = "M" * 33 + "A" * 168 + "K" + "A" * 100
    struct_seq = "A" * 168 + "K" + "A" * 100
    mapping = catalytic_engine.map_sequence_to_structure(
        ref_sequence=ref_seq,
        structure_sequence=struct_seq,
        signal_peptide_length=33
    )
    assert len(mapping) == len(ref_seq)
    lys_entry = mapping[201]  # index 201 is 202nd residue
    assert lys_entry["ref_aa"] == "K"
    assert lys_entry["struct_pos"] == "169"
    assert lys_entry["is_identity_match"] is True

def test_active_site_validation_engine():
    # Valid proposal for PTE: position 202 in precursor (Lys169 mature)
    valid = catalytic_engine.validate_residue_proposal(
        ec_number="EC 3.1.8.1",
        proposed_position=202,
        proposed_aa="Lys",
        proposed_role="Carbamylated catalytic base coordinating binuclear metal center"
    )
    assert valid["is_valid"] is True
    assert valid["status"] == "VERIFIED_MATCH"
    assert valid["matched_curated_residue"]["is_catalytic"] is True

    # Unknown position
    invalid = catalytic_engine.validate_residue_proposal(
        ec_number="EC 3.1.8.1",
        proposed_position=999,
        proposed_aa="Ala",
        proposed_role="Catalytic"
    )
    assert invalid["is_valid"] is False
    assert invalid["status"] == "NOT_IN_ACTIVE_SITE"

def test_result_verification_laboratory_verdicts():
    verifier = ResultVerificationLaboratory()
    
    # 1. Supported claim: authentic PTE with organophosphate degradation
    supported_claim = """
    Phosphotriesterase (EC 3.1.8.1) from Pseudomonas diminuta degrades chlorpyrifos 
    via hydrolysis of the central phosphorothionate ester bond. Catalytic active site features 
    binuclear zinc/cobalt center with carbamylated Lys169 and His55 residues. Crystal structure PDB 1HZY.
    """
    res1 = verifier.verify_claim(supported_claim)
    assert res1["verdict"] in [VERDICTS["SUPPORTED"], VERDICTS["PARTIAL"]]
    assert res1["confidence"] >= 0.70
    
    # 2. Contradicted claim: claiming AtzA degrades DDT
    contradicted_claim = """
    AtzA chlorohydrolase (EC 3.8.1.8) directly hydrolyzes DDT via reductive dehalogenation 
    yielding non-toxic water-soluble metabolites.
    """
    res2 = verifier.verify_claim(contradicted_claim)
    assert res2["verdict"] == VERDICTS["CONTRADICTED"]

def test_api_endpoints_catalytic_and_verification():
    # 1. Submitted catalog endpoint
    res = client.get("/api/catalog/submitted?section=Z")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert any("zeta-cypermethrin" in p["submitted_name"].lower() for p in data["pesticides"])
    
    # 2. Statistics endpoint
    res_stats = client.get("/api/catalog/statistics")
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert stats["total_records"] == 784
    
    # 3. Catalytic report endpoint
    res_cat = client.get("/api/catalytic/report/EC 3.1.8.1")
    assert res_cat.status_code == 200
    assert "report_markdown" in res_cat.json()
    
    # 4. Result verification endpoint
    res_ver = client.post("/api/verification/verify", json={
        "claim_text": "Phosphotriesterase EC 3.1.8.1 hydrolyzes chlorpyrifos in soil with PDB 1HZY."
    })
    assert res_ver.status_code == 200
    ver_data = res_ver.json()
    assert ver_data["verdict"] in VERDICTS.values()
    
    # 5. History endpoint
    res_hist = client.get("/api/verification/history")
    assert res_hist.status_code == 200
    assert len(res_hist.json()["verifications"]) >= 1
