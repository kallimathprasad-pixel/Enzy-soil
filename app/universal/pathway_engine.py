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
from typing import Any, Dict, List, Optional, Tuple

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
    """One enzymatic or abiotic transformation step in a metabolic pathway."""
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
    evidence_classification: str = "HYPOTHETICAL"
    step_relationship: str = "independent_candidate"  # independent_candidate | sequential_from_previous | abiotic_initial
    rule_provenance: List[str] = field(default_factory=list)

    @property
    def evidence_status(self) -> str:
        """Expose controlled evidence status aligned with EvidenceStatus vocabulary."""
        return self.evidence_classification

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


_INTERNAL_HEURISTIC_MARKERS = (
    "reaction_rules",
    "keyword/fg inference",
    "smarts substructure",
    "enzysoil v3",
    "biodegradation literature for ",
    "pending primary db verification",
    "hypothesis",
)


def _is_traceable_reference(ev: Dict[str, Any]) -> bool:
    """
    Return True ONLY when an evidence dictionary references an actual traceable
    scientific source (valid PMID, valid DOI/KEGG URL, or verified PDB/GenBank/
    UniProt primary experimental record) — NEVER internal rule heuristics.
    """
    if not isinstance(ev, dict):
        return False
    desc_blob = f"{ev.get('source', '')} {ev.get('description', '')} {ev.get('title', '')}".lower()
    if any(tok in desc_blob for tok in ("reaction_rules", "keyword/fg", "smarts substructure", "pending primary")):
        return False

    pmid = str(ev.get("pmid") or "").strip()
    if pmid and re.match(r"^(?:PMID:?\s*)?\d{4,10}$", pmid, re.IGNORECASE):
        return True

    doi = str(ev.get("doi") or "").strip()
    if doi and (
        re.match(r"^10\.\d{4,9}/\S+$", doi)
        or doi.startswith("https://www.kegg.jp/entry/")
    ):
        return True

    # Traceable structural / curated primary experimental evidence with verified accession
    if ev.get("experimental") and any(
        str(ev.get(k) or "").strip() for k in ("pdb", "genbank", "uniprot", "mcsa")
    ):
        return True
    return False


def _is_resolved_intermediate(name: Optional[str], smiles: Optional[str]) -> bool:
    """
    Return True ONLY when a step produces a chemically identified intermediate
    rather than an unresolved / 'Unknown Product' placeholder.
    """
    if not smiles or not str(smiles).strip():
        return False
    clean_name = (name or "").strip().lower()
    if not clean_name:
        return False
    if any(tok in clean_name for tok in ("unknown product", "unidentified", "unconfirmed", "unresolved", "not determined")):
        return False
    return True


def _infer_step_type(
    step_number: int,
    product_name: str,
    product_smiles: Optional[str],
    reaction_chem: Any,
    total_steps: int,
    *,
    is_sequential_from_previous: bool = False,
    has_traceable_evidence: bool = False,
) -> str:
    """
    Assign a valid STEP_TYPE_LITERAL step type without fabricating downstream
    'assimilation' or 'mineralisation' for independent candidate reactions.
    """
    prod_lc = (product_name or "").lower()
    rxn_type = str(_get_reaction_attr(reaction_chem, "reaction_type", "") or "").lower()

    if _is_tca_intermediate(prod_lc, product_smiles) and has_traceable_evidence and is_sequential_from_previous:
        return "mineralisation"

    # Independent parallel / initial reactions acting directly on parent compound
    # must NEVER be promoted into downstream 'assimilation'.
    if step_number == 1 or not is_sequential_from_previous:
        if ("ring" in rxn_type or "cleavage" in rxn_type) and "dithiocarbamate" not in str(_get_reaction_attr(reaction_chem, "transformation_family", "")).lower():
            return "ring_cleavage"
        return "initial_transformation"

    if "ring" in rxn_type or "cleavage" in rxn_type or ("catechol" in prod_lc and has_traceable_evidence):
        return "ring_cleavage"

    if any(w in prod_lc for w in ("acetyl-coa", "pyruvate", "glyoxylate", "succinate", "malate", "assimilation")) and has_traceable_evidence:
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
    """
    Extract traceable published citations from an EnzymeCandidate (or dict) without
    converting heuristic source strings into literature claims.
    """
    evidence: List[Dict] = []

    pub_ev = _get_candidate_attr(candidate, "published_evidence", [])
    if isinstance(pub_ev, list):
        for item in pub_ev:
            if isinstance(item, dict) and _is_traceable_reference(item):
                evidence.append(dict(item))

    lit = _get_candidate_attr(candidate, "literature_evidence", [])
    if isinstance(lit, list):
        for item in lit:
            if isinstance(item, dict) and _is_traceable_reference(item):
                evidence.append(dict(item))

    sources = _get_candidate_attr(candidate, "evidence_sources", [])
    if isinstance(sources, list):
        for src in sources:
            if isinstance(src, dict) and _is_traceable_reference(src):
                evidence.append(dict(src))

    return evidence


def _match_enzyme_for_reaction(
    rxn: Any,
    enzyme_candidates: List[Any],
    enzyme_map: Dict[str, Any],
) -> Any:
    """
    Match an enzyme candidate strictly to its reaction by reaction_id or
    compatible EC / reaction class. Never pairs enzymes onto abiotic steps
    or mismatches unrelated EC numbers.
    """
    rxn_type = str(_get_reaction_attr(rxn, "reaction_type", "") or "").lower()
    trans_fam = str(_get_reaction_attr(rxn, "transformation_family", "") or "").lower()
    enz_fam = str(_get_reaction_attr(rxn, "enzyme_family", "") or "").lower()
    if "abiotic" in rxn_type or "abiotic" in trans_fam or enz_fam.startswith("none (abiotic"):
        return None

    reaction_id = _get_reaction_attr(rxn, "reaction_id", None)
    if reaction_id and str(reaction_id) in enzyme_map:
        return enzyme_map[str(reaction_id)]

    rxn_ec = str(_get_reaction_attr(rxn, "ec_number", "") or "").replace("EC ", "").strip()
    rxn_ec_prefix = rxn_ec.rstrip(".-")
    if not rxn_ec_prefix:
        return None

    # Prefer exact EC + non-hypothetical evidence match first, then EC prefix match
    best_cand = None
    best_score = -1
    for cand in enzyme_candidates or []:
        cand_ec = str(_get_candidate_attr(cand, "ec_number", "") or "").replace("EC ", "").strip()
        cand_prefix = cand_ec.rstrip(".-")
        if not cand_prefix:
            continue
        ec_exact = (cand_ec == rxn_ec) or (
            len(rxn_ec_prefix.split(".")) >= 3
            and len(cand_prefix.split(".")) >= 3
            and ".".join(cand_prefix.split(".")[:3]) == ".".join(rxn_ec_prefix.split(".")[:3])
        )
        if not (ec_exact or cand_prefix == rxn_ec_prefix):
            continue

        cand_cat = _get_candidate_attr(cand, "evidence_category", "")
        cat_str = (cand_cat.value if hasattr(cand_cat, "value") else str(cand_cat or "")).upper()
        tier_bonus = 4 if cat_str == "EXPERIMENTALLY_VERIFIED" else (
            3 if cat_str in ("LITERATURE_SUPPORTED", "EXPERIMENTALLY_RELATED") else (
                2 if cat_str == "HOMOLOGOUS" else 1
            )
        )
        exact_ec_bonus = 2 if cand_ec == rxn_ec else (1 if ec_exact else 0)
        score = tier_bonus * 10 + exact_ec_bonus
        if score > best_score:
            best_score = score
            best_cand = cand

    return best_cand


def _classify_step_evidence(
    traceable_lit: List[Dict[str, Any]],
    enzyme_candidate: Any,
    rxn: Any,
) -> Tuple[str, bool]:
    """
    Classify step evidence strictly as one of:
      EXPERIMENTALLY_VERIFIED | LITERATURE_SUPPORTED |
      COMPUTATIONALLY_PREDICTED | HYPOTHETICAL
    Returns (evidence_classification, is_hypothetical).

    Internal REACTION_RULES entries without external DOI/PMID/experimental proof
    NEVER yield LITERATURE_SUPPORTED or EXPERIMENTALLY_VERIFIED.
    """
    cand_cat = _get_candidate_attr(enzyme_candidate, "evidence_category", None)
    cat_str = (cand_cat.value if hasattr(cand_cat, "value") else str(cand_cat or "")).upper()
    exact_sub = _get_candidate_attr(enzyme_candidate, "is_exact_substrate_match", None)

    rxn_sources = [str(s).lower() for s in (_get_reaction_attr(rxn, "evidence_sources", []) or [])]
    has_smarts_match = any("smarts substructure match" in s for s in rxn_sources)
    has_traceable = any(_is_traceable_reference(ev) for ev in traceable_lit)

    if cat_str == "EXPERIMENTALLY_VERIFIED" and has_traceable:
        return "EXPERIMENTALLY_VERIFIED", False
    if has_traceable and cat_str == "LITERATURE_SUPPORTED":
        return "LITERATURE_SUPPORTED", False
    # Analog / related-substrate enzyme (e.g. TfdA 2,4-D matched to Dicamba by generic EC)
    # must NOT be promoted to LITERATURE_SUPPORTED for an unverified target substrate.
    if has_traceable and cat_str == "EXPERIMENTALLY_RELATED":
        if exact_sub is False:
            return "COMPUTATIONALLY_PREDICTED", True
        return "LITERATURE_SUPPORTED", False
    # Traceable external literature on the reaction itself (when no contradicting analog-only enzyme)
    if has_traceable and cat_str in ("", "EXPERIMENTALLY_VERIFIED", "LITERATURE_SUPPORTED"):
        return "LITERATURE_SUPPORTED", False

    # No external experimental/literature proof -> remains unverified / hypothetical for gate purposes
    if has_smarts_match or cat_str in ("COMPUTATIONALLY_PREDICTED", "HOMOLOGOUS", "EXPERIMENTALLY_RELATED"):
        return "COMPUTATIONALLY_PREDICTED", True
    return "HYPOTHETICAL", True


def _assess_evidence(step: PathwayStep) -> bool:
    """Return True ONLY if step has traceable non-heuristic scientific evidence."""
    if any(_is_traceable_reference(ev) for ev in (step.literature_evidence or [])):
        ec = _get_candidate_attr(step.enzyme_candidate, "evidence_category", "")
        ec_str = (ec.value if hasattr(ec, "value") else str(ec or "")).upper()
        if ec_str not in ("HYPOTHETICAL", "UNKNOWN", ""):
            return True
    return step.evidence_classification in ("EXPERIMENTALLY_VERIFIED", "LITERATURE_SUPPORTED")


# ---------------------------------------------------------------------------
# Main reconstruction function
# ---------------------------------------------------------------------------

def reconstruct_pathway(
    chemical_identity: Any,
    reaction_predictions: List[Any],
    enzyme_candidates: List[Any],
) -> MetabolicPathway:
    """
    Reconstruct an evidence-checked transformation map / pathway from chemical
    identity, predicted reactions, and discovered enzyme candidates.

    Key integrity guarantees:
      1. Internal REACTION_RULES entries alone NEVER qualify as literature-supported.
      2. Independent reactions predicted on the parent compound remain separate
         and are NEVER chained onto 'Unknown Product' or labeled 'assimilation'
         unless a chemically identified intermediate explicitly connects them.
      3. Abiotic initial transformations (e.g. Mancozeb complex dissociation) are
         represented distinctly without fabricating enzymatic pathways or
         confirmed ETU secondary biodegradation without supporting evidence.
    """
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

    def _conf(r: Any) -> float:
        c = _get_reaction_attr(r, "confidence", 0.5)
        try:
            return float(c)
        except (TypeError, ValueError):
            return 0.5

    sorted_reactions = sorted(reaction_predictions or [], key=_conf, reverse=True)

    enzyme_map: Dict[str, Any] = {}
    for ec in (enzyme_candidates or []):
        rid = _get_candidate_attr(ec, "reaction_id", None)
        if rid:
            enzyme_map[str(rid)] = ec

    prev_product_smiles: Optional[str] = None
    prev_product_name: Optional[str] = None
    total_reactions = len(sorted_reactions)
    saw_independent_branches = False

    for idx, rxn in enumerate(sorted_reactions):
        step_number = idx + 1
        substrate_smiles = _get_reaction_attr(rxn, "substrate_smiles")
        product_smiles = _get_reaction_attr(rxn, "product_smiles")
        explicit_sub_name = _get_reaction_attr(rxn, "substrate_name", None)
        explicit_prod_name = _get_reaction_attr(rxn, "product_name", None)
        bond_formed = str(_get_reaction_attr(rxn, "bond_formed", "") or "").strip()
        rxn_type = str(_get_reaction_attr(rxn, "reaction_type", "") or "")
        trans_family = str(_get_reaction_attr(rxn, "transformation_family", "") or "")
        is_abiotic = "abiotic" in rxn_type.lower() or "abiotic" in trans_family.lower()

        # Check whether rxn can legitimately chain sequentially from step i-1
        is_sequential = False
        if idx > 0 and _is_resolved_intermediate(prev_product_name, prev_product_smiles):
            if substrate_smiles and _smiles_match(prev_product_smiles, substrate_smiles):
                if not (parent_smiles and _smiles_match(substrate_smiles, parent_smiles)):
                    is_sequential = True
            elif explicit_sub_name and prev_product_name and explicit_sub_name.strip().lower() == prev_product_name.strip().lower():
                if explicit_sub_name.strip().lower() != compound_name.strip().lower():
                    is_sequential = True

        if is_sequential:
            substrate_name = str(prev_product_name)
            chemical_compat = True
            step_relationship = "sequential_from_previous"
        else:
            substrate_name = str(explicit_sub_name or compound_name)
            substrate_smiles = substrate_smiles or parent_smiles
            if idx == 0:
                chemical_compat = True
                step_relationship = "abiotic_initial" if is_abiotic else "independent_candidate"
            else:
                saw_independent_branches = True
                # Not sequentially derived from prior step — kept explicitly separate
                chemical_compat = False
                step_relationship = "abiotic_initial" if is_abiotic else "independent_candidate"

        if explicit_prod_name:
            product_name = str(explicit_prod_name)
        elif product_smiles:
            product_name = str(product_smiles)
        elif bond_formed:
            product_name = f"Unconfirmed product ({bond_formed}) [unisolated]"
        else:
            product_name = "Unidentified transformation product [requires isolation]"

        # Match enzyme strictly (no abiotic enzyme fabrication or EC mismatch)
        enzyme_candidate = _match_enzyme_for_reaction(rxn, enzyme_candidates or [], enzyme_map)

        # Extract ONLY traceable scientific literature (keep rule heuristics separate)
        lit_ev: List[Dict] = []
        if enzyme_candidate is not None:
            lit_ev = _build_literature_evidence_from_candidate(enzyme_candidate)

        rxn_evidence = _get_reaction_attr(rxn, "evidence_sources", [])
        rule_provenance: List[str] = []
        if isinstance(rxn_evidence, list):
            for src in rxn_evidence:
                if isinstance(src, dict) and _is_traceable_reference(src):
                    lit_ev.append(dict(src))
                else:
                    rule_provenance.append(str(src))

        # KEGG enrichment ONLY if explicit kegg_id exists
        kegg_id = _get_reaction_attr(rxn, "kegg_id", None)
        if kegg_id:
            kegg_text = _fetch_kegg_compound(str(kegg_id))
            if kegg_text:
                lit_ev.append({
                    "pmid": None,
                    "doi": f"https://www.kegg.jp/entry/cpd:{kegg_id}",
                    "description": f"KEGG Compound {kegg_id} record retrieved.",
                })

        cofactors = _get_reaction_attr(rxn, "cofactors", []) or []
        if not isinstance(cofactors, list):
            cofactors = [str(cofactors)]

        if is_abiotic:
            organism_source = "Non-enzymatic (abiotic environmental transformation)"
        elif enzyme_candidate is not None:
            organism_source = (
                _get_candidate_attr(enzyme_candidate, "organism", None)
                or _get_candidate_attr(enzyme_candidate, "organism_source", "Unknown")
                or "Unknown"
            )
        else:
            organism_source = "Unknown (no verified enzyme assigned)"

        # Strict evidence classification: never treat REACTION_RULES strings as literature
        ev_class, is_hyp = _classify_step_evidence(lit_ev, enzyme_candidate, rxn)
        has_traceable = ev_class in ("EXPERIMENTALLY_VERIFIED", "LITERATURE_SUPPORTED")

        rxn_conf = _conf(rxn)
        enzyme_conf = 0.25 if enzyme_candidate is None else 0.5
        if enzyme_candidate is not None:
            try:
                enzyme_conf = float(
                    _get_candidate_attr(
                        enzyme_candidate,
                        "confidence_score",
                        _get_candidate_attr(enzyme_candidate, "confidence", 0.5),
                    )
                )
            except (TypeError, ValueError):
                pass
        step_confidence = round((rxn_conf + enzyme_conf) / 2.0, 4)

        inferred_type = _infer_step_type(
            step_number,
            product_name,
            product_smiles,
            rxn,
            total_reactions,
            is_sequential_from_previous=is_sequential,
            has_traceable_evidence=has_traceable,
        )

        unknown_t: List[str] = []
        uncertainty = _get_reaction_attr(rxn, "uncertainty", None)
        if uncertainty:
            unknown_t.append(str(uncertainty))
        if not has_traceable:
            unknown_t.append(
                f"Classification={ev_class}: prediction originates from internal rule/SMARTS matching "
                "without independent experimental literature or verified catalytic enzyme proof."
            )

        step = PathwayStep(
            step_number=step_number,
            substrate_name=substrate_name,
            substrate_smiles=substrate_smiles,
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
            evidence_classification=ev_class,
            step_relationship=step_relationship,
            rule_provenance=rule_provenance,
        )
        steps.append(step)

        # Advance sequential tracker ONLY if current product is a chemically identified intermediate
        if _is_resolved_intermediate(product_name, product_smiles):
            prev_product_smiles = product_smiles
            prev_product_name = product_name
        else:
            prev_product_smiles = None
            prev_product_name = None

        # Mineralisation requires both a verified sequential TCA step AND traceable literature
        if has_traceable and is_sequential and _is_tca_intermediate(product_name, product_smiles):
            mineralisation_evidence.append({
                "step": step_number,
                "product": product_name,
                "evidence": lit_ev[:2],
            })

    if saw_independent_branches:
        limitations.append(
            "Multiple reactions were predicted independently on the parent compound rather than forming a "
            "verified sequential pathway; they are kept separate without assuming intermediate chaining."
        )

    mineralisation_claimed = bool(mineralisation_evidence)
    if not mineralisation_claimed and steps:
        limitations.append(
            "Mineralisation to CO2/H2O not substantiated by this analysis. "
            "No TCA cycle intermediates with supporting evidence were identified."
        )

    if not steps:
        completeness = "UNKNOWN"
    elif all(not s.is_hypothetical for s in steps) and mineralisation_claimed:
        completeness = "COMPLETE_EVIDENCE"
    elif any(not s.is_hypothetical for s in steps):
        completeness = "PARTIAL_EVIDENCE"
    else:
        completeness = "HYPOTHETICAL"

    total_conf = round(sum(s.confidence for s in steps) / len(steps), 4) if steps else 0.0

    if any(s.is_hypothetical for s in steps):
        limitations.append(
            "One or more pathway reactions rely on computational rule inference / hypothetical transformations — "
            "experimental metabolite identification and enzyme validation required."
        )
    if not reaction_predictions:
        limitations.append(
            "No reaction predictions provided; pathway is fully hypothetical."
        )

    if parent_smiles:
        reachable = _try_eawag_bbd(parent_smiles)
        if not reachable:
            limitations.append(
                "EAWAG-BBD PPS endpoint was unreachable; biotransformation predictions "
                "not cross-validated against EAWAG-BBD."
            )

    return MetabolicPathway(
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
