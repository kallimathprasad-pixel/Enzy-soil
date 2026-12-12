from __future__ import annotations

from app.cloud_guard import CloudServiceUnavailableError
from .agents import ResearchAgents
from .evidence import deduplicate_evidence
from .models import EvidenceRecord, ProteinCandidate, ResearchRequest, ResearchResult
from .providers import ModelProvider, provider_from_environment


class ResearchOrchestrator:
    """Bounded cloud-only scientific workflow with zero rule-based or local fallback."""

    def __init__(self, provider: ModelProvider | None = None, max_model_calls: int = 18):
        self.provider = provider
        self.max_model_calls = max(1, max_model_calls)

    def _active_provider(self) -> ModelProvider:
        if self.provider is None:
            self.provider = provider_from_environment()
        return self.provider

    def run(
        self,
        request: ResearchRequest,
        evidence: list[EvidenceRecord] | None = None,
        candidates: list[ProteinCandidate] | None = None,
    ) -> ResearchResult:
        provider = self._active_provider()
        agents = ResearchAgents(provider)
        evidence = deduplicate_evidence(evidence or [])
        candidates = candidates or []
        warnings: list[str] = []
        calls = 0
        max_calls = min(max(1, request.max_model_calls), self.max_model_calls)
        max_cycles = min(max(1, request.max_reasoning_cycles), 5)

        def invoke(task: str, extra: dict | None = None) -> dict:
            nonlocal calls
            if calls >= max_calls:
                raise CloudServiceUnavailableError(
                    f"Cloud model-call budget ({max_calls}) exhausted before '{task}'; "
                    "rule-based fallback is disabled."
                )
            calls += 1
            return agents.run(task, request, evidence, candidates, extra)

        plan = invoke("plan")
        hypotheses = invoke("hypotheses", {"research_plan": plan})
        critique = {"issues": []}
        revision_log = []

        for cycle in range(max_cycles):
            critique = invoke(
                "critique",
                {
                    "hypotheses": hypotheses,
                    "cycle": cycle + 1,
                    "evidence_count": len(evidence),
                    "candidate_count": len(candidates),
                },
            )
            issues = critique.get("issues", [])
            if not issues:
                break
            refinement = invoke(
                "refine",
                {
                    "hypotheses": hypotheses,
                    "critique": critique,
                    "cycle": cycle + 1,
                },
            )
            revised = refinement.get("hypotheses")
            revision_log.append(
                {
                    "cycle": cycle + 1,
                    "revision_summary": refinement.get("revision_summary", "No revision summary supplied."),
                }
            )
            if isinstance(revised, list) and revised:
                hypotheses = {"hypotheses": revised}
            if refinement.get("continue_review") is False:
                break

        decision = invoke(
            "decision",
            {
                "hypotheses": hypotheses,
                "critique": critique,
                "revision_log": revision_log,
            },
        )

        if not evidence:
            warnings.append(
                "No source records were supplied. Connectors must retrieve evidence before any candidate can be prioritised."
            )
        if not candidates:
            warnings.append("No protein candidates were supplied. No enzyme sequence or design has been generated.")
        next_actions = decision.get("recommended_next_actions", [])
        if not isinstance(next_actions, list):
            next_actions = []
        next_actions += [
            {"action": "Retrieve and attach source-linked pesticide, enzyme and reaction records.", "priority": "high"},
            {"action": "Require experimental validation before claiming biodegradation or detoxification.", "priority": "high"},
        ]
        return ResearchResult(
            request=request,
            research_plan=plan.get("steps", []) if isinstance(plan.get("steps", []), list) else [],
            evidence=evidence,
            candidates=candidates,
            hypotheses=hypotheses.get("hypotheses", []) if isinstance(hypotheses.get("hypotheses", []), list) else [],
            critique=critique.get("issues", []) if isinstance(critique.get("issues", []), list) else [],
            next_actions=next_actions,
            status=(
                "research_workflow_completed_with_evidence_gaps"
                if not evidence or not candidates
                else "research_workflow_completed"
            ),
            model_mode=getattr(provider, "mode", "cloud_llm"),
            warnings=warnings + ([f"Completed {len(revision_log)} bounded critique/refinement cycle(s)."] if revision_log else []),
        )
