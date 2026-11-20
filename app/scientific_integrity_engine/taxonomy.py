"""
EnzySoil Scientific Integrity Engine — Core Taxonomy & Standards
Defines the mandatory 6-Tier Scientific Evidence Levels and 8 Scientific Status Codes.
Zero Fabrication Policy: Unsupported claims are rejected or flagged as uncomputed.
"""

from enum import Enum
from typing import List, Dict, Any

class EvidenceTier(str, Enum):
    EXPERIMENTALLY_VERIFIED = "EXPERIMENTALLY VERIFIED"      # Direct laboratory wet-lab evidence / crystal structure
    LITERATURE_SUPPORTED = "LITERATURE SUPPORTED"            # Peer-reviewed publication with verified PMID/DOI
    COMPUTATIONALLY_PREDICTED = "COMPUTATIONALLY PREDICTED"  # Rigorous computational tool execution (docking, MD, etc.)
    HYPOTHETICAL = "HYPOTHETICAL"                            # Scientifically plausible hypothesis lacking direct proof
    UNKNOWN = "UNKNOWN"                                      # Insufficient data
    INVALID = "INVALID"                                      # Chemically or biologically contradictory / fabricated

ALL_EVIDENCE_TIERS: List[str] = [
    EvidenceTier.EXPERIMENTALLY_VERIFIED.value,
    EvidenceTier.LITERATURE_SUPPORTED.value,
    EvidenceTier.COMPUTATIONALLY_PREDICTED.value,
    EvidenceTier.HYPOTHETICAL.value,
    EvidenceTier.UNKNOWN.value,
    EvidenceTier.INVALID.value,
]

class ScientificStatus(str, Enum):
    VERIFIED = "VERIFIED"
    NOT_COMPUTED_UNAVAILABLE = "NOT COMPUTED — REQUIRED TOOL UNAVAILABLE"
    REJECTED_UNSUPPORTED_CLAIMS = "REJECTED — UNSUPPORTED SCIENTIFIC CLAIMS"
    REJECTED_CHEMICAL_INCONSISTENCY = "REJECTED — CHEMICAL INCONSISTENCY"
    REJECTED_MASS_IMBALANCE = "REJECTED — STOICHIOMETRIC MASS IMBALANCE"
    REJECTED_CONTRADICTED = "REJECTED — CONTRADICTED BY EVIDENCE"
    REQUIRES_WET_LAB_CONFIRMATION = "REQUIRES EXPERIMENTAL VALIDATION"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT EVIDENCE"
