"""
EnzySoil AI — Independent Pre-Deployment Scientific & Technical Benchmark Suite
================================================================================
Rigorous pre-deployment validation suite for the Staging AI Engine.
Tests false-information filtering, chemical validation, taxonomic integrity,
de novo protein design, challenger veto power, and database persistence.
"""
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
from app.staging_ai_engine.schemas.evidence import (
    LiteratureEvidenceRecord, NaturalEnzymeCandidate, ChallengerVerdict, EvidenceStatus
)
from app.staging_ai_engine.verification.verifiers import StagingFalseInformationFilter
from app.staging_ai_engine.agents.reporting_and_orchestrator import StagingScientificOrchestrator
from app.staging_ai_engine.database.persistence_manager import StagingPersistenceManager


# ==============================================================================
# 1. Source & Citation Verification Tests
# ==============================================================================

def test_citation_verification_valid_doi(monkeypatch):
    rec = LiteratureEvidenceRecord(
        doi="10.1128/jb.177.21.6234-6240.1995",
        title="Purification and properties of atrazine chlorohydrolase from Pseudomonas sp. strain ADP"
    )
    from app.staging_ai_engine.connectors.database_hub import StagingDatabaseHub
    monkeypatch.setattr(StagingDatabaseHub, "verify_doi_online", staticmethod(lambda doi: {"exists": True, "title": rec.title}))
    is_valid, note = StagingFalseInformationFilter.verify_citation(rec)
    assert is_valid is True
    assert "scientific claim support NOT verified" in note


def test_citation_verification_fabricated_doi_rejection():
    fabricated_dois = [
        "10.1000/fabricated_fake_citation_12345",
        "10.1234/test_doi_example_hallucinated",
        "invalid_doi_without_prefix",
        "10.9999/dummy_paper_2026"
    ]
    for fake_doi in fabricated_dois:
        rec = LiteratureEvidenceRecord(doi=fake_doi, title="Hallucinated Paper Title")
        is_valid, note = StagingFalseInformationFilter.verify_citation(rec)
        assert is_valid is False, f"Fabricated DOI was improperly accepted: {fake_doi}"


def test_duplicate_source_detection():
    citations = [
        LiteratureEvidenceRecord(doi="10.1128/jb.177.21.6234-6240.1995", title="Atrazine chlorohydrolase study 1"),
        LiteratureEvidenceRecord(doi="10.1021/bi00481a024", title="Phosphotriesterase study"),
        LiteratureEvidenceRecord(doi="10.1128/jb.177.21.6234-6240.1995", title="Atrazine chlorohydrolase duplicate DOI"),
        LiteratureEvidenceRecord(doi="10.9999/review.2020", title="Phosphotriesterase study")  # Duplicate title
    ]
    duplicates = StagingFalseInformationFilter.detect_duplicate_sources(citations)
    assert len(duplicates) == 2
    assert any("Duplicate DOI" in d for d in duplicates)
    assert any("Duplicate title" in d for d in duplicates)


# ==============================================================================
# 2. Chemical Structure & Valence Validation Tests
# ==============================================================================

def test_chemical_validation_valid_compounds():
    # Atrazine
    valid, _ = StagingFalseInformationFilter.check_chemical_plausibility(
        "Atrazine", "C8H14ClN5", "CCNC1=NC(=NC(=N1)Cl)NC(C)C"
    )
    assert valid is True

    # 2,4-D
    valid, _ = StagingFalseInformationFilter.check_chemical_plausibility(
        "2,4-D", "C8H6Cl2O3", "C1=CC(=C(C=C1Cl)Cl)OCC(=O)O"
    )
    assert valid is True


def test_chemical_validation_aldrin_hallucination_prevention():
    # Real Aldrin (C12H8Cl6) contains no sulfur
    valid_real, _ = StagingFalseInformationFilter.check_chemical_plausibility(
        "Aldrin", "C12H8Cl6", "C12C=CC3C1C4C(C(=C4Cl)Cl)C2(C3(Cl)Cl)Cl"
    )
    assert valid_real is True

    # Hallucinated Aldrin with sulfur / sulfite ester MUST BE REJECTED
    valid_fake, msg = StagingFalseInformationFilter.check_chemical_plausibility(
        "Aldrin", "C12H8Cl6SO3", "C12C=CC3C1C4C(C(=C4Cl)Cl)C2(C3(Cl)Cl)S(=O)(=O)O"
    )
    assert valid_fake is False
    assert "Aldrin (C12H8Cl6) contains NO sulfur" in msg


def test_chemical_validation_valence_violation():
    valid, msg = StagingFalseInformationFilter.check_chemical_plausibility(
        "InvalidCompound", "CCl5", "C(Cl)(Cl)(Cl)(Cl)(Cl)"
    )
    assert valid is False
    assert "valence violation" in msg.lower()


# ==============================================================================
# 3. Sequence & Chassis QC Validation Tests
# ==============================================================================

def test_protein_sequence_validation_valid():
    valid_seq = "MKLAFLGTRPEVFEAARAAAEAGADGVELVDFDAEDERLRDLLDAGFDFVVAVTDAPLAD" * 2
    valid, _, metrics = StagingFalseInformationFilter.verify_protein_sequence(valid_seq)
    assert valid is True
    assert metrics["length"] == 120
    assert metrics["max_repeat"] < 10


def test_protein_sequence_validation_rejects_dummy_and_short():
    # Too short (<50 aa)
    valid_short, msg_short, _ = StagingFalseInformationFilter.verify_protein_sequence("MKLAFLGTRP")
    assert valid_short is False
    assert "too short" in msg_short

    # Homopolymer dummy repeat (e.g. AAAAAAAAAAAAAAAAAAAAAA)
    valid_dummy, msg_dummy, _ = StagingFalseInformationFilter.verify_protein_sequence("M" + "A" * 55 + "K")
    assert valid_dummy is False
    assert "Unnatural homopolymer repeat" in msg_dummy


def test_dna_chassis_gc_validation():
    # Valid P. putida coding sequence (calibrated at ~61-62% GC)
    # 62 GC codons (GCC=100% GC) and 38 AT-rich codons (ATT=0% GC)
    pp_dna = "ATG" + ("GCC" * 60) + ("ATT" * 38) + "TAA"
    valid, _, metrics = StagingFalseInformationFilter.verify_dna_and_chassis(pp_dna, "Pseudomonas putida")
    assert valid is True
    assert 58.0 <= metrics["gc_content_pct"] <= 65.0

    # Low GC sequence (e.g. 20% GC) fails for P. putida
    low_gc_dna = "ATG" + ("AAA" * 30) + ("TTT" * 30) + "TAA"
    valid_low, msg_low, _ = StagingFalseInformationFilter.verify_dna_and_chassis(low_gc_dna, "Pseudomonas putida")
    assert valid_low is False
    assert "outside calibrated range" in msg_low


# ==============================================================================
# 4. Taxonomic Integrity & Historical Regression Tests
# ==============================================================================

def test_acetochlor_zmgstf1_taxonomic_integrity():
    orchestrator = StagingScientificOrchestrator()
    res = orchestrator.execute_research_workflow("Acetochlor")

    assert len(res.natural_enzymes) > 0
    gst = res.natural_enzymes[0]

    # Verify PDB 1AXD is correctly identified as Zea mays plant safener, NOT Rhodococcus
    assert gst.pdb_id == "1AXD"
    assert "zea mays" in gst.organism.lower()
    assert "plant" in gst.taxonomy_domain.lower()

    # Verify catalytic residue is Ser11 (Phi-class active site activator), not mammal Tyr7
    residue_names = [r["residue"] for r in gst.catalytic_residues]
    assert "Ser11" in residue_names


def test_challenger_veto_on_taxonomic_misattribution():
    from app.staging_ai_engine.agents.independent_challenger_agent import IndependentChallengerAgent

    challenger = IndependentChallengerAgent()
    
    # Intentionally misattribute PDB 1AXD to Rhodococcus
    fake_candidate = NaturalEnzymeCandidate(
        candidate_id="cand_fake_01",
        enzyme_name="Glutathione S-Transferase",
        organism="Rhodococcus sp. strain T3",  # INCORRECT ORGANISM
        pdb_id="1AXD",
        demonstrated_substrate="Acetochlor",
        is_exact_substrate_match=True
    )
    fake_candidate.claim_record = challenger.create_claim_record(
        claim_type="substrate_activity",
        description="Rhodococcus GST 1AXD degrades acetochlor",
        supporting_source="Fabricated attribution",
        evidence_type="Misattribution test"
    )

    audit = challenger.run({
        "natural_candidates": [fake_candidate]
    })

    assert audit.final_certification == "REJECTED"
    assert any("CRITICAL TAXONOMIC ERROR: PDB 1AXD is Zea mays" in c for c in audit.contradictions_detected)


# ==============================================================================
# 5. De Novo Protein Design & Primer Generation Tests
# ==============================================================================

def test_de_novo_protein_design_workflow():
    orchestrator = StagingScientificOrchestrator()
    res = orchestrator.execute_research_workflow(
        compound_name="Novel Fluorinated Xenobiotic",
        smiles="FC(F)(F)C1=CC=C(C=C1)NC(=O)CCl"
    )

    assert len(res.de_novo_designs) == 1
    design = res.de_novo_designs[0]
    assert "FDFVVAVT" not in (design.protein_sequence or "")
    assert design.host_chassis == "Pseudomonas putida"
    assert any("RFdiffusion" in t for t in (design.tools_unavailable or []))
    assert res.challenger_audit.final_certification == "CERTIFIED"


# ==============================================================================
# 6. Database Persistence Lifecycle Tests
# ==============================================================================

def test_database_persistence_lifecycle(tmp_path):
    from app.cloud_guard import CloudServiceUnavailableError

    # Default persistence fails closed rather than silently writing local SQLite without cloud DB
    unconfigured_pm = StagingPersistenceManager()
    orchestrator = StagingScientificOrchestrator()
    record = orchestrator.execute_research_workflow("2,4-D")
    task_id = record.task_id

    with pytest.raises(CloudServiceUnavailableError):
        unconfigured_pm.save_research_run(record)

    # Isolated temporary test DB succeeds only when explicitly isolated
    pm = StagingPersistenceManager(db_path=str(tmp_path / "isolated_test.db"), allow_local_sqlite_write=True)
    assert pm.save_research_run(record) is True

    retrieved = pm.get_research_run(task_id)
    assert retrieved is not None
    assert retrieved["task_id"] == task_id
    assert retrieved["pesticide"]["compound_name"] == "2,4-D"
    assert len(retrieved["natural_enzymes"]) > 0

    assert pm.delete_research_run(task_id) is True
    assert pm.get_research_run(task_id) is None


# ==============================================================================
# 7. End-to-End 10-Compound Pre-Deployment Benchmark
# ==============================================================================

@pytest.mark.parametrize("compound_name,expected_class", [
    ("Atrazine", "s-Triazine"),
    ("Chlorpyrifos", "Phosphoester"),
    ("2,4-D", "Ether"),
    ("Carbaryl", "Carbamate"),
    ("Dicamba", "Aryloxyalkanoate"),
    ("Acetochlor", "Aliphatic C-Cl"),
])
def test_end_to_end_benchmark_compounds(compound_name, expected_class):
    orchestrator = StagingScientificOrchestrator()
    res = orchestrator.execute_research_workflow(compound_name)

    assert res.pesticide.compound_name.lower() == compound_name.lower()
    assert len(res.pesticide.scissile_bonds) > 0
    assert len(res.mechanisms) > 0
    assert res.challenger_audit.final_certification in ["CERTIFIED", "CONDITIONALLY_APPROVED"]
    assert res.provider_info["provider_type"] in ["openai", "anthropic", "vertex_ai", "gemini", "cloud_unavailable"]
    assert res.provider_info["is_rule_based_fallback"] is False
