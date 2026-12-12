"""
Focused unit & regression tests for app/universal/pathway_engine.py (Phase 4B).

Tests strictly verify:
  1. Internal REACTION_RULES entries alone NEVER qualify as LITERATURE_SUPPORTED
     and retain COMPUTATIONALLY_PREDICTED / HYPOTHETICAL status with honest
     `is_hypothetical=True` and empty fabricated citations.
  2. Traceable published references (PMID / DOI / experimental PDB) properly
     support EXPERIMENTALLY_VERIFIED / LITERATURE_SUPPORTED steps without cross-
     transferring related-analog evidence (`is_exact_substrate_match=False`).
  3. Independent reaction predictions are kept separate (never chained onto
     'Unknown Product' or promoted into synthetic 'assimilation' steps), while
     genuinely connected intermediate SMILES link sequentially.
  4. Mancozeb abiotic dissociation stays distinct from secondary ETU oxidation
     without confirming an unverified ETU enzymatic pathway.
  5. General applicability across Dicamba, Chlorpyrifos, Atrazine, Aminopyralid.
"""
from __future__ import annotations

from typing import Dict

import pytest

from app.universal import pathway_engine as pe
from app.universal.chemical_identity_resolver import ChemicalIdentity
from app.universal.enzyme_discovery_service import EnzymeCandidate, EvidenceCategory
from app.universal.pesticide_classifier import classify_compound
from app.universal.pathway_engine import MetabolicPathway, PathwayStep, reconstruct_pathway
from app.universal.reaction_engine import ReactionPrediction, predict_reactions


@pytest.fixture(autouse=True)
def _disable_network_pings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pe, "_try_eawag_bbd", lambda *a, **kw: False)
    monkeypatch.setattr(pe, "_fetch_kegg_compound", lambda *a, **kw: None)


def _dummy_rxn(
    rid: str,
    *,
    reaction_type: str = "Hydrolysis",
    transformation_family: str = "Test cleavage",
    ec_number: str = "3.1.1.-",
    evidence_sources: list | None = None,
    substrate_smiles: str | None = None,
    product_smiles: str | None = None,
    product_name: str | None = None,
    substrate_name: str | None = None,
    cofactors: list | None = None,
    bond_formed: str = "Alcohol + acid",
    confidence: float = 0.85,
) -> Dict[str, object]:
    d: Dict[str, object] = {
        "reaction_id": rid,
        "substrate_smiles": substrate_smiles,
        "product_smiles": product_smiles,
        "reaction_type": reaction_type,
        "transformation_family": transformation_family,
        "enzyme_family": "Test enzyme",
        "ec_number": ec_number,
        "cofactors": cofactors if cofactors is not None else ["H2O"],
        "bond_broken": "Test bond",
        "bond_formed": bond_formed,
        "evidence_sources": evidence_sources if evidence_sources is not None else [
            "REACTION_RULES registry (EnzySoil v3)",
            "Keyword/FG inference",
        ],
        "confidence": confidence,
        "uncertainty": "Experimental validation required.",
    }
    if product_name is not None:
        d["product_name"] = product_name
    if substrate_name is not None:
        d["substrate_name"] = substrate_name
    return d


# ---------------------------------------------------------------------------
# 1. Evidence classification tests (no REACTION_RULES promotion)
# ---------------------------------------------------------------------------

def test_internal_reaction_rules_never_become_literature_supported() -> None:
    ident = ChemicalIdentity(compound_name="UnstudiedPesticide", smiles="CC(=O)NC1=CC=CC=C1")
    rxns = [
        _dummy_rxn("R_KW", evidence_sources=["REACTION_RULES registry (EnzySoil v3)", "Keyword/FG inference"]),
        _dummy_rxn("R_SMARTS", evidence_sources=["REACTION_RULES registry (EnzySoil v3)", "SMARTS substructure match"]),
    ]

    pathway = reconstruct_pathway(ident, rxns, [])
    assert len(pathway.steps) == 2

    kw_step, smarts_step = pathway.steps
    assert kw_step.evidence_classification == "HYPOTHETICAL"
    assert kw_step.evidence_status == "HYPOTHETICAL"
    assert kw_step.is_hypothetical is True
    assert kw_step.literature_evidence == []
    assert "REACTION_RULES registry (EnzySoil v3)" in kw_step.rule_provenance

    assert smarts_step.evidence_classification == "COMPUTATIONALLY_PREDICTED"
    assert smarts_step.is_hypothetical is True
    assert smarts_step.literature_evidence == []
    assert pathway.pathway_completeness == "HYPOTHETICAL"
    assert pathway.mineralisation_claimed is False


def test_traceable_pmid_supports_step_while_unmatched_analog_does_not() -> None:
    ident = ChemicalIdentity(compound_name="Dicamba", formula="C8H6Cl2O3", smiles="COC1=C(C=CC(=C1Cl)Cl)C(=O)O")
    rxns = [
        _dummy_rxn("R_DMO", reaction_type="Oxidation", ec_number="1.14.13.-", confidence=0.92),
        _dummy_rxn("R_ANALOG", reaction_type="Oxidation", ec_number="1.14.11.-", confidence=0.88),
    ]
    enzymes = [
        EnzymeCandidate(
            protein_accession="Q5S3I3",
            gene_accession="3GL2",
            organism="Stenotrophomonas maltophilia DI-6",
            strain="DI-6",
            protein_sequence=None,
            enzyme_family="Dicamba O-Demethylase (DMO)",
            ec_number="1.14.13.-",
            domain_architecture="Rieske oxygenase",
            published_evidence=[{"pmid": "15855162", "pdb": "3GL2", "experimental": True}],
            evidence_category=EvidenceCategory.EXPERIMENTALLY_VERIFIED,
            confidence_score=0.96,
            is_exact_substrate_match=True,
        ),
        EnzymeCandidate(
            protein_accession="P10088",
            gene_accession=None,
            organism="Cupriavidus pinatubonensis",
            strain="JMP134",
            protein_sequence=None,
            enzyme_family="2,4-D dioxygenase (TfdA)",
            ec_number="1.14.11.-",
            domain_architecture="Fe(II)/aKG dioxygenase",
            published_evidence=[{"pmid": "3036764", "experimental": True}],
            evidence_category=EvidenceCategory.EXPERIMENTALLY_RELATED,
            confidence_score=0.68,
            is_exact_substrate_match=False,
        ),
    ]

    pathway = reconstruct_pathway(ident, rxns, enzymes)
    assert pathway.steps[0].evidence_classification == "EXPERIMENTALLY_VERIFIED"
    assert pathway.steps[0].is_hypothetical is False
    assert any(ev.get("pmid") == "15855162" for ev in pathway.steps[0].literature_evidence)

    # Second rule paired with analog-only TfdA (is_exact_substrate_match=False) MUST remain unverified/computational
    assert pathway.steps[1].evidence_classification == "COMPUTATIONALLY_PREDICTED"
    assert pathway.steps[1].is_hypothetical is True
    assert pathway.pathway_completeness == "PARTIAL_EVIDENCE"


def test_mineralisation_not_claimed_without_sequential_traceable_evidence() -> None:
    ident = ChemicalIdentity(compound_name="FakeMinTest", smiles="CCO")
    rxns = [
        _dummy_rxn(
            "R_CO2",
            product_name="CO2",
            product_smiles="O=C=O",
            evidence_sources=["REACTION_RULES registry (EnzySoil v3)"],
        )
    ]
    pathway = reconstruct_pathway(ident, rxns, [])
    assert pathway.mineralisation_claimed is False
    assert pathway.mineralisation_evidence == []


# ---------------------------------------------------------------------------
# 2. Pathway reconstruction tests (no synthetic chaining / assimilation)
# ---------------------------------------------------------------------------

def test_independent_reactions_not_chained_onto_unknown_product_or_assimilation() -> None:
    ident = ChemicalIdentity(
        compound_name="Aminopyralid",
        formula="C6H4Cl2N2O2",
        smiles="NC1=C(Cl)C=NC(C(=O)O)=C1Cl",
        functional_groups=["Pyridine ring", "Carboxylic acid", "Halogen (C-Cl)"],
    )
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    assert len(rxns) >= 2

    pathway = reconstruct_pathway(ident, rxns, [])
    assert len(pathway.steps) >= 2

    for s in pathway.steps:
        assert s.substrate_name == "Aminopyralid"
        assert "unknown product" not in s.substrate_name.lower()
        assert "unknown product" not in s.product_name.lower()
        assert s.step_type != "assimilation"
        assert s.step_relationship == "independent_candidate"
        assert s.is_hypothetical is True

    assert pathway.steps[1].chemical_compatibility_with_previous_step is False
    assert any("kept separate" in lim.lower() for lim in pathway.limitations)


def test_genuine_sequential_intermediate_links_when_smiles_match() -> None:
    ident = ChemicalIdentity(compound_name="Atrazine", smiles="CCNC1=NC(=NC(=N1)Cl)NC(C)C")
    rxns = [
        _dummy_rxn(
            "S1",
            reaction_type="Hydrolysis",
            ec_number="3.8.1.8",
            substrate_smiles="CCNC1=NC(=NC(=N1)Cl)NC(C)C",
            product_smiles="CCNC1=NC(=NC(=N1)O)NC(C)C",
            product_name="Hydroxyatrazine",
            confidence=0.95,
        ),
        _dummy_rxn(
            "S2",
            reaction_type="Hydrolysis",
            ec_number="3.5.99.3",
            substrate_smiles="CCNC1=NC(=NC(=N1)O)NC(C)C",
            product_smiles="NC1=NC(=NC(=N1)O)NC(C)C",
            product_name="N-isopropylammelide",
            confidence=0.90,
        ),
    ]
    enzs = [
        EnzymeCandidate(
            protein_accession="P72156",
            gene_accession="4V1X",
            organism="Pseudomonas sp. ADP",
            strain="ADP",
            protein_sequence=None,
            enzyme_family="AtzA",
            ec_number="3.8.1.8",
            domain_architecture="Amidohydrolase",
            published_evidence=[{"pmid": "25760618", "pdb": "4V1X", "experimental": True}],
            evidence_category=EvidenceCategory.EXPERIMENTALLY_VERIFIED,
            confidence_score=0.96,
            is_exact_substrate_match=True,
        ),
        EnzymeCandidate(
            protein_accession="O52866",
            gene_accession=None,
            organism="Pseudomonas sp. ADP",
            strain="ADP",
            protein_sequence=None,
            enzyme_family="AtzB",
            ec_number="3.5.99.3",
            domain_architecture="Amidohydrolase",
            published_evidence=[{"pmid": "9726925", "experimental": True}],
            evidence_category=EvidenceCategory.EXPERIMENTALLY_VERIFIED,
            confidence_score=0.93,
            is_exact_substrate_match=True,
        ),
    ]

    pathway = reconstruct_pathway(ident, rxns, enzs)
    assert len(pathway.steps) == 2
    assert pathway.steps[1].substrate_name == "Hydroxyatrazine"
    assert pathway.steps[1].step_relationship == "sequential_from_previous"
    assert pathway.steps[1].chemical_compatibility_with_previous_step is True
    assert pathway.steps[1].step_type == "further_biodegradation"


# ---------------------------------------------------------------------------
# 3. Mancozeb abiotic preservation & ETU separation
# ---------------------------------------------------------------------------

def test_mancozeb_abiotic_pathway_and_etu_separation() -> None:
    mancozeb_ident = ChemicalIdentity(
        compound_name="Mancozeb",
        formula="C8H12MnN4S8Zn",
        smiles="C(CNC(=S)[S-])NC(=S)[S-].C(CNC(=S)[S-])NC(=S)[S-].[Mn+2].[Zn+2]",
        functional_groups=["Dithiocarbamate"],
        reactive_bonds=["Dithiocarbamate C=S / C-S"],
    )
    m_classes = classify_compound(mancozeb_ident.smiles or "", "Mancozeb", mancozeb_ident.formula or "")
    m_rxns = predict_reactions(mancozeb_ident, m_classes)

    pathway = reconstruct_pathway(mancozeb_ident, m_rxns, [])
    assert len(pathway.steps) == 1
    step = pathway.steps[0]
    assert step.substrate_name == "Mancozeb"
    assert step.step_type == "initial_transformation"
    assert step.step_relationship == "abiotic_initial"
    assert step.cofactors == ["H2O"]
    assert "non-enzymatic" in step.organism_source.lower()
    assert step.enzyme_candidate == {}
    assert step.evidence_classification in ("COMPUTATIONALLY_PREDICTED", "HYPOTHETICAL")
    assert step.is_hypothetical is True
    assert pathway.mineralisation_claimed is False
    assert pathway.pathway_completeness == "HYPOTHETICAL"

    # Secondary ETU pathway reconstructed separately without claiming confirmed enzyme pathway
    etu_ident = ChemicalIdentity(compound_name="Ethylenethiourea", formula="C3H6N2S", smiles="C1CNC(=S)N1")
    etu_rxns = predict_reactions(etu_ident, [])
    etu_pathway = reconstruct_pathway(etu_ident, etu_rxns, [])
    assert len(etu_pathway.steps) == 1
    assert etu_pathway.steps[0].substrate_name == "Ethylenethiourea"
    assert etu_pathway.steps[0].is_hypothetical is True
    assert etu_pathway.steps[0].evidence_classification in ("COMPUTATIONALLY_PREDICTED", "HYPOTHETICAL")


def test_chlorpyrifos_ec_matching_does_not_leak_pte_onto_dehalogenation() -> None:
    ident = ChemicalIdentity(
        compound_name="Chlorpyrifos",
        formula="C9H11Cl3NO3PS",
        smiles="CCOP(=S)(OCC)OC1=NC(=C(C(=C1Cl)Cl)Cl)Cl",
        functional_groups=["Thiophosphate", "Halogen (C-Cl)"],
    )
    rxns = predict_reactions(ident)
    pte = EnzymeCandidate(
        protein_accession="P0A434",
        gene_accession="1HZY",
        organism="Brevundimonas diminuta",
        strain="MG",
        protein_sequence=None,
        enzyme_family="Phosphotriesterase (PTE / OpdA)",
        ec_number="3.1.8.1",
        domain_architecture="Binuclear Zn",
        published_evidence=[{"pdb": "1HZY", "experimental": True}],
        evidence_category=EvidenceCategory.EXPERIMENTALLY_VERIFIED,
        confidence_score=0.96,
        is_exact_substrate_match=True,
    )
    pathway = reconstruct_pathway(ident, rxns, [pte])
    op_step = next(s for s in pathway.steps if getattr(s.reaction_chemistry, "ec_number", "") == "3.1.8.1")
    dehal_step = next(s for s in pathway.steps if getattr(s.reaction_chemistry, "ec_number", "") == "3.8.1.-")
    assert op_step.enzyme_candidate is pte
    assert dehal_step.enzyme_candidate == {}
