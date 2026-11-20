from __future__ import annotations
from typing import Any
from .models import ResearchRequest, EvidenceRecord, ProteinCandidate
from .providers import ModelProvider

BASE_RULES = """
You are an evidence-grounded scientific research assistant for enzyme discovery.
Use only facts in the supplied payload. Do not invent sources, accessions, sequences,
experimental results, chemical transformations, or pathways. Distinguish experiments,
literature claims, database annotations, computational predictions and hypotheses.
Never claim sequence similarity or docking proves catalytic activity. If evidence is
missing, say so. Return one valid JSON object matching the requested output shape.
Do not reveal hidden chain-of-thought. Return concise rationale, evidence references,
assumptions, uncertainty and actionable next steps.
"""

class ResearchAgents:
    def __init__(self, provider: ModelProvider):
        self.provider = provider

    def run(self, task: str, request: ResearchRequest, evidence: list[EvidenceRecord],
            candidates: list[ProteinCandidate], extra: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = {
            "task": task,
            "target_name": request.target_name,
            "research_goal": request.research_goal,
            "target_smiles": request.target_smiles,
            "target_cas": request.target_cas,
            "organism_context": request.organism_context,
            "constraints": request.constraints,
            "evidence": [e.to_dict() for e in evidence],
            "candidates": [c.__dict__ for c in candidates],
            "additional_context": extra or {},
        }
        prompts = {
            "plan": "Create an ordered, resource-aware research plan. JSON: {steps:[{step,reason}]}",
            "hypotheses": "Create cautious testable research hypotheses. JSON: {hypotheses:[{statement,rationale,required_evidence,evidence_level,risk}]}",
            "critique": "Act as an independent skeptical reviewer. JSON: {issues:[{severity,issue,action}]}",
            "refine": "Revise the hypotheses in response to the critique. Do not force a positive conclusion. Preserve uncertainty and list evidence still needed. JSON: {hypotheses:[{statement,rationale,required_evidence,evidence_level,risk}],revision_summary,continue_review}",
            "decision": "Summarise what evidence supports, what remains unknown, and next actions. JSON: {summary,recommended_next_actions:[{action,priority}]}",
        }
        if task not in prompts:
            raise ValueError(f"Unsupported agent task: {task}")
        return self.provider.generate_json(
            system_prompt=BASE_RULES + "\n" + prompts[task],
            user_payload=payload
        )
