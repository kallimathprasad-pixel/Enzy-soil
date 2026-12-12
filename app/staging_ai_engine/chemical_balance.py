"""
EnzySoil AI — Staging Chemical & Stoichiometric Balance Verifier
==================================================================
Provides typed chemical-plausibility and elemental atom-balance validation
for staging-engine ``ChemicalStructureRecord`` and ``CatalyticMechanismRecord`` objects,
delegating core elemental parsing and plausibility checks to
``app.universal.chemical_balance`` so no atom-counting logic is duplicated.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.staging_ai_engine.schemas.evidence import (
    CatalyticMechanismRecord,
    ChallengerVerdict,
    ChemicalStructureRecord,
    ClaimEvidenceRecord,
    EvidenceStatus,
    ProvenanceType,
)
from app.universal.chemical_balance import (
    AtomBalanceResult,
    CO_REACTANTS,
    COMMON_LEAVING_GROUPS,
    ElementCount,
    UniversalReactionType,
    parse_formula,
    validate_chemical_plausibility,
    verify_reaction_atom_balance,
)


@dataclass
class StagingChemicalValidationResult:
    """Result of validating chemical plausibility and atom balance for a staging mechanism."""

    is_plausible: bool
    is_balanced: Optional[bool]
    errors: List[str] = field(default_factory=list)
    balance_result: Optional[AtomBalanceResult] = None
    status: EvidenceStatus = EvidenceStatus.COMPUTATIONALLY_EVALUATED
    claim_record: Optional[ClaimEvidenceRecord] = None


def verify_mechanism_chemical_balance(
    pesticide: Optional[ChemicalStructureRecord],
    mechanism: Optional[CatalyticMechanismRecord],
    product_formula: Optional[str] = None,
    cofactors: Optional[List[str]] = None,
    byproducts: Optional[List[str]] = None,
    leaving_group_name: Optional[str] = None,
) -> StagingChemicalValidationResult:
    """
    Verifies chemical plausibility and (when ``product_formula`` is supplied)
    elemental atom balance for a staging-engine reaction mechanism.
    """
    if pesticide is None or mechanism is None:
        return StagingChemicalValidationResult(
            is_plausible=False,
            is_balanced=None,
            errors=["Missing pesticide structure or catalytic mechanism record."],
            status=EvidenceStatus.UNVERIFIED,
        )

    residue_text = " ".join(
        f"{r.get('residue', '')} {r.get('role', '')}"
        for r in (mechanism.catalytic_residues_with_roles or [])
        if isinstance(r, dict)
    )
    summary = " ".join(
        [
            mechanism.reaction_type or "",
            mechanism.target_bond or "",
            residue_text,
            " ".join(mechanism.electron_flow_steps or []),
            " ".join(mechanism.predicted_intermediates or []),
            " ".join(mechanism.terminal_products or []),
        ]
    )

    is_plausible, errors = validate_chemical_plausibility(
        compound_name=pesticide.compound_name,
        formula=pesticide.molecular_formula,
        smiles=pesticide.smiles,
        proposed_pathway_summary=summary,
    )

    # Check specific incompatible enzyme-family/functional-group pairings
    low_summary = summary.lower()
    if (
        "serine" in low_summary
        and any(triad in low_summary for triad in ("triad", "ser165", "ser154", "esterase", "hydrolase"))
        and "C(=O)O" not in (pesticide.smiles or "")
        and "OC(=O)" not in (pesticide.smiles or "")
    ):
        err_msg = (
            f"Chemical Impossibility: '{pesticide.compound_name}' has no ester bond in SMILES "
            f"'{pesticide.smiles}' to support serine esterase/triad cleavage."
        )
        if err_msg not in errors:
            errors.append(err_msg)
        is_plausible = False

    bal_result: Optional[AtomBalanceResult] = None
    is_balanced: Optional[bool] = None
    if product_formula:
        bal_result = verify_reaction_atom_balance(
            reaction_id=mechanism.mechanism_id,
            substrate_formula=pesticide.molecular_formula,
            product_formula=product_formula,
            reaction_type=mechanism.reaction_type,
            leaving_group_name=leaving_group_name,
            cofactors=cofactors if cofactors is not None else (mechanism.cofactors or None),
            byproducts=byproducts,
        )
        is_balanced = bal_result.is_balanced
        if not bal_result.is_balanced and bal_result.error_message:
            errors.append(bal_result.error_message)

    overall_ok = is_plausible and (is_balanced is None or is_balanced)
    status = (
        EvidenceStatus.COMPUTATIONALLY_EVALUATED
        if overall_ok
        else EvidenceStatus.REJECTED
    )
    verdict = ChallengerVerdict.APPROVED if overall_ok else ChallengerVerdict.REJECTED
    claim_desc = (
        f"Chemical plausibility and stoichiometry check for {pesticide.compound_name} "
        f"({mechanism.reaction_type})"
    )
    claim_id = hashlib.sha256(f"chem_balance:{claim_desc}".encode("utf-8")).hexdigest()[:16]
    claim = ClaimEvidenceRecord(
        claim_id=claim_id,
        claim_type="reaction_stoichiometry",
        claim_description=claim_desc,
        supporting_source="RDKit/ElementalStoichiometryVerifier",
        evidence_type="Deterministic elemental & functional-group chemical validation",
        retrieval_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        relevant_passage="; ".join(errors) if errors else "Chemical checks passed.",
        source_provenance=ProvenanceType.COMPUTATIONAL_PREDICTION,
        status=status,
        verification_result=verdict,
        confidence_score=0.9 if overall_ok else 0.0,
        limitations=(
            "Chemical plausibility verified computationally; kinetic feasibility requires experimental assay."
            if overall_ok
            else "; ".join(errors)
        ),
    )

    return StagingChemicalValidationResult(
        is_plausible=is_plausible,
        is_balanced=is_balanced,
        errors=errors,
        balance_result=bal_result,
        status=status,
        claim_record=claim,
    )


__all__ = [
    "AtomBalanceResult",
    "CO_REACTANTS",
    "COMMON_LEAVING_GROUPS",
    "ElementCount",
    "StagingChemicalValidationResult",
    "UniversalReactionType",
    "parse_formula",
    "validate_chemical_plausibility",
    "verify_mechanism_chemical_balance",
    "verify_reaction_atom_balance",
]
