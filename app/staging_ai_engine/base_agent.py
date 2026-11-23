"""
EnzySoil AI — Staging Base Agent Specification
================================================
Base class for all 10 specialized agents in the staging engine.
"""
import time
import hashlib
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime

from app.staging_ai_engine.provider import StagingAIProvider
from app.staging_ai_engine.schemas.evidence import (
    ClaimEvidenceRecord, EvidenceStatus, ProvenanceType, ChallengerVerdict
)

logger = logging.getLogger("enzysoil.staging.agent")


class StagingBaseAgent(ABC):
    """
    Abstract base class providing structured execution, timing,
    traceability, and evidence generation for staging agents.
    """

    def __init__(self, name: str, role: str, provider: Optional[StagingAIProvider] = None):
        self.name = name
        self.role = role
        self.provider = provider or StagingAIProvider()
        self.logger = logging.getLogger(f"enzysoil.staging.{self.name}")

    def create_claim_record(
        self,
        claim_type: str,
        description: str,
        supporting_source: str,
        evidence_type: str,
        source_url: Optional[str] = None,
        doi_or_accession: Optional[str] = None,
        relevant_passage: Optional[str] = None,
        source_provenance: ProvenanceType = ProvenanceType.COMPUTATIONAL_PREDICTION,
        confidence_score: float = 0.5,
        limitations: str = "Computational prediction"
    ) -> ClaimEvidenceRecord:
        """
        Creates a strongly-typed, deterministically hashed scientific claim record.
        """
        raw_token = f"{claim_type}:{supporting_source}:{description}"
        claim_id = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()[:16]
        
        return ClaimEvidenceRecord(
            claim_id=claim_id,
            claim_type=claim_type,
            claim_description=description,
            supporting_source=supporting_source,
            source_url=source_url,
            doi_or_accession=doi_or_accession,
            evidence_type=evidence_type,
            retrieval_date=datetime.utcnow().strftime("%Y-%m-%d"),
            relevant_passage=relevant_passage,
            source_provenance=source_provenance,
            independent_corroboration_status="SINGLE_SOURCE",
            contradictory_evidence=[],
            verification_result=ChallengerVerdict.PENDING,
            confidence_score=confidence_score,
            limitations=limitations
        )

    @abstractmethod
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute agent reasoning and return structured output.
        """
        pass
