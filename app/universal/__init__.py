"""
EnzySoil AI — Universal Engine Package
Provides universal enzyme discovery, de novo design, and sequence validation services.
"""

from .enzyme_discovery_service import EvidenceCategory, EnzymeCandidate, discover_enzymes
from .denovo_design_service import DeNovoDesignProposal, design_enzyme
from .sequence_validator import SequenceValidationResult, validate_sequence

__all__ = [
    "EvidenceCategory",
    "EnzymeCandidate",
    "discover_enzymes",
    "DeNovoDesignProposal",
    "design_enzyme",
    "SequenceValidationResult",
    "validate_sequence",
]
