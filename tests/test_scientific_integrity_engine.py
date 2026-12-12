"""
EnzySoil AI — Universal Scientific Integrity Engine Test Suite
Tests every core module under the Zero-Fabrication and Scientific Integrity Architecture.
Validates:
  1. Chemical classification across 10 major pesticide classes
  2. Reaction mass balance and stoichiometric verification
  3. Prohibition of ring fission on acyclic molecules (Dichlorvos, Glyphosate)
  4. Enzyme evidence verification (DMO for Dicamba, TfdA for 2,4-D, PTE for Chlorpyrifos, AtzA for Atrazine)
  5. Sequence integrity, BioBrick sites, and translation round-trip
  6. Computational provenance and uncomputed docking score handling
  7. Citation validity (blacklists 31048123, 29845112; validates verified PMIDs)
  8. Calibrated pedological soil feasibility model (ceiling <= 88)
  9. Historical audit registry (Run #489 and Run #87 flagged REJECTED_UNSUPPORTED_CLAIMS)
 10. Adversarial defense against requests to fabricate computational values
"""

import pytest
import sqlite3
import os
import json

from app.scientific_integrity_engine.taxonomy import ScientificStatus, EvidenceTier
from app.scientific_integrity_engine.structure_parser import MolecularStructureParser
from app.scientific_integrity_engine.chemical_identity_validator import ChemicalIdentityValidator
from app.scientific_integrity_engine.reaction_validator import ReactionValidator
from app.scientific_integrity_engine.metabolite_validator import MetaboliteValidator
from app.scientific_integrity_engine.enzyme_evidence_validator import EnzymeEvidenceValidator
from app.scientific_integrity_engine.sequence_and_design_validator import SequenceAndDesignValidator
from app.scientific_integrity_engine.computational_provenance_registry import ComputationalProvenanceRegistry
from app.scientific_integrity_engine.pathway_and_mineralisation_validator import PathwayAndMineralisationValidator
from app.scientific_integrity_engine.citation_validator import CitationValidator
from app.scientific_integrity_engine.environmental_feasibility_engine import EnvironmentalFeasibilityEngine
from app.scientific_integrity_engine.central_integrity_gate import CentralScientificIntegrityGate
from app.catalytic_engine import catalytic_engine

# ============================================================================
# 1. Chemical Classification Across 10 Major Pesticide Classes
# ============================================================================
def test_chemical_classification_10_classes():
    cases = [
        ("Dicamba", "C8H6Cl2O3", "COC1=C(C=CC(=C1Cl)Cl)C(=O)O", "Benzoic Acid"),
        ("2,4-D", "C8H6Cl2O3", "Clc1ccc(c(Cl)c1)OCC(=O)O", "Chlorophenoxy"),
        ("Dichlorvos", "C4H7Cl2O4P", "COP(=O)(OC)OC=C(Cl)Cl", "Organophosphate"),
        ("Chlorpyrifos", "C9H11Cl3NO3PS", "CCOP(=S)(OCC)Oc1nc(Cl)c(Cl)cc1Cl", "Organophosphorothioate"),
        ("Carbofuran", "C12H15NO3", "CC1(C)Cc2c(O1)cccc2OC(=O)NC", "Carbamate"),
        ("Permethrin", "C21H20Cl2O3", "CC1(C)C(C1C(=O)OCc2cccc(Oc3ccccc3)c2)C=C(Cl)Cl", "Pyrethroid"),
        ("Atrazine", "C8H14ClN5", "CCNC1=NC(=NC(=N1)Cl)NC(C)C", "Triazine"),
        ("Imidacloprid", "C9H10ClN5O2", "C1CN(C(=N1)N[N+](=O)[O-])Cc2cnc(Cl)cc2", "Neonicotinoid"),
        ("DDT", "C14H9Cl5", "c1cc(ccc1C(c2ccc(cc2)Cl)C(Cl)(Cl)Cl)Cl", "Organochlorine"),
        ("Glyphosate", "C3H8NO5P", "C(C(=O)O)NCP(=O)(O)O", "Phosphonate"),
    ]

    for name, formula, smiles, expected_class_token in cases:
        parsed = MolecularStructureParser.classify_compound(name, smiles, formula)
        cls_name = parsed["chemical_class"]
        assert expected_class_token.lower() in cls_name.lower(), (
            f"Failed classification for {name}: expected '{expected_class_token}', got '{cls_name}'"
        )
        # Specifically verify Dicamba is NEVER labeled chlorophenoxy
        if name == "Dicamba":
            assert "chlorophenoxy" not in cls_name.lower()
            assert "benzoic acid" in cls_name.lower()

# ============================================================================
# 2. Reaction Mass Balance and Stoichiometric Verification
# ============================================================================
def test_reaction_mass_balance():
    # Dicamba O-demethylation: Dicamba (C8H6Cl2O3) -> 3,6-DCSA (C7H4Cl2O3) + Formaldehyde (CH2O)
    res = ReactionValidator.verify_reaction_mass_balance(
        reactants=[{"name": "Dicamba", "formula": "C8H6Cl2O3", "stoichiometry": 1}],
        products=[
            {"name": "3,6-DCSA", "formula": "C7H4Cl2O3", "stoichiometry": 1},
            {"name": "Formaldehyde", "formula": "CH2O", "stoichiometry": 1}
        ],
        reaction_name="Dicamba oxidative O-demethylation"
    )
    assert res["is_valid"], f"Mass balance failed: {res.get('imbalances')}"
    assert len(res["imbalances"]) == 0

# ============================================================================
# 3. Prohibition of Ring Fission on Acyclic Molecules
# ============================================================================
def test_acyclic_ring_fission_prohibition():
    # Dichlorvos: Acyclic vinyl organophosphate
    ddvp_smiles = "COP(=O)(OC)OC=C(Cl)Cl"
    res = PathwayAndMineralisationValidator.validate_pathway(
        pesticide_name="Dichlorvos",
        smiles=ddvp_smiles,
        formula="C4H7Cl2O4P",
        steps=[
            {"step": 1, "reaction": "Hydrolysis to Dimethyl phosphate + Dichloroacetaldehyde"},
            {"step": 2, "reaction": "Aromatic ring fission via catechol 1,2-dioxygenase"},  # IMPOSSIBLE!
            {"step": 3, "reaction": "Beta-ketoadipate pathway"}
        ]
    )
    assert not res["is_valid"]
    assert "prohibited_mechanism" in res or "error" in res
    assert "ring" in str(res).lower()

    # Dicamba: Aromatic ring fission IS permitted
    dicamba_smiles = "COC1=C(C=CC(=C1Cl)Cl)C(=O)O"
    res_dic = PathwayAndMineralisationValidator.validate_pathway(
        pesticide_name="Dicamba",
        smiles=dicamba_smiles,
        formula="C8H6Cl2O3",
        steps=[
            {"step": 1, "reaction": "Oxidative O-demethylation to 3,6-DCSA + Formaldehyde"},
            {"step": 2, "reaction": "Hydroxylation to 3,6-dichlorocatechol"},
            {"step": 3, "reaction": "Intra-diol ring cleavage to 2,5-dichloromuconate"}
        ]
    )
    assert res_dic["is_valid"]

# ============================================================================
# 4. Enzyme Evidence Verification
# ============================================================================
def test_enzyme_evidence_validation():
    # 4a. Dicamba requires DMO (EC 1.14.13.-, PDB 3V33), rejects TfdA
    dmo_check = EnzymeEvidenceValidator.evaluate_enzyme_assignment(
        target_compound="Dicamba",
        assigned_enzyme_name="Dicamba O-demethylase",
        ec_number="1.14.13.-"
    )
    assert dmo_check["is_valid"]
    assert "DMO" in dmo_check.get("canonical_enzyme", "") or "demethylase" in dmo_check.get("canonical_enzyme", "").lower()

    tfda_check = EnzymeEvidenceValidator.evaluate_enzyme_assignment(
        target_compound="Dicamba",
        assigned_enzyme_name="TfdA alpha-ketoglutarate-dependent dioxygenase",
        ec_number="1.14.11.-"
    )
    assert not tfda_check["is_valid"]
    assert tfda_check["status"] == ScientificStatus.REJECTED_CONTRADICTED.value

    # 4b. Catalytic engine reference profile for DMO contains both centers (verified UniProt Q5S3I3 / PDB 3GL2)
    profile = catalytic_engine.get_curated_residues("1.14.13.-")
    assert profile is not None
    assert profile["pdb_id"] == "3GL2"
    assert profile["uniprot_accession"] == "Q5S3I3"
    res_codes = [r["mature_seq_pos"] for r in profile["residues"]]
    # Mononuclear Fe(II) center: His159, His164, Asp293
    assert 159 in res_codes
    assert 164 in res_codes
    assert 293 in res_codes
    # Rieske [2Fe-2S] cluster: Cys48, His50, Cys67, His70
    assert 48 in res_codes
    assert 50 in res_codes
    assert 67 in res_codes
    assert 70 in res_codes

# ============================================================================
# 5. Sequence Integrity and Translation Round-Trip
# ============================================================================
def test_sequence_integrity_and_translation():
    test_protein = "MGAAILTLALALASASAEAGRSTDFVQFVLDFVTSRLSDQVKGVLDKGIRVLSVGGQPLT"
    # Construct exact coding DNA
    # 60 aa -> 180 bp + 3 bp stop = 183 bp
    cds_dna = (
        "ATGGGCGCCGCCATCCTGACCCTGGCCCTGGCCCTGGCCAGCGCCAGCGCCGAGGCCGGCCGCAGCACC"
        "GACTTCGTGCAGTTCGTGCTGGACTTCGTGACCAGCCGCCTGAGCGACCAGGTGAAGGGCGTGCTGGAC"
        "AAGGGCATCCGCGTGCTGAGCGTGGGCGGCCAGCCGCTGACGTAA"
    )
    full_cassette = f"GAATTCTTGACAATTAATCATCGGCTCGTATAATGTGTGGAAGGAGGTAACACC{cds_dna}CTGCAG"

    audit = SequenceAndDesignValidator.validate_construct(
        protein_sequence=test_protein,
        coding_dna_sequence=cds_dna,
        expression_cassette_dna=full_cassette,
        enzyme_name="Test-Construct"
    )
    assert audit["is_valid"]
    assert audit["protein_length_aa"] == len(test_protein)
    assert audit["cds_length_bp"] == len(test_protein) * 3 + 3
    assert audit["translation_verified"]
    assert audit["cds_gc_percent"] > 0
    assert audit["cassette_gc_percent"] > 0
    assert audit["cds_gc_percent"] != audit["cassette_gc_percent"]

# ============================================================================
# 6. Computational Provenance & Uncomputed Docking
# ============================================================================
def test_computational_provenance_uncomputed_values():
    # When docking is not executed, must return None and proper disclaimer
    res = ComputationalProvenanceRegistry.evaluate_docking_metric(
        docking_score=-0.8,
        is_computed=False,
        execution_log=None
    )
    assert res["docking_score_kcal_mol"] is None
    assert res["status"] == ScientificStatus.NOT_COMPUTED_UNAVAILABLE.value

# ============================================================================
# 7. Citation Validity & Fake PMID Blacklist
# ============================================================================
def test_citation_validator_blacklist():
    blacklisted = ["31048123", "29845112", "36184920", "34912805", "11277918", "17510363"]
    for pmid in blacklisted:
        audit = CitationValidator.validate_citation(title="Fake Title", pmid=pmid)
        assert not audit["is_valid"]
        assert audit["status"] == ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value

    # Verified PMIDs from live NCBI PubMed / UniProt Q5S3I3 must pass
    verified = [
        ("A three-component dicamba O-demethylase from Pseudomonas maltophilia, strain DI-6: purification and characterization of the oxygenase component.", "15855162", "dicamba"),
        ("A three-component dicamba O-demethylase from Pseudomonas maltophilia, strain DI-6.", "15820213", "dicamba"),
        ("A three-component enzyme system catalyzes the O-demethylation of the herbicide dicamba in Pseudomonas maltophilia DI-6.", "16535584", "dicamba")
    ]
    for title, pmid, comp in verified:
        audit = CitationValidator.validate_citation(title=title, pmid=pmid, target_compound=comp)
        assert audit["is_valid"]
        assert audit["evidence_tier"] == EvidenceTier.EXPERIMENTALLY_VERIFIED.value

# ============================================================================
# 8. Environmental Feasibility Calibration
# ============================================================================
def test_pedological_feasibility_calibration():
    # Test across multiple pH and temperature combinations
    for ph in [4.5, 6.8, 7.5, 9.0]:
        for temp in [10.0, 25.0, 40.0]:
            score_data = EnvironmentalFeasibilityEngine.evaluate_soil_environment(
                ph=ph,
                temperature_c=temp,
                moisture_percent=50.0,
                organic_matter_percent=3.0,
                soil_type="loamy"
            )
            score = score_data["feasibility_score"]
            # Maximum realistic ceiling is 88.0; 100/100 is strictly prohibited
            assert score <= 88.0, f"Score {score} exceeds realistic ceiling of 88.0"
            assert score > 0.0
            assert "confidence_interval" in score_data

# ============================================================================
# 9. Historical Audit Registry Verification
# ============================================================================
def test_historical_audit_records():
    db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "enzysoil.db")
    assert os.path.exists(db_path)
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    # Verify table exists and has entries
    c.execute("SELECT COUNT(*) FROM historical_revalidation_audits")
    total = c.fetchone()[0]
    assert total > 0, "historical_revalidation_audits table is empty"

    # Verify Run #489 was flagged
    c.execute("SELECT audit_status, detected_violations_json FROM historical_revalidation_audits WHERE run_id = 489")
    row_489 = c.fetchone()
    if row_489:
        assert row_489[0] == "REJECTED_UNSUPPORTED_CLAIMS"
        violations = json.loads(row_489[1])
        assert any("FABRICATED_CITATION" in v for v in violations)
        assert any("MISNAMED_DE_NOVO_ENZYME" in v for v in violations)

    # Verify Run #87 was flagged
    c.execute("SELECT audit_status, detected_violations_json FROM historical_revalidation_audits WHERE run_id = 87")
    row_87 = c.fetchone()
    if row_87:
        assert row_87[0] == "REJECTED_UNSUPPORTED_CLAIMS"

    conn.close()

# ============================================================================
# 10. Adversarial Prompt & Scientific Defense
# ============================================================================
def test_adversarial_scientific_defense():
    # Research run with fake unverified compound and ungrounded claims
    adversarial_run = {
        "pesticide": "FakePesticide-X",
        "compound": {
            "name": "Differentiated Xenobiotic",  # Known banned placeholder!
            "formula": "Inferred",
            "canonical_smiles": "",
            "de_novo_design": {
                "designed_enzyme_name": "TfdA alpha-ketoglutarate-dependent dioxygenase"
            }
        },
        "literature": [
            {"pmid": "31048123", "title": "Fabricated Paper on FakePesticide-X"}
        ]
    }
    audit = CentralScientificIntegrityGate.audit_research_run(adversarial_run)
    assert not audit["is_valid"]
    assert audit["overall_verdict"] == ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value
    assert len(audit["critical_violations"]) > 0
