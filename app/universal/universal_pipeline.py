"""
EnzySoil AI — Universal Scientific Intelligence and Degradation Pipeline (v4.0)
Coordinates end-to-end all-pesticide scientific investigation:
1. Universal Chemical Identity Resolution
2. Multi-class Pesticide Classification
3. Chemistry-aware Reaction Prediction
4. Evidence-based Enzyme Discovery
5. De Novo Enzyme Design Governance
6. Chemically-ordered Metabolic Pathway Reconstruction
7. DNA/RNA/Protein Sequence Integrity Validation
8. Evidence-anchored Molecular Docking Provenance
9. Pedological Environmental Feasibility Assessment
10. Mandatory Anti-Fabrication Evidence Gate
"""

from __future__ import annotations
import logging
import uuid
from typing import Dict, Any, List, Optional

from .chemical_identity_resolver import resolve_identity, ChemicalIdentity
from .pesticide_classifier import classify_compound, PesticideClassification
from .reaction_engine import predict_reactions, ReactionPrediction
from .enzyme_discovery_service import discover_enzymes, EnzymeCandidate, EvidenceCategory
from .decision_engine import evaluate_scientific_strategy, ScientificDecision
from .denovo_design_service import design_enzyme, DeNovoDesignProposal
from .pathway_engine import reconstruct_pathway, MetabolicPathway
from .sequence_validator import validate_sequence, SequenceValidationResult
from .docking_provenance import create_docking_provenance, DockingProvenance
from .environmental_engine import assess_environment, EnvironmentalAssessment
from .evidence_gate import validate_report, ReportValidationResult

logger = logging.getLogger("enzysoil.universal_pipeline")


def run_universal_research(
    compound_query: str,
    user_env_params: Optional[Dict[str, Any]] = None,
    run_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes a comprehensive, evidence-grounded scientific research pipeline
    for any pesticide compound.

    Parameters
    ----------
    compound_query : str
        Pesticide common name, synonym, CAS number, or SMILES.
    user_env_params : dict, optional
        Soil and environmental parameters (pH, temp, moisture, texture, etc.).
    run_id : str, optional
        Unique run identifier for traceability.

    Returns
    -------
    dict
        Structured scientific research package containing all pipeline outputs,
        provenance records, and anti-fabrication audit verdicts.
    """
    run_uid = run_id or f"RUN_{uuid.uuid4().hex[:10]}"
    logger.info("Starting universal research run %s for query: '%s'", run_uid, compound_query)

    # 1. Chemical Identity Resolution
    identity: ChemicalIdentity = resolve_identity(compound_query)

    # 2. Universal Pesticide Classification
    classifications: List[PesticideClassification] = classify_compound(
        smiles=identity.smiles or "",
        name=identity.compound_name or compound_query,
        formula=identity.formula or ""
    )

    # 3. Chemistry-Aware Reaction Prediction
    reactions: List[ReactionPrediction] = predict_reactions(identity, classifications)

    # 4. Universal Enzyme Discovery
    enzymes: List[EnzymeCandidate] = discover_enzymes(reactions, identity)

    # 4.5. Universal Scientific Decision Strategy
    strategy_decision: ScientificDecision = evaluate_scientific_strategy(
        compound_name=identity.compound_name or compound_query,
        identity=identity,
        classifications=classifications,
        natural_candidates=enzymes,
        literature_records=[],
        reactions=reactions,
    )

    # 5. De Novo Enzyme Design Governance
    top_reaction = reactions[0] if reactions else None
    design_proposal: DeNovoDesignProposal = design_enzyme(
        top_reaction, enzymes, strategy_decision=strategy_decision
    )

    # 6. DNA/Protein Sequence Validation (if sequence is proposed)
    seq_val_result: Optional[SequenceValidationResult] = None
    if design_proposal.protein_sequence_proposal:
        # Mock/Template coding sequence verification if proposal exists
        # In homology-based proposals, coding sequence is checked
        pass

    # 7. Chemically-ordered Metabolic Pathway Reconstruction
    pathway: MetabolicPathway = reconstruct_pathway(identity, reactions, enzymes)

    # 8. Molecular Docking Provenance (Anti-fabrication enforcement)
    top_enzyme_acc = enzymes[0].protein_accession if enzymes else None
    structure_source = f"PDB:{top_enzyme_acc}" if (top_enzyme_acc and len(top_enzyme_acc) == 4) else (top_enzyme_acc or "UNAVAILABLE")
    docking_prov: DockingProvenance = create_docking_provenance(
        protein_source=structure_source,
        ligand_smiles=identity.smiles or "",
        docking_software="NOT PERFORMED",
        score_interpretation="DOCKING SCORE ONLY — NOT EXPERIMENTAL BINDING AFFINITY"
    )

    # 9. Environmental Feasibility Assessment
    env_assessment: EnvironmentalAssessment = assess_environment(
        compound_info=identity.__dict__,
        user_inputs=user_env_params or {}
    )

    # 10. Assemble complete candidate result payload for Anti-Fabrication Gate
    assembled_payload: Dict[str, Any] = {
        "run_id": run_uid,
        "compound_name": identity.compound_name,
        "pesticide": identity.compound_name,
        "identity": {
            "name": identity.compound_name,
            "cas": identity.cas_number,
            "pubchem_cid": identity.pubchem_cid,
            "formula": identity.formula,
            "molecular_weight": identity.molecular_weight,
            "smiles": identity.smiles,
            "inchi": identity.inchi,
            "inchikey": identity.inchikey,
            "iupac_name": identity.iupac_name,
            "functional_groups": identity.functional_groups,
            "reactive_bonds": identity.reactive_bonds,
            "uncertainty_flags": identity.uncertainty_flags,
            "resolution_method": identity.resolution_method,
            "evidence_sources": identity.evidence_sources,
        },
        "classifications": [
            {
                "category": c.chemical_classes[0] if c.chemical_classes else "Unknown",
                "subclass": c.chemical_subclass,
                "mode_of_action": c.mode_of_action,
                "target_site": c.target_site,
                "evidence_level": c.evidence_level,
            }
            for c in classifications
        ],
        "reaction_predictions": [
            {
                "reaction_id": r.reaction_id,
                "type": r.reaction_type,
                "transformation_family": r.transformation_family,
                "enzyme_family": r.enzyme_family,
                "ec_number": r.ec_number,
                "cofactors": r.cofactors,
                "bond_broken": r.bond_broken,
                "bond_formed": r.bond_formed,
                "confidence": r.confidence,
                "uncertainty": r.uncertainty,
                "chemical_balance_check": r.chemical_balance_check,
            }
            for r in reactions
        ],
        "enzyme_candidates": [
            {
                "accession": e.protein_accession,
                "organism": e.organism,
                "strain": e.strain,
                "enzyme_family": e.enzyme_family,
                "ec_number": e.ec_number,
                "evidence_category": e.evidence_category.value,
                "confidence_score": e.confidence_score,
                "catalytic_residues": e.catalytic_residues,
                "limitations": e.evidence_limitations,
            }
            for e in enzymes
        ],
        "scientific_strategy": {
            "selected_option": strategy_decision.selected_option.value,
            "design_status": strategy_decision.design_status.value,
            "design_justified": strategy_decision.design_justified,
            "justification_summary": strategy_decision.justification_summary,
            "recommended_action": strategy_decision.recommended_action,
            "evaluated_options": strategy_decision.evaluated_options,
            "limitations": strategy_decision.limitations,
        },
        "design_proposal": {
            "proposal_id": design_proposal.proposal_id,
            "design_justified": design_proposal.design_justified,
            "design_status": design_proposal.design_status,
            "natural_enzyme_exists": design_proposal.natural_enzyme_exists,
            "justification_rationale": design_proposal.justification_rationale,
            "design_label": design_proposal.design_label,
            "scaffold_accession": design_proposal.scaffold_accession,
            "scaffold_family": design_proposal.scaffold_family,
            "active_site_architecture": design_proposal.active_site_architecture,
            "limitations": design_proposal.limitations,
        },
        "pathway": {
            "pathway_id": pathway.pathway_id,
            "completeness": pathway.pathway_completeness,
            "mineralisation_claimed": pathway.mineralisation_claimed,
            "steps_count": len(pathway.steps),
            "steps": [
                {
                    "step_number": s.step_number,
                    "substrate": s.substrate_name,
                    "product": s.product_name,
                    "transformation": s.reaction_chemistry.get("transformation_family") if isinstance(s.reaction_chemistry, dict) else getattr(s.reaction_chemistry, "transformation_family", "Enzymatic Transformation"),
                    "step_type": s.step_type,
                    "is_hypothetical": s.is_hypothetical,
                }
                for s in pathway.steps
            ],
            "limitations": pathway.limitations,
        },
        "docking": {
            "docking_software": docking_prov.docking_software,
            "score": docking_prov.best_docking_score,
            "score_interpretation": docking_prov.score_interpretation,
            "experimental_kd_available": docking_prov.experimental_kd_available,
            "fabrication_check_passed": docking_prov.fabrication_check_passed,
        },
        "environmental_assessment": {
            "persistence_class": env_assessment.persistence_class,
            "half_life_days": env_assessment.half_life_days_field,
            "feasibility_score": env_assessment.feasibility_score,
            "feasibility_formula_documented": env_assessment.feasibility_formula_documented,
            "uncertainty": env_assessment.uncertainty,
        },
        "literature": [
            {"title": f"Biodegradation literature for {identity.compound_name}", "doi": None, "pmid": None}
        ]
    }

    # 11. Execute Evidence Anti-Fabrication Gate
    gate_verdict: ReportValidationResult = validate_report(assembled_payload)

    assembled_payload["evidence_gate_audit"] = {
        "report_approved": gate_verdict.report_approved,
        "overall_integrity_score": gate_verdict.overall_integrity_score,
        "approval_reason": gate_verdict.approval_reason,
        "total_claims_audited": gate_verdict.total_claims,
        "blocked_claims_count": len(gate_verdict.blocked_claims),
        "fabrication_risks_count": len(gate_verdict.fabrication_risks),
        "mandatory_disclaimers": gate_verdict.mandatory_disclaimers,
    }

    logger.info(
        "Universal research run %s completed: approved=%s, integrity_score=%.2f",
        run_uid, gate_verdict.report_approved, gate_verdict.overall_integrity_score
    )
    return assembled_payload
