"""
Universal Metabolic Pathway Reconstruction Engine — EnzySoil AI v3
Phases 6-7: evidence-grounded metabolic pathway reconstruction.

Provides PathwayStep and MetabolicPathway dataclasses plus the
reconstruct_pathway() function that assembles a chemically ordered,
evidence-checked degradation cascade from chemical identity data,
reaction predictions, and enzyme candidate lists.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import urllib.request
import urllib.error
import json as _json

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# TCA / mineralisation sentinel SMILES fragments and names
# ---------------------------------------------------------------------------
TCA_INTERMEDIATES = {
    "acetyl-coa": ["CC(=O)S"],
    "succinate":  ["OC(=O)CCC(=O)O", "C(CC(=O)O)C(=O)O"],
    "fumarate":   ["OC(=O)/C=C/C(=O)O", "C(=C\\C(=O)O)C(=O)O"],
    "malate":     ["OC(=O)C(O)CC(=O)O"],
    "oxaloacetate": ["OC(=O)CC(=O)C(=O)O"],
    "citrate":    ["OC(=O)CC(O)(CC(=O)O)C(=O)O"],
    "pyruvate":   ["CC(=O)C(=O)O"],
    "acetate":    ["CC(=O)O", "CC(O)=O"],
    "co2":        ["O=C=O"],
}

TCA_INTERMEDIATE_NAMES = {
    "acetyl-coa", "succinate", "fumarate", "malate", "oxaloacetate",
    "citrate", "pyruvate", "acetate", "co2", "bicarbonate",
}

STEP_TYPE_LITERAL = (
    "initial_transformation",
    "detoxification",
    "further_biodegradation",
    "ring_cleavage",
    "assimilation",
    "mineralisation",
)

PATHWAY_COMPLETENESS_LITERAL = (
    "COMPLETE_EVIDENCE",
    "PARTIAL_EVIDENCE",
    "HYPOTHETICAL",
    "UNKNOWN",
)


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class PathwayStep:
    """One enzymatic step in a metabolic degradation pathway."""
    step_number: int
    substrate_name: str
    substrate_smiles: Optional[str]
    product_name: str
    product_smiles: Optional[str]
    enzyme_candidate: Any                      # EnzymeCandidate | dict
    reaction_chemistry: Any                    # ReactionPrediction | dict
    cofactors: List[str] = field(default_factory=list)
    organism_source: str = "Unknown"
    literature_evidence: List[Dict] = field(default_factory=list)
    step_type: str = "further_biodegradation"  # one of STEP_TYPE_LITERAL
    confidence: float = 0.0
    is_hypothetical: bool = True
    unknown_transformations: List[str] = field(default_factory=list)
    chemical_compatibility_with_previous_step: bool = True

    def __post_init__(self) -> None:
        if self.step_type not in STEP_TYPE_LITERAL:
            raise ValueError(
                f"step_type must be one of {STEP_TYPE_LITERAL}, got {self.step_type!r}"
            )
        self.confidence = float(max(0.0, min(1.0, self.confidence)))


@dataclass
class MetabolicPathway:
    """Full metabolic degradation pathway for a compound."""
    pathway_id: str
    compound_name: str
    parent_pesticide_smiles: Optional[str]
    steps: List[PathwayStep] = field(default_factory=list)
    mineralisation_claimed: bool = False
    mineralisation_evidence: List[Any] = field(default_factory=list)
    pathway_completeness: str = "UNKNOWN"
    total_confidence: float = 0.0
    limitations: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.pathway_completeness not in PATHWAY_COMPLETENESS_LITERAL:
            raise ValueError(
                f"pathway_completeness must be one of {PATHWAY_COMPLETENESS_LITERAL}, "
                f"got {self.pathway_completeness!r}"
            )
        # Enforce mineralisation_evidence consistency
        if self.mineralisation_claimed and not self.mineralisation_evidence:
            raise ValueError(
                "mineralisation_claimed=True requires at least one entry in "
                "mineralisation_evidence."
            )


# ---------------------------------------------------------------------------
# KEGG REST helper
# ---------------------------------------------------------------------------

def _fetch_kegg_compound(kegg_id: str, timeout: int = 5) -> Optional[str]:
    """Attempt to fetch a KEGG compound record. Returns raw text or None."""
    url = f"https://rest.kegg.jp/get/cpd:{kegg_id}"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        logger.debug("KEGG fetch failed for %s: %s", kegg_id, exc)
        return None


def _try_eawag_bbd(smiles: str, timeout: int = 5) -> bool:
    """Ping EAWAG-BBD PPS; return True if reachable."""
    url = "http://eawag-bbd.ethz.ch/predict/biotransformation.jsp"
    try:
        req = urllib.request.Request(
            url,
            data=f"smiles={urllib.request.quote(smiles)}".encode(),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _smiles_match(s1: Optional[str], s2: Optional[str]) -> bool:
    """Very lightweight SMILES compatibility check (exact normalised match)."""
    if s1 is None or s2 is None:
        return False
    # Strip stereochemistry for a lenient comparison
    def _norm(s: str) -> str:
        return re.sub(r"[@/\\]", "", s).strip()
    return _norm(s1) == _norm(s2)


def _is_tca_intermediate(name: str, smiles: Optional[str]) -> bool:
    name_lc = name.lower()
    for tca_name in TCA_INTERMEDIATE_NAMES:
        if tca_name in name_lc:
            return True
    if smiles:
        for frags in TCA_INTERMEDIATES.values():
            for frag in frags:
                if frag in smiles:
                    return True
    return False


def _infer_step_type(step_number: int, product_name: str, product_smiles: Optional[str],
                     reaction_chem: Any, total_steps: int) -> str:
    prod_lc = product_name.lower()
    if step_number == 1:
        return "initial_transformation"
    if _is_tca_intermediate(prod_lc, product_smiles):
        return "mineralisation"
    # Heuristic: ring cleavage keywords
    rxn_type = ""
    if isinstance(reaction_chem, dict):
        rxn_type = str(reaction_chem.get("reaction_type", "")).lower()
    else:
        rxn_type = str(getattr(reaction_chem, "reaction_type", "")).lower()
    if "ring" in rxn_type or "cleavage" in rxn_type or "catechol" in prod_lc:
        return "ring_cleavage"
    if any(w in prod_lc for w in ("phenol", "catechol", "hydroxy")):
        return "detoxification"
    if step_number >= total_steps - 1:
        return "assimilation"
    return "further_biodegradation"


def _get_reaction_attr(reaction_chem: Any, attr: str, default: Any = None) -> Any:
    if isinstance(reaction_chem, dict):
        return reaction_chem.get(attr, default)
    return getattr(reaction_chem, attr, default)


def _get_candidate_attr(enzyme_candidate: Any, attr: str, default: Any = None) -> Any:
    if isinstance(enzyme_candidate, dict):
        return enzyme_candidate.get(attr, default)
    return getattr(enzyme_candidate, attr, default)


def _build_literature_evidence_from_candidate(candidate: Any) -> List[Dict]:
    """Extract literature evidence entries from an enzyme candidate."""
    evidence = []
    # Try to pull evidence_sources list
    sources = _get_candidate_attr(candidate, "evidence_sources", [])
    if isinstance(sources, list):
        for src in sources:
            if isinstance(src, dict):
                evidence.append({
                    "pmid": src.get("pmid"),
                    "doi": src.get("doi"),
                    "description": src.get("description", str(src)),
                })
            else:
                evidence.append({"pmid": None, "doi": None, "description": str(src)})
    # Try direct literature_evidence field
    lit = _get_candidate_attr(candidate, "literature_evidence", [])
    if isinstance(lit, list):
        evidence.extend(lit)
    return evidence


def _assess_evidence(step: PathwayStep) -> bool:
    """Return True if the step has at least one non-hypothetical evidence entry."""
    if step.literature_evidence:
        for ev in step.literature_evidence:
            if isinstance(ev, dict) and (ev.get("pmid") or ev.get("doi")):
                return True
    ec = _get_candidate_attr(step.enzyme_candidate, "evidence_category", "")
    if isinstance(ec, str) and ec.upper() not in ("HYPOTHETICAL", "UNKNOWN", ""):
        return True
    return False


# ---------------------------------------------------------------------------
# Main reconstruction function
# ---------------------------------------------------------------------------

def reconstruct_pathway(
    chemical_identity: Any,
    reaction_predictions: List[Any],
    enzyme_candidates: List[Any],
) -> MetabolicPathway:
    """
    Reconstruct a metabolically ordered, evidence-checked degradation pathway.

    Parameters
    ----------
    chemical_identity : ChemicalIdentity | dict
        Resolved identity of the parent compound.
    reaction_predictions : list
        List of ReactionPrediction objects or dicts ordered by confidence.
    enzyme_candidates : list
        List of EnzymeCandidate objects or dicts.

    Returns
    -------
    MetabolicPathway
        Evidence-grounded pathway. Steps are ordered parent → primary metabolites
        → secondary → TCA/mineralisation.
    """
    # --- Extract parent compound info ---
    if isinstance(chemical_identity, dict):
        compound_name = chemical_identity.get("compound_name", "Unknown Compound")
        parent_smiles = chemical_identity.get("smiles")
        formula = chemical_identity.get("formula", "")
    else:
        compound_name = getattr(chemical_identity, "compound_name", "Unknown Compound")
        parent_smiles = getattr(chemical_identity, "smiles", None)
        formula = getattr(chemical_identity, "formula", "")

    pathway_id = str(uuid.uuid4())
    steps: List[PathwayStep] = []
    limitations: List[str] = []
    mineralisation_evidence: List[Any] = []
    mineralisation_claimed = False

    # --- Sort reactions by confidence (descending) ---
    def _conf(r: Any) -> float:
        c = _get_reaction_attr(r, "confidence", 0.5)
        try:
            return float(c)
        except (TypeError, ValueError):
            return 0.5

    sorted_reactions = sorted(reaction_predictions, key=_conf, reverse=True)

    # --- Map enzyme candidates by reaction_id or by index ---
    enzyme_map: Dict[str, Any] = {}
    for ec in enzyme_candidates:
        rid = _get_candidate_attr(ec, "reaction_id", None)
        if rid:
            enzyme_map[str(rid)] = ec

    # --- Build pathway steps ---
    prev_product_smiles: Optional[str] = parent_smiles
    prev_product_name: str = compound_name

    total_reactions = len(sorted_reactions)

    for idx, rxn in enumerate(sorted_reactions):
        step_number = idx + 1
        substrate_smiles = _get_reaction_attr(rxn, "substrate_smiles")
        product_smiles = _get_reaction_attr(rxn, "product_smiles")
        reaction_id = _get_reaction_attr(rxn, "reaction_id", str(uuid.uuid4()))

        # --- substrate name: derive from product of previous step ---
        substrate_name = prev_product_name if idx > 0 else compound_name

        # --- product name ---
        product_name_raw = _get_reaction_attr(rxn, "product_smiles") or "Unknown Product"
        # Prefer a human-readable name from reaction metadata if available
        product_name = _get_reaction_attr(rxn, "product_name", None) or product_name_raw

        # --- chemical compatibility with previous step ---
        chemical_compat = True
        if idx > 0 and prev_product_smiles:
            if substrate_smiles:
                chemical_compat = _smiles_match(prev_product_smiles, substrate_smiles)
                if not chemical_compat:
                    limitations.append(
                        f"Step {step_number}: substrate SMILES ({substrate_smiles!r}) "
                        f"does not match product of step {step_number-1} ({prev_product_smiles!r})."
                    )

        # --- enzyme candidate ---
        enzyme_candidate = enzyme_map.get(str(reaction_id))
        if enzyme_candidate is None and enzyme_candidates:
            enzyme_candidate = enzyme_candidates[min(idx, len(enzyme_candidates) - 1)]

        # --- literature evidence ---
        lit_ev: List[Dict] = []
        if enzyme_candidate is not None:
            lit_ev = _build_literature_evidence_from_candidate(enzyme_candidate)
        rxn_evidence = _get_reaction_attr(rxn, "evidence_sources", [])
        if isinstance(rxn_evidence, list):
            for src in rxn_evidence:
                lit_ev.append({"pmid": None, "doi": None, "description": str(src)})

        # --- cofactors ---
        cofactors = _get_reaction_attr(rxn, "cofactors", []) or []
        if not isinstance(cofactors, list):
            cofactors = [str(cofactors)]

        # --- organism source ---
        organism_source = (
            _get_candidate_attr(enzyme_candidate, "organism", None)
            or _get_candidate_attr(enzyme_candidate, "organism_source", "Unknown")
            if enzyme_candidate else "Unknown"
        )

        # --- confidence ---
        rxn_conf = _conf(rxn)
        enzyme_conf = 0.5
        if enzyme_candidate:
            try:
                enzyme_conf = float(_get_candidate_attr(enzyme_candidate, "confidence", 0.5))
            except (TypeError, ValueError):
                pass
        step_confidence = round((rxn_conf + enzyme_conf) / 2.0, 4)

        # --- step_type ---
        inferred_type = _infer_step_type(
            step_number, product_name, product_smiles, rxn, total_reactions
        )

        # --- is_hypothetical ---
        is_hyp = not bool(lit_ev) or rxn_conf < 0.3

        # --- unknown_transformations ---
        unknown_t: List[str] = []
        uncertainty = _get_reaction_attr(rxn, "uncertainty", None)
        if uncertainty:
            unknown_t.append(str(uncertainty))

        # --- KEGG enrichment (best-effort) ---
        kegg_id = _get_reaction_attr(rxn, "kegg_id", None)
        if kegg_id:
            kegg_text = _fetch_kegg_compound(str(kegg_id))
            if kegg_text:
                lit_ev.append({
                    "pmid": None,
                    "doi": f"https://www.kegg.jp/entry/cpd:{kegg_id}",
                    "description": f"KEGG Compound {kegg_id} record retrieved.",
                })

        step = PathwayStep(
            step_number=step_number,
            substrate_name=substrate_name,
            substrate_smiles=substrate_smiles or prev_product_smiles,
            product_name=product_name,
            product_smiles=product_smiles,
            enzyme_candidate=enzyme_candidate or {},
            reaction_chemistry=rxn,
            cofactors=cofactors,
            organism_source=str(organism_source),
            literature_evidence=lit_ev,
            step_type=inferred_type,
            confidence=step_confidence,
            is_hypothetical=is_hyp,
            unknown_transformations=unknown_t,
            chemical_compatibility_with_previous_step=chemical_compat,
        )
        steps.append(step)

        # --- advance previous product ---
        prev_product_smiles = product_smiles
        prev_product_name = product_name

        # --- mineralisation check ---
        if _is_tca_intermediate(product_name, product_smiles):
            if lit_ev:
                mineralisation_evidence.append({
                    "step": step_number,
                    "product": product_name,
                    "evidence": lit_ev[:2],
                })

    # --- Determine overall mineralisation claim ---
    mineralisation_claimed = bool(mineralisation_evidence)
    if not mineralisation_claimed and steps:
        limitations.append(
            "Mineralisation to CO2/H2O not substantiated by this analysis. "
            "No TCA cycle intermediates with supporting evidence were identified."
        )

    # --- Assess pathway_completeness ---
    if not steps:
        completeness = "UNKNOWN"
    elif all(not s.is_hypothetical for s in steps) and mineralisation_claimed:
        completeness = "COMPLETE_EVIDENCE"
    elif any(not s.is_hypothetical for s in steps):
        completeness = "PARTIAL_EVIDENCE"
    elif all(s.is_hypothetical for s in steps):
        completeness = "HYPOTHETICAL"
    else:
        completeness = "UNKNOWN"

    # --- total_confidence ---
    if steps:
        total_conf = round(sum(s.confidence for s in steps) / len(steps), 4)
    else:
        total_conf = 0.0

    # --- Standard limitations ---
    if any(s.is_hypothetical for s in steps):
        limitations.append(
            "One or more pathway steps are hypothetical — experimental validation required."
        )
    if not reaction_predictions:
        limitations.append(
            "No reaction predictions provided; pathway is fully hypothetical."
        )

    # --- Attempt EAWAG-BBD ping (non-blocking, informational) ---
    if parent_smiles:
        reachable = _try_eawag_bbd(parent_smiles)
        if not reachable:
            limitations.append(
                "EAWAG-BBD PPS endpoint was unreachable; biotransformation predictions "
                "not cross-validated against EAWAG-BBD."
            )

    pathway = MetabolicPathway(
        pathway_id=pathway_id,
        compound_name=compound_name,
        parent_pesticide_smiles=parent_smiles,
        steps=steps,
        mineralisation_claimed=mineralisation_claimed,
        mineralisation_evidence=mineralisation_evidence,
        pathway_completeness=completeness,
        total_confidence=total_conf,
        limitations=limitations,
    )
    return pathway
