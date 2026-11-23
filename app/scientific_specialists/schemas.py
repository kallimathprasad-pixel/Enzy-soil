"""
Scientific Specialist Data Schemas — EnzySoil AI v3 (Part 3)
Defines strongly typed I/O schemas for all 16 specialized scientific expert modules.
Enforces 6-tier evidence grading:
  1. EXPERIMENTALLY_VERIFIED
  2. LITERATURE_SUPPORTED
  3. COMPUTATIONALLY_PREDICTED
  4. HYPOTHETICAL
  5. UNKNOWN
  6. INVALID
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class EvidenceTier(str, Enum):
    EXPERIMENTALLY_VERIFIED = "EXPERIMENTALLY_VERIFIED"
    LITERATURE_SUPPORTED = "LITERATURE_SUPPORTED"
    COMPUTATIONALLY_PREDICTED = "COMPUTATIONALLY_PREDICTED"
    HYPOTHETICAL = "HYPOTHETICAL"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"


# 1. Chemical Identification Specialist
@dataclass
class ChemicalIdentityRecord:
    compound_name: str
    cid: Optional[int] = None
    cas_number: Optional[str] = None
    molecular_formula: str = ""
    molecular_weight: Optional[float] = None
    canonical_smiles: str = ""
    isomeric_smiles: Optional[str] = None
    iupac_name: str = ""
    inchi: Optional[str] = None
    inchikey: Optional[str] = None
    synonyms: List[str] = field(default_factory=list)
    resolution_source: str = "Unresolved"  # PubChem REST | Local Catalog | Input
    evidence_tier: EvidenceTier = EvidenceTier.UNKNOWN
    is_valid_structure: bool = False


# 2. Cheminformatics Specialist
@dataclass
class CheminformaticsProfile:
    compound_name: str
    smiles: str
    molecular_formula: str
    detected_functional_groups: List[str] = field(default_factory=list)
    candidate_scissile_bonds: List[str] = field(default_factory=list)
    is_aromatic: bool = False
    ring_count: int = 0
    heteroatom_count: int = 0
    rotatable_bonds_count: int = 0
    logp: Optional[float] = None
    tpsa: Optional[float] = None
    h_bond_donors: int = 0
    h_bond_acceptors: int = 0
    stereocenters_count: int = 0
    reactivity_notes: List[str] = field(default_factory=list)


# 3. Pesticide Classification Specialist
@dataclass
class PesticideClassificationRecord:
    compound_name: str
    primary_class: str                      # e.g., Organophosphorus, Chloroacetanilide, s-Triazine
    subclass: str                           # e.g., Acyclic vinyl phosphate, Monochloroacetamide
    hrac_irac_frac_code: Optional[str] = None  # e.g., HRAC Group 15, IRAC 1B
    target_site: str = "Unknown"
    mechanism_class: str = "Unknown"
    classification_confidence: float = 0.0
    evidence_tier: EvidenceTier = EvidenceTier.UNKNOWN


# 4. Scientific Literature Researcher
@dataclass
class LiteraturePaperEntry:
    title: str
    authors: str = ""
    journal: str = ""
    year: Optional[int] = None
    pmid: Optional[str] = None
    doi: Optional[str] = None
    relevance_score: float = 0.0
    extracted_findings: List[str] = field(default_factory=list)
    evidence_tier: EvidenceTier = EvidenceTier.LITERATURE_SUPPORTED


@dataclass
class LiteratureResearchRecord:
    compound_name: str
    query_variants_used: List[str] = field(default_factory=list)
    total_papers_found: int = 0
    curated_papers: List[LiteraturePaperEntry] = field(default_factory=list)
    extracted_microbial_leads: List[str] = field(default_factory=list)
    extracted_enzymatic_leads: List[str] = field(default_factory=list)
    search_timestamp: str = ""


# 5. Environmental Chemistry Specialist
@dataclass
class EnvironmentalFateRecord:
    compound_name: str
    half_life_soil_days: Optional[float] = None
    half_life_range: str = "Unknown"
    koc_ml_g: Optional[float] = None
    water_solubility_mg_l: Optional[float] = None
    vapor_pressure_mpa: Optional[float] = None
    gus_leaching_index: Optional[float] = None
    soil_persistence_category: str = "Moderate"
    temperature_sensitivity_factor: float = 1.0
    ph_stability_range: str = "Stable pH 6-8"
    pedological_interpretation: str = ""


# 6. Microbial Biodegradation Specialist
@dataclass
class MicrobialIsolateEntry:
    scientific_name: str
    strain_designation: Optional[str] = None
    culture_collection_accession: Optional[str] = None
    isolation_source: str = "Soil / Rhizosphere"
    reported_degradation_percentage: Optional[float] = None
    timeframe_days: Optional[float] = None
    reported_enzymes: List[str] = field(default_factory=list)
    evidence_tier: EvidenceTier = EvidenceTier.LITERATURE_SUPPORTED
    source_citation: str = ""


@dataclass
class MicrobialCandidateRecord:
    compound_name: str
    documented_microorganisms: List[MicrobialIsolateEntry] = field(default_factory=list)
    recommended_expression_hosts: List[str] = field(default_factory=list)
    syntrophic_consortium_required: bool = False
    evidence_tier: EvidenceTier = EvidenceTier.UNKNOWN


# 7. Enzyme Discovery Specialist
@dataclass
class EnzymeDiscoveryEntry:
    enzyme_name: str
    ec_number: str
    uniprot_accession: Optional[str] = None
    pdb_id: Optional[str] = None
    organism_source: str = ""
    catalytic_mechanism: str = ""
    catalytic_residues_summary: str = ""
    cofactors: List[str] = field(default_factory=list)
    is_natural_wild_type: bool = True
    evidence_tier: EvidenceTier = EvidenceTier.UNKNOWN
    confidence_score: float = 0.0


@dataclass
class EnzymeDiscoveryRecord:
    compound_name: str
    primary_enzyme_candidates: List[EnzymeDiscoveryEntry] = field(default_factory=list)
    is_natural_enzyme_available: bool = False
    recommended_lead_enzyme: Optional[EnzymeDiscoveryEntry] = None
    evidence_tier: EvidenceTier = EvidenceTier.UNKNOWN


# 8. Protein Engineering Specialist
@dataclass
class ProposedMutation:
    original_residue: str
    position: int
    proposed_substitution: str
    mutation_code: str
    structural_context: str
    mechanistic_rationale: str
    supporting_literature: str
    predicted_stability_impact_kcal_mol: float = 0.0
    confidence: str = "Moderate"


@dataclass
class ProteinEngineeringRecord:
    target_enzyme_name: str
    scaffold_ec: str
    target_compound: str
    engineering_objective: str
    proposed_mutations: List[ProposedMutation] = field(default_factory=list)
    predicted_kcat_km_fold_change: Optional[float] = None
    evidence_tier: EvidenceTier = EvidenceTier.COMPUTATIONALLY_PREDICTED


# 9. De Novo Enzyme Design Specialist
@dataclass
class DeNovoDesignRecord:
    target_pesticide: str
    design_justified: bool
    justification_rationale: str
    designed_enzyme_name: str
    fold_architecture: str
    active_site_catalytic_center: str
    active_site_residues: List[int] = field(default_factory=list)
    mandatory_banner: str = "COMPUTATIONAL DESIGN PROPOSAL — EXPERIMENTALLY UNVALIDATED"
    natural_counterpart_recommendation: Optional[str] = None
    zero_fabrication_confirmed: bool = True


# 10. Protein Structure Validation Specialist
@dataclass
class StructureValidationRecord:
    enzyme_code: str
    has_experimental_pdb: bool = False
    pdb_id: Optional[str] = None
    resolution_angstroms: Optional[float] = None
    model_source: str = "AlphaFold2 / Homology / Not Available"
    catalytic_pocket_volume_angstrom3: Optional[float] = None
    active_site_geometry_consistent: bool = True
    fabricated_coordinates_detected: bool = False
    validation_status: str = "PASSED"


# 11. Molecular Docking Specialist
@dataclass
class DockingProvenanceRecord:
    compound_name: str
    docking_software: str = "NOT PERFORMED"
    binding_affinity_kcal_mol: Optional[float] = None
    estimated_kd_um: Optional[float] = None
    docking_status: str = "NOT COMPUTED — REQUIRED DOCKING TOOL UNAVAILABLE"
    docking_pose_summary: str = "Docking was not computed; no fabricated scores generated."
    zero_score_fabrication_confirmed: bool = True


# 12. Metabolic Pathway Specialist
@dataclass
class PathwayStepRecord:
    step_number: int
    step_title: str
    substrate_name: str
    substrate_smiles: Optional[str]
    product_name: str
    product_smiles: Optional[str]
    enzyme_name: str
    ec_number: str
    cofactors: List[str] = field(default_factory=list)
    reaction_mechanism: str = ""
    is_hypothetical: bool = False
    chemical_compatibility_verified: bool = True


@dataclass
class MetabolicPathwayRecord:
    compound_name: str
    pathway_name: str
    total_steps: int
    steps: List[PathwayStepRecord] = field(default_factory=list)
    toxic_intermediates_warning: Optional[str] = None
    mineralisation_claimed: bool = False
    mineralisation_evidence_valid: bool = False
    evidence_tier: EvidenceTier = EvidenceTier.HYPOTHETICAL


# 13. DNA and RNA Validation Specialist
@dataclass
class DNAConstructValidationRecord:
    enzyme_code: str
    host_organism: str
    promoter: str
    full_dna_sequence: str
    cds_length_bp: int
    gc_percent: float
    is_gc_balanced: bool
    has_in_frame_stop_codon: bool
    has_premature_stop_codon: bool
    forbidden_restriction_sites_detected: List[str] = field(default_factory=list)
    mrna_sequence: str = ""
    validation_passed: bool = True


# 14. Environmental Risk Specialist
@dataclass
class EnvironmentalRiskRecord:
    compound_name: str
    parent_toxicity_category: str
    groundwater_ubiquity_score: Optional[float] = None
    major_metabolites_assessed: List[str] = field(default_factory=list)
    metabolite_hazard_flags: List[str] = field(default_factory=list)
    ecotoxicity_concerns: List[str] = field(default_factory=list)
    field_remediation_guidelines: List[str] = field(default_factory=list)


# 15. Scientific Evidence Auditor
@dataclass
class EvidenceAuditRecord:
    target_compound: str
    overall_evidence_tier: EvidenceTier
    detected_contradictions: List[str] = field(default_factory=list)
    fabricated_claims_detected: List[str] = field(default_factory=list)
    claims_blocked_count: int = 0
    claims_passed_count: int = 0
    integrity_score: float = 1.0
    audit_passed: bool = True
    audit_summary: str = ""


# 16. Research Report Validator
@dataclass
class ValidatedResearchReport:
    report_id: str
    target_compound: str
    chemical_identity: ChemicalIdentityRecord
    classification: PesticideClassificationRecord
    environmental_fate: EnvironmentalFateRecord
    microbial_candidates: MicrobialCandidateRecord
    lead_enzyme: Optional[EnzymeDiscoveryEntry]
    de_novo_design: Optional[DeNovoDesignRecord]
    pathway: MetabolicPathwayRecord
    docking_provenance: DockingProvenanceRecord
    dna_construct: Optional[DNAConstructValidationRecord]
    evidence_audit: EvidenceAuditRecord
    executive_summary: str
    mandatory_disclaimers: List[str] = field(default_factory=list)
    report_approved: bool = True
