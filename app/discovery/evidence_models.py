"""
Structured scientific evidence models for Natural Enzyme Discovery,
7-Tier Evidence Filtering, 6-Class Candidate Classification,
15-Field Natural Enzyme Presentation, Rate Improvement, and Decision Cases A-D.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional


CASE_C_NOTIFICATION = (
    "No suitable verified natural enzyme found across searched scientific databases; "
    "automatically transitioning to the De Novo Enzyme Design workflow."
)
CASE_D_NOTIFICATION = "INSUFFICIENT EVIDENCE — NATURAL ENZYME AVAILABILITY CANNOT BE DETERMINED."


class ProvenanceLabel(str, Enum):
    EXPERIMENTAL_EVIDENCE = "EXPERIMENTAL EVIDENCE"
    CURATED_DATABASE_EVIDENCE = "CURATED DATABASE EVIDENCE"
    COMPUTATIONAL_PREDICTION = "COMPUTATIONAL PREDICTION"
    ENGINEERING_HYPOTHESIS = "ENGINEERING HYPOTHESIS"
    UNKNOWN = "UNKNOWN"
    CONTRADICTED = "CONTRADICTED"


class EvidenceTier7(str, Enum):
    """Part 1C: Strict 7-tier scientific evidence hierarchy."""
    TIER_1_PRIMARY_EXPERIMENTAL = "Tier 1 — Primary Experimental Evidence (Purified Enzyme / Recombinant Assay / Mutagenesis)"
    TIER_2_REPRODUCIBLE_BIOCHEMICAL = "Tier 2 — Reproducible Biochemical Characterisation (Stoichiometry & Substrate-Product Proof)"
    TIER_3_CURATED_ENZYME_DB = "Tier 3 — Curated Enzyme Databases (UniProt Reviewed / Rhea / M-CSA / BRENDA)"
    TIER_4_EXPERIMENTAL_STRUCTURE = "Tier 4 — Experimental Structural Evidence (X-ray Crystallography / Cryo-EM PDB)"
    TIER_5_SECONDARY_REVIEW = "Tier 5 — Secondary Reviews / Compilations (Insufficient Alone for Experimental Claim)"
    TIER_6_COMPUTATIONAL_PREDICTION = "Tier 6 — Computational Predictions / Homology Annotation Transfer"
    TIER_7_UNVERIFIED_ASSERTION = "Tier 7 — Unverified Assertion / Contradicted (Rejected)"


class CandidateClass6(str, Enum):
    """Part 1D: Strict 6-class natural enzyme candidate classification."""
    DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE = "DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE"
    EXPERIMENTALLY_VERIFIED_FOR_RELATED_SUBSTRATE = "EXPERIMENTALLY_VERIFIED_FOR_RELATED_SUBSTRATE"
    BIOLOGICALLY_PLAUSIBLE_CANDIDATE = "BIOLOGICALLY_PLAUSIBLE_CANDIDATE"
    COMPUTATIONAL_ONLY = "COMPUTATIONAL_ONLY"
    UNVERIFIED = "UNVERIFIED"
    REJECTED = "REJECTED"


class ReactionOutcomeType(str, Enum):
    """Distinguish parent disappearance from proven biochemical endpoints."""
    DISAPPEARANCE_ONLY = "Substrate disappearance only (no enzyme or product proof)"
    PRIMARY_BIOTRANSFORMATION = "Verified enzymatic biotransformation to primary intermediate"
    DETOXIFICATION = "Verified detoxification reducing parent biological toxicity"
    METABOLITE_DEGRADATION = "Degradation of downstream metabolite rather than parent pesticide"
    COMPLETE_MINERALISATION = "Proven complete mineralisation to CO2, H2O, and inorganic ions"
    PLANT_TOLERANCE_CONJUGATION = "Plant tolerance conjugation (non-catabolic vacuolar sequestration)"
    ABIOTIC_TRANSFORMATION = "Non-enzymatic / abiotic spontaneous chemical dissociation"


class DecisionCase(str, Enum):
    """Part 4: Four decision outcomes governing Natural vs De Novo tab behavior."""
    CASE_A_NATURAL_VERIFIED = "CASE_A_NATURAL_VERIFIED"
    CASE_B_RELATED_GAP = "CASE_B_RELATED_GAP"
    CASE_C_NO_NATURAL_FOUND = "CASE_C_NO_NATURAL_FOUND"
    CASE_D_INSUFFICIENT_EVIDENCE = "CASE_D_INSUFFICIENT_EVIDENCE"


@dataclass
class ChemicalVerificationResult:
    """Part 1A: Mandatory pre-discovery chemical verification gate."""
    query: str
    resolved_name: str
    is_verified: bool
    is_ambiguous: bool
    ambiguity_reasons: List[str] = field(default_factory=list)
    cas_number: Optional[str] = None
    pubchem_cid: Optional[int] = None
    molecular_formula: Optional[str] = None
    molecular_weight: Optional[float] = None
    canonical_smiles: Optional[str] = None
    isomeric_smiles: Optional[str] = None
    inchi: Optional[str] = None
    inchikey: Optional[str] = None
    iupac_name: Optional[str] = None
    stereochemistry_notes: str = "Achiral or stereochemistry not specified"
    functional_groups: List[str] = field(default_factory=list)
    plausible_transformation_sites: List[str] = field(default_factory=list)
    authoritative_sources: List[str] = field(default_factory=list)
    provenance_label: str = ProvenanceLabel.CURATED_DATABASE_EVIDENCE.value

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SourceQueryRecord:
    """Tracks every queried scientific resource, terms, status, and coverage."""
    source_name: str
    is_critical: bool
    search_terms: List[str]
    retrieval_status: str  # SUCCESS, EMPTY, TIMEOUT, ERROR, AUTH_REQUIRED, OFFLINE
    http_status: Optional[int] = None
    records_retrieved: int = 0
    records_retained: int = 0
    records_rejected: int = 0
    rejection_reasons: List[str] = field(default_factory=list)
    error_detail: Optional[str] = None
    latency_ms: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DiscoverySearchAudit:
    """Complete provenance audit of natural enzyme search coverage and failures."""
    compound_name: str
    timestamp_utc: str
    sources_queried: List[SourceQueryRecord] = field(default_factory=list)
    total_sources: int = 0
    successful_sources: int = 0
    failed_sources: int = 0
    critical_failures: List[str] = field(default_factory=list)
    source_coverage_ratio: float = 0.0
    search_complete_enough_for_negative_claim: bool = False
    excluded_items: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["sources_queried"] = [s.to_dict() for s in self.sources_queried]
        return d


@dataclass
class KineticMeasurement:
    """Experimentally published steady-state kinetics (NEVER invented)."""
    substrate: str
    km_value: Optional[float] = None
    km_units: str = "µM"
    kcat_value: Optional[float] = None
    kcat_units: str = "s^-1"
    vmax_value: Optional[float] = None
    vmax_units: str = "µmol/(min·mg)"
    kcat_over_km: Optional[float] = None
    kcat_over_km_units: str = "M^-1 s^-1"
    assay_ph: Optional[float] = None
    assay_temperature_c: Optional[float] = None
    source_citation: Optional[str] = None
    evidence_provenance: str = ProvenanceLabel.UNKNOWN.value
    notes: str = "No peer-reviewed experimental kinetics retrieved from authenticated sources."

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class NaturalEnzyme15FieldCard:
    """Part 2: Complete 15-field evidence-grounded natural enzyme record."""
    candidate_id: str
    classification_6: CandidateClass6
    evidence_tier_7: EvidenceTier7
    provenance_label: ProvenanceLabel
    # 15 Mandatory Display Fields:
    enzyme_name: str                                    # 1
    ec_number: str                                      # 2
    uniprot_accession: Optional[str]                    # 3
    protein_sequence: Optional[str]                     # 4
    organism_and_strain: str                            # 5
    experimentally_verified_substrate: str              # 6
    reaction_equation: str                              # 7
    products: List[str]                                 # 8
    catalytic_mechanism: str                            # 9
    catalytic_residues: List[Dict[str, Any]]            # 10
    cofactors_and_metal_ions: List[str]                 # 11
    pdb_structure: Optional[Dict[str, Any]]             # 12
    experimental_literature: List[Dict[str, Any]]       # 13
    published_kinetic_measurements: KineticMeasurement  # 14
    limitations_and_uncertainties: List[str]            # 15

    taxonomy_domain: str = "Bacteria"
    reaction_outcome_type: ReactionOutcomeType = ReactionOutcomeType.PRIMARY_BIOTRANSFORMATION
    is_exact_target_substrate: bool = False
    computational_estimates: Dict[str, Any] = field(default_factory=dict)
    rejection_or_downgrade_reason: Optional[str] = None
    evidence_gap: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["classification_6"] = self.classification_6.value
        d["evidence_tier_7"] = self.evidence_tier_7.value
        d["provenance_label"] = self.provenance_label.value
        d["reaction_outcome_type"] = self.reaction_outcome_type.value
        d["published_kinetic_measurements"] = self.published_kinetic_measurements.to_dict()
        return d


@dataclass
class RateFactorRecommendation:
    """One biochemical/process optimization factor from Part 3 (A through N)."""
    factor_code: str
    factor_name: str
    biochemical_lever: str
    scientific_rationale: str
    supporting_evidence: str
    expected_benefit: str
    potential_disadvantages: str
    evidence_status: str  # EXPERIMENTALLY_ESTABLISHED or ENGINEERING_HYPOTHESIS
    provenance_label: str
    suggested_experiment: str
    applicable_to_target: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RateImprovementAnalysis:
    """Complete Michaelis-Menten and 14-factor reaction-rate optimization output."""
    enzyme_name: str
    target_compound: str
    michaelis_menten_equations: List[str]
    measured_kinetics_available: bool
    kinetic_regime_assessment: str
    factors: List[RateFactorRecommendation] = field(default_factory=list)
    assumptions_and_limitations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["factors"] = [f.to_dict() for f in self.factors]
        return d


@dataclass
class DiscoveryDecisionResult:
    """Binding routing outcome from Part 4 (Cases A-D) controlling UI tabs & pipeline."""
    decision_case: DecisionCase
    active_tab: str  # "discovery" or "denovo-lab"
    auto_open_denovo: bool
    natural_enzyme_available: bool
    banner_title: str
    banner_message: str
    evidence_gap_summary: Optional[str]
    next_actions: List[str] = field(default_factory=list)
    allow_manual_denovo_engineering: bool = True

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["decision_case"] = self.decision_case.value
        return d
