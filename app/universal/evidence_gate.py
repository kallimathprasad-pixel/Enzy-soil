"""
EnzySoil Universal Evidence Anti-Fabrication Gate (Phase 10)

Validates every major claim in a research run result dict against strict
scientific evidence rules.  Any claim labelled INVALID blocks the report.
Mandatory disclaimers are appended for HYPOTHETICAL or
COMPUTATIONALLY_PREDICTED claims.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from .chemical_balance import validate_chemical_plausibility, verify_reaction_atom_balance

_FABRICATED_MARKER_RE = re.compile(r"(fake|fabricated|dummy|hallucinated|placeholder|0000/fake)", re.IGNORECASE)
_VALID_DOI_RE = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
_VALID_PMID_RE = re.compile(r"^(?:PMID:?\s*)?(\d{4,10})$", re.IGNORECASE)
_UNSUPPORTED_SRC_TOKENS = ("hypothetical", "missing", "unavailable", "unknown", "none", "n/a", "tbd", "placeholder")


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class EvidenceStatus(str, Enum):
    EXPERIMENTALLY_VERIFIED = "EXPERIMENTALLY_VERIFIED"
    LITERATURE_SUPPORTED = "LITERATURE_SUPPORTED"
    COMPUTATIONALLY_PREDICTED = "COMPUTATIONALLY_PREDICTED"
    HYPOTHETICAL = "HYPOTHETICAL"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class ClaimValidation:
    claim_id: str
    claim_text: str
    claim_type: str  # enzyme_assignment | pathway_step | docking_score |
                     # kinetic_parameter | citation | mineralisation |
                     # metabolite | sequence
    evidence_status: EvidenceStatus
    evidence_sources: List[str] = field(default_factory=list)
    is_fabrication_risk: bool = False
    fabrication_flags: List[str] = field(default_factory=list)
    is_blocked: bool = False
    block_reason: Optional[str] = None
    allowed_in_report: bool = True
    display_label: str = ""


@dataclass
class ReportValidationResult:
    run_id: str
    compound_name: str
    total_claims: int
    validated_claims: List[ClaimValidation] = field(default_factory=list)
    blocked_claims: List[ClaimValidation] = field(default_factory=list)
    fabrication_risks: List[ClaimValidation] = field(default_factory=list)
    overall_integrity_score: float = 1.0
    report_approved: bool = True
    approval_reason: str = ""
    mandatory_disclaimers: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _new_claim_id() -> str:
    return f"claim-{uuid.uuid4().hex[:8]}"


def _block(claim: ClaimValidation, reason: str) -> None:
    """Mark a claim as INVALID, blocked, and not allowed in report."""
    claim.evidence_status = EvidenceStatus.INVALID
    claim.is_blocked = True
    claim.block_reason = reason
    claim.allowed_in_report = False
    claim.is_fabrication_risk = True
    if reason not in claim.fabrication_flags:
        claim.fabrication_flags.append(reason)


def _hypothetical(claim: ClaimValidation, flag: str) -> None:
    """Downgrade a claim to HYPOTHETICAL and flag it."""
    if claim.evidence_status not in (EvidenceStatus.INVALID,):
        claim.evidence_status = EvidenceStatus.HYPOTHETICAL
    claim.is_fabrication_risk = True
    if flag not in claim.fabrication_flags:
        claim.fabrication_flags.append(flag)


# ---------------------------------------------------------------------------
# Validation rules
# ---------------------------------------------------------------------------

def _validate_enzyme_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """Check enzyme assignments."""
    claims: List[ClaimValidation] = []
    enzymes: List[Any] = []

    # Various possible locations in run_data
    for key in ("enzyme_candidates", "enzymes", "candidates"):
        val = run_data.get(key)
        if isinstance(val, list):
            enzymes = val
            break

    for enz in enzymes:
        if not isinstance(enz, dict):
            continue
        name = str(
            enz.get("name")
            or enz.get("enzyme_name")
            or enz.get("enzyme_family")
            or enz.get("accession")
            or "Unknown enzyme"
        )
        source = str(
            enz.get("source")
            or enz.get("evidence_source")
            or enz.get("supporting_source")
            or enz.get("accession")
            or enz.get("protein_accession")
            or ""
        ).strip()
        stated_status = str(
            enz.get("evidence_status")
            or enz.get("evidence_category")
            or enz.get("status")
            or enz.get("evidence")
            or ""
        ).strip()
        stated_upper = stated_status.upper()
        src_lower = source.lower()
        missing_or_unsupported_src = (not src_lower) or any(
            tok == src_lower or tok in src_lower for tok in _UNSUPPORTED_SRC_TOKENS
        )
        fabricated_src = bool(source and _FABRICATED_MARKER_RE.search(source))

        # Determine safe initial classification without trusting missing sources
        if "HYPOTHETICAL" in stated_upper or "UNVERIFIED" in stated_upper or "hypothetical" in name.lower() or "hypothetical" in src_lower:
            initial_status = EvidenceStatus.HYPOTHETICAL
        elif any(tok in stated_upper for tok in ("COMPUTATIONAL", "HOMOLOGY", "PREDICT", "SEQUENCE_SIMILARITY", "MECHANISTIC")):
            initial_status = EvidenceStatus.COMPUTATIONALLY_PREDICTED
        elif any(tok in stated_upper for tok in ("EXPERIMENTALLY_VERIFIED", "EXPERIMENTALLY_VALIDATED", "EXPERIMENTALLY_DEMONSTRATED", "DIRECTLY_VERIFIED")):
            initial_status = EvidenceStatus.EXPERIMENTALLY_VERIFIED
        elif source and not missing_or_unsupported_src and not fabricated_src:
            initial_status = EvidenceStatus.LITERATURE_SUPPORTED
        else:
            initial_status = EvidenceStatus.UNKNOWN

        c = ClaimValidation(
            claim_id=_new_claim_id(),
            claim_text=f"Enzyme assignment: {name}",
            claim_type="enzyme_assignment",
            evidence_status=initial_status,
            evidence_sources=[source] if source else [],
            display_label=name,
        )

        # Rule: fabricated source must always block
        if fabricated_src:
            _block(c, f"Enzyme source identifier appears fabricated: '{source}'")

        # Rule: labelled EXPERIMENTALLY_VERIFIED/VALIDATED but source is missing, hypothetical, computational, or homology
        if any(tok in stated_upper for tok in ("EXPERIMENTALLY_VERIFIED", "EXPERIMENTALLY_VALIDATED", "DIRECTLY_VERIFIED")):
            if missing_or_unsupported_src or any(k in src_lower for k in ("computational", "homology", "predicted")):
                _block(c, "Enzyme labelled EXPERIMENTALLY_VERIFIED but source is Hypothetical/missing")

        # Rule: hypothetical enzyme should not appear as EXPERIMENTALLY_VERIFIED
        if "hypothetical" in name.lower() or "hypothetical" in src_lower:
            if (
                initial_status == EvidenceStatus.EXPERIMENTALLY_VERIFIED
                or "EXPERIMENTALLY_VERIFIED" in stated_upper
                or "EXPERIMENTALLY_VALIDATED" in stated_upper
            ):
                _block(c, "Hypothetical enzyme cannot be EXPERIMENTALLY_VERIFIED")
            else:
                c.evidence_status = EvidenceStatus.HYPOTHETICAL
                c.is_fabrication_risk = True
                if "Source indicates hypothetical status" not in c.fabrication_flags:
                    c.fabrication_flags.append("Source indicates hypothetical status")

        if c.evidence_status == EvidenceStatus.UNKNOWN:
            c.is_fabrication_risk = True
            if "Missing evidence source for enzyme assignment" not in c.fabrication_flags:
                c.fabrication_flags.append("Missing evidence source for enzyme assignment")

        claims.append(c)

    return claims


def _validate_pathway_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """Check pathway completeness / mineralisation claims."""
    claims: List[ClaimValidation] = []

    pathway = run_data.get("pathway") or run_data.get("degradation_pathway") or {}
    if not isinstance(pathway, dict):
        return claims

    is_complete = str(pathway.get("status") or "").lower() == "complete"
    min_evidence = pathway.get("mineralisation_evidence") or pathway.get("mineralization_evidence") or []

    # Steps
    steps: Any = pathway.get("steps") or []
    if isinstance(steps, list):
        for i, step in enumerate(steps):
            if not isinstance(step, dict):
                continue
            step_desc = str(
                step.get("description")
                or step.get("reaction")
                or step.get("transformation")
                or f"Step {i+1}"
            )
            step_stat = str(step.get("evidence_status") or step.get("status") or "").lower()
            is_hyp = bool(step.get("is_hypothetical")) or "hypothetical" in step_stat or "proposed" in step_stat
            is_comp = "computational" in step_stat or "predict" in step_stat
            step_status = (
                EvidenceStatus.HYPOTHETICAL
                if is_hyp
                else (EvidenceStatus.COMPUTATIONALLY_PREDICTED if is_comp else EvidenceStatus.LITERATURE_SUPPORTED)
            )
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text=f"Pathway step: {step_desc}",
                claim_type="pathway_step",
                evidence_status=step_status,
                is_fabrication_risk=is_hyp,
                fabrication_flags=(["Pathway step marked hypothetical"] if is_hyp else []),
                display_label=step_desc,
            )
            claims.append(c)

    # Mineralisation claim
    min_claimed = pathway.get("mineralisation_claimed") or pathway.get("mineralization_claimed") or is_complete
    c_min = ClaimValidation(
        claim_id=_new_claim_id(),
        claim_text="Pathway mineralisation completeness",
        claim_type="mineralisation",
        evidence_status=EvidenceStatus.LITERATURE_SUPPORTED,
        display_label="Mineralisation claim",
    )
    if min_claimed and (not min_evidence or min_evidence == []):
        _block(c_min, "Pathway marked complete/mineralisation claimed but mineralisation_evidence is empty")
    claims.append(c_min)

    return claims


def _validate_docking_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """Check docking scores for software provenance."""
    claims: List[ClaimValidation] = []

    docking = run_data.get("docking") or run_data.get("docking_result") or {}
    if not isinstance(docking, dict):
        return claims

    score = docking.get("score") or docking.get("docking_score")
    software = str(docking.get("software") or docking.get("docking_software") or "")

    if score is not None:
        c = ClaimValidation(
            claim_id=_new_claim_id(),
            claim_text=f"Docking score: {score}",
            claim_type="docking_score",
            evidence_status=EvidenceStatus.COMPUTATIONALLY_PREDICTED,
            display_label=f"Docking score {score}",
        )
        if software.upper() in ("NOT PERFORMED", "NONE", "N/A", ""):
            _block(c, "Docking score present but docking_software is 'NOT PERFORMED' or missing")
        claims.append(c)

    return claims


def _validate_citation_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """Check citations for valid DOI/PMID and reject fabricated identifiers."""
    claims: List[ClaimValidation] = []

    citations: List[Any] = run_data.get("citations") or run_data.get("references") or []
    if not isinstance(citations, list):
        return claims

    for cite in citations:
        cite_status = ""
        if isinstance(cite, str):
            text = cite
            doi = ""
            pmid = ""
        elif isinstance(cite, dict):
            text = str(cite.get("title") or cite.get("text") or str(cite))
            doi = str(cite.get("doi") or "").strip()
            pmid = str(cite.get("pmid") or "").strip()
            cite_status = str(cite.get("verification_status") or cite.get("status") or "").strip()
        else:
            continue

        c = ClaimValidation(
            claim_id=_new_claim_id(),
            claim_text=f"Citation: {text[:120]}",
            claim_type="citation",
            evidence_status=EvidenceStatus.LITERATURE_SUPPORTED,
            evidence_sources=[x for x in (doi, pmid) if x],
            display_label=text[:60],
        )
        if cite_status.upper() in ("INVALID", "FABRICATED", "FAILED") or _FABRICATED_MARKER_RE.search(cite_status):
            _block(c, f"Citation marked '{cite_status}'")
        elif doi and (_FABRICATED_MARKER_RE.search(doi) or not _VALID_DOI_RE.match(doi)):
            _block(c, f"Invalid or fabricated DOI: '{doi}'")
        elif pmid and (_FABRICATED_MARKER_RE.search(pmid) or not _VALID_PMID_RE.match(pmid)):
            _block(c, f"Invalid or fabricated PMID: '{pmid}'")
        elif not doi and not pmid:
            _hypothetical(c, "Citation has no DOI or PMID")
        claims.append(c)

    return claims


def _validate_kinetic_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """Check kinetic parameters for source attribution."""
    claims: List[ClaimValidation] = []

    kinetics: Dict = run_data.get("kinetic_parameters") or run_data.get("kinetics") or {}
    if not isinstance(kinetics, dict):
        return claims

    for param_name, param_val in kinetics.items():
        if param_name.lower() in ("km", "kcat", "kcat_km", "vmax") and param_val is not None:
            source = str(kinetics.get(f"{param_name}_source") or kinetics.get("source") or "")
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text=f"Kinetic parameter {param_name}={param_val}",
                claim_type="kinetic_parameter",
                evidence_status=EvidenceStatus.COMPUTATIONALLY_PREDICTED,
                display_label=f"{param_name}={param_val}",
            )
            if not source:
                c.evidence_status = EvidenceStatus.COMPUTATIONALLY_PREDICTED
                c.fabrication_flags.append(f"No source for kinetic parameter {param_name}")
                c.is_fabrication_risk = True
            else:
                c.evidence_sources = [source]
                c.evidence_status = EvidenceStatus.LITERATURE_SUPPORTED
            claims.append(c)

    return claims


def _validate_metabolite_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """Check metabolite SMILES when described as identified."""
    claims: List[ClaimValidation] = []

    metabolites: List[Any] = run_data.get("metabolites") or []
    if not isinstance(metabolites, list):
        return claims

    for met in metabolites:
        if not isinstance(met, dict):
            continue
        name = met.get("name") or "Unknown metabolite"
        smiles = met.get("smiles")
        identified = str(met.get("status") or "").lower() == "identified"

        c = ClaimValidation(
            claim_id=_new_claim_id(),
            claim_text=f"Metabolite: {name}",
            claim_type="metabolite",
            evidence_status=EvidenceStatus.COMPUTATIONALLY_PREDICTED,
            display_label=name,
        )
        if identified and smiles is None:
            _block(c, f"Metabolite '{name}' described as 'identified' but SMILES is None")
        claims.append(c)

    return claims


def _validate_active_site_and_contradiction_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """Check active site architecture and de novo design for cross-specialist contradictions and fabricated distances."""
    claims: List[ClaimValidation] = []

    comp_obj = run_data.get("compound")
    comp_obj_name = comp_obj.get("name") if isinstance(comp_obj, dict) else (comp_obj if isinstance(comp_obj, str) else "")
    compound_name = str(
        run_data.get("compound_name")
        or run_data.get("pesticide")
        or comp_obj_name
        or ""
    ).lower()

    asa = run_data.get("active_site_architecture") or run_data.get("active_site")
    if not asa:
        dn = run_data.get("de_novo_design") or {}
        if isinstance(dn, dict):
            asa = dn.get("active_site_architecture") or dn.get("active_site")
        pr = run_data.get("pesticide_results")
        if isinstance(pr, list) and len(pr) > 0 and isinstance(pr[0], dict):
            dn0 = pr[0].get("de_novo_design") or {}
            if isinstance(dn0, dict) and not asa:
                asa = dn0.get("active_site_architecture") or dn0.get("active_site")

    if not isinstance(asa, dict):
        return claims

    cat_center = str(asa.get("catalytic_center") or "")
    docking_stat = str(asa.get("docking_status") or "")
    subsites = asa.get("subsites") or []

    # 1. Contradiction: Chloroacetanilide with Ser-His-Asp catalytic triad
    if any(k in compound_name for k in ["acetochlor", "alachlor", "metolachlor", "butachlor", "chloroacetanilide"]):
        if "catalytic triad: ser" in cat_center.lower() or "ser165" in cat_center.lower() or "ser154" in cat_center.lower():
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text=f"Active site catalytic center for {compound_name}: {cat_center}",
                claim_type="enzyme_assignment",
                evidence_status=EvidenceStatus.INVALID,
                display_label="Active site contradiction",
            )
            _block(c, "Contradiction: Chloroacetanilide assigned serine catalytic triad; authentic cleavage is glutathione transfer or dehalogenation")
            claims.append(c)

    # 2. Contradiction: Pyridine carboxylic acid (Aminopyralid) with Ser-His-Asp catalytic triad
    if any(k in compound_name for k in ["aminopyralid", "clopyralid", "picloram"]):
        if "catalytic triad: ser" in cat_center.lower() or "ser165" in cat_center.lower() or "ser154" in cat_center.lower():
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text=f"Active site catalytic center for {compound_name}: {cat_center}",
                claim_type="enzyme_assignment",
                evidence_status=EvidenceStatus.INVALID,
                display_label="Active site contradiction",
            )
            _block(c, "Contradiction: Pyridine carboxylic acid assigned serine catalytic triad; compound lacks scissile ester")
            claims.append(c)

    # 3. Contradiction: Dithiocarbamate (Mancozeb) with Ser-His-Asp catalytic triad
    if any(k in compound_name for k in ["mancozeb", "maneb", "zineb", "dithiocarbamate"]):
        if "catalytic triad: ser" in cat_center.lower() or "ser165" in cat_center.lower() or "ser154" in cat_center.lower():
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text=f"Active site catalytic center for {compound_name}: {cat_center}",
                claim_type="enzyme_assignment",
                evidence_status=EvidenceStatus.INVALID,
                display_label="Active site contradiction",
            )
            _block(c, "Contradiction: Polymeric dithiocarbamate coordination complex assigned serine catalytic triad")
            claims.append(c)

    # 4. Contradiction: Dicamba with TfdA or alpha-ketoglutarate-dependent facial triad
    if "dicamba" in compound_name:
        if "tfda" in cat_center.lower() or ("alpha-ketoglutarate" in cat_center.lower() and "dmo" not in cat_center.lower()):
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text=f"Active site catalytic center for {compound_name}: {cat_center}",
                claim_type="enzyme_assignment",
                evidence_status=EvidenceStatus.INVALID,
                display_label="Active site contradiction",
            )
            _block(c, "Contradiction: Dicamba is a methoxybenzoate; TfdA alpha-ketoglutarate-dependent cleavage is chemically incompatible with methyl ether (requires DMO)")
            claims.append(c)

    # 5. Fabricated subsite distances when docking was NOT performed
    if "not computed" in docking_stat.lower() or "not performed" in docking_stat.lower() or not docking_stat:
        has_distance = any(isinstance(s, dict) and s.get("distance") is not None and "Å" in str(s.get("distance")) for s in subsites)
        if has_distance:
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text="Subsite distance coordinates without docking or experimental PDB",
                claim_type="docking_score",
                evidence_status=EvidenceStatus.INVALID,
                display_label="Fabricated active-site distances",
            )
            _block(c, "Fabrication: Subsite distances claimed without experimental 3D coordinates or docking simulation")
            claims.append(c)

    return claims


def _validate_chemical_and_stoichiometric_claims(run_data: Dict[str, Any]) -> List[ClaimValidation]:
    """
    Validate chemical structure plausibility, atom conservation,
    and non-transferability of plant tolerance enzymes to bacterial catabolism.
    """
    claims: List[ClaimValidation] = []

    raw_identity = run_data.get("identity")
    identity = raw_identity if isinstance(raw_identity, dict) else {}
    compound_name = str(
        run_data.get("compound_name")
        or run_data.get("pesticide")
        or identity.get("name")
        or ""
    ).strip()

    formula = str(identity.get("formula") or run_data.get("formula") or "")
    smiles = str(identity.get("smiles") or run_data.get("smiles") or "")

    # 1. Chemical identity and valence plausibility
    raw_pathway = run_data.get("pathway")
    pathway = raw_pathway if isinstance(raw_pathway, dict) else {}
    steps = pathway.get("steps") or []
    step_descs = (
        " ".join(
            [
                f"{s.get('transformation', '')} {s.get('description', '')} {s.get('reaction', '')} {s.get('product', '')}"
                for s in steps
                if isinstance(s, dict)
            ]
        )
        if isinstance(steps, list)
        else ""
    )
    if compound_name and (formula or smiles):
        is_plausible, plausibility_errors = validate_chemical_plausibility(
            compound_name=compound_name,
            formula=formula,
            smiles=smiles,
            proposed_pathway_summary=step_descs,
        )
        if not is_plausible:
            c = ClaimValidation(
                claim_id=_new_claim_id(),
                claim_text=f"Chemical identity validation for {compound_name}",
                claim_type="chemical_identity",
                evidence_status=EvidenceStatus.INVALID,
                display_label="Chemical structure violation",
            )
            _block(c, f"Chemical plausibility violation: {'; '.join(plausibility_errors)}")
            claims.append(c)

    # 2. Reaction Stoichiometry & Atom Balance
    reactions = run_data.get("reaction_predictions") or run_data.get("reactions") or []
    if isinstance(reactions, list):
        for rxn in reactions:
            if not isinstance(rxn, dict):
                continue
            rxn_id = str(rxn.get("reaction_id") or "rxn")
            sub_form = rxn.get("substrate_formula")
            prod_form = rxn.get("product_formula")
            cofactors = rxn.get("cofactors")
            byproducts = rxn.get("byproducts")
            rxn_type = rxn.get("reaction_type") or rxn.get("type")
            leaving_group = rxn.get("leaving_group_name") or rxn.get("leaving_group")
            if sub_form and prod_form:
                bal = verify_reaction_atom_balance(
                    reaction_id=rxn_id,
                    substrate_formula=sub_form,
                    product_formula=prod_form,
                    reaction_type=rxn_type,
                    leaving_group_name=leaving_group,
                    cofactors=cofactors if isinstance(cofactors, list) else None,
                    byproducts=byproducts if isinstance(byproducts, list) else None,
                )
                if not bal.is_balanced:
                    c = ClaimValidation(
                        claim_id=_new_claim_id(),
                        claim_text=f"Atom balance for reaction {rxn_id}",
                        claim_type="reaction_stoichiometry",
                        evidence_status=EvidenceStatus.HYPOTHETICAL,
                        display_label=f"Stoichiometric imbalance ({rxn_id})",
                    )
                    _hypothetical(c, f"Unbalanced elemental stoichiometry: {bal.error_message}")
                    claims.append(c)

    # 3. Non-transferability of plant tolerance enzymes (PDB 1AXD) to bacterial catabolism
    c_lower = compound_name.lower()
    if any(k in c_lower for k in ["acetochlor", "alachlor", "metolachlor", "chloroacetanilide"]):
        enzymes = run_data.get("enzyme_candidates") or run_data.get("enzymes") or []
        if isinstance(enzymes, list):
            for enz in enzymes:
                if not isinstance(enz, dict):
                    continue
                acc = str(
                    enz.get("accession")
                    or enz.get("protein_accession")
                    or enz.get("uniprot_accession")
                    or enz.get("pdb_id")
                    or ""
                )
                org = str(enz.get("organism") or "")
                ev_cat = str(
                    enz.get("evidence_category")
                    or enz.get("evidence_status")
                    or enz.get("status")
                    or ""
                ).upper()
                if ("1AXD" in acc.upper() or "P12653" in acc.upper() or "zea mays" in org.lower()) and (
                    "EXPERIMENTALLY_VERIFIED" in ev_cat
                    or "EXPERIMENTALLY_VALIDATED" in ev_cat
                    or "DIRECTLY_VERIFIED" in ev_cat
                ):
                    c = ClaimValidation(
                        claim_id=_new_claim_id(),
                        claim_text=f"Enzyme assignment for {compound_name}: Plant GST {acc} ({org})",
                        claim_type="enzyme_assignment",
                        evidence_status=EvidenceStatus.INVALID,
                        display_label="Plant safener cross-transfer violation",
                    )
                    _block(
                        c,
                        "Scientific violation: Plant GST (PDB 1AXD) is a crop tolerance enzyme, "
                        "NOT an experimentally verified bacterial soil degradation enzyme."
                    )
                    claims.append(c)

    return claims


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_report(run_data: Dict[str, Any]) -> ReportValidationResult:
    """
    Validate every major claim in run_data against evidence rules.

    Parameters
    ----------
    run_data : dict
        A research run result dict as produced by the EnzySoil pipeline.

    Returns
    -------
    ReportValidationResult
        Structured outcome including per-claim verdicts, integrity score,
        approval flag, and mandatory disclaimers.
    """
    if not isinstance(run_data, dict):
        run_data = {}
    run_id = str(run_data.get("run_id") or run_data.get("id") or _new_claim_id())
    comp_obj = run_data.get("compound")
    comp_obj_name = comp_obj.get("name") if isinstance(comp_obj, dict) else (comp_obj if isinstance(comp_obj, str) else None)
    compound_name = str(
        run_data.get("compound_name")
        or run_data.get("pesticide")
        or comp_obj_name
        or "Unknown compound"
    )

    all_claims: List[ClaimValidation] = []
    all_claims.extend(_validate_chemical_and_stoichiometric_claims(run_data))
    all_claims.extend(_validate_enzyme_claims(run_data))
    all_claims.extend(_validate_pathway_claims(run_data))
    all_claims.extend(_validate_docking_claims(run_data))
    all_claims.extend(_validate_citation_claims(run_data))
    all_claims.extend(_validate_kinetic_claims(run_data))
    all_claims.extend(_validate_metabolite_claims(run_data))
    all_claims.extend(_validate_active_site_and_contradiction_claims(run_data))

    blocked = [c for c in all_claims if c.is_blocked]
    risks = [c for c in all_claims if c.is_fabrication_risk and not c.is_blocked]
    validated = [c for c in all_claims if not c.is_blocked]

    # Compute integrity score
    total = len(all_claims) or 1
    n_invalid = len(blocked)
    n_risk = len(risks)
    integrity_score = max(0.0, 1.0 - (n_invalid * 0.3 + n_risk * 0.05) / total)
    integrity_score = round(min(1.0, max(0.0, integrity_score)), 4)

    report_approved = len(blocked) == 0

    if report_approved:
        approval_reason = "All claims passed evidence validation."
    else:
        reasons = list({c.block_reason for c in blocked if c.block_reason})
        approval_reason = "Report blocked due to INVALID claims: " + "; ".join(reasons[:3])

    # Mandatory disclaimers
    disclaimers: List[str] = []
    for c in all_claims:
        if c.evidence_status == EvidenceStatus.HYPOTHETICAL:
            disclaimers.append(
                f"[HYPOTHETICAL] {c.display_label or c.claim_text}: "
                f"This claim is not experimentally verified. {'; '.join(c.fabrication_flags)}"
            )
        elif c.evidence_status == EvidenceStatus.COMPUTATIONALLY_PREDICTED:
            disclaimers.append(
                f"[COMPUTATIONAL] {c.display_label or c.claim_text}: "
                f"Computationally predicted — requires experimental validation."
            )
    # deduplicate
    seen: set = set()
    deduped: List[str] = []
    for d in disclaimers:
        if d not in seen:
            deduped.append(d)
            seen.add(d)

    return ReportValidationResult(
        run_id=run_id,
        compound_name=compound_name,
        total_claims=len(all_claims),
        validated_claims=validated,
        blocked_claims=blocked,
        fabrication_risks=risks,
        overall_integrity_score=integrity_score,
        report_approved=report_approved,
        approval_reason=approval_reason,
        mandatory_disclaimers=deduped,
    )
