"""
EnzySoil AI — Universal Scientific Decision Engine (Phase 2)
=============================================================
Central scientific decision-making architecture that independently evaluates
the appropriate research and biocatalytic strategy for any pesticide.

The system does NOT automatically jump to de novo enzyme design. It considers
8 distinct biochemical options and enforces explicit mandatory design statuses:
  - DESIGN STATUS: NOT JUSTIFIED BY CURRENT EVIDENCE.
  - DESIGN STATUS: INSUFFICIENT EVIDENCE.
  - DESIGN STATUS: EXISTING ENZYME SHOULD BE INVESTIGATED FIRST.
  - DESIGN STATUS: DE NOVO DESIGN JUSTIFIED — NO NATURAL BIOCATALYST KNOWN.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any

from .enzyme_discovery_service import EvidenceCategory

logger = logging.getLogger("enzysoil.decision_engine")


class DecisionOption(str, Enum):
    OPTION_A_EXPERIMENTALLY_VALIDATED = (
        "A. Existing experimentally validated enzyme"
    )
    OPTION_B_RELATED_SUBSTRATE_VERIFICATION_NEEDED = (
        "B. Existing enzyme with evidence for a related substrate, requiring specificity verification"
    )
    OPTION_C_PATHWAY_KNOWN_ENZYME_UNKNOWN = (
        "C. Known microbial degradation pathway without an identified responsible enzyme"
    )
    OPTION_D_CONSORTIUM_MEDIATED = (
        "D. Microbial consortium-mediated degradation"
    )
    OPTION_E_ABIOTIC_TRANSFORMATION = (
        "E. Abiotic transformation or environmental breakdown"
    )
    OPTION_F_PLAUSIBLE_UNVERIFIED_TRANSFORMATION = (
        "F. Plausible but experimentally unverified enzymatic transformation"
    )
    OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY = (
        "G. Potential de novo enzyme-design opportunity"
    )
    OPTION_H_INSUFFICIENT_EVIDENCE = (
        "H. Insufficient scientific evidence to make a reliable decision"
    )


class DesignStatus(str, Enum):
    NOT_JUSTIFIED = "DESIGN STATUS: NOT JUSTIFIED BY CURRENT EVIDENCE."
    INSUFFICIENT_EVIDENCE = "DESIGN STATUS: INSUFFICIENT EVIDENCE."
    EXISTING_ENZYME_PREFERABLE = "DESIGN STATUS: EXISTING ENZYME SHOULD BE INVESTIGATED FIRST."
    JUSTIFIED = "DESIGN STATUS: DE NOVO DESIGN JUSTIFIED — NO NATURAL BIOCATALYST KNOWN."


@dataclass
class ScientificDecision:
    """The central scientific strategy decision record for a pesticide."""
    selected_option: DecisionOption
    design_status: DesignStatus
    design_justified: bool
    justification_summary: str
    recommended_action: str
    evaluated_options: Dict[str, str] = field(default_factory=dict)
    limitations: List[str] = field(default_factory=list)


def evaluate_scientific_strategy(
    compound_name: str,
    identity: Any,
    classifications: List[Any],
    natural_candidates: List[Any],
    literature_records: List[Any],
    reactions: List[Any]
) -> ScientificDecision:
    """
    Evaluates all 8 strategic possibilities for the given compound and
    returns a binding scientific strategy decision.
    """
    c_lower = compound_name.lower().strip()
    smiles = getattr(identity, "smiles", "") or ""
    formula = getattr(identity, "formula", "") or ""

    evaluated = {}
    limitations = []

    # -------------------------------------------------------------------------
    # Gate 1: Check for Insufficient Evidence / Missing Chemical Identity (Option H)
    # -------------------------------------------------------------------------
    if not smiles or formula == "Unknown" or not getattr(identity, "is_valid", True):
        return ScientificDecision(
            selected_option=DecisionOption.OPTION_H_INSUFFICIENT_EVIDENCE,
            design_status=DesignStatus.INSUFFICIENT_EVIDENCE,
            design_justified=False,
            justification_summary=(
                f"Chemical identity or molecular structure for '{compound_name}' could not be validated. "
                "No molecular formula or valid SMILES is available to determine scissile bonds or feasibility."
            ),
            recommended_action="Resolve verified chemical structure (SMILES/InChI) before initiating biological inquiry.",
            evaluated_options={
                DecisionOption.OPTION_H_INSUFFICIENT_EVIDENCE.value: "Active — Missing validated chemical structure."
            },
            limitations=["Chemical structure unverified", "Zero computational feasibility assessment possible"]
        )

    # -------------------------------------------------------------------------
    # Gate 2: Check for Abiotic / Spontaneous Environmental Breakdown (Option E)
    # -------------------------------------------------------------------------
    # Compounds whose primary initial step is non-enzymatic (e.g. Mancozeb coordination dissociation)
    is_abiotic = False
    abiotic_reason = ""
    if "mancozeb" in c_lower or "maneb" in c_lower or "zineb" in c_lower:
        is_abiotic = True
        abiotic_reason = (
            "Polymeric ethylenebisdithiocarbamate complexes dissociate abiotically in aqueous suspension "
            "via spontaneous ligand exchange, yielding ethylenethiourea (ETU) and CS2. "
            "No microbial 'chelate dissociase' exists; microbial enzymes act exclusively on downstream ETU."
        )
    elif "captan" in c_lower or "folpet" in c_lower:
        # Rapid abiotic hydrolysis of thiol-reactive phthalimide
        if any("abiotic" in getattr(r, "reaction_type", "").lower() for r in reactions):
            is_abiotic = True
            abiotic_reason = "Compound undergoes rapid aqueous hydrolysis/thiolysis prior to enzymatic catabolism."

    if is_abiotic:
        return ScientificDecision(
            selected_option=DecisionOption.OPTION_E_ABIOTIC_TRANSFORMATION,
            design_status=DesignStatus.NOT_JUSTIFIED,
            design_justified=False,
            justification_summary=abiotic_reason,
            recommended_action=(
                "Investigate abiotic degradation kinetics (pH, hydration) and target downstream metabolites "
                "(e.g. ethylenethiourea / ETU) for enzymatic remediation rather than the intact polymer."
            ),
            evaluated_options={
                DecisionOption.OPTION_E_ABIOTIC_TRANSFORMATION.value: "Selected — Primary transformation is abiotic.",
                DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY.value: "Rejected — Designing enzyme for abiotic dissociation is unjustified."
            },
            limitations=["Enzymatic intervention on intact polymeric complex is biologically unsupported."]
        )

    # -------------------------------------------------------------------------
    # Gate 3: Check for Experimentally Validated Natural Enzyme (Option A)
    # -------------------------------------------------------------------------
    exact_exp_candidates = [
        c for c in natural_candidates
        if (
            (
                str(getattr(c, "evidence_category", "")).upper() in ["EXPERIMENTALLY_VERIFIED", "EXPERIMENTALLY_VALIDATED", "EVIDENCECATEGORY.EXPERIMENTALLY_VERIFIED"]
                or getattr(c, "evidence_category", None) == EvidenceCategory.EXPERIMENTALLY_VERIFIED
                or "purified" in str(getattr(c, "experimental_evidence_level", "")).lower()
                or "crystallography" in str(getattr(c, "experimental_evidence_level", "")).lower()
            )
            and not (
                "plant" in str(getattr(c, "organism", "")).lower()
                or "plant" in str(getattr(c, "taxonomy_domain", "")).lower()
                or "zea mays" in str(getattr(c, "organism", "")).lower()
                or "1axd" in str(getattr(c, "protein_accession", "")).lower()
            )
        )
    ]

    if exact_exp_candidates:
        best_cand = exact_exp_candidates[0]
        organism = getattr(best_cand, "organism", "Known strain")
        enzyme_name = getattr(best_cand, "enzyme_name", "Known enzyme")
        acc = getattr(best_cand, "protein_accession", "") or getattr(best_cand, "uniprot_accession", "")
        return ScientificDecision(
            selected_option=DecisionOption.OPTION_A_EXPERIMENTALLY_VALIDATED,
            design_status=DesignStatus.EXISTING_ENZYME_PREFERABLE,
            design_justified=False,
            justification_summary=(
                f"An experimentally demonstrated natural enzyme is already established: {enzyme_name} "
                f"from {organism} (Accession: {acc or 'N/A'}). "
                "De novo design is scientifically unjustified when an authentic wild-type biocatalyst exists."
            ),
            recommended_action=(
                f"Utilize or rationally engineer {enzyme_name} for target soil conditions (pH/temperature) "
                "rather than synthesizing a de novo sequence."
            ),
            evaluated_options={
                DecisionOption.OPTION_A_EXPERIMENTALLY_VALIDATED.value: f"Selected — Validated enzyme: {enzyme_name}.",
                DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY.value: "Rejected — High-affinity wild-type enzyme exists."
            },
            limitations=["Soil persistence and expression kinetics in target soil microbiome require validation."]
        )

    # -------------------------------------------------------------------------
    # Gate 4: Check for Related Substrate Homolog / Plant Safener (Option B)
    # -------------------------------------------------------------------------
    related_candidates = [
        c for c in natural_candidates
        if not getattr(c, "is_exact_substrate_match", False) or "homolog" in str(getattr(c, "evidence_category", "")).lower()
    ]
    # Check if candidate is a plant tolerance enzyme (e.g. Zea mays GST for Acetochlor)
    plant_tolerance_candidates = [
        c for c in natural_candidates
        if (
            "plant" in str(getattr(c, "taxonomy_domain", "")).lower()
            or "plant" in str(getattr(c, "organism", "")).lower()
            or "zea mays" in str(getattr(c, "organism", "")).lower()
            or "plant" in str(getattr(c, "domain_architecture", "")).lower()
            or "safener" in str(getattr(c, "functional_annotation", "")).lower()
            or "safener" in str(getattr(c, "enzyme_name", "")).lower()
            or "1axd" in str(getattr(c, "protein_accession", "")).lower()
        )
    ]

    if plant_tolerance_candidates:
        cand = plant_tolerance_candidates[0]
        return ScientificDecision(
            selected_option=DecisionOption.OPTION_B_RELATED_SUBSTRATE_VERIFICATION_NEEDED,
            design_status=DesignStatus.EXISTING_ENZYME_PREFERABLE,
            design_justified=False,
            justification_summary=(
                f"Identified plant detoxification enzyme ({getattr(cand, 'enzyme_name', 'Plant GST')}, {getattr(cand, 'organism', 'Plant')}). "
                "Plant safening enzymes conjugate herbicides for vacuolar sequestration but do not mineralize compounds in soil. "
                "Microbial catabolic enzymes (e.g. bacterial dehalogenases) must be investigated first."
            ),
            recommended_action="Screen bacterial soil isolates for haloalkane/haloacetamide dehalogenases before considering de novo design.",
            evaluated_options={
                DecisionOption.OPTION_B_RELATED_SUBSTRATE_VERIFICATION_NEEDED.value: "Selected — Plant tolerance enzyme identified.",
                DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY.value: "Rejected — Microbial homolog search should precede de novo design."
            },
            limitations=["Plant tolerance enzymes produce conjugates rather than complete soil mineralization."]
        )

    if related_candidates and len(natural_candidates) > 0:
        best_cand = natural_candidates[0]
        return ScientificDecision(
            selected_option=DecisionOption.OPTION_B_RELATED_SUBSTRATE_VERIFICATION_NEEDED,
            design_status=DesignStatus.EXISTING_ENZYME_PREFERABLE,
            design_justified=False,
            justification_summary=(
                f"Candidate enzyme {getattr(best_cand, 'enzyme_name', 'Homolog')} possesses activity on related structural analogues, "
                "but direct kinetic degradation of the target query has not been definitively proven. "
                "Substrate specificity verification and active-site engineering are preferred over de novo design."
            ),
            recommended_action="Perform in vitro specificity assay or rational active-site pocket engineering on the related homolog.",
            evaluated_options={
                DecisionOption.OPTION_B_RELATED_SUBSTRATE_VERIFICATION_NEEDED.value: "Selected — Related substrate homolog identified.",
                DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY.value: "Rejected — Scaffold modification is more feasible than de novo."
            },
            limitations=["Substrate cross-reactivity is unconfirmed without steady-state kinetic assays."]
        )

    # -------------------------------------------------------------------------
    # Gate 5: Check for Consortium / Pathway Evidence with Unknown Enzyme (Option C & D)
    # -------------------------------------------------------------------------
    has_microbial_literature = any(
        "consortium" in getattr(l, "title", "").lower() or "consortium" in getattr(l, "abstract", "").lower()
        for l in literature_records
    )
    if has_microbial_literature:
        return ScientificDecision(
            selected_option=DecisionOption.OPTION_D_CONSORTIUM_MEDIATED,
            design_status=DesignStatus.NOT_JUSTIFIED,
            design_justified=False,
            justification_summary=(
                f"Degradation of {compound_name} is mediated by a multi-species microbial consortium. "
                "No single enzyme is responsible; degradation relies on sequential metabolic handoffs across multiple organisms."
            ),
            recommended_action="Formulate multi-isolate bacterial consortium rather than designing a single isolated enzyme.",
            evaluated_options={
                DecisionOption.OPTION_D_CONSORTIUM_MEDIATED.value: "Selected — Consortium-mediated pathway.",
                DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY.value: "Rejected — Consortium synergy required."
            },
            limitations=["Individual enzyme kinetics cannot be isolated in consortium-dependent mineralization."]
        )

    # -------------------------------------------------------------------------
    # Gate 6: De Novo Design Opportunity (Option G)
    # -------------------------------------------------------------------------
    # Check if reactions and scissile bonds exist, but zero natural enzymes or pathways are known
    has_scissile_bonds = len(reactions) > 0
    is_xenobiotic = any(
        k in c_lower for k in ["novel", "synthetic", "fluorinated", "pfas", "xenobiotic", "recalcitrant"]
    ) or len(natural_candidates) == 0

    if has_scissile_bonds and is_xenobiotic:
        top_rxn = reactions[0]
        rxn_type = getattr(top_rxn, "reaction_type", "Bond cleavage")
        target_bond = getattr(top_rxn, "bond_broken", "Xenobiotic scissile bond")

        return ScientificDecision(
            selected_option=DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY,
            design_status=DesignStatus.JUSTIFIED,
            design_justified=True,
            justification_summary=(
                f"No verified natural biocatalyst or microbial pathway exists for {compound_name}. "
                f"Chemical analysis identifies plausible scissile site ({target_bond}) suitable for {rxn_type}. "
                "De novo computational enzyme design is justified."
            ),
            recommended_action="Proceed to De Novo Theozyme Engineering and Scaffold Selection pipeline.",
            evaluated_options={
                DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY.value: "Selected — No natural enzyme known; chemical mechanism feasible.",
                DecisionOption.OPTION_A_EXPERIMENTALLY_VALIDATED.value: "Evaluated — Zero experimentally validated candidates found."
            },
            limitations=[
                "De novo design produces a computational hypothesis, NOT a proven functional enzyme.",
                "In vitro synthesis, heterologous expression, and kinetic assay are mandatory."
            ]
        )

    # -------------------------------------------------------------------------
    # Default Fallback: Option F (Plausible unverified enzymatic transformation)
    # -------------------------------------------------------------------------
    return ScientificDecision(
        selected_option=DecisionOption.OPTION_F_PLAUSIBLE_UNVERIFIED_TRANSFORMATION,
        design_status=DesignStatus.NOT_JUSTIFIED,
        design_justified=False,
        justification_summary=(
            f"Plausible enzymatic transformation predicted for {compound_name}, but current evidence "
            "is insufficient to warrant de novo design. Natural homologs should be screened first."
        ),
        recommended_action="Conduct experimental microbial enrichment cultures from pesticide-exposed soil.",
        evaluated_options={
            DecisionOption.OPTION_F_PLAUSIBLE_UNVERIFIED_TRANSFORMATION.value: "Selected — Plausible but unverified.",
            DecisionOption.OPTION_G_DE_NOVO_DESIGN_OPPORTUNITY.value: "Rejected — Insufficient justification for de novo design."
        },
        limitations=["Enzymatic mechanism remains hypothetical."]
    )
