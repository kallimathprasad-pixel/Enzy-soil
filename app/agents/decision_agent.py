"""
EnzySoil AI — Agent 9: Research Decision Agent
Synthesizes evidence from all specialized agents, prioritizes candidate designs using transparent
multi-criteria scoring, bounds uncertainties, and formulates the optimal next research action.
"""

from __future__ import annotations
from typing import Dict, Any, List
from .base_agent import BaseResearchAgent

class ResearchDecisionAgent(BaseResearchAgent):
    agent_id = "research_decision"
    agent_name = "Research Decision Agent"
    role_description = "Synthesizes multi-agent evidence, prioritizes candidate designs, bounds uncertainty, and decides next research action"

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        pesticide = context.get("pesticide_name", "Unknown Contaminant")
        candidate_variants = context.get("candidate_variants", [])
        critic_challenges = context.get("critic_challenges", [])

        candidates = [
            {
                "rank": None,
                "variant_id": candidate.get("variant_id", f"Variant-{i+1}"),
                "mutations": candidate.get("mutation"),
                "composite_prioritization_score": None,
                "score_breakdown": {},
                "mechanistic_rationale": candidate.get("mechanistic_rationale", ""),
                "status": "UNASSESSED_HYPOTHESIS",
            }
            for i, candidate in enumerate(candidate_variants)
        ]
        return self.create_output(
            summary=f"Research decision for {pesticide}: no calibrated candidate ranking available.",
            findings=candidates,
            confidence=0.0,
            evidence_citations=[],
            uncertainties=["No verified measurements supplied for quantitative ranking."],
            next_recommended_actions=["Obtain independently verified evidence before ranking candidates."],
        )
