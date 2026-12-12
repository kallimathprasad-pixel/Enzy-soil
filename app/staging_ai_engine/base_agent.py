"""
EnzySoil AI — Staging Base Agent Specification
================================================
Base class for all 10 specialized agents in the staging engine.
"""
import time
import hashlib
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone

from app.agents.base_agent import BaseResearchAgent
from app.staging_ai_engine.provider import StagingAIProvider
from app.staging_ai_engine.schemas.evidence import (
    ClaimEvidenceRecord, EvidenceStatus, ProvenanceType, ChallengerVerdict
)

logger = logging.getLogger("enzysoil.staging.agent")


class StagingBaseAgent(BaseResearchAgent):
    """
    Abstract base class providing structured execution, timing,
    traceability, and evidence generation for staging agents.
    Unifies the synchronous ``run()`` interface with ``BaseResearchAgent.evaluate()``.
    """

    def __init__(self, name: str, role: str, provider: Optional[StagingAIProvider] = None):
        super().__init__()
        self.name = name
        self.role = role
        self.agent_id = name.lower().replace(" ", "_")
        self.agent_name = name
        self.role_description = role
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
        limitations: str = "Computational prediction",
        status: Optional[EvidenceStatus] = None,
    ) -> ClaimEvidenceRecord:
        """
        Creates a strongly-typed, deterministically hashed scientific claim record.
        """
        raw_token = f"{claim_type}:{supporting_source}:{description}"
        claim_id = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()[:16]

        resolved_status = status
        if resolved_status is None:
            if source_provenance == ProvenanceType.DE_NOVO_HYPOTHESIS:
                resolved_status = EvidenceStatus.HYPOTHESIS
            elif source_provenance == ProvenanceType.COMPUTATIONAL_PREDICTION:
                resolved_status = EvidenceStatus.COMPUTATIONALLY_EVALUATED
            elif not (supporting_source or "").strip():
                resolved_status = EvidenceStatus.UNVERIFIED
            else:
                resolved_status = EvidenceStatus.EVIDENCE_SUPPORTED

        return ClaimEvidenceRecord(
            claim_id=claim_id,
            claim_type=claim_type,
            claim_description=description,
            supporting_source=supporting_source,
            source_url=source_url,
            doi_or_accession=doi_or_accession,
            evidence_type=evidence_type,
            retrieval_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            relevant_passage=relevant_passage,
            source_provenance=source_provenance,
            status=resolved_status,
            independent_corroboration_status="SINGLE_SOURCE",
            contradictory_evidence=[],
            verification_result=ChallengerVerdict.PENDING,
            confidence_score=confidence_score,
            limitations=limitations,
        )

    @staticmethod
    def _serialize_result(result: Any) -> Any:
        if hasattr(result, "model_dump"):
            return result.model_dump()
        if isinstance(result, list):
            return [item.model_dump() if hasattr(item, "model_dump") else item for item in result]
        return result

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Async ``BaseResearchAgent`` entrypoint delegating to synchronous ``run()``.
        """
        safe_context = context if isinstance(context, dict) else {}
        t0 = time.perf_counter()
        raw_result = self.run(safe_context)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        serialized = self._serialize_result(raw_result)
        findings = serialized if isinstance(serialized, list) else ([serialized] if isinstance(serialized, dict) else [])
        raw_payload = serialized if isinstance(serialized, dict) else {"items": serialized}
        raw_payload["execution_time_ms"] = elapsed_ms

        return self.create_output(
            summary=f"{self.agent_name} completed in {elapsed_ms} ms.",
            findings=findings,
            confidence=0.5,
            evidence_citations=[],
            uncertainties=[],
            next_recommended_actions=[],
            raw_data=raw_payload,
        )

    def run(self, context: Dict[str, Any]) -> Any:
        """
        Execute agent reasoning and return structured output.
        """
        raise NotImplementedError(f"{self.__class__.__name__} must implement run(context)")
