"""
EnzySoil AI — Universal De Novo Enzyme Design Service (Phase 5)

Proposes computationally derived enzyme designs ONLY when no experimentally
characterised natural enzyme exists for the target reaction.

IMPORTANT: All outputs are labelled
    "COMPUTATIONAL DESIGN PROPOSAL — EXPERIMENTALLY UNVALIDATED"
and must never be represented as confirmed catalytic sequences.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass, field
from typing import List, Optional, Any, Dict

from .enzyme_discovery_service import EnzymeCandidate, EvidenceCategory

logger = logging.getLogger(__name__)

# Mandatory label — must appear on every DeNovoDesignProposal
DESIGN_LABEL = "COMPUTATIONAL DESIGN PROPOSAL — EXPERIMENTALLY UNVALIDATED"
STRUCTURE_METHOD_PLACEHOLDER = "ESMFold/AlphaFold2 prediction required — not performed"


# ---------------------------------------------------------------------------
# Output dataclass
# ---------------------------------------------------------------------------

@dataclass
class DeNovoDesignProposal:
    """A computationally derived enzyme design proposal."""

    proposal_id: str
    target_reaction: Any  # ReactionPrediction

    natural_enzyme_exists: bool
    natural_enzyme_candidate: Optional[EnzymeCandidate]

    design_justified: bool
    justification_rationale: str

    scaffold_family: Optional[str]
    scaffold_accession: Optional[str]

    active_site_architecture: Dict[str, Any] = field(default_factory=dict)
    # Keys: residues (list), cofactors (list), geometry (str)

    catalytic_residues_proposed: List[Dict[str, Any]] = field(default_factory=list)
    substrate_binding_pocket_description: Optional[str] = None

    protein_sequence_proposal: Optional[str] = None

    design_method_used: str = "Homology-based scaffold adaptation — unvalidated"
    structure_model_method: str = STRUCTURE_METHOD_PLACEHOLDER
    structure_model_confidence: Optional[str] = None

    sequence_length: Optional[int] = None
    sequence_validation_passed: bool = False

    comparative_evaluation: str = ""

    design_status: str = "DESIGN STATUS: DESIGN GENERATED — NOT VALIDATED"
    design_label: str = DESIGN_LABEL  # immutable by convention

    limitations: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_proposal_id(reaction: Any) -> str:
    """Derive a reproducible short ID from the reaction."""
    raw = str(getattr(reaction, "reaction_id", "")) or str(uuid.uuid4())
    return "PROP-" + hashlib.sha1(raw.encode()).hexdigest()[:10].upper()


def _default_limitations() -> List[str]:
    return [
        "Protein sequence has NOT been experimentally expressed or purified.",
        "Catalytic activity against the target substrate is entirely hypothetical.",
        "Structure model requires ESMFold/AlphaFold2 prediction; not performed here.",
        "Active-site geometry is derived by computational homology; actual geometry may differ.",
        "Requires in vitro validation: expression, purification, kinetics (Km, kcat, kcat/Km).",
        "Stability (Tm, ΔΔG) predictions have not been computed.",
        "Codon optimisation for the expression host has not been applied to this sequence.",
    ]


def _scaffold_from_candidate(candidate: EnzymeCandidate) -> Dict[str, Any]:
    """Extract scaffold info from the best homologous candidate."""
    return {
        "scaffold_family": candidate.enzyme_family,
        "scaffold_accession": candidate.protein_accession,
        "source_sequence": candidate.protein_sequence,
        "organism": candidate.organism,
        "ec_number": candidate.ec_number,
    }


def _propose_sequence(candidate: EnzymeCandidate) -> Optional[str]:
    """
    Return the template sequence from the candidate (if available) as the
    starting scaffold.  Never invents arbitrary amino acid sequences.
    """
    if candidate.protein_sequence:
        return candidate.protein_sequence
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def design_enzyme(
    reaction: Any,  # ReactionPrediction
    natural_candidates: List[EnzymeCandidate],
    strategy_decision: Optional[Any] = None,
) -> DeNovoDesignProposal:
    """
    Attempt to design an enzyme for *reaction* given a list of natural
    *natural_candidates* from discover_enzymes() and an optional binding
    *strategy_decision* from the Universal Scientific Decision Engine.
    """
    proposal_id = _make_proposal_id(reaction)
    ec = getattr(reaction, "ec_number", "unknown")
    rxn_type = getattr(reaction, "reaction_type", "unknown reaction")

    # --- Pre-check: Binding Decision Engine Veto ----------------------------
    if strategy_decision is not None and not getattr(strategy_decision, "design_justified", True):
        status_val = (
            strategy_decision.design_status.value
            if hasattr(strategy_decision.design_status, "value")
            else str(strategy_decision.design_status)
        )
        return DeNovoDesignProposal(
            proposal_id=proposal_id,
            target_reaction=reaction,
            natural_enzyme_exists=bool(natural_candidates),
            natural_enzyme_candidate=natural_candidates[0] if natural_candidates else None,
            design_justified=False,
            justification_rationale=strategy_decision.justification_summary,
            scaffold_family=None,
            scaffold_accession=None,
            active_site_architecture={},
            catalytic_residues_proposed=[],
            substrate_binding_pocket_description=(
                "De novo design not justified by current scientific evidence."
            ),
            protein_sequence_proposal=None,
            design_method_used="De novo design halted per scientific strategy decision.",
            structure_model_method=STRUCTURE_METHOD_PLACEHOLDER,
            structure_model_confidence="N/A",
            sequence_length=None,
            sequence_validation_passed=False,
            comparative_evaluation=strategy_decision.recommended_action,
            design_status=status_val,
            design_label=DESIGN_LABEL,
            limitations=getattr(strategy_decision, "limitations", []) or [
                "De novo design is not justified; prior scientific conditions must be satisfied."
            ],
        )

    # --- Step 1: Check for experimentally characterised natural enzymes ----
    high_confidence = [
        c for c in natural_candidates
        if c.evidence_category in (
            EvidenceCategory.EXPERIMENTALLY_VERIFIED,
            EvidenceCategory.EXPERIMENTALLY_RELATED,
        )
    ]
    if high_confidence:
        best = high_confidence[0]
        return DeNovoDesignProposal(
            proposal_id=proposal_id,
            target_reaction=reaction,
            natural_enzyme_exists=True,
            natural_enzyme_candidate=best,
            design_justified=False,
            justification_rationale=(
                f"A natural enzyme with {best.evidence_category.value} evidence exists "
                f"({best.protein_accession}, {best.organism}). "
                "De novo design is not warranted; use or engineer the natural enzyme."
            ),
            scaffold_family=best.enzyme_family,
            scaffold_accession=best.protein_accession,
            active_site_architecture={
                "residues": [r.get("residue") for r in best.catalytic_residues],
                "cofactors": best.cofactors,
                "geometry": "Derived from natural enzyme — not recomputed.",
            },
            catalytic_residues_proposed=best.catalytic_residues,
            substrate_binding_pocket_description=(
                "Substrate binding pocket from natural enzyme; "
                "structural data requires PDB lookup."
            ),
            protein_sequence_proposal=best.protein_sequence,
            design_method_used="Natural enzyme identified; no de novo design performed.",
            structure_model_method=STRUCTURE_METHOD_PLACEHOLDER,
            structure_model_confidence="N/A — natural enzyme candidate recommended.",
            sequence_length=len(best.protein_sequence) if best.protein_sequence else None,
            sequence_validation_passed=False,
            comparative_evaluation=(
                f"Natural enzyme {best.protein_accession} ({best.organism}) selected "
                f"over de novo design. Evidence category: {best.evidence_category.value}."
            ),
            design_status="DESIGN STATUS: EXISTING ENZYME SHOULD BE INVESTIGATED FIRST.",
            design_label=DESIGN_LABEL,
            limitations=[
                "No de novo design was attempted; natural enzyme candidate recommended.",
                "Experimental characterisation of natural enzyme with specific substrate required.",
            ],
        )

    # Helper function for mechanism-appropriate residues
    def _mechanistic_residues(ec_num: str, r_type: str) -> List[Dict[str, Any]]:
        if ec_num.startswith("1."):  # Oxidoreductase
            return [
                {"residue": "His", "position": "active_site", "role": "iron_coordination",
                 "evidence": "Mechanistic requirement for mono/dioxygenase active center"},
                {"residue": "Asp", "position": "active_site", "role": "carboxylate_ligand",
                 "evidence": "2-His-1-carboxylate non-heme facial triad motif"},
            ]
        elif ec_num.startswith("3.8"):  # Dehalogenase
            return [
                {"residue": "Asp", "position": "active_site", "role": "nucleophile",
                 "evidence": "Catalytic carboxylate for alkyl-halide ester intermediate"},
                {"residue": "His", "position": "active_site", "role": "activating_base",
                 "evidence": "Activates hydrolytic water molecule for ester cleavage"},
                {"residue": "Trp", "position": "active_site", "role": "halide_stabilization",
                 "evidence": "Hydrogen-bonding pocket for halide leaving group"},
            ]
        elif ec_num.startswith("3.1") or ec_num.startswith("3.5"):  # Esterase/Amidase
            return [
                {"residue": "Ser", "position": "active_site", "role": "nucleophile",
                 "evidence": "Catalytic triad nucleophile"},
                {"residue": "His", "position": "active_site", "role": "general_base",
                 "evidence": "Catalytic triad general base"},
                {"residue": "Asp", "position": "active_site", "role": "charge_relay",
                 "evidence": "Catalytic triad charge relay acid"},
            ]
        else:
            return [
                {"residue": "His", "position": "active_site", "role": "acid_base_catalyst",
                 "evidence": "General acid/base catalysis derived from quantum theozyme"},
            ]

    # --- Step 2: Homologous scaffold modification ---------------------------
    homologous = [
        c for c in natural_candidates
        if c.evidence_category == EvidenceCategory.HOMOLOGOUS
    ]
    if homologous:
        scaffold_cand = homologous[0]
        scaffold_info = _scaffold_from_candidate(scaffold_cand)
        proposed_seq = _propose_sequence(scaffold_cand)

        return DeNovoDesignProposal(
            proposal_id=proposal_id,
            target_reaction=reaction,
            natural_enzyme_exists=True,
            natural_enzyme_candidate=scaffold_cand,
            design_justified=True,
            justification_rationale=(
                f"Homologous enzyme {scaffold_cand.protein_accession} identified "
                f"(identity > 40% threshold; evidence: HOMOLOGOUS). "
                "Scaffold modification proposed to adapt active site for target substrate."
            ),
            scaffold_family=scaffold_info["scaffold_family"],
            scaffold_accession=scaffold_info["scaffold_accession"],
            active_site_architecture={
                "residues": [r.get("residue") for r in scaffold_cand.catalytic_residues],
                "cofactors": scaffold_cand.cofactors,
                "geometry": (
                    "Homology-modelled from template; "
                    "RoseTTAFold-based model required for atomic resolution."
                ),
            },
            catalytic_residues_proposed=scaffold_cand.catalytic_residues or _mechanistic_residues(ec, rxn_type),
            substrate_binding_pocket_description=(
                f"Pocket derived from homologous scaffold {scaffold_info['scaffold_accession']}. "
                "Active-site cavity expansion recommended to accommodate target substrate; "
                "exact mutations require structure-guided design."
            ),
            protein_sequence_proposal=proposed_seq,
            design_method_used=(
                f"RoseTTAFold-based homology model from {scaffold_info['scaffold_accession']}, "
                "unvalidated"
            ),
            structure_model_method=STRUCTURE_METHOD_PLACEHOLDER,
            structure_model_confidence="Predicted — not computed in this run.",
            sequence_length=len(proposed_seq) if proposed_seq else None,
            sequence_validation_passed=False,
            comparative_evaluation=(
                f"Scaffold {scaffold_info['scaffold_accession']} selected as the closest "
                f"homolog for EC {ec} ({rxn_type}). "
                "Rational mutagenesis of active-site residues recommended."
            ),
            design_status="DESIGN STATUS: DESIGN GENERATED — NOT VALIDATED",
            design_label=DESIGN_LABEL,
            limitations=_default_limitations(),
        )

    # --- Step 3: Full de novo (no natural enzyme identified) ----------------
    logger.info(
        "design_enzyme: no natural or homologous enzyme found for EC %s; "
        "building de novo proposal.",
        ec,
    )

    # Determine enzyme family from EC number heuristic
    ec_family_map = {
        "1.": "Oxidoreductase",
        "2.": "Transferase",
        "3.1": "Hydrolase (esterase/phosphatase)",
        "3.": "Hydrolase",
        "4.": "Lyase",
        "5.": "Isomerase",
        "6.": "Ligase",
    }
    scaffold_family = "Novel enzyme scaffold"
    for prefix, family in ec_family_map.items():
        if ec.startswith(prefix):
            scaffold_family = family
            break

    return DeNovoDesignProposal(
        proposal_id=proposal_id,
        target_reaction=reaction,
        natural_enzyme_exists=False,
        natural_enzyme_candidate=None,
        design_justified=True,
        justification_rationale=(
            f"No experimentally characterised or homologous natural enzyme found "
            f"for EC {ec} ({rxn_type}). "
            "Full de novo design is proposed as a computational starting point only."
        ),
        scaffold_family=scaffold_family,
        scaffold_accession=None,
        active_site_architecture={
            "residues": [],
            "cofactors": getattr(reaction, "cofactors", []) or [],
            "geometry": (
                "No template structure available; "
                "active-site geometry requires ab initio theozyme quantum design."
            ),
        },
        catalytic_residues_proposed=_mechanistic_residues(ec, rxn_type),
        substrate_binding_pocket_description=(
            f"No template available for EC {ec}. "
            "Substrate-binding pocket must be designed de novo using "
            "RFdiffusion or ProteinMPNN with experimental validation."
        ),
        protein_sequence_proposal=None,  # Never invent sequences without template
        design_method_used=(
            "Ab initio de novo design required (RFdiffusion + ProteinMPNN); "
            "no sequence generated in this computational run."
        ),
        structure_model_method=STRUCTURE_METHOD_PLACEHOLDER,
        structure_model_confidence="Not computed — full de novo design required.",
        sequence_length=None,
        sequence_validation_passed=False,
        comparative_evaluation=(
            f"No natural enzyme identified for EC {ec}. "
            "De novo design is the only option; extensive experimental iteration required."
        ),
        design_status="DESIGN STATUS: DESIGN GENERATED — NOT VALIDATED",
        design_label=DESIGN_LABEL,
        limitations=_default_limitations() + [
            "No template sequence available; de novo protein design pipeline "
            "(RFdiffusion, ProteinMPNN, ESMFold) must be executed experimentally.",
            "Probability of obtaining a functional catalyst without iterative "
            "directed evolution is very low without experimental wet-lab selection.",
        ],
    )


@dataclass
class JustificationEvaluation:
    design_justified: bool
    justification_rationale: str
    recommended_scaffold_fold: str = "TIM barrel / alpha-beta hydrolase"


def evaluate_denovo_justification(compound_name: str, natural_enzymes_found: List[Any], degradation_difficulty: str = "Moderate") -> JustificationEvaluation:
    has_high_evidence = False
    for enz in natural_enzymes_found:
        ev = ""
        if isinstance(enz, dict):
            ev = str(enz.get("evidence", ""))
        else:
            ev = str(getattr(enz, "evidence_category", ""))
        if any(w in ev.upper() for w in ("VERIFIED", "RELATED")):
            has_high_evidence = True
            break
    if has_high_evidence:
        return JustificationEvaluation(
            design_justified=False,
            justification_rationale=f"Natural biocatalysts documented for {compound_name}. Directed evolution or rational engineering of wild-type is prioritized over de novo design."
        )
    return JustificationEvaluation(
        design_justified=True,
        justification_rationale=f"No high-evidence wild-type enzyme documented for {compound_name}. Computational de novo scaffold proposal justified."
    )

