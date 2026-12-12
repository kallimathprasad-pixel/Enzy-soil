"""
ES-SVE Gate 4: Enzyme Evidence & Substrate Specificity Audit
Verifies enzyme classifications, catalytic residues (M-CSA), mature sequence coordinates,
and distinguishes experimentally measured activity from homologous annotations.
"""

from __future__ import annotations
from typing import Dict, Any, List, Optional
from ..constants import (
    GATE_4_ENZYME_EVIDENCE,
    EVIDENCE_VERIFIED_EXPERIMENTAL,
    EVIDENCE_PUBLISHED_BIOCHEMICAL,
    EVIDENCE_COMPUTATIONALLY_SUPPORTED,
    EVIDENCE_UNVERIFIED
)
from ...catalytic_engine import catalytic_engine

class EnzymeEvidenceGate:
    """Gate 4: Audits enzyme-substrate biochemical evidence and catalytic residue integrity."""

    def evaluate_enzyme_evidence(
        self,
        enzyme_name: str,
        ec_number: str,
        target_pesticide: str,
        catalytic_residues: Optional[List[int]] = None,
        uniprot_accession: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Audits whether an enzyme has established activity against the target pesticide
        or represents a homologous / predicted candidate requiring experimental proof.
        """
        catalytic_residues = catalytic_residues or []
        profile = catalytic_engine.get_reference_profile(ec_number)

        is_curated = bool(profile.get("residues"))
        curated_positions = [r.get("mature_seq_pos") for r in profile.get("residues", []) if "mature_seq_pos" in r]

        # Check catalytic residues match
        residues_verified = True
        missing_residues = []
        if catalytic_residues and curated_positions:
            for r in catalytic_residues:
                if r not in curated_positions:
                    missing_residues.append(r)
            if missing_residues:
                residues_verified = False

        # Determine evidence level for specific pesticide (never trust quarantined stubs)
        from ...pesticide_catalog import get_catalog_entry, is_catalog_enzyme_verified
        cat_entry = get_catalog_entry(target_pesticide)
        is_known_pair = False
        if cat_entry and is_catalog_enzyme_verified(cat_entry):
            primary_enz = [e.lower() for e in cat_entry.get("primary_enzymes", [])]
            if any(ec_number in pe or enzyme_name.lower() in pe for pe in primary_enz):
                is_known_pair = True

        if is_known_pair and is_curated and residues_verified:
            tier = EVIDENCE_VERIFIED_EXPERIMENTAL
            notes = (
                f"Direct published evidence establishes {enzyme_name} (EC {ec_number}) as a competent "
                f"biocatalyst for {target_pesticide}. Catalytic residues {curated_positions} verified via M-CSA / PDB."
            )
        elif is_curated:
            tier = EVIDENCE_PUBLISHED_BIOCHEMICAL
            notes = (
                f"Enzyme family (EC {ec_number}) has characterized catalytic machinery for chemically related substrates, "
                f"but specific activity against {target_pesticide} represents a homologous computational prediction."
            )
        else:
            tier = EVIDENCE_COMPUTATIONALLY_SUPPORTED
            notes = (
                f"Enzyme {enzyme_name} (EC {ec_number}) lacks curated active-site experimental profiles. "
                f"Function against {target_pesticide} is an in silico hypothesis."
            )

        return {
            "gate": GATE_4_ENZYME_EVIDENCE,
            "status": "PASS" if residues_verified else "WARN",
            "is_verified": residues_verified,
            "enzyme_name": enzyme_name,
            "ec_number": ec_number,
            "uniprot_accession": uniprot_accession or profile.get("uniprot_accession"),
            "target_pesticide": target_pesticide,
            "catalytic_residues_verified": residues_verified,
            "catalytic_residues_matched": residues_verified,
            "curated_active_site_residues": curated_positions,
            "evidence_tier": tier,
            "is_known_pair": is_known_pair,
            "notes": notes
        }

enzyme_evidence_gate = EnzymeEvidenceGate()
