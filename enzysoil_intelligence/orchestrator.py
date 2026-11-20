from __future__ import annotations
from .agents import ResearchAgents
from .evidence import deduplicate_evidence
from .models import ResearchRequest, ResearchResult, EvidenceRecord, ProteinCandidate
from .providers import ModelProvider, RuleBasedProvider

class ResearchOrchestrator:
    """Bounded scientific workflow with explicit critique-and-refine cycles."""
    def __init__(self, provider: ModelProvider | None = None, max_model_calls: int = 18):
        self.provider = provider or RuleBasedProvider()
        self.agents = ResearchAgents(self.provider)
        self.max_model_calls = max(1, max_model_calls)

    def run(self, request: ResearchRequest,
            evidence: list[EvidenceRecord] | None = None,
            candidates: list[ProteinCandidate] | None = None) -> ResearchResult:
        evidence = deduplicate_evidence(evidence or [])
        candidates = candidates or []
        warnings = []
        calls = 0
        max_calls = min(max(1, request.max_model_calls), self.max_model_calls)
        max_cycles = min(max(1, request.max_reasoning_cycles), 5)
        fallback_agents = ResearchAgents(RuleBasedProvider())

        def invoke(task: str, extra: dict | None = None) -> dict:
            nonlocal calls
            if calls >= max_calls:
                warnings.append(f"Model-call budget reached before {task}; remaining stages use fallback.")
                return fallback_agents.run(task, request, evidence, candidates, extra)
            calls += 1
            try:
                return self.agents.run(task, request, evidence, candidates, extra)
            except Exception as exc:
                warnings.append(f"{task} stage failed; transparent rule-based fallback used ({type(exc).__name__}).")
                return fallback_agents.run(task, request, evidence, candidates, extra)

        plan = invoke("plan")
        hypotheses = invoke("hypotheses", {"research_plan": plan})
        critique = {"issues": []}
        revision_log = []

        # The loop is deliberately bounded; each cycle critiques and may refine the hypotheses.
        for cycle in range(max_cycles):
            critique = invoke("critique", {
                "hypotheses": hypotheses,
                "cycle": cycle + 1,
                "evidence_count": len(evidence),
                "candidate_count": len(candidates),
            })
            issues = critique.get("issues", [])
            if not issues:
                break
            refinement = invoke("refine", {
                "hypotheses": hypotheses,
                "critique": critique,
                "cycle": cycle + 1,
            })
            revised = refinement.get("hypotheses")
            revision_log.append({
                "cycle": cycle + 1,
                "revision_summary": refinement.get("revision_summary", "No revision summary supplied."),
            })
            if isinstance(revised, list) and revised:
                hypotheses = {"hypotheses": revised}
            if refinement.get("continue_review") is False:
                break

        decision = invoke("decision", {
            "hypotheses": hypotheses,
            "critique": critique,
            "revision_log": revision_log,
        })

        # The host app must retrieve and inject real connector results; this engine does not fabricate data.
        if not evidence:
            warnings.append("No source records were supplied. Connectors must retrieve evidence before any candidate can be prioritised.")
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
            status="research_workflow_completed_with_evidence_gaps" if not evidence or not candidates else "research_workflow_completed",
            model_mode=getattr(self.provider, "mode", "custom_provider"),
            warnings=warnings + ([f"Completed {len(revision_log)} bounded critique/refinement cycle(s)."] if revision_log else [])
        )
