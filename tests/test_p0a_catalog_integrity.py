"""
P0-A Regression Tests — Pesticide Catalogue Data Integrity & Downstream Protection

Verifies:
1. Unverified expanded records cannot be labelled VERIFIED / VERIFIED_PPDB or pass identity gates.
2. Quarantined generic primary_enzymes templates cannot create verified enzyme-substrate claims.
3. Missing SMILES and molecular formulas are handled safely without hallucination.
4. Existing 167 verified curated pesticide records retain their full identities.
5. Duplicate emamectin-benzoate consolidation preserves both verified structure and PPDB provenance.
6. Raw imported provenance is preserved on both pesticide_catalog.py and expanded_library.py.
7. Existing Mancozeb and Dicamba scientific strategy & discovery behavior remains intact.
"""

from __future__ import annotations

from unittest.mock import patch

from app.pesticide_catalog import (
    CATALOG,
    CATALOG_VERIFICATION_STATES,
    get_catalog_entry,
    is_catalog_enzyme_verified,
    is_catalog_identity_verified,
    normalize_catalog_key,
)
from app.expanded_library import get_all_submitted_pesticides
from app.universal import chemical_identity_resolver as cir
from app.universal.decision_engine import DecisionOption, DesignStatus, evaluate_scientific_strategy
from app.universal.enzyme_discovery_service import discover_enzymes
from app.universal.pesticide_classifier import classify_compound
from app.universal.reaction_engine import predict_reactions
from app.universal.chemical_identity_resolver import ChemicalIdentity
from app.sve.gates.chemical_identity_gate import chemical_identity_gate
from app.sve.gates.enzyme_evidence_gate import enzyme_evidence_gate
from app.scientific_integrity_engine.chemical_identity_validator import ChemicalIdentityValidator
from app.scientific_integrity_engine.taxonomy import EvidenceTier, ScientificStatus
from app.result_verifier import ResultVerificationLaboratory
from app.scientific_specialists.specialists import (
    MicrobialBiodegradationSpecialist,
    ScientificLiteratureResearcher,
)
from app.scientific_specialists.schemas import ChemicalIdentityRecord, PesticideClassificationRecord
from app.discovery.conservative_pathway import _resolve_chemical_sync


def test_verification_states_and_no_legacy_verified_ppdb_labels() -> None:
    """No catalog entry may carry legacy auto-promoted VERIFIED_PPDB / VERIFIED_PPDB_MATCH."""
    assert len(CATALOG) == 888
    states = {}
    for _, entry in CATALOG.items():
        vs = entry.get("verification_status")
        assert vs in CATALOG_VERIFICATION_STATES, f"Unexpected verification_status: {vs}"
        states[vs] = states.get(vs, 0) + 1
        assert vs not in ("VERIFIED_PPDB", "VERIFIED_PPDB_MATCH")

    assert states["VERIFIED"] == 167
    assert states["PARTIALLY_VERIFIED"] == 11
    assert states["UNVERIFIED_CATALOG_STUB"] == 710
    assert states.get("INVALID", 0) == 0


def test_generic_enzyme_templates_quarantined_and_provenance_preserved() -> None:
    """All 721 expanded records clear active enzyme discovery lists while keeping legacy provenance."""
    # Example strobilurin-like acrylate formerly misclassified with LinA/LinB (PPDB-2659)
    strobilurin_stub = CATALOG[
        "(e)-2-(2-(2-(2,3-dichlorophenylamino)-6-trifluoromethylpyrimidin-4-yloxymethyl)phenyl)-3-methoxyacrylate"
    ]
    assert strobilurin_stub["verification_status"] == "UNVERIFIED_CATALOG_STUB"
    assert strobilurin_stub["primary_enzymes"] == []
    assert strobilurin_stub["secondary_enzymes"] == []
    assert strobilurin_stub["known_organisms"] == []
    assert strobilurin_stub["enzyme_verification_status"] == "QUARANTINED_GENERIC_TEMPLATE"
    assert "Haloalkane dehalogenase (LinA / LinB, EC 3.8.1.5)" in strobilurin_stub["legacy_primary_enzymes"]
    assert strobilurin_stub["legacy_verification_status"] == "VERIFIED_PPDB"
    assert strobilurin_stub["source_provenance"]["ppdb_id"] == "PPDB-2659"
    assert is_catalog_identity_verified(strobilurin_stub) is False
    assert is_catalog_enzyme_verified(strobilurin_stub) is False

    # Zeta-cypermethrin (formerly VERIFIED_PPDB_MATCH with empty SMILES)
    z_cyp = CATALOG["zeta-cypermethrin"]
    assert z_cyp["verification_status"] == "UNVERIFIED_CATALOG_STUB"
    assert z_cyp["legacy_verification_status"] == "VERIFIED_PPDB_MATCH"
    assert z_cyp["primary_enzymes"] == []
    assert "Pyrethroid hydrolase (PytH / EstP)" in z_cyp["legacy_primary_enzymes"]

    # Submitted library stays complete (784 entries): verified subset keeps identity, empty stubs quarantined
    submitted = get_all_submitted_pesticides()
    assert len(submitted) == 784
    assert all(r["verification_status"] in CATALOG_VERIFICATION_STATES for r in submitted)
    unverified_submitted = [r for r in submitted if not (r.get("canonical_smiles") or "").strip()]
    assert len(unverified_submitted) == 722
    assert all(r["verification_status"] in ("UNVERIFIED_CATALOG_STUB", "PARTIALLY_VERIFIED") for r in unverified_submitted)
    assert all(r["primary_enzymes"] == [] for r in unverified_submitted)
    assert all("legacy_primary_enzymes" in r and "source_provenance" in r for r in submitted)


def test_unverified_records_blocked_by_all_validation_and_discovery_gates() -> None:
    """Unverified stubs and PARTIALLY_VERIFIED entries must never pass identity or enzyme gates."""
    stub_name = "Zeta-cypermethrin"
    partial_name = "Paraffin oil (CAS no. 64741-88-4)"

    # 1. Chemical identity resolver offline
    with patch.object(cir, "_pubchem_fetch", return_value=None):
        ident_stub = cir.resolve_identity(stub_name)
        ident_partial = cir.resolve_identity(partial_name)

    assert ident_stub.resolution_method == "UNVERIFIED_CATALOG_STUB"
    assert ident_stub.smiles is None
    assert ident_stub.formula is None
    assert ident_stub.pubchem_cid is None

    assert ident_partial.resolution_method == "PARTIALLY_VERIFIED"
    assert ident_partial.cas_number == "64741-88-4"
    assert ident_partial.smiles is None
    assert ident_partial.formula is None

    # 2. Decision Engine must halt at Option H (Insufficient Evidence)
    dec = evaluate_scientific_strategy(
        compound_name=stub_name,
        identity=ident_stub,
        classifications=[],
        natural_candidates=[],
        literature_records=[],
        reactions=[],
    )
    assert dec.selected_option == DecisionOption.OPTION_H_INSUFFICIENT_EVIDENCE
    assert dec.design_status == DesignStatus.INSUFFICIENT_EVIDENCE
    assert dec.design_justified is False

    # 3. ES-SVE Gate 1 & Gate 4 must NOT mark unverified stubs as PASS / experimentally verified
    g1_stub = chemical_identity_gate.evaluate(stub_name)
    g1_partial = chemical_identity_gate.evaluate(partial_name)
    assert g1_stub["status"] == "FAIL" and g1_stub["verified"] is False
    assert g1_partial["status"] == "FAIL" and g1_partial["verified"] is False

    g4 = enzyme_evidence_gate.evaluate_enzyme_evidence(
        enzyme_name="Pyrethroid hydrolase (PytH / EstP)",
        ec_number="3.1.1.-",
        target_pesticide=stub_name,
    )
    assert g4["is_known_pair"] is False
    assert g4["evidence_tier"] != "EXPERIMENTALLY_VERIFIED"

    # 4. Scientific Integrity Engine validator must reject empty-structure stub
    sie_res = ChemicalIdentityValidator.validate_compound(stub_name)
    assert sie_res["is_valid"] is False
    assert sie_res["status"] == ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value
    assert sie_res["evidence_tier"] == EvidenceTier.UNKNOWN.value

    # 5. ResultVerificationLaboratory must return INCONCLUSIVE rather than PASS
    rvl = ResultVerificationLaboratory()._check_pesticide(stub_name)
    assert rvl["status"] == "INCONCLUSIVE"

    # 6. Specialists & Conservative pathway must not assert verified literature/identity
    chem_rec = ChemicalIdentityRecord(
        compound_name=stub_name,
        canonical_smiles="",
        molecular_formula="",
        evidence_tier=EvidenceTier.UNKNOWN,
    )
    from app.universal.reaction_engine import ReactionPrediction

    cls_rec = PesticideClassificationRecord(
        compound_name=stub_name,
        primary_class="Synthetic pyrethroid",
        subclass="Pyrethroid",
        evidence_tier=EvidenceTier.HYPOTHETICAL,
    )
    lit = ScientificLiteratureResearcher.research(chem_rec, cls_rec)
    assert lit.total_papers_found == 0
    assert lit.extracted_enzymatic_leads == []

    mic = MicrobialBiodegradationSpecialist.discover(chem_rec, cls_rec, lit)
    assert mic.evidence_tier == EvidenceTier.HYPOTHETICAL

    cpw_chem = _resolve_chemical_sync(stub_name)
    assert cpw_chem.is_verified is False

    # 7. Enzyme discovery service must NOT surface quarantined catalog templates
    dummy_rxn = ReactionPrediction(
        reaction_id="TEST_HYP_01",
        substrate_smiles=None,
        product_smiles=None,
        reaction_type="hydrolysis",
        transformation_family="ester_hydrolysis",
        enzyme_family="Carboxylesterase",
        ec_number="3.1.1.-",
        cofactors=[],
        bond_broken="Ester C-O",
        bond_formed="Carboxylic acid + Alcohol",
        atom_mapping_description=None,
        chemical_balance_check=False,
        evidence_sources=["Test hypothesis"],
        confidence=0.3,
        uncertainty="Unverified stub test",
    )
    with patch("app.universal.enzyme_discovery_service._search_kegg", return_value=""), \
         patch("app.universal.enzyme_discovery_service._search_uniprot", return_value=[]), \
         patch("app.universal.enzyme_discovery_service._search_ncbi", return_value=[]):
        cands = discover_enzymes([dummy_rxn], ident_stub, compound_name=stub_name)
    assert all("local pesticide_catalog.py" not in " ".join(c.provenance_sources).lower() for c in cands)

    # Also test strobilurin-like stub formerly mislabeled EC 3.8.1.5 (LinB) cannot become EXPERIMENTALLY_VERIFIED
    strob_name = "(E)-2-(2-(2-(2,3-dichlorophenylamino)-6-trifluoromethylpyrimidin-4-yloxymethyl)phenyl)-3-methoxyacrylate"
    strob_rxn = ReactionPrediction(
        reaction_id="TEST_HYP_02",
        substrate_smiles=None,
        product_smiles=None,
        reaction_type="dehalogenation",
        transformation_family="dehalogenation",
        enzyme_family="Haloalkane dehalogenase",
        ec_number="3.8.1.5",
        cofactors=[],
        bond_broken="C-Cl",
        bond_formed="C-OH",
        atom_mapping_description=None,
        chemical_balance_check=False,
        evidence_sources=["Test hypothesis"],
        confidence=0.3,
        uncertainty="Unverified stub test",
    )
    with patch.object(cir, "_pubchem_fetch", return_value=None):
        strob_ident = cir.resolve_identity(strob_name)
    with patch("app.universal.enzyme_discovery_service._search_kegg", return_value=""), \
         patch("app.universal.enzyme_discovery_service._search_uniprot", return_value=[]), \
         patch("app.universal.enzyme_discovery_service._search_ncbi", return_value=[]):
        strob_cands = discover_enzymes([strob_rxn], strob_ident, compound_name=strob_name)
    assert all("local pesticide_catalog.py" not in " ".join(c.provenance_sources).lower() for c in strob_cands)
    assert all(c.evidence_category.value != "EXPERIMENTALLY_VERIFIED" for c in strob_cands)


def test_verified_curated_records_retain_identities_and_gate_pass() -> None:
    """All 167 verified entries preserve chemical structures, CAS, CID, and Gate 1 validation."""
    verified_entries = [v for v in CATALOG.values() if v.get("verification_status") == "VERIFIED"]
    assert len(verified_entries) == 167
    for entry in verified_entries:
        assert entry.get("canonical_smiles")
        assert entry.get("formula")
        assert entry.get("molecular_weight")
        assert entry.get("cas")
        assert int(entry.get("cid") or 0) > 0
        assert is_catalog_identity_verified(entry) is True

    g1_atr = chemical_identity_gate.evaluate("Atrazine")
    assert g1_atr["status"] == "PASS" and g1_atr["verified"] is True

    sie_atr = ChemicalIdentityValidator.validate_compound("Atrazine")
    assert sie_atr["is_valid"] is True and sie_atr["formula"] == "C8H14ClN5"


def test_emamectin_benzoate_consolidation_preserves_structure_and_ppdb_provenance() -> None:
    """Emamectin benzoate duplicate shadow is eliminated without losing valid data or PPDB provenance."""
    norm_keys = [k for k in CATALOG if normalize_catalog_key(k) == "emamectin benzoate"]
    assert norm_keys == ["emamectin-benzoate"]
    assert "emamectin benzoate" not in CATALOG

    entry = get_catalog_entry("Emamectin benzoate")
    assert entry is not None
    assert entry["verification_status"] == "VERIFIED"
    assert entry["cas"] == "155569-91-8"
    assert entry["cid"] == 9832402
    assert entry["formula"] == "C49H75NO13"
    assert entry["canonical_smiles"].startswith("CCC(C)C1CC2CC")
    assert entry["ppdb_id"] == "PPDB-1326"
    assert len(entry["merged_duplicate_records"]) == 1
    assert entry["merged_duplicate_records"][0]["catalog_key"] == "emamectin benzoate"

    with patch.object(cir, "_pubchem_fetch", return_value=None):
        ident = cir.resolve_identity("Emamectin benzoate")
    assert ident.resolution_method == "CATALOG_FALLBACK"
    assert ident.pubchem_cid == 9832402
    assert ident.formula == "C49H75NO13"
    assert ident.smiles is not None and len(ident.smiles) > 20


def test_mancozeb_and_dicamba_regressions_preserved() -> None:
    """Dicamba (Option A) and Mancozeb (Option E abiotic) remain scientifically sound."""
    with patch.object(cir, "_pubchem_fetch", return_value=None):
        dic_ident = cir.resolve_identity("Dicamba")
        man_ident = cir.resolve_identity("Mancozeb")

    assert dic_ident.formula == "C8H6Cl2O3"
    assert man_ident.formula == "C8H12MnN4S8Zn"
    assert man_ident.pubchem_cid == 135408438

    dic_cls = classify_compound(dic_ident.smiles or "", dic_ident.compound_name, dic_ident.formula or "")
    man_cls = classify_compound(man_ident.smiles or "", man_ident.compound_name, man_ident.formula or "")
    dic_rxns = predict_reactions(dic_ident, dic_cls)
    man_rxns = predict_reactions(man_ident, man_cls)

    with patch("app.universal.enzyme_discovery_service._search_kegg", return_value=""), \
         patch("app.universal.enzyme_discovery_service._search_uniprot", return_value=[]), \
         patch("app.universal.enzyme_discovery_service._search_ncbi", return_value=[]):
        dic_cands = discover_enzymes(dic_rxns, dic_ident, compound_name="Dicamba")
        man_cands = discover_enzymes(man_rxns, man_ident, compound_name="Mancozeb")

    dic_dec = evaluate_scientific_strategy("Dicamba", dic_ident, dic_cls, dic_cands, [], dic_rxns)
    man_dec = evaluate_scientific_strategy("Mancozeb", man_ident, man_cls, man_cands, [], man_rxns)

    assert dic_dec.selected_option == DecisionOption.OPTION_A_EXPERIMENTALLY_VALIDATED
    assert dic_dec.design_status == DesignStatus.EXISTING_ENZYME_PREFERABLE
    assert man_dec.selected_option == DecisionOption.OPTION_E_ABIOTIC_TRANSFORMATION
    assert man_dec.design_justified is False
