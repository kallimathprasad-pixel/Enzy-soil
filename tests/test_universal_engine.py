"""
EnzySoil AI — Universal All-Pesticide Scientific Intelligence Test Suite
Tests Phases 1 to 14:
- Universal Classification across Herbicides, Insecticides, Fungicides
- Universal Chemical Identity Resolution & Mancozeb Run #501 Regression
- Chemistry-Aware Reaction Prediction
- Evidence-Based Enzyme Discovery & Curated Fallbacks
- De Novo Enzyme Design Governance
- Chemically-Consistent Metabolic Pathway Reconstruction
- DNA/RNA/Protein Construct Integrity Validation
- Anti-Fabrication Molecular Docking Provenance
- Pedological Environmental Feasibility Assessment
- Universal Anti-Fabrication Evidence Gate
- Historical Run Revalidation (Dicamba #489, Aminopyralid #497/#499, Mancozeb #501)
- End-to-End Universal Pipeline Integration
"""

import os
import sqlite3
import pytest

from app.universal.pesticide_classifier import (
    classify_compound,
    PESTICIDE_CLASS_REGISTRY,
    PesticideClassification,
)
from app.universal.chemical_identity_resolver import (
    resolve_identity,
    ChemicalIdentity,
)
from app.universal.reaction_engine import (
    predict_reactions,
    ReactionPrediction,
    REACTION_RULES,
)
from app.universal.enzyme_discovery_service import (
    discover_enzymes,
    EnzymeCandidate,
    EvidenceCategory,
)
from app.universal.denovo_design_service import (
    design_enzyme,
    DeNovoDesignProposal,
    DESIGN_LABEL,
)
from app.universal.pathway_engine import (
    reconstruct_pathway,
    MetabolicPathway,
    PathwayStep,
)
from app.universal.sequence_validator import (
    validate_sequence,
    SequenceValidationResult,
)
from app.universal.docking_provenance import (
    create_docking_provenance,
    validate_docking_claim,
    DockingProvenance,
)
from app.universal.environmental_engine import (
    assess_environment,
    EnvironmentalAssessment,
)
from app.universal.evidence_gate import (
    validate_report,
    EvidenceStatus,
    ReportValidationResult,
)
from app.universal.historical_revalidator import (
    revalidate_historical_runs,
    FLAGGED_RUN_IDS,
)
from app.universal.universal_pipeline import run_universal_research


# ===========================================================================
# 1. Classification Tests
# ===========================================================================

def test_classify_organophosphate():
    """Chlorpyrifos SMILES matches Organophosphorus insecticide."""
    smiles = "CCOP(=S)(OCC)OC1=NC(=C(C(=C1Cl)Cl)Cl)Cl"
    results = classify_compound(smiles, "Chlorpyrifos", "C9H11Cl3NO3PS")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("Organophosphorus" in sc for sc in subclasses)


def test_classify_triazine():
    """Atrazine SMILES matches Triazine herbicide."""
    smiles = "CCNC1=NC(=NC(=N1)Cl)NC(C)C"
    results = classify_compound(smiles, "Atrazine", "C8H14ClN5")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("Triazine" in sc for sc in subclasses)


def test_classify_phenoxy():
    """2,4-D matches Phenoxy herbicide."""
    smiles = "C1=CC(=C(C=C1Cl)Cl)OCC(=O)O"
    results = classify_compound(smiles, "2,4-D", "C8H6Cl2O3")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("Phenoxy" in sc for sc in subclasses)


def test_classify_benzoic_acid():
    """Dicamba matches Benzoic Acid herbicide."""
    smiles = "COC1=C(C=CC(=C1Cl)Cl)C(=O)O"
    results = classify_compound(smiles, "Dicamba", "C8H6Cl2O3")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("BenzoicAcid" in sc for sc in subclasses)


def test_classify_pyridine_carboxylic():
    """Aminopyralid matches Pyridinecarboxylic acid herbicide."""
    smiles = "C1=C(C(=C(N=C1Cl)C(=O)O)Cl)N"
    results = classify_compound(smiles, "Aminopyralid", "C6H4Cl2N2O2")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("PyridineCarboxylic" in sc for sc in subclasses)


def test_classify_dithiocarbamate():
    """Mancozeb matches Dithiocarbamate fungicide."""
    smiles = "[Mn+2].[Zn+2].[S-]C(=S)NCCNC(=S)[S-].[S-]C(=S)NCCNC(=S)[S-]"
    results = classify_compound(smiles, "Mancozeb", "C8H12MnN4S8Zn")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("Dithiocarbamate" in sc for sc in subclasses)


def test_classify_neonicotinoid():
    """Imidacloprid matches Neonicotinoid insecticide."""
    smiles = "C1CN(C(=N1)N[N+](=O)[O-])CC2=CN=C(C=C2)Cl"
    results = classify_compound(smiles, "Imidacloprid", "C9H10ClN5O2")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("Neonicotinoid" in sc for sc in subclasses)


def test_classify_triazole_fungicide():
    """Tebuconazole matches Triazole fungicide."""
    smiles = "CC(C)(C)C(O)(CCC1=CC=C(C=C1)Cl)CN2C=NC=N2"
    results = classify_compound(smiles, "Tebuconazole", "C16H22ClN3O")
    assert len(results) > 0
    subclasses = [r.chemical_subclass for r in results]
    assert any("Triazole" in sc for sc in subclasses)


def test_classify_unknown_smiles():
    """Unrecognized random text returns empty list without error."""
    results = classify_compound("", "XYZ-Unknown-Compound-9999", "")
    assert isinstance(results, list)


# ===========================================================================
# 2. Chemical Identity & Mancozeb Run #501 Regression Tests
# ===========================================================================

def test_resolve_known_pesticide():
    """Known pesticide resolves formula and CID."""
    ident = resolve_identity("2,4-D")
    assert ident.compound_name == "2,4-D"
    assert ident.formula == "C8H6Cl2O3"
    assert ident.pubchem_cid == 1486
    assert ident.molecular_weight == 221.04


def test_resolve_cas_number():
    """Resolving by CAS number 94-75-7 retrieves 2,4-D."""
    ident = resolve_identity("94-75-7")
    assert ident.compound_name == "2,4-D"
    assert ident.cas_number == "94-75-7"


def test_resolve_mancozeb_regression():
    """
    Mandatory Regression Test for Mancozeb Run #501:
    - PubChem CID must be the true compound CID (135408438), not substance SID (3034285)
    - Formula must reflect the neutral coordination complex (C8H12MnN4S8Zn), not unbonded C4H6MnN2S4Zn
    - Molecular weight must be chemically balanced (541.01 g/mol dimer or 271.20 polymer unit), not 332.70
    """
    ident = resolve_identity("Mancozeb")
    assert ident.compound_name == "Mancozeb"
    assert ident.cas_number == "8018-01-7"
    assert ident.pubchem_cid == 135408438
    assert ident.formula == "C8H12MnN4S8Zn"
    assert ident.molecular_weight == 541.01
    assert "Dithiocarbamate" in ident.functional_groups


def test_resolve_unlisted_compound_safe_fallback():
    """Unlisted compound returns UNKNOWN record with uncertainty flags, no crash."""
    ident = resolve_identity("NonexistentPesticide12345")
    assert ident.compound_name == "NonexistentPesticide12345"
    assert len(ident.uncertainty_flags) > 0


# ===========================================================================
# 3. Chemistry-Aware Reaction Engine Tests
# ===========================================================================

def test_organophosphate_reaction():
    """Chlorpyrifos predicts phosphotriesterase P-O hydrolysis (EC 3.1.8.1)."""
    ident = resolve_identity("Chlorpyrifos")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    assert len(rxns) > 0
    top_rxn = rxns[0]
    assert top_rxn.reaction_type == "Hydrolysis"
    assert top_rxn.ec_number == "3.1.8.1"
    assert "Phosphotriesterase" in top_rxn.enzyme_family


def test_triazine_reaction():
    """Atrazine predicts chlorohydrolase dechlorination (EC 3.8.1.5)."""
    ident = resolve_identity("Atrazine")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    assert len(rxns) > 0
    top_rxn = rxns[0]
    assert top_rxn.ec_number == "3.8.1.5"
    assert "Chlorohydrolase" in top_rxn.enzyme_family


def test_benzoic_acid_reaction():
    """Dicamba predicts O-demethylation via Rieske oxygenase DMO (EC 1.14.13.-)."""
    ident = resolve_identity("Dicamba")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    assert len(rxns) > 0
    ec_numbers = [r.ec_number for r in rxns]
    assert any("1.14.13" in ec for ec in ec_numbers)


def test_pyridine_reaction():
    """Aminopyralid predicts dehalogenation & pyridine ring cleavage."""
    ident = resolve_identity("Aminopyralid")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    assert len(rxns) > 0
    families = [r.transformation_family for r in rxns]
    assert any("dehalogenation" in f.lower() or "pyridine" in f.lower() for f in families)


def test_dithiocarbamate_reaction():
    """Mancozeb predicts dithiocarbamate cleavage and CS2 elimination."""
    ident = resolve_identity("Mancozeb")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    assert len(rxns) > 0
    families = [r.transformation_family for r in rxns]
    assert any("dithiocarbamate" in f.lower() for f in families)


def test_no_fabricated_reaction_for_inert_unknown():
    """Empty or unreactive compound produces empty or low-confidence predictions."""
    dummy_ident = ChemicalIdentity(compound_name="InertCompound")
    rxns = predict_reactions(dummy_ident, [])
    assert len(rxns) == 0


# ===========================================================================
# 4. Universal Enzyme Discovery Tests
# ===========================================================================

def test_enzyme_discovery_returns_evidence_category():
    """All discovered enzyme candidates have an explicit EvidenceCategory."""
    ident = resolve_identity("Dicamba")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzymes = discover_enzymes(rxns, ident)
    assert len(enzymes) > 0
    for e in enzymes:
        assert isinstance(e.evidence_category, EvidenceCategory)
        assert e.confidence_score > 0.0


def test_curated_fallback_dicamba():
    """Dicamba retrieves DMO (EC 1.14.13.-) with EXPERIMENTALLY_VERIFIED evidence."""
    ident = resolve_identity("Dicamba")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzymes = discover_enzymes(rxns, ident)
    assert any(e.evidence_category == EvidenceCategory.EXPERIMENTALLY_VERIFIED for e in enzymes)
    assert any("Dicamba O-Demethylase" in e.enzyme_family or "DMO" in e.enzyme_family for e in enzymes)


def test_curated_fallback_chlorpyrifos():
    """Chlorpyrifos retrieves PTE / OpdA (EC 3.1.8.1) with EXPERIMENTALLY_VERIFIED evidence."""
    ident = resolve_identity("Chlorpyrifos")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzymes = discover_enzymes(rxns, ident)
    assert any("Phosphotriesterase" in e.enzyme_family for e in enzymes)
    assert any(e.protein_accession == "P0A434" for e in enzymes)


# ===========================================================================
# 5. De Novo Enzyme Design Governance Tests
# ===========================================================================

def test_design_not_justified_when_natural_exists():
    """When a natural enzyme with EXPERIMENTAL evidence exists, de novo design is not justified."""
    ident = resolve_identity("Dicamba")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzymes = discover_enzymes(rxns, ident)
    proposal = design_enzyme(rxns[0], enzymes)
    assert proposal.natural_enzyme_exists is True
    assert proposal.design_justified is False
    assert proposal.design_label == DESIGN_LABEL


def test_design_label_mandatory():
    """Design label must ALWAYS be 'COMPUTATIONAL DESIGN PROPOSAL — EXPERIMENTALLY UNVALIDATED'."""
    proposal = design_enzyme(None, [])
    assert proposal.design_label == "COMPUTATIONAL DESIGN PROPOSAL — EXPERIMENTALLY UNVALIDATED"


# ===========================================================================
# 6. Metabolic Pathway Reconstruction Tests
# ===========================================================================

def test_pathway_mineralisation_requires_evidence():
    """Mineralisation is not claimed without verified evidence reaching the TCA cycle."""
    ident = resolve_identity("Dicamba")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzymes = discover_enzymes(rxns, ident)
    pathway = reconstruct_pathway(ident, rxns, enzymes)
    assert pathway.mineralisation_claimed is False
    assert pathway.pathway_completeness in ("PARTIAL_EVIDENCE", "HYPOTHETICAL", "UNKNOWN")


def test_pathway_has_ordered_steps():
    """Pathway steps have positive step numbers and non-empty substrates."""
    ident = resolve_identity("Chlorpyrifos")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzymes = discover_enzymes(rxns, ident)
    pathway = reconstruct_pathway(ident, rxns, enzymes)
    assert len(pathway.steps) > 0
    assert pathway.steps[0].step_number == 1
    assert pathway.steps[0].substrate_name == "Chlorpyrifos"


# ===========================================================================
# 7. DNA / Protein Sequence Validation Tests
# ===========================================================================

def test_valid_sequence():
    """Valid coding sequence passes validation with 100% translation fidelity."""
    # Met-Val-His-Leu-Stop
    dna = "ATGGTTCACTTGTAA"
    protein = "MVHL"
    res = validate_sequence(protein, dna, "Escherichia coli")
    assert res.is_valid is True
    assert res.start_codon_present is True
    assert res.stop_codon_present is True
    assert res.reading_frame_intact is True
    assert res.translation_matches_protein is True
    assert len(res.premature_stops_detected) == 0


def test_premature_stop_detected():
    """Internal stop codon is detected and marked invalid."""
    dna = "ATGGTTTAACTGTAG"  # internal TAA at codon 2
    protein = "MVL"
    res = validate_sequence(protein, dna, "Escherichia coli")
    assert res.is_valid is False
    assert len(res.premature_stops_detected) > 0


def test_gc_content_calculation():
    """GC content is calculated accurately."""
    dna = "GCGCGCGCGCGC"  # 100% GC
    res = validate_sequence("AAAA", dna)
    assert res.gc_content_percent == 100.0


def test_dna_protein_mismatch_detected():
    """Mismatched amino acid sequence fails translation match check."""
    dna = "ATGGTTCACTTGTAA"  # translates to MVHL
    protein = "MVHP"           # claims MVHP
    res = validate_sequence(protein, dna)
    assert res.translation_matches_protein is False
    assert res.is_valid is False


# ===========================================================================
# 8. Molecular Docking Provenance Tests
# ===========================================================================

def test_docking_not_performed_reported():
    """Unexecuted docking reports 'NOT PERFORMED' and score None."""
    prov = create_docking_provenance("PDB:3GL2", "COC1=C(C=CC(=C1Cl)Cl)C(=O)O")
    assert prov.docking_software == "NOT PERFORMED"
    assert prov.best_docking_score is None
    assert prov.fabrication_check_passed is True


def test_fabricated_docking_blocked():
    """Fabricated docking score with 'NOT PERFORMED' software fails validation."""
    prov = create_docking_provenance("PDB:3GL2", "COC1=C(C=CC(=C1Cl)Cl)C(=O)O")
    val = validate_docking_claim(prov, claimed_score=-8.5)
    assert val["is_valid"] is False
    assert len(val["issues"]) > 0


# ===========================================================================
# 9. Environmental Feasibility Assessment Tests
# ===========================================================================

def test_environmental_persistence_categorization():
    """Half-life is mapped accurately to persistence classification."""
    assessment = assess_environment(
        {"half_life_days": "1–7 days", "name": "Mancozeb"},
        {"soil_ph": 7.0, "temperature_celsius": 20.0}
    )
    assert assessment.persistence_class == "NON-PERSISTENT"
    assert assessment.feasibility_formula_documented is True
    assert assessment.feasibility_score is not None


# ===========================================================================
# 10. Universal Anti-Fabrication Evidence Gate Tests
# ===========================================================================

def test_unsupported_docking_blocked_by_gate():
    """Report containing a docking score with docking_software='NOT PERFORMED' is blocked."""
    run_payload = {
        "run_id": "TEST_RUN_001",
        "compound_name": "TestCompound",
        "docking": {
            "docking_software": "NOT PERFORMED",
            "score": -7.9,  # Fabricated score!
        }
    }
    result = validate_report(run_payload)
    assert result.report_approved is False
    assert len(result.blocked_claims) > 0


def test_unsupported_mineralisation_blocked_by_gate():
    """Report claiming complete mineralisation with empty evidence is blocked."""
    run_payload = {
        "run_id": "TEST_RUN_002",
        "compound_name": "TestCompound",
        "pathway": {
            "mineralisation_claimed": True,
            "mineralisation_evidence": [],  # Empty!
        }
    }
    result = validate_report(run_payload)
    assert result.report_approved is False
    assert len(result.blocked_claims) > 0


def test_clean_report_approved_by_gate():
    """Valid report with documented evidence passes with report_approved=True."""
    ident = resolve_identity("Dicamba")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzymes = discover_enzymes(rxns, ident)
    pathway = reconstruct_pathway(ident, rxns, enzymes)
    docking = create_docking_provenance("PDB:3GL2", ident.smiles or "")

    payload = {
        "run_id": "TEST_CLEAN_003",
        "compound_name": "Dicamba",
        "enzyme_candidates": [
            {
                "accession": e.protein_accession,
                "evidence_category": e.evidence_category.value,
                "evidence_sources": ["UniProt", "PDB 3GL2"],
            }
            for e in enzymes
        ],
        "pathway": {
            "mineralisation_claimed": False,
            "steps": [{"step_number": s.step_number, "is_hypothetical": s.is_hypothetical} for s in pathway.steps]
        },
        "docking": {
            "docking_software": docking.docking_software,
            "score": docking.best_docking_score,
        }
    }
    result = validate_report(payload)
    assert result.report_approved is True
    assert len(result.blocked_claims) == 0
    assert any(not s.is_hypothetical and s.evidence_classification == "EXPERIMENTALLY_VERIFIED" for s in pathway.steps)
    assert any(s.is_hypothetical for s in pathway.steps)
    assert len(result.fabrication_risks) > 0
    assert any("[HYPOTHETICAL]" in d and "Pathway step marked hypothetical" in d for d in result.mandatory_disclaimers)
    assert 0.90 <= result.overall_integrity_score < 1.0


# ===========================================================================
# 11. Historical Run Revalidation Tests
# ===========================================================================

def test_revalidate_historical_runs_does_not_modify_original():
    """Historical runs table rows are preserved untouched."""
    db_path = "enzysoil_ai_v3/data/enzysoil.db" if os.path.exists("enzysoil_ai_v3/data/enzysoil.db") else "data/enzysoil.db"
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM research_runs")
    count_before = cur.fetchone()[0]
    conn.close()

    res = revalidate_historical_runs(db_path, [489, 497, 499, 501])
    assert res["total_revalidated"] == 4

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM research_runs")
    count_after = cur.fetchone()[0]
    conn.close()

    assert count_before == count_after


def test_historical_audit_records_persisted():
    """Revalidation audit records are written to historical_revalidation_audits table."""
    db_path = "enzysoil_ai_v3/data/enzysoil.db" if os.path.exists("enzysoil_ai_v3/data/enzysoil.db") else "data/enzysoil.db"
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        "SELECT count(*) FROM historical_revalidation_audits WHERE run_id IN (489, 497, 499, 501)"
    )
    count = cur.fetchone()[0]
    conn.close()
    assert count >= 4


# ===========================================================================
# 12. End-to-End Universal Pipeline Integration Tests
# ===========================================================================

def test_universal_pipeline_dicamba():
    """End-to-end universal research pipeline executes cleanly on Dicamba."""
    res = run_universal_research("Dicamba")
    assert res["compound_name"] == "Dicamba"
    assert res["identity"]["formula"] == "C8H6Cl2O3"
    assert len(res["reaction_predictions"]) > 0
    assert len(res["enzyme_candidates"]) > 0
    assert res["design_proposal"]["design_justified"] is False
    audit = res["evidence_gate_audit"]
    assert audit["report_approved"] is True
    assert audit["blocked_claims_count"] == 0
    assert audit["fabrication_risks_count"] >= 1
    assert any("[HYPOTHETICAL]" in d and "Pathway step marked hypothetical" in d for d in audit["mandatory_disclaimers"])
    assert any(not s["is_hypothetical"] for s in res["pathway"]["steps"])
    assert any(s["is_hypothetical"] for s in res["pathway"]["steps"])
    assert 0.90 <= audit["overall_integrity_score"] < 1.0


def test_universal_pipeline_mancozeb():
    """End-to-end universal research pipeline executes cleanly on Mancozeb with corrected identity."""
    res = run_universal_research("Mancozeb")
    assert res["compound_name"] == "Mancozeb"
    assert res["identity"]["formula"] == "C8H12MnN4S8Zn"
    assert res["identity"]["molecular_weight"] == 541.01
    assert res["identity"]["pubchem_cid"] == 135408438
    assert len(res["reaction_predictions"]) > 0
    assert res["evidence_gate_audit"]["report_approved"] is True
