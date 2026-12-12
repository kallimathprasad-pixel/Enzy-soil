"""
EnzySoil AI — Staging Engine Strongly-Typed Scientific Evidence Schemas
========================================================================
Defines the typed evidence records exchanged between all 10 specialized agents.
Complies strictly with Part 4 & Part 5 of the Master Project Instruction.
"""
from enum import Enum
import re
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, model_validator


_COMPUTATIONAL_MARKERS = (
    "computational",
    "homology",
    "in silico",
    "predicted",
    "prediction",
    "docking",
    "hypothetical",
    "de novo",
    "theozyme",
)

_UNSUPPORTED_SOURCE_MARKERS = (
    "hypothetical",
    "unavailable",
    "missing",
    "unknown",
    "unverified",
    "none",
    "n/a",
    "tbd",
    "placeholder",
    "fabricated",
)

_FABRICATED_ID_MARKERS = (
    "fake",
    "fabricated",
    "dummy",
    "hallucinated",
    "placeholder",
    "example",
    "0000/fake",
)

_PLANT_OR_NON_BACTERIAL_MARKERS = (
    "eukaryota",
    "plant",
    "zea mays",
    "maize",
    "arabidopsis",
    "oryza",
    "glycine max",
    "fungi",
    "animalia",
    "mammalia",
)

_VALID_ID_PATTERNS = (
    re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$"),
    re.compile(r"^(?:PMID:?\s*)?\d{4,10}$", re.IGNORECASE),
    re.compile(r"^[A-NR-Z][0-9][A-Z0-9]{3}[0-9](?:[A-Z0-9]{4}[0-9])?$|^[OPQ][0-9][A-Z0-9]{3}[0-9]$"),
    re.compile(r"^[1-9][A-Za-z0-9]{3}$"),
    re.compile(r"^(?:EC\s*)?\d+(?:\.(?:\d+|-)){3}$", re.IGNORECASE),
)

_STANDARD_COMPUTATIONAL_DISCLAIMER = (
    "Computational prediction / hypothesis only; not experimentally validated."
)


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
    status: Optional[EvidenceStatus] = Field(None, description="Explicit scientific evidence classification")
    independent_corroboration_status: str = Field("SINGLE_SOURCE", description="SINGLE_SOURCE, CORROBORATED, or UNCORROBORATED")
    contradictory_evidence: List[str] = Field(default_factory=list, description="Any detected opposing peer-reviewed evidence")
    verification_result: ChallengerVerdict = Field(ChallengerVerdict.PENDING, description="Verdict from Independent Challenger")
    confidence_score: float = Field(0.0, ge=0.0, le=1.0, description="Calibrated confidence score (never subjective probability)")
    limitations: str = Field("None documented", description="Explicit caveats and uncertainties")

    def has_fabricated_identifier(self) -> bool:
        raw_id = (self.doi_or_accession or "").strip()
        if not raw_id:
            return False
        low = raw_id.lower()
        if any(m in low for m in _FABRICATED_ID_MARKERS):
            return True
        if raw_id.startswith("10.") and not _VALID_ID_PATTERNS[0].match(raw_id):
            return True
        return False

    def has_valid_source(self) -> bool:
        src = (self.supporting_source or "").strip().lower()
        if not src:
            return False
        if any(tok == src or tok in src for tok in _UNSUPPORTED_SOURCE_MARKERS):
            return False
        if self.has_fabricated_identifier():
            return False
        if self.doi_or_accession and self.doi_or_accession.strip():
            ident = self.doi_or_accession.strip()
            if not any(p.match(ident) for p in _VALID_ID_PATTERNS) and len(ident) < 4:
                return False
        return True

    @model_validator(mode="after")
    def _validate_claim_integrity(self) -> "ClaimEvidenceRecord":
        src_lower = (self.supporting_source or "").strip().lower()
        ev_lower = (self.evidence_type or "").strip().lower()
        missing_or_unsupported = (not src_lower) or any(
            tok == src_lower or tok in src_lower for tok in _UNSUPPORTED_SOURCE_MARKERS
        )
        fabricated_id = self.has_fabricated_identifier()
        is_computational = (
            self.source_provenance == ProvenanceType.COMPUTATIONAL_PREDICTION
            or any(m in ev_lower for m in _COMPUTATIONAL_MARKERS)
        )
        is_hypothesis = (
            self.source_provenance == ProvenanceType.DE_NOVO_HYPOTHESIS
            or "hypothes" in ev_lower
            or "hypothes" in src_lower
        )

        # Resolve status if omitted without ever auto-promoting unverified/computational claims.
        if self.status is None:
            if fabricated_id or self.verification_result == ChallengerVerdict.REJECTED:
                self.status = EvidenceStatus.REJECTED
            elif self.contradictory_evidence:
                self.status = EvidenceStatus.CONTRADICTORY
            elif missing_or_unsupported:
                self.status = EvidenceStatus.UNVERIFIED
            elif is_hypothesis:
                self.status = EvidenceStatus.HYPOTHESIS
            elif is_computational:
                self.status = EvidenceStatus.COMPUTATIONALLY_EVALUATED
            elif self.source_provenance in (
                ProvenanceType.PRIMARY_EXPERIMENTAL,
                ProvenanceType.DATABASE_CURATED,
                ProvenanceType.REVIEW_SUMMARY,
            ):
                self.status = EvidenceStatus.EVIDENCE_SUPPORTED
            else:
                self.status = EvidenceStatus.UNVERIFIED

        # Enforce strict gate on EXPERIMENTALLY_VALIDATED.
        if self.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED:
            has_primary_ref = bool(
                (self.doi_or_accession and self.doi_or_accession.strip())
                or (self.relevant_passage and self.relevant_passage.strip())
            )
            valid_for_exp = (
                self.source_provenance == ProvenanceType.PRIMARY_EXPERIMENTAL
                and not missing_or_unsupported
                and not fabricated_id
                and not is_computational
                and not is_hypothesis
                and self.verification_result != ChallengerVerdict.REJECTED
                and not self.contradictory_evidence
                and has_primary_ref
            )
            if not valid_for_exp:
                reason = (
                    "Claim marked EXPERIMENTALLY_VALIDATED lacks verified primary experimental "
                    "provenance or relies on missing/computational/fabricated evidence."
                )
                self.verification_result = ChallengerVerdict.REJECTED
                if reason not in self.contradictory_evidence:
                    self.contradictory_evidence.append(reason)
                if fabricated_id or missing_or_unsupported:
                    self.status = EvidenceStatus.REJECTED
                elif is_hypothesis:
                    self.status = EvidenceStatus.HYPOTHESIS
                elif is_computational:
                    self.status = EvidenceStatus.COMPUTATIONALLY_EVALUATED
                else:
                    self.status = EvidenceStatus.UNVERIFIED
                self.confidence_score = min(self.confidence_score, 0.35)

        if fabricated_id:
            self.status = EvidenceStatus.REJECTED
            self.verification_result = ChallengerVerdict.REJECTED
            self.confidence_score = 0.0

        # Ensure computational / hypothetical claims always carry explicit caveats.
        lim_lower = (self.limitations or "").lower()
        if self.status in (EvidenceStatus.HYPOTHESIS, EvidenceStatus.COMPUTATIONALLY_EVALUATED):
            if not any(k in lim_lower for k in ("experimental", "hypothesis", "prediction", "unverified", "not validated")):
                prefix = f"{self.limitations.strip()} " if self.limitations and self.limitations != "None documented" else ""
                self.limitations = f"{prefix}{_STANDARD_COMPUTATIONAL_DISCLAIMER}".strip()
        elif self.status in (EvidenceStatus.UNVERIFIED, EvidenceStatus.REJECTED):
            self.confidence_score = min(self.confidence_score, 0.45 if self.status == EvidenceStatus.UNVERIFIED else 0.0)
            if not self.limitations or self.limitations == "None documented":
                self.limitations = "Insufficient verified experimental support; claim blocked or unverified."

        return self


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

    @model_validator(mode="after")
    def _validate_citation(self) -> "LiteratureEvidenceRecord":
        raw_doi = (self.doi or "").strip()
        low = raw_doi.lower()
        if any(m in low for m in _FABRICATED_ID_MARKERS) or (raw_doi.startswith("10.") and not _VALID_ID_PATTERNS[0].match(raw_doi)):
            self.verified_online = False
            self.relevance_score = 0.0
            if not self.citation_validity_note:
                self.citation_validity_note = f"Invalid or fabricated citation identifier: '{raw_doi}'"
        return self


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
    is_bacterial_soil_degrader: Optional[bool] = None
    uniprot_accession: Optional[str] = None
    pdb_id: Optional[str] = None
    ec_number: Optional[str] = None
    demonstrated_substrate: str
    is_exact_substrate_match: bool = False
    reaction_catalyzed: str = ""
    degradation_scope: str = "Initial biotransformation step only (complete mineralisation not established)"
    wild_type_sequence: str = ""
    sequence_length: int = 0
    catalytic_residues: List[Dict[str, str]] = Field(default_factory=list)
    experimental_evidence_level: str = "Homology"
    status: Optional[EvidenceStatus] = None
    km_umol: Optional[float] = None
    kcat_s_inv: Optional[float] = None
    literature_citations: List[LiteratureEvidenceRecord] = Field(default_factory=list)
    claim_record: Optional[ClaimEvidenceRecord] = None

    @model_validator(mode="after")
    def _validate_candidate_integrity(self) -> "NaturalEnzymeCandidate":
        tax_blob = f"{self.taxonomy_domain} {self.organism} {self.enzyme_name}".lower()
        if self.is_bacterial_soil_degrader is None:
            if any(m in tax_blob for m in _PLANT_OR_NON_BACTERIAL_MARKERS):
                self.is_bacterial_soil_degrader = False
            elif "bacteria" in (self.taxonomy_domain or "").lower():
                self.is_bacterial_soil_degrader = True
            else:
                self.is_bacterial_soil_degrader = False

        ev_lower = (self.experimental_evidence_level or "").lower()
        is_comp_or_homology = any(m in ev_lower for m in _COMPUTATIONAL_MARKERS)
        has_fabricated_citation = any(
            "invalid or fabricated" in (c.citation_validity_note or "").lower()
            for c in self.literature_citations
        )
        has_claim_rejection = (
            self.claim_record is not None
            and self.claim_record.status in (EvidenceStatus.REJECTED, EvidenceStatus.UNVERIFIED)
        )
        has_direct_exp = (
            "experiment" in ev_lower
            and not is_comp_or_homology
            and self.is_exact_substrate_match
            and not has_fabricated_citation
            and not has_claim_rejection
            and bool(
                self.literature_citations
                or (self.claim_record is not None and self.claim_record.has_valid_source())
            )
        )

        if self.status is None:
            if has_fabricated_citation or has_claim_rejection:
                self.status = EvidenceStatus.REJECTED
            elif is_comp_or_homology:
                self.status = EvidenceStatus.COMPUTATIONALLY_EVALUATED
            elif not self.is_exact_substrate_match:
                self.status = EvidenceStatus.UNVERIFIED
            elif has_direct_exp:
                self.status = EvidenceStatus.EVIDENCE_SUPPORTED
            else:
                self.status = EvidenceStatus.UNVERIFIED

        if self.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED and not has_direct_exp:
            self.status = (
                EvidenceStatus.REJECTED
                if has_fabricated_citation or has_claim_rejection
                else (
                    EvidenceStatus.COMPUTATIONALLY_EVALUATED
                    if is_comp_or_homology
                    else EvidenceStatus.UNVERIFIED
                )
            )
        return self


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
    status: Optional[EvidenceStatus] = None
    claim_record: Optional[ClaimEvidenceRecord] = None

    @model_validator(mode="after")
    def _validate_mechanism_status(self) -> "CatalyticMechanismRecord":
        if self.status is None:
            self.status = (
                EvidenceStatus.EVIDENCE_SUPPORTED
                if self.is_experimentally_supported
                else EvidenceStatus.HYPOTHESIS
            )
        if not self.is_experimentally_supported and self.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED:
            self.status = EvidenceStatus.HYPOTHESIS
        return self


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

    @model_validator(mode="after")
    def _validate_engineered_status(self) -> "EngineeredEnzymeProposal":
        if self.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED:
            self.status = EvidenceStatus.COMPUTATIONALLY_EVALUATED
        return self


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

    @model_validator(mode="after")
    def _validate_denovo_status(self) -> "DeNovoDesignRecord":
        if self.status == EvidenceStatus.EXPERIMENTALLY_VALIDATED:
            self.status = EvidenceStatus.HYPOTHESIS
        return self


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

    def is_approved(self) -> bool:
        return self.final_certification in ("CERTIFIED", "CONDITIONALLY_APPROVED") and self.claims_rejected_count == 0

    @model_validator(mode="after")
    def _enforce_rejection_on_defects(self) -> "ChallengerAuditReport":
        if (
            self.claims_rejected_count > 0
            or self.fabricated_citations_detected
            or self.invalid_accessions_detected
            or self.chemical_inconsistencies
        ):
            self.final_certification = "REJECTED"
        return self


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
    provider_info: Dict[str, Any] = Field(default_factory=list)
    confidence_tier: str = "MEDIUM"
    limitations: List[str] = Field(default_factory=list)
    execution_time_seconds: float = 0.0

    @model_validator(mode="after")
    def _enforce_gate_block(self) -> "ResearchSynthesisRecord":
        if self.challenger_audit.final_certification == "REJECTED":
            self.confidence_tier = "REJECTED"
            block_msg = (
                "REPORT BLOCKED BY SCIENTIFIC CHALLENGER: one or more claims were rejected "
                "or lacked valid experimental/chemical support."
            )
            if block_msg not in self.limitations:
                self.limitations.insert(0, block_msg)
        return self
