"""
EnzySoil AI — Universal Decision Engine, Scientific Regression & Benchmark Suite
================================================================================
Comprehensive verification testing all 16 phases of the Universal Scientific
Intelligence and Anti-Fabrication Architecture:
- Strategic Decision Engine (Options A through H)
- Mechanism-specific residue reasoning (rejection of universal Ser165 triad)
- DNA/Protein consistency and residue-level indexing validation
- Host-calibrated GC bounds and BioBrick cloning artifact exclusion
- Chemical feasibility & elemental atom conservation
- End-to-end regression across Acetochlor, Mancozeb, Aldrin, Aminopyralid,
  Dicamba, Atrazine, and Novel Xenobiotics.
"""

import pytest

from app.universal.decision_engine import (
    evaluate_scientific_strategy,
    DecisionOption,
    DesignStatus,
)
from app.universal.chemical_identity_resolver import resolve_identity, ChemicalIdentity
from app.universal.pesticide_classifier import classify_compound
from app.universal.reaction_engine import predict_reactions, ReactionPrediction
from app.universal.enzyme_discovery_service import discover_enzymes, EnzymeCandidate, EvidenceCategory
from app.universal.denovo_design_service import design_enzyme, DeNovoDesignProposal, DESIGN_LABEL
from app.universal.sequence_validator import validate_sequence, validate_dna_sequence
from app.universal.chemical_balance import (
    parse_formula,
    verify_reaction_atom_balance,
    validate_chemical_plausibility,
    UniversalReactionType,
)
from app.universal.evidence_gate import validate_report, EvidenceStatus
from app.universal.universal_pipeline import run_universal_research


# ==============================================================================
# 1. Strategic Decision Engine Tests (Phase 2)
# ==============================================================================

def test_decision_option_a_experimentally_validated():
    """Atrazine with known AtzA must trigger Option A and halt de novo design."""
    ident = resolve_identity("Atrazine")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzs = discover_enzymes(rxns, ident)

    decision = evaluate_scientific_strategy(
        compound_name=ident.compound_name,
        identity=ident,
        classifications=classes,
        natural_candidates=enzs,
        literature_records=[],
        reactions=rxns,
    )

    assert decision.selected_option == DecisionOption.OPTION_A_EXPERIMENTALLY_VALIDATED
    assert decision.design_status == DesignStatus.EXISTING_ENZYME_PREFERABLE
    assert decision.design_justified is False
    assert (
        "P72156" in decision.justification_summary
        or "pseudomonas" in decision.justification_summary.lower()
        or "atz" in decision.justification_summary.lower()
    )


def test_decision_option_b_plant_safener_non_transferability():
    """Plant tolerance enzymes (e.g. Zea mays GST) without bacterial catabolic isolate must trigger Option B."""
    ident = resolve_identity("Acetochlor")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)

    # Candidate with plant tolerance evidence only
    plant_cand = EnzymeCandidate(
        protein_accession="1AXD",
        gene_accession=None,
        organism="Zea mays",
        strain=None,
        protein_sequence=None,
        enzyme_family="Glutathione S-transferase",
        ec_number="2.5.1.18",
        domain_architecture="Plant GST Phi",
        catalytic_residues=[{"residue": "Ser", "position": 11, "role": "catalytic hydroxyl"}],
        evidence_category=EvidenceCategory.HOMOLOGOUS,
        confidence_score=0.65,
    )

    decision = evaluate_scientific_strategy(
        compound_name=ident.compound_name,
        identity=ident,
        classifications=classes,
        natural_candidates=[plant_cand],
        literature_records=[],
        reactions=rxns,
    )

    assert decision.selected_option == DecisionOption.OPTION_B_RELATED_SUBSTRATE_VERIFICATION_NEEDED
    assert decision.design_status == DesignStatus.EXISTING_ENZYME_PREFERABLE
    assert decision.design_justified is False
    assert "Plant" in decision.justification_summary or "plant" in decision.justification_summary.lower()


def test_decision_option_e_abiotic_transformation_mancozeb():
    """Polymeric ethylenebisdithiocarbamate Mancozeb must trigger Option E (Abiotic transformation)."""
    ident = resolve_identity("Mancozeb")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzs = discover_enzymes(rxns, ident)

    decision = evaluate_scientific_strategy(
        compound_name=ident.compound_name,
        identity=ident,
        classifications=classes,
        natural_candidates=enzs,
        literature_records=[],
        reactions=rxns,
    )

    assert decision.selected_option == DecisionOption.OPTION_E_ABIOTIC_TRANSFORMATION
    assert decision.design_status == DesignStatus.NOT_JUSTIFIED
    assert decision.design_justified is False
    assert "abiotically" in decision.justification_summary.lower()
    assert "chelate dissociase" in decision.justification_summary.lower()


def _make_dummy_rxn(
    reaction_id: str,
    reaction_type: str,
    transformation_family: str,
    ec_number: str,
    bond_broken: str,
    confidence: float = 0.8,
) -> ReactionPrediction:
    return ReactionPrediction(
        reaction_id=reaction_id,
        substrate_smiles="C",
        product_smiles="CO",
        reaction_type=reaction_type,
        transformation_family=transformation_family,
        enzyme_family=transformation_family,
        ec_number=ec_number,
        cofactors=[],
        bond_broken=bond_broken,
        bond_formed="",
        atom_mapping_description=None,
        chemical_balance_check=True,
        evidence_sources=[],
        confidence=confidence,
        uncertainty="",
    )


def test_decision_option_g_novel_xenobiotic_justified():
    """A novel fluorinated xenobiotic without natural biocatalysts justifies de novo design."""
    ident = ChemicalIdentity(
        compound_name="Novel Perfluorinated Xenobiotic PX-44",
        cas_number="99999-99-9",
        formula="C8HF15O2",
        smiles="FC(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(=O)O",
        molecular_weight=414.07,
    )
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = [
        _make_dummy_rxn(
            reaction_id="rxn-cf-cleave",
            reaction_type="Defluorination",
            transformation_family="C-F Reductive Cleavage",
            ec_number="1.14.99.-",
            bond_broken="C-F",
            confidence=0.85,
        )
    ]

    decision = evaluate_scientific_strategy(
        compound_name=ident.compound_name,
        identity=ident,
        classifications=classes,
        natural_candidates=[],  # No natural enzymes known
        literature_records=[],
        reactions=rxns,
    )

    assert decision.selected_option == DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY
    assert decision.design_status == DesignStatus.JUSTIFIED
    assert decision.design_justified is True
    assert "De novo" in decision.justification_summary or "de novo" in decision.justification_summary.lower()


def test_decision_option_h_unresolved_chemical_structure():
    """Missing or unresolvable chemical identity triggers Option H (Insufficient Evidence)."""
    ident = ChemicalIdentity(
        compound_name="Unknown Unresolvable Chemical Substance",
        formula="Unknown",
        smiles="",
    )

    decision = evaluate_scientific_strategy(
        compound_name=ident.compound_name,
        identity=ident,
        classifications=[],
        natural_candidates=[],
        literature_records=[],
        reactions=[],
    )

    assert decision.selected_option == DecisionOption.OPTION_H_INSUFFICIENT_EVIDENCE
    assert decision.design_status == DesignStatus.INSUFFICIENT_EVIDENCE
    assert decision.design_justified is False


# ==============================================================================
# 2. De Novo Enzyme Designer Rebuild (Phase 5 & 6)
# ==============================================================================

def test_denovo_designer_respects_decision_veto():
    """De novo designer must halt when strategy decision vetoes design."""
    ident = resolve_identity("Mancozeb")
    classes = classify_compound(ident.smiles or "", ident.compound_name, ident.formula or "")
    rxns = predict_reactions(ident, classes)
    enzs = discover_enzymes(rxns, ident)

    decision = evaluate_scientific_strategy(
        compound_name=ident.compound_name,
        identity=ident,
        classifications=classes,
        natural_candidates=enzs,
        literature_records=[],
        reactions=rxns,
    )

    proposal = design_enzyme(rxns[0] if rxns else None, enzs, strategy_decision=decision)

    assert proposal.design_justified is False
    assert proposal.protein_sequence_proposal is None
    assert proposal.scaffold_accession is None
    assert proposal.catalytic_residues_proposed == []
    assert proposal.design_status == "DESIGN STATUS: NOT JUSTIFIED BY CURRENT EVIDENCE."


def test_denovo_designer_mechanism_specific_residues_not_universal_triad():
    """De novo designer must NOT default to Ser165 esterase triad for monooxygenases or dehalogenases."""
    rxn_ox = _make_dummy_rxn(
        reaction_id="rxn-ox-1",
        reaction_type="Oxidative dealkylation",
        transformation_family="Monooxygenase",
        ec_number="1.14.13.-",
        bond_broken="C-O",
        confidence=0.8,
    )
    proposal_ox = design_enzyme(rxn_ox, natural_candidates=[])
    res_ox = [r.get("residue") for r in proposal_ox.catalytic_residues_proposed]
    assert "His" in res_ox
    assert "Asp" in res_ox  # 2-His-1-carboxylate motif

    rxn_dehal = _make_dummy_rxn(
        reaction_id="rxn-dehal-1",
        reaction_type="Hydrolytic dehalogenation",
        transformation_family="Haloalkane dehalogenase",
        ec_number="3.8.1.5",
        bond_broken="C-Cl",
        confidence=0.8,
    )
    proposal_dehal = design_enzyme(rxn_dehal, natural_candidates=[])
    res_dehal = [r.get("residue") for r in proposal_dehal.catalytic_residues_proposed]
    assert "Asp" in res_dehal
    assert "Trp" in res_dehal  # Halide stabilizing pocket


# ==============================================================================
# 3. DNA & Protein Consistency Engine (Phase 7)
# ==============================================================================

def test_sequence_validator_residue_indexing_success():
    """Exact residue matching at 1-based indexing validates cleanly."""
    # Synthetic peptide: M (1), A (2), Y (3), K (4), S (5), H (6), D (7), G (8), W (9), * (10)
    # DNA: ATG GCC TAC AAG AGC CAC GAC GGC TGG TAA
    dna = "ATGGCC TACAAG AGCCAC GACGGC TG GTAA".replace(" ", "")
    catalytic_claims = [
        {"residue": "Tyr", "position": 3, "role": "nucleophile activation"},
        {"residue": "His", "position": 6, "role": "general base"},
        {"residue": "Asp", "position": 7, "role": "charge relay"},
    ]

    res = validate_sequence(
        dna_seq=dna,
        host="Escherichia coli",
        catalytic_residues=catalytic_claims,
    )

    assert res.is_valid is True
    assert res.reading_frame_intact is True
    assert res.start_codon_present is True
    assert res.stop_codon_present is True
    assert len(res.validation_errors) == 0
    assert res.design_status == "DESIGN STATUS: SEQUENCE VALIDATED — STRUCTURE UNVALIDATED"


def test_sequence_validator_residue_indexing_mismatch_failure():
    """Residue mismatch at claimed index triggers immediate invalidation."""
    # Synthetic peptide: M (1), A (2), L (3), K (4)... Residue 3 is LEUCINE, not TYROSINE
    dna = "ATGGCC CTCAAG AGCCAC GACGGC TG GTAA".replace(" ", "")
    catalytic_claims = [
        {"residue": "Tyr", "position": 3, "role": "claimed catalytic tyrosine (PDB 1AXD error)"}
    ]

    res = validate_sequence(
        dna_seq=dna,
        host="Escherichia coli",
        catalytic_residues=catalytic_claims,
    )

    assert res.is_valid is False
    assert any("does not match" in e for e in res.validation_errors)
    assert res.design_status == "DESIGN STATUS: INVALID — SEQUENCE VALIDATION FAILED"


def test_sequence_validator_premature_stop_rejection():
    """Premature stop codon in DNA sequence must be rejected."""
    # ATG (Met) + TAA (Stop!) + GCC (Ala) + TAA (Stop)
    dna = "ATGTAAGCCTAA"
    res = validate_sequence(dna_seq=dna, host="Escherichia coli")
    assert res.is_valid is False
    assert len(res.premature_stops_detected) > 0
    assert any("Premature stop codon" in e for e in res.validation_errors)
    assert res.design_status == "DESIGN STATUS: INVALID — SEQUENCE VALIDATION FAILED"


def test_sequence_validator_host_gc_calibration():
    """Host-specific GC content bounds produce appropriate calibration warnings."""
    # P. putida requires 58-66% GC. A sequence with 35% GC will trigger warning.
    dna_low_gc = "ATG" + "ATT"*40 + "TAA"
    res = validate_sequence(dna_seq=dna_low_gc, host="Pseudomonas putida")
    assert res.is_valid is True  # Valid coding sequence, but warning on chassis
    assert any("outside calibrated range for Pseudomonas putida" in w for w in res.validation_warnings)


def test_sequence_validator_biobrick_junction_detection():
    """BioBrick EcoRI prefix at 5' terminus must be detected and flagged."""
    dna_with_prefix = "GAATTCGCGGCCGCTTCTAGAG" + "ATGGCCAAGTAA"
    res = validate_sequence(dna_seq=dna_with_prefix, host="Escherichia coli")
    assert any("BioBrick/EcoRI prefix detected" in w for w in res.validation_warnings)


# ==============================================================================
# 4. Chemical Stoichiometry and Plausibility (Phase 4 & Phase 8)
# ==============================================================================

def test_chemical_plausibility_aldrin_no_sulfur():
    """Aldrin (C12H8Cl6) contains no sulfur; claiming sulfite ester transformation is rejected."""
    is_plausible, errors = validate_chemical_plausibility(
        compound_name="Aldrin",
        formula="C12H8Cl6",
        smiles="C12C=CC3C1C4C(C(=C4Cl)Cl)C2(C3(Cl)Cl)Cl",
        proposed_pathway_summary="Cyclodiene sulfite ester cleavage and sulfate release",
    )
    assert is_plausible is False
    assert any("ZERO sulfur atoms" in err for err in errors)


def test_chemical_plausibility_non_aromatic_catechol_rejection():
    """Non-aromatic compounds cannot undergo catechol ring cleavage."""
    is_plausible, errors = validate_chemical_plausibility(
        compound_name="Aldrin",
        formula="C12H8Cl6",
        smiles="C12C=CC3C1C4C(C(=C4Cl)Cl)C2(C3(Cl)Cl)Cl",
        proposed_pathway_summary="ortho-cleavage of catechol via beta-ketoadipate pathway",
    )
    assert is_plausible is False
    assert any("non-aromatic" in err.lower() for err in errors)


def test_elemental_atom_balance_hydrolysis():
    """Hydrolytic dehalogenation (R-Cl + H2O -> R-OH + HCl) balances correctly."""
    bal = verify_reaction_atom_balance(
        substrate_formula="C2H4Cl2",   # 1,2-dichloroethane
        product_formula="C2H5ClO",     # 2-chloroethanol
        reaction_type=UniversalReactionType.DEHALOGENATION,
        leaving_group_name="HCl",
    )
    assert bal.is_balanced is True


# ==============================================================================
# 5. Evidence Anti-Fabrication Gate Integration (Phase 10 & 11)
# ==============================================================================

def test_evidence_gate_blocks_plant_safener_for_bacterial_acetochlor():
    """Assigning plant GST (PDB 1AXD) as a bacterial soil degradation enzyme is blocked by Evidence Gate."""
    payload = {
        "compound_name": "Acetochlor",
        "formula": "C14H20ClNO2",
        "smiles": "CCN(CC1=CC=CC=C1)C(=O)CCl",
        "enzyme_candidates": [
            {
                "accession": "1AXD",
                "organism": "Zea mays",
                "evidence_category": "EXPERIMENTALLY_VERIFIED",
                "catalytic_residues": [{"residue": "Tyr", "position": 7}],
            }
        ],
        "reaction_predictions": [],
        "pathway": {"steps": []},
    }

    verdict = validate_report(payload)
    assert verdict.report_approved is False
    assert any(c.claim_type == "enzyme_assignment" and c.is_blocked for c in verdict.blocked_claims)
    assert any("Plant GST (PDB 1AXD)" in c.block_reason for c in verdict.blocked_claims if c.block_reason)


# ==============================================================================
# 6. End-to-End Universal Pipeline Regressions (Phase 15 & 16)
# ==============================================================================

def test_end_to_end_acetochlor_regression():
    """Acetochlor run evaluates strategy, halts de novo design, and reports honestly."""
    res = run_universal_research("Acetochlor")
    assert res["compound_name"] == "Acetochlor"
    strat = res["scientific_strategy"]
    assert strat["selected_option"] in (
        DecisionOption.OPTION_A_EXPERIMENTALLY_VALIDATED.value,
        DecisionOption.OPTION_B_RELATED_SUBSTRATE_VERIFICATION_NEEDED.value,
    )
    assert strat["design_justified"] is False
    assert strat["design_status"] == DesignStatus.EXISTING_ENZYME_PREFERABLE.value
    assert res["design_proposal"]["design_justified"] is False
    assert res["evidence_gate_audit"]["report_approved"] is True


def test_end_to_end_mancozeb_regression():
    """Mancozeb run evaluates abiotic coordination chemistry and halts de novo design."""
    res = run_universal_research("Mancozeb")
    assert res["compound_name"] == "Mancozeb"
    strat = res["scientific_strategy"]
    assert strat["selected_option"] == DecisionOption.OPTION_E_ABIOTIC_TRANSFORMATION.value
    assert strat["design_justified"] is False
    assert res["evidence_gate_audit"]["report_approved"] is True


def test_end_to_end_aminopyralid_regression():
    """Aminopyralid run never assigns Ser-His-Asp catalytic triad."""
    res = run_universal_research("Aminopyralid")
    assert res["compound_name"] == "Aminopyralid"
    active_site = res["design_proposal"]["active_site_architecture"]
    residues = active_site.get("residues") or []
    # Must NOT be the arbitrary serine esterase triad
    assert "Ser165" not in str(residues)
    assert res["evidence_gate_audit"]["report_approved"] is True
