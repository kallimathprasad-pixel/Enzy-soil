"""
Historical Failures Regression Test Suite — EnzySoil AI v3 (Part 8)

Validates that historical scientific errors never recur:
  - Run #489: Dicamba (DMO vs TfdA; authentic 3,6-DCSA; zero serine triad)
  - Runs #497 & #499: Aminopyralid (Halopyridine dehalogenase vs esterase; zero serine triad)
  - Run #501: Mancozeb (C8H12MnN4S8Zn, ETU formation, zero serine triad)
  - Run #508: Acetochlor (GST EC 2.5.1.18, GSH conjugate, zero Ser165 triad, zero OpdA residues, zero fake distances)
"""

import pytest
from app.enzyme_designer import (
    analyze_chemical_structure,
    generate_active_site_architecture,
    generate_metabolic_pathway,
    design_de_novo_enzyme,
)
from app.catalytic_engine import catalytic_engine, CURATED_CATALYTIC_RESIDUES
from app.pesticide_catalog import CATALOG
from app.universal.chemical_identity_resolver import resolve_chemical_identity
from app.universal.pesticide_classifier import classify_pesticide
from app.universal.evidence_gate import validate_report, EvidenceStatus


# ===========================================================================
# 1. Dicamba Historical Failure Regression (#489)
# ===========================================================================

def test_dicamba_regression_dmo_not_tfda():
    """Dicamba must use DMO (EC 1.14.13.-) and reject TfdA (EC 1.14.11.80)."""
    clean = "Dicamba"
    features = analyze_chemical_structure(clean, formula="C8H6Cl2O3")
    pathway = generate_metabolic_pathway(clean, features)
    step1 = pathway["steps"][0]

    # Verify DMO assignment
    assert "DMO" in step1["enzyme"] or "demethylase" in step1["enzyme"].lower()
    assert "1.14.13" in step1["enzyme"]
    # Reject TfdA
    assert "tfda" not in step1["enzyme"].lower()
    assert "1.14.11" not in step1["enzyme"]

    # Verify 3,6-DCSA product
    assert "3,6-Dichlorosalicylic acid" in step1["product"] or "3,6-DCSA" in step1["product"]

    # Verify active site architecture
    asa = generate_active_site_architecture(clean, features)
    assert "His205" in asa["catalytic_center"] or "Rieske" in asa["oxyanion_hole"]
    assert "Ser165" not in asa["catalytic_center"]


# ===========================================================================
# 2. Aminopyralid Historical Failures Regression (#497, #499)
# ===========================================================================

def test_aminopyralid_regression_dehalogenase_not_esterase():
    """Aminopyralid must use dehalogenase/oxygenase and reject serine esterase."""
    clean = "Aminopyralid"
    features = analyze_chemical_structure(clean, formula="C6H4Cl2N2O2")
    
    # Active site must NOT have Ser165-His290-Asp260 triad
    asa = generate_active_site_architecture(clean, features)
    assert "Ser165" not in asa["catalytic_center"]
    assert "Halopyridine" in asa["catalytic_center"] or "dehalogenase" in asa["catalytic_center"].lower()

    # Pathway step 1 must be dehalogenation, not ester hydrolysis
    pathway = generate_metabolic_pathway(clean, features)
    step1 = pathway["steps"][0]
    assert "dehalogenase" in step1["enzyme"].lower() or "oxygenase" in step1["enzyme"].lower()
    assert "esterase" not in step1["enzyme"].lower()

    # De novo design must not have OpdA residues
    denovo = design_de_novo_enzyme(clean, formula="C6H4Cl2N2O2")
    assert denovo["designed_enzyme_name"] != "Syn-AMIN-Hydrolase"
    assert "Dehalogenase" in denovo["designed_enzyme_name"] or "Candidate" in denovo["designed_enzyme_name"]
    for mut in denovo.get("justified_mutations", []):
        assert mut.get("mutation_code") != "L106A"


# ===========================================================================
# 3. Mancozeb Historical Failure Regression (#501)
# ===========================================================================

def test_mancozeb_regression_coordination_complex_not_esterase():
    """Mancozeb must be recognized as polymeric dithiocarbamate releasing ETU, not esterase."""
    clean = "Mancozeb"
    ident = resolve_chemical_identity(clean)
    assert ident.molecular_formula == "C8H12MnN4S8Zn"
    assert ident.pubchem_cid == 135408438

    features = analyze_chemical_structure(clean, formula=ident.molecular_formula)
    asa = generate_active_site_architecture(clean, features)
    assert "Ser165" not in asa["catalytic_center"]
    assert "Dithiocarbamate" in asa["catalytic_center"] or "coordination" in asa["catalytic_center"].lower()

    pathway = generate_metabolic_pathway(clean, features)
    step1 = pathway["steps"][0]
    assert "ETU" in step1["product"] or "Ethylenethiourea" in step1["product"]
    assert "esterase" not in step1["enzyme"].lower()


# ===========================================================================
# 4. Acetochlor Historical Failure Regression (#508)
# ===========================================================================

def test_acetochlor_regression_gst_not_serine_triad():
    """Acetochlor must use GST (EC 2.5.1.18) or dehalogenase, NEVER Ser165 triad."""
    clean = "Acetochlor"
    features = analyze_chemical_structure(clean, formula="C14H20ClNO2")
    assert features["compound_class"] == "Chloroacetanilide"

    # 1. Active site architecture must be GST
    asa = generate_active_site_architecture(clean, features)
    assert "Glutathione S-transferase" in asa["catalytic_center"]
    assert "2.5.1.18" in asa["catalytic_center"]
    assert "Ser165" not in asa["catalytic_center"]
    assert "His290" not in asa["catalytic_center"]
    assert "Asp260" not in asa["catalytic_center"]

    # 2. Subsite distances must NOT be fabricated (distances must be None)
    for sub in asa["subsites"]:
        assert sub["distance"] is None, f"Subsite distance should be None, got {sub['distance']}"

    # 3. Metabolic pathway must form GSH conjugate and ESA/OA
    pathway = generate_metabolic_pathway(clean, features)
    step1 = pathway["steps"][0]
    assert "Glutathione" in step1["title"] or "Conjugation" in step1["title"]
    assert "2.5.1.18" in step1["enzyme"]
    assert "GSH" in step1["cofactor"] or "Glutathione" in step1["cofactor"]
    assert "Active site catalytic triad" not in step1["cofactor"]
    assert "serine" not in step1["enzyme"].lower()

    step2 = pathway["steps"][1]
    assert "ESA" in step2["product"] or "OA" in step2["product"]

    # 4. De novo design must assign GST, catalytic residues [7, 11, 14, 45], and reject OpdA
    denovo = design_de_novo_enzyme(clean, formula="C14H20ClNO2")
    assert denovo["designed_enzyme_name"] == "Syn-ACET-GST"
    
    # Check mutations are for GST (V54A, L107A) and NOT phosphotriesterase (L106A, F272V)
    mut_codes = [m["mutation_code"] for m in denovo.get("justified_mutations", [])]
    assert "V54A" in mut_codes
    assert "L107A" in mut_codes
    assert "L106A" not in mut_codes
    assert "F272V" not in mut_codes

    # 5. Evidence gate audit must pass without contradictions
    audit_res = validate_report({
        "compound_name": clean,
        "active_site_architecture": asa,
        "pathway": pathway,
        "de_novo_design": denovo
    })
    assert audit_res.report_approved is True
    assert len(audit_res.blocked_claims) == 0


def test_acetochlor_regression_negative_blocks_fake_run_508():
    """Evidence gate must catch and block the exact contradictory data from historical Run #508."""
    fake_run_508 = {
        "run_id": 508,
        "compound_name": "Acetochlor",
        "active_site_architecture": {
            "docking_status": "NOT COMPUTED — REQUIRED DOCKING TOOL UNAVAILABLE",
            "catalytic_center": "Engineered Catalytic Triad: Ser165 (nucleophile) - His290 (base) - Asp260 (relay)",
            "subsites": [
                {"residue": "Ser165", "distance": "2.9 Å"},
                {"residue": "His290", "distance": "2.8 Å"}
            ]
        }
    }
    audit = validate_report(fake_run_508)
    assert audit.report_approved is False
    assert len(audit.blocked_claims) >= 1
    reasons = [c.block_reason for c in audit.blocked_claims]
    assert any("Chloroacetanilide assigned serine catalytic triad" in r for r in reasons)
    assert any("Fabrication: Subsite distances claimed" in r for r in reasons)
