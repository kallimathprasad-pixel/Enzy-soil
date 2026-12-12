"""
EnzySoil AI v3 — Discovery-to-Design Automatic Decision Controller (Part 4)

Enforces strict four-case scientific routing:
  - Case A: Direct experimental verified natural enzyme -> Natural Enzyme Discovery tab
  - Case B: Related-substrate / biologically plausible / plant-safener gap -> Discovery tab + gap explanation + optional engineering/de novo path
  - Case C: Broad successful search yields ZERO suitable natural enzymes -> Exact notification + AUTOMATIC switch to De Novo Enzyme Design tab
  - Case D: Critical DB failure OR incomplete/unresolved chemistry -> Exact string "INSUFFICIENT EVIDENCE — NATURAL ENZYME AVAILABILITY CANNOT BE DETERMINED." (NO false De Novo transition)
"""

from __future__ import annotations

from typing import List, Optional
from .evidence_models import (
    CASE_C_NOTIFICATION,
    CASE_D_NOTIFICATION,
    CandidateClass6,
    ChemicalVerificationResult,
    DecisionCase,
    DiscoveryDecisionResult,
    DiscoverySearchAudit,
    NaturalEnzyme15FieldCard,
)


def evaluate_discovery_decision(
    chemical_verification: ChemicalVerificationResult,
    search_audit: DiscoverySearchAudit,
    candidates: List[NaturalEnzyme15FieldCard],
    rejected_candidates: Optional[List[NaturalEnzyme15FieldCard]] = None,
) -> DiscoveryDecisionResult:
    rejected_candidates = rejected_candidates or []
    name = chemical_verification.resolved_name or chemical_verification.query

    # Gate 1: Ambiguous chemical identity -> Case D
    if not chemical_verification.is_verified:
        return DiscoveryDecisionResult(
            decision_case=DecisionCase.CASE_D_INSUFFICIENT_EVIDENCE,
            active_tab="discovery",
            auto_open_denovo=False,
            natural_enzyme_available=False,
            banner_title=CASE_D_NOTIFICATION,
            banner_message=(
                f"{CASE_D_NOTIFICATION} Chemical verification failed for '{chemical_verification.query}': "
                f"{'; '.join(chemical_verification.ambiguity_reasons) or 'unresolved structure/formula'}. "
                "Cannot determine natural enzyme availability or initiate valid de novo design without verified target structure."
            ),
            evidence_gap_summary="Unresolved or ambiguous target chemical identity (Part 1A halt).",
            next_actions=[
                "Provide exact IUPAC name, CAS number, PubChem CID, or canonical SMILES.",
                "Re-run chemical verification before querying biological databases.",
            ],
            allow_manual_denovo_engineering=False,
        )

    direct_verified = [
        c for c in candidates
        if c.classification_6 == CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE
    ]
    related_or_plausible = [
        c for c in candidates
        if c.classification_6 in (
            CandidateClass6.EXPERIMENTALLY_VERIFIED_FOR_RELATED_SUBSTRATE,
            CandidateClass6.BIOLOGICALLY_PLAUSIBLE_CANDIDATE,
        )
    ]

    # Case A: Direct experimental evidence for target substrate
    if direct_verified:
        lead = direct_verified[0]
        return DiscoveryDecisionResult(
            decision_case=DecisionCase.CASE_A_NATURAL_VERIFIED,
            active_tab="discovery",
            auto_open_denovo=False,
            natural_enzyme_available=True,
            banner_title=f"Natural Enzyme Identified — {lead.enzyme_name}",
            banner_message=(
                f"Experimentally supported natural biocatalyst found for {name}: {lead.enzyme_name} "
                f"(UniProt: {lead.uniprot_accession or 'N/A'}, Organism: {lead.organism_and_strain}). "
                "Inspect catalytic mechanism, kinetics provenance, and 14-factor rate optimization below; "
                "protein engineering / de novo exploration remains optionally available."
            ),
            evidence_gap_summary=None,
            next_actions=[
                "Inspect 15-field natural enzyme dossier and primary experimental literature.",
                "Review 14-factor Scientific Reaction-Rate Improvement Engine recommendations.",
                "Optionally open De Novo / Protein Engineering tab to design improved variants.",
            ],
            allow_manual_denovo_engineering=True,
        )

    # Case B: Related-substrate / biologically plausible / plant-safener exclusion gap
    if related_or_plausible:
        lead = related_or_plausible[0]
        gap = (
            lead.evidence_gap
            or lead.rejection_or_downgrade_reason
            or "Related enzyme/homolog identified, but direct purified-enzyme kinetics on exact target substrate are lacking."
        )
        return DiscoveryDecisionResult(
            decision_case=DecisionCase.CASE_B_RELATED_GAP,
            active_tab="discovery",
            auto_open_denovo=False,
            natural_enzyme_available=False,
            banner_title="Related Candidate Enzyme Identified — Direct Evidence Gap",
            banner_message=(
                f"Found candidate '{lead.enzyme_name}' ({lead.classification_6.value}), "
                f"but direct experimental proof for bacterial degradation of {name} is incomplete: {gap} "
                "Use protein engineering / substrate-specificity testing or switch manually to De Novo Design."
            ),
            evidence_gap_summary=gap,
            next_actions=[
                "Inspect candidate evidence gap and limitations before assuming target activity.",
                "Test wild-type candidate on target substrate via HPLC/LC-MS or engineer active-site pocket.",
                "Optionally launch De Novo Enzyme Design tab to explore scaffold adaptation.",
            ],
            allow_manual_denovo_engineering=True,
        )

    # Critical check before Case C: Were critical databases actually searched successfully?
    # Note: Even if plant safener was rejected or only abiotic/consortium disappearance existed,
    # we can ONLY claim "no suitable natural enzyme exists" (Case C) when search_complete_enough_for_negative_claim is True.
    if not search_audit.search_complete_enough_for_negative_claim:
        failed_list = ", ".join(search_audit.critical_failures) or "critical scientific databases"
        plant_note = ""
        if rejected_candidates:
            plant_note = (
                f" Note: {len(rejected_candidates)} candidate record(s) were rejected during filtering "
                f"(e.g. {rejected_candidates[0].rejection_or_downgrade_reason or 'insufficient direct evidence'})."
            )
        return DiscoveryDecisionResult(
            decision_case=DecisionCase.CASE_D_INSUFFICIENT_EVIDENCE,
            active_tab="discovery",
            auto_open_denovo=False,
            natural_enzyme_available=False,
            banner_title=CASE_D_NOTIFICATION,
            banner_message=(
                f"{CASE_D_NOTIFICATION} Search coverage incomplete ({int(search_audit.source_coverage_ratio * 100)}% critical sources reached; "
                f"unavailable/failed: {failed_list}). EnzySoil refuses to falsely claim no natural enzyme exists "
                f"or trigger automatic de novo transition until database searches succeed.{plant_note}"
            ),
            evidence_gap_summary=f"Database availability / search coverage failure: {failed_list}",
            next_actions=[
                "Verify internet / API connectivity to PubMed, Europe PMC, UniProt, and Rhea.",
                "Re-run multi-source discovery once external endpoints are reachable.",
                "De Novo tab remains manually accessible for exploratory hypothesis drafting only.",
            ],
            allow_manual_denovo_engineering=True,
        )

    # Case C: Broad, complete, successful search confirmed zero suitable natural enzymes
    rejected_summary = ""
    if rejected_candidates:
        reasons = [r.rejection_or_downgrade_reason or r.evidence_tier_7.value for r in rejected_candidates]
        rejected_summary = f" Screened & rejected {len(rejected_candidates)} inadequate candidate(s): {'; '.join(reasons[:2])}."

    return DiscoveryDecisionResult(
        decision_case=DecisionCase.CASE_C_NO_NATURAL_FOUND,
        active_tab="denovo-lab",
        auto_open_denovo=True,
        natural_enzyme_available=False,
        banner_title="Automatic Transition to De Novo Enzyme Design (Case C)",
        banner_message=(
            f"{CASE_C_NOTIFICATION} Searched {search_audit.successful_sources}/{search_audit.total_sources} scientific sources "
            f"(100% critical source coverage) for {name} and found zero experimentally verified or suitable natural biocatalysts."
            f"{rejected_summary}"
        ),
        evidence_gap_summary=(
            f"Broad search across PubMed, Europe PMC, UniProt, Rhea, M-CSA, KEGG, and RCSB PDB yielded zero suitable natural enzymes for {name}."
        ),
        next_actions=[
            "Review Natural Enzyme Discovery search audit & exclusion rationale in Tab 1.",
            "Execute Stage 1–9 De Novo Enzyme Design workflow in Tab 2.",
            "Install required external modeling tools (RFdiffusion, ProteinMPNN, ESMFold/AlphaFold, AutoDock Vina) for physical 3D execution.",
        ],
        allow_manual_denovo_engineering=True,
    )
