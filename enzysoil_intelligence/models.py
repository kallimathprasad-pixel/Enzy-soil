from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any

class EvidenceType(str, Enum):
    EXPERIMENTAL = "experimental"
    LITERATURE = "literature"
    DATABASE_ANNOTATION = "database_annotation"
    COMPUTATIONAL = "computational_prediction"
    AI_HYPOTHESIS = "ai_generated_hypothesis"

@dataclass
class EvidenceRecord:
    title: str
    source: str
    evidence_type: EvidenceType | str
    summary: str
    source_id: str | None = None
    url: str | None = None
    organism: str | None = None
    substrate: str | None = None
    product: str | None = None
    reaction: str | None = None
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    limitations: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["evidence_type"] = str(self.evidence_type.value if isinstance(self.evidence_type, EvidenceType) else self.evidence_type)
        return result

@dataclass
class ProteinCandidate:
    name: str
    accession: str | None = None
    organism: str | None = None
    sequence: str | None = None
    ec_number: str | None = None
    reported_substrates: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    structure_ids: list[str] = field(default_factory=list)
    evidence_level: str = "unknown"
    limitations: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass
class ResearchRequest:
    target_name: str
    research_goal: str
    target_smiles: str | None = None
    target_cas: str | None = None
    organism_context: str | None = None
    constraints: list[str] = field(default_factory=list)
    max_reasoning_cycles: int = 3
    max_model_calls: int = 18

@dataclass
class ResearchResult:
    request: ResearchRequest
    research_plan: list[dict[str, Any]]
    evidence: list[EvidenceRecord]
    candidates: list[ProteinCandidate]
    hypotheses: list[dict[str, Any]]
    critique: list[dict[str, Any]]
    next_actions: list[dict[str, Any]]
    status: str
    model_mode: str
    warnings: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "request": asdict(self.request),
            "research_plan": self.research_plan,
            "evidence": [x.to_dict() for x in self.evidence],
            "candidates": [asdict(x) for x in self.candidates],
            "hypotheses": self.hypotheses,
            "critique": self.critique,
            "next_actions": self.next_actions,
            "status": self.status,
            "model_mode": self.model_mode,
            "warnings": self.warnings,
            "created_at": self.created_at,
        }
