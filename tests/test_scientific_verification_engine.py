"""
EnzySoil Scientific Verification Engine (ES-SVE) Test Suite
Tests all 10 Mandatory Scientific Quality Gates, the 7-Tier Scientific Evidence Classification,
Zero Fabrication Policy enforcement, strict cross-pesticide contamination prevention,
and SQLite provenance audit persistence.
"""

import pytest
from app.sve import (
    scientific_verification_engine,
    EVIDENCE_VERIFIED_EXPERIMENTAL,
    EVIDENCE_PUBLISHED_BIOCHEMICAL,
    EVIDENCE_COMPUTATIONALLY_SUPPORTED,
    EVIDENCE_LITERATURE_HYPOTHESIS,
    EVIDENCE_AI_HYPOTHESIS,
    EVIDENCE_UNVERIFIED,
    EVIDENCE_CONTRADICTED,
    GATE_1_CHEMICAL_IDENTITY,
    GATE_2_REACTION_CHEMISTRY,
    GATE_3_METABOLITE_IDENTITY,
    GATE_4_ENZYME_EVIDENCE,
    GATE_5_CITATION_VALIDITY,
    GATE_6_COMPUTATIONAL,
    GATE_7_SEQUENCE_INTEGRITY,
    GATE_8_STRUCTURAL,
    GATE_9_ENVIRONMENTAL,
    GATE_10_FINAL_AUDIT,
    STATUS_PASSED,
    STATUS_REJECTED
)
from app.sve.gates.chemical_identity_gate import parse_molecular_formula, calculate_formula_mw
from app.sve.gates.sequence_integrity_gate import translate_dna
from app.enzyme_designer import generate_metabolic_pathway, design_synthetic_expression_construct
from app.protein_design.candidate_generator import candidate_generator
from app.db import get_sve_audit_record, list_sve_audit_records
from starlette.testclient import TestClient
from app.main import app

client = TestClient(app)


# ===========================================================================
# 1. Zero Fabrication & Anti-Contamination Tests (Fenthion, Chlorpyrifos, Simazine, Carbaryl)
# ===========================================================================

def test_fenthion_zero_contamination_pathway():
    """
    Critical Test: Fenthion (C10H15O3PS2) contains NO chlorine atoms and NO pyridine ring.
    It MUST produce 4-methylthio-m-cresol and MUST NOT produce Chlorpyrifos' 3,5,6-TCP.
    """
    pathway = generate_metabolic_pathway("Fenthion", {"compound_class": "Organophosphate insecticide", "formula": "C10H15O3PS2"})
    assert pathway["total_steps"] == 4
    steps = pathway["steps"]

    # Step 1 must produce 4-methylthio-m-cresol
    step1_product = steps[0]["product"]
    assert "4-methylthio-m-cresol" in step1_product or "3-methyl-4-(methylthio)phenol" in step1_product

    # Step 2 must be S-oxidation / sulfoxide pathway
    step2_product = steps[1]["product"]
    assert "sulfinyl" in step2_product or "sulfoxide" in step2_product

    # Strictly assert 3,5,6-TCP is NOT present in any step or warning
    for step in steps:
        assert "3,5,6-TCP" not in step["product"]
        assert "3,5,6-trichloro-2-pyridinol" not in step["product"].lower()
        assert "TCP Monooxygenase" not in step.get("enzyme", "")

    warning = pathway.get("toxic_intermediates_warning", "")
    assert "3,5,6-trichloro-2-pyridinol" not in warning
    assert "TCP" not in warning
    assert "sulfoxide" in warning.lower()

    # SVE audit must confirm zero contamination
    assert pathway.get("cross_contamination_detected") is False
    assert pathway["scientific_verification"]["is_pathway_valid"] is True


def test_fenthion_prohibited_transfer_rejection():
    """Gate 3 must actively reject Chlorpyrifos TCP injected into Fenthion."""
    res = scientific_verification_engine.gate_3.evaluate_metabolite(
        parent_pesticide="fenthion",
        parent_formula="C10H15O3PS2",
        metabolite_name="3,5,6-trichloro-2-pyridinol",
        metabolite_formula="C5H2Cl3NO"
    )
    assert res["status"] == "FAIL"
    assert res["is_contaminated"] is True
    assert res["evidence_tier"] == EVIDENCE_CONTRADICTED
    assert "CRITICAL CONTAMINATION" in res["error"]


def test_chlorpyrifos_valid_pathway():
    """Chlorpyrifos legitimately produces 3,5,6-TCP."""
    pathway = generate_metabolic_pathway("Chlorpyrifos", {"compound_class": "Organophosphorus insecticide", "formula": "C9H11Cl3NO3PS"})
    step1 = pathway["steps"][0]
    assert "3,5,6-TCP" in step1["product"] or "3,5,6-trichloro-2-pyridinol" in step1["product"]
    assert pathway.get("cross_contamination_detected") is False


def test_simazine_vs_atrazine_no_cross_contamination():
    """
    Simazine (2-chloro-4,6-bis(ethylamino)-s-triazine) lacks isopropyl groups.
    It MUST NOT produce Atrazine's hydroxyatrazine or isopropylamine.
    """
    sim_pathway = generate_metabolic_pathway("Simazine", {"compound_class": "s-Triazine herbicide", "formula": "C7H12ClN5"})
    sim_step1 = sim_pathway["steps"][0]
    assert "Hydroxysimazine" in sim_step1["product"]
    assert "Hydroxyatrazine" not in sim_step1["product"]
    assert "isopropylamine" not in sim_pathway["steps"][1]["product"].lower()

    # Gate 3 blocks hydroxyatrazine under Simazine
    cross_check = scientific_verification_engine.gate_3.evaluate_metabolite(
        parent_pesticide="simazine",
        parent_formula="C7H12ClN5",
        metabolite_name="hydroxyatrazine"
    )
    assert cross_check["is_contaminated"] is True
    assert cross_check["status"] == "FAIL"


def test_carbaryl_vs_carbendazim_no_cross_contamination():
    """
    Carbaryl (1-naphthyl methylcarbamate) MUST produce 1-naphthol,
    and MUST NOT produce Carbendazim's 2-aminobenzimidazole (2-AB).
    """
    carb_pathway = generate_metabolic_pathway("Carbaryl", {"compound_class": "Carbamate insecticide", "formula": "C12H11NO2"})
    carb_step1 = carb_pathway["steps"][0]
    assert "1-Naphthol" in carb_step1["product"]
    assert "2-Aminobenzimidazole" not in carb_step1["product"]
    assert "2-AB" not in carb_step1["product"]

    # Gate 3 blocks 2-AB under Carbaryl
    cross_check = scientific_verification_engine.gate_3.evaluate_metabolite(
        parent_pesticide="carbaryl",
        parent_formula="C12H11NO2",
        metabolite_name="2-aminobenzimidazole"
    )
    assert cross_check["is_contaminated"] is True
    assert cross_check["status"] == "FAIL"


# ===========================================================================
# 2. Gate 1: Chemical Identity & Molecular Formula
# ===========================================================================

def test_gate_1_chemical_identity_and_formula_mw():
    """Gate 1 audits molecular formula and validates empirical molecular weight."""
    fenthion_counts = parse_molecular_formula("C10H15O3PS2")
    assert fenthion_counts == {'C': 10, 'H': 15, 'O': 3, 'P': 1, 'S': 2}
    mw = calculate_formula_mw("C10H15O3PS2")
    assert 277.0 <= mw <= 280.0

    # Evaluate cataloged pesticide
    g1_eval = scientific_verification_engine.verify_chemical_identity("Fenthion")
    assert g1_eval["status"] == "PASS"
    assert g1_eval["cas_number"] == "55-38-9"
    assert g1_eval["evidence_tier"] == EVIDENCE_VERIFIED_EXPERIMENTAL


# ===========================================================================
# 3. Gate 2: Reaction Chemistry & Mass Balance
# ===========================================================================

def test_gate_2_elemental_impossibility_detection():
    """Gate 2 detects chemical impossibilities (e.g. phosphoester cleavage without P)."""
    res = scientific_verification_engine.gate_2.evaluate_transformation(
        substrate_name="Carbaryl",
        substrate_formula="C12H11NO2",
        target_bond="Phosphoester bond hydrolysis",
        proposed_enzyme_class="Phosphotriesterase"
    )
    assert res["status"] == "FAIL"
    assert res["is_feasible"] is False
    assert any("Phosphorus" in err for err in res["errors"])


# ===========================================================================
# 4. Gate 4: Enzyme Evidence & M-CSA Catalytic Residues
# ===========================================================================

def test_gate_4_enzyme_evidence_and_catalytic_residues():
    """Gate 4 audits catalytic residues against M-CSA reference profiles."""
    # PTE (EC 3.1.8.1) catalytic residues: 55, 57, 169, 201, 230, 301
    res = scientific_verification_engine.gate_4.evaluate_enzyme_evidence(
        enzyme_name="Phosphotriesterase",
        ec_number="3.1.8.1",
        target_pesticide="Chlorpyrifos",
        catalytic_residues=[55, 57, 169, 201, 230, 301]
    )
    assert res["status"] == "PASS"
    assert res["is_verified"] is True
    assert res["catalytic_residues_matched"] is True

    # Mutating or missing an essential residue triggers warning
    res_bad = scientific_verification_engine.gate_4.evaluate_enzyme_evidence(
        enzyme_name="Phosphotriesterase",
        ec_number="3.1.8.1",
        target_pesticide="Chlorpyrifos",
        catalytic_residues=[999]
    )
    assert res_bad["status"] in ["WARN", "FAIL"]


# ===========================================================================
# 5. Gate 5: Citation Validity & Semantic Filter
# ===========================================================================

def test_gate_5_irrelevant_oncology_citation_rejection():
    """Gate 5 screens out unrelated clinical/oncology literature."""
    cancer_cit = "Phase III randomized trial of adjuvant chemotherapy in breast cancer patients"
    res = scientific_verification_engine.verify_citation(cancer_cit, pmid="38112345", target_compound="Atrazine")
    assert res["status"] == "FAIL"
    assert res["evidence_tier"] == EVIDENCE_CONTRADICTED
    assert "cancer" in res["error"].lower() or "unrelated" in res["error"].lower()

    # Valid bioremediation citation passes
    valid_cit = "Microbial biodegradation of chlorpyrifos and enzymatic characterization in agricultural soils"
    res_valid = scientific_verification_engine.verify_citation(valid_cit, pmid="31048123", target_compound="Chlorpyrifos")
    assert res_valid["status"] == "PASS"


# ===========================================================================
# 6. Gate 6: Computational Sanity & Metric Segregation
# ===========================================================================

def test_gate_6_docking_score_not_experimental_kd():
    """Gate 6 forbids converting docking scores into experimental Kd."""
    res = scientific_verification_engine.gate_6.evaluate_computational_metric(
        metric_name="experimental_kd",
        value=1.5,
        method_declared="molecular docking with AutoDock Vina"
    )
    assert res["status"] == "FAIL"
    assert res["evidence_tier"] == EVIDENCE_CONTRADICTED


# ===========================================================================
# 7. Gate 7: Sequence Integrity & Translation Round-Trip
# ===========================================================================

def test_gate_7_translation_round_trip_and_biobrick_screening():
    """Gate 7 verifies independent DNA -> protein translation and BioBrick site detection."""
    prot = "MKTIIALSYIFCLVFA"
    # Create valid coding DNA
    codon_map = {'M':'ATG', 'K':'AAA', 'T':'ACC', 'I':'ATC', 'A':'GCC', 'L':'CTG', 'S':'AGC', 'Y':'TAC', 'F':'TTC', 'C':'TGC', 'V':'GTG', '*':'TAA'}
    dna = "".join([codon_map[aa] for aa in prot]) + codon_map['*']
    assert translate_dna(dna) == prot

    res = scientific_verification_engine.verify_sequence_construct(
        protein_sequence=prot,
        dna_sequence=dna,
        expression_host="E. coli"
    )
    assert res["status"] == "PASS"
    assert res["translation_verified"] is True

    # Inject internal EcoRI site (GAATTC) inside CDS core
    dna_with_ecori = dna[:12] + "GAATTC" + dna[12:]
    res_bad = scientific_verification_engine.verify_sequence_construct(
        protein_sequence=prot,
        dna_sequence=dna_with_ecori,
        assembly_method="BioBrick (EcoRI/PstI)"
    )
    assert any("EcoRI" in str(w) for w in (res_bad.get("warnings", []) + res_bad.get("errors", [])))


# ===========================================================================
# 8. Gate 8: Structural Plausibility & Active-Site Protection
# ===========================================================================

def test_gate_8_active_site_mutation_collision():
    """Gate 8 prevents mutating invariant catalytic residues."""
    # PTE catalytic residue His55 mutated to Ala -> must fail
    res = scientific_verification_engine.gate_8.evaluate_structure_and_mutations(
        pdb_id="1HZY",
        ec_number="3.1.8.1",
        mutations=["H55A", "F272V"]
    )
    assert res["status"] == "FAIL"
    assert res["evidence_tier"] == EVIDENCE_CONTRADICTED
    assert "Active-site violation" in res["error"]

    # Non-catalytic cavity expansion mutations pass
    res_pass = scientific_verification_engine.gate_8.evaluate_structure_and_mutations(
        pdb_id="1HZY",
        ec_number="3.1.8.1",
        mutations=["L106A", "F272V"]
    )
    assert res_pass["status"] == "PASS"
    assert res_pass["is_plausible"] is True


# ===========================================================================
# 9. Gate 9: Calibrated Soil Assessment
# ===========================================================================

def test_gate_9_calibrated_soil_model():
    """Gate 9 reports Measured vs Estimated vs Missing environmental parameters."""
    res = scientific_verification_engine.verify_soil_feasibility(
        pesticide_name="Chlorpyrifos",
        ph=6.8,
        temperature_c=24.0,
        soil_texture="loamy",
        organic_matter_pct=2.5
    )
    assert res["status"] == "PASS"
    measured = res["measured_parameters"]
    assert measured["soil_ph"] == 6.8
    assert measured["temperature_c"] == 24.0
    assert measured["organic_matter_pct"] == 2.5
    assert len(res["missing_parameters"]) > 0  # moisture, koc estimated
    assert "microcosm" in res["disclaimer"].lower()


# ===========================================================================
# 10. Gate 10 & SQLite Provenance Persistence
# ===========================================================================

def test_gate_10_and_sqlite_provenance_audit():
    """End-to-end verification writes complete record to sve_scientific_provenance_audit."""
    audit = scientific_verification_engine.verify_claim(
        claim_text="OpdA hydrolyzes Chlorpyrifos into 3,5,6-TCP and diethyl phosphorothioate.",
        compound_name="Chlorpyrifos",
        enzyme_name="Phosphotriesterase (OpdA)",
        ec_number="3.1.8.1",
        context={
            "formula": "C9H11Cl3NO3PS",
            "target_bond": "Phosphoester bond hydrolysis",
            "products": [{"name": "3,5,6-trichloro-2-pyridinol", "formula": "C5H2Cl3NO"}],
            "catalytic_residues": [55, 57, 169, 201, 230, 301]
        },
        persist=True
    )

    claim_id = audit["claim_id"]
    assert claim_id.startswith("sve-")
    assert audit["evidence_tier"] in [EVIDENCE_VERIFIED_EXPERIMENTAL, EVIDENCE_PUBLISHED_BIOCHEMICAL, EVIDENCE_COMPUTATIONALLY_SUPPORTED]

    # Verify retrieval from database
    persisted = get_sve_audit_record(claim_id)
    assert persisted is not None
    assert persisted["compound_name"] == "Chlorpyrifos"
    assert persisted["enzyme_name"] == "Phosphotriesterase (OpdA)"
    assert GATE_1_CHEMICAL_IDENTITY in persisted["quality_gates"]
    assert GATE_10_FINAL_AUDIT in persisted["quality_gates"]

    # Verify audit listing
    records = list_sve_audit_records(compound_name="Chlorpyrifos", limit=10)
    assert any(r["claim_id"] == claim_id for r in records)


# ===========================================================================
# 11. SVE API Endpoints
# ===========================================================================

def test_sve_api_endpoints():
    """Verifies HTTP API endpoints for ES-SVE."""
    # 1. POST /api/sve/verify
    resp = client.post("/api/sve/verify", json={
        "claim_text": "Fenthion degradation by Phosphotriesterase yields 4-methylthio-m-cresol.",
        "compound_name": "Fenthion",
        "enzyme_name": "Phosphotriesterase",
        "ec_number": "3.1.8.1"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "claim_id" in data
    assert "quality_gates" in data

    # 2. GET /api/sve/audits
    list_resp = client.get("/api/sve/audits?limit=5")
    assert list_resp.status_code == 200
    assert "audits" in list_resp.json()

    # 3. POST /api/sve/pathway/verify
    p_resp = client.post("/api/sve/pathway/verify", json={
        "compound_name": "Fenthion",
        "formula": "C10H15O3PS2",
        "steps": [
            {"step": 1, "target_bond": "Phosphoester", "products": [{"name": "4-methylthio-m-cresol"}]}
        ]
    })
    assert p_resp.status_code == 200
    assert p_resp.json()["is_pathway_valid"] is True
