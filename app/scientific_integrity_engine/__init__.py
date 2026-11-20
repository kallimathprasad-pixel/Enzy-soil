"""
EnzySoil Scientific Integrity Engine (SIE) Package
Provides platform-wide scientific validation, zero-fabrication enforcement,
and rigorous provenance tracking across all EnzySoil AI computational pipelines.
"""

from .taxonomy import EvidenceTier, ScientificStatus, ALL_EVIDENCE_TIERS
from .structure_parser import MolecularStructureParser, calculate_formula_mw, parse_molecular_formula
from .chemical_identity_validator import ChemicalIdentityValidator
from .reaction_validator import ReactionValidator
from .metabolite_validator import MetaboliteValidator, MetaboliteTier
from .enzyme_evidence_validator import EnzymeEvidenceValidator, EnzymeEvidenceLevel
from .sequence_and_design_validator import SequenceAndDesignValidator, translate_dna, calculate_gc_content
from .computational_provenance_registry import ComputationalProvenanceRegistry
from .pathway_and_mineralisation_validator import PathwayAndMineralisationValidator
from .citation_validator import CitationValidator
from .environmental_feasibility_engine import EnvironmentalFeasibilityEngine
from .central_integrity_gate import CentralScientificIntegrityGate

scientific_integrity_gate = CentralScientificIntegrityGate()

__all__ = [
    "EvidenceTier",
    "ScientificStatus",
    "ALL_EVIDENCE_TIERS",
    "MolecularStructureParser",
    "calculate_formula_mw",
    "parse_molecular_formula",
    "ChemicalIdentityValidator",
    "ReactionValidator",
    "MetaboliteValidator",
    "MetaboliteTier",
    "EnzymeEvidenceValidator",
    "EnzymeEvidenceLevel",
    "SequenceAndDesignValidator",
    "translate_dna",
    "calculate_gc_content",
    "ComputationalProvenanceRegistry",
    "PathwayAndMineralisationValidator",
    "CitationValidator",
    "EnvironmentalFeasibilityEngine",
    "CentralScientificIntegrityGate",
    "scientific_integrity_gate"
]
