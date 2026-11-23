"""
EnzySoil AI — Staging Engine Strongly-Typed Scientific Evidence Schemas
========================================================================
Defines the typed evidence records exchanged between all 10 specialized agents.
Complies strictly with Part 4 & Part 5 of the Master Project Instruction.
"""
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class EvidenceStatus(str, Enum):
    HYPOTHESIS = "HYPOTHESIS"
    UNVERIFIED = "UNVERIFIED"
    COMPUTATIONALLY_EVALUATED = "COMPUTATIONALLY_EVALUATED"
    EVIDENCE_SUPPORTED = "EVIDENCE_SUPPORTED"
    CONTRADICTORY = "CONTRADICTORY"
    REJECTED = "REJECTED"
    EXPERIMENTALLY_VALIDATED = "EXPERIMENTALLY_VALIDATED"


class ChallengerVerdict(str, Enum):
    APPROVED = "APPROVED"
    WARNED = "WARNED"
    REJECTED = "REJECTED"
    PENDING = "PENDING"


class ProvenanceType(str, Enum):
    PRIMARY_EXPERIMENTAL = "PRIMARY_EXPERIMENTAL"
    DATABASE_CURATED = "DATABASE_CURATED"
    REVIEW_SUMMARY = "REVIEW_SUMMARY"
    COMPUTATIONAL_PREDICTION = "COMPUTATIONAL_PREDICTION"
    DE_NOVO_HYPOTHESIS = "DE_NOVO_HYPOTHESIS"


class ClaimEvidenceRecord(BaseModel):
    """
    Every important scientific assertion carries this traceable claim record.
    """
    claim_id: str = Field(..., description="Deterministic SHA-256 hash of claim contents")
    claim_type: str = Field(..., description="e.g. chemical_identity, substrate_activity, catalytic_residue, pathway_step")
    claim_description: str = Field(..., description="Clear, testable scientific statement")
    supporting_source: str = Field(..., description="DOI, UniProt accession, PDB ID, or algorithmic reference")
    source_url: Optional[str] = Field(None, description="Authoritative HTTPS link")
    doi_or_accession: Optional[str] = Field(None, description="Standardized DOI or database accession")
    evidence_type: str = Field(..., description="Crystallography, mutagenesis, spectrophotometric assay, sequence homology, etc.")
    retrieval_date: str = Field(..., description="ISO 8601 retrieval date")
    relevant_passage: Optional[str] = Field(None, description="Supporting excerpt or empirical metric from source")
    source_provenance: ProvenanceType = Field(ProvenanceType.COMPUTATIONAL_PREDICTION, description="Primary vs secondary vs computational")
    independent_corroboration_status: str = Field("SINGLE_SOURCE", description="SINGLE_SOURCE, CORROBORATED, or UNCORROBORATED")
    contradictory_evidence: List[str] = Field(default_factory=list, description="Any detected opposing peer-reviewed evidence")
    verification_result: ChallengerVerdict = Field(ChallengerVerdict.PENDING, description="Verdict from Independent Challenger")
    confidence_score: float = Field(0.0, ge=0.0, le=1.0, description="Calibrated confidence score (never subjective probability)")
    limitations: str = Field("None documented", description="Explicit caveats and uncertainties")


class LiteratureEvidenceRecord(BaseModel):
    """
    Peer-reviewed literature citation with verified DOI.
    """
    doi: str
    title: str
    authors: List[str] = Field(default_factory=list)
    journal: str = ""
    year: Optional[int] = None
    abstract: str = ""
    relevance_score: float = 0.0
    is_primary_source: bool = True
    verified_online: bool = False
    citation_validity_note: str = ""


class ChemicalStructureRecord(BaseModel):
    """
    Cheminformatics representation of pesticide query.
    """
    compound_name: str
    molecular_formula: str
    smiles: str
    inchi: Optional[str] = None
    inchikey: Optional[str] = None
    iupac_name: Optional[str] = None
    molecular_weight: float = 0.0
    chemical_family: str = "Unknown"
    scissile_bonds: List[Dict[str, Any]] = Field(default_factory=list)
    functional_groups: List[str] = Field(default_factory=list)
    chiral_centers_count: int = 0
    logp: Optional[float] = None
    tpsa: Optional[float] = None
    is_chemically_valid: bool = True
    validation_errors: List[str] = Field(default_factory=list)


class NaturalEnzymeCandidate(BaseModel):
    """
    Discovered natural wild-type enzyme candidate.
    """
    candidate_id: str
    enzyme_name: str
    organism: str
    taxonomy_domain: str = "Bacteria"
    uniprot_accession: Optional[str] = None
    pdb_id: Optional[str] = None
    ec_number: Optional[str] = None
    demonstrated_substrate: str
    is_exact_substrate_match: bool = False
    reaction_catalyzed: str = ""
    wild_type_sequence: str = ""
    sequence_length: int = 0
    catalytic_residues: List[Dict[str, str]] = Field(default_factory=list)
    experimental_evidence_level: str = "Homology"
    km_umol: Optional[float] = None
    kcat_s_inv: Optional[float] = None
    literature_citations: List[LiteratureEvidenceRecord] = Field(default_factory=list)
    claim_record: Optional[ClaimEvidenceRecord] = None


class CatalyticMechanismRecord(BaseModel):
    """
    Enzymatic reaction mechanism detailing scissile bond cleavage.
    """
    mechanism_id: str
    target_bond: str
    reaction_type: str  # Hydrolysis, Oxidation, Dehalogenation, etc.
    catalytic_residues_with_roles: List[Dict[str, str]] = Field(default_factory=list)
    electron_flow_steps: List[str] = Field(default_factory=list)
    cofactors: List[str] = Field(default_factory=list)
    predicted_intermediates: List[str] = Field(default_factory=list)
    terminal_products: List[str] = Field(default_factory=list)
    is_experimentally_supported: bool = False
    claim_record: Optional[ClaimEvidenceRecord] = None


class EngineeredEnzymeProposal(BaseModel):
    """
    Rational mutagenesis proposal for wild-type enzyme optimization.
    """
    design_id: str
    parent_accession: str
    parent_organism: str
    mutations_proposed: List[str] = Field(default_factory=list)  # e.g. ["L272A", "I106V"]
    structural_rationale: str
    predicted_delta_delta_g: Optional[float] = None
    active_site_volume_change_a3: Optional[float] = None
    target_soil_ph: float = 7.0
    engineered_sequence: str = ""
    cai_score: float = 0.0
    status: EvidenceStatus = EvidenceStatus.COMPUTATIONALLY_EVALUATED
    claim_record: Optional[ClaimEvidenceRecord] = None


class DeNovoDesignRecord(BaseModel):
    """
    De novo designed enzyme scaffold and expression construct.
    """
    design_id: str
    target_transformation: str
    scissile_bond: str
    theozyme_residues: List[Dict[str, str]] = Field(default_factory=list)
    scaffold_family: str  # TIM barrel, alpha/beta hydrolase, etc.
    protein_sequence: str
    sequence_length: int
    host_chassis: str  # P. putida, C. necator, E. coli, etc.
    optimized_dna_sequence: str
    cai_score: float
    gc_content_pct: float
    cloning_primers: Dict[str, str] = Field(default_factory=dict)
    restriction_sites_screened: List[str] = Field(default_factory=list)
    tools_executed: List[str] = Field(default_factory=list)
    tools_unavailable: List[str] = Field(default_factory=list)
    status: EvidenceStatus = EvidenceStatus.HYPOTHESIS
    claim_record: Optional[ClaimEvidenceRecord] = None


class ChallengerAuditReport(BaseModel):
    """
    Audit output produced by the Independent Scientific Verification Challenger.
    """
    audit_id: str
    timestamp: str
    claims_evaluated_count: int = 0
    claims_approved_count: int = 0
    claims_warned_count: int = 0
    claims_rejected_count: int = 0
    fabricated_citations_detected: List[str] = Field(default_factory=list)
    invalid_accessions_detected: List[str] = Field(default_factory=list)
    chemical_inconsistencies: List[str] = Field(default_factory=list)
    contradictions_detected: List[str] = Field(default_factory=list)
    final_certification: str = "PENDING"  # CERTIFIED, CONDITIONALLY_APPROVED, REJECTED
    certification_notes: str = ""


class ResearchSynthesisRecord(BaseModel):
    """
    Final certified research response generated by the staging AI engine.
    """
    task_id: str
    pesticide: ChemicalStructureRecord
    natural_enzymes: List[NaturalEnzymeCandidate] = Field(default_factory=list)
    mechanisms: List[CatalyticMechanismRecord] = Field(default_factory=list)
    engineered_proposals: List[EngineeredEnzymeProposal] = Field(default_factory=list)
    de_novo_designs: List[DeNovoDesignRecord] = Field(default_factory=list)
    challenger_audit: ChallengerAuditReport
    provider_info: Dict[str, Any] = Field(default_factory=dict)
    confidence_tier: str = "MEDIUM"
    limitations: List[str] = Field(default_factory=list)
    execution_time_seconds: float = 0.0
