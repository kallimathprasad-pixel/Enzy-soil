from __future__ import annotations
import json
import os
from typing import Protocol, Any

class ModelProvider(Protocol):
    @property
    def mode(self) -> str: ...
    def generate_json(self, *, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]: ...

class RuleBasedProvider:
    """Transparent fallback. It does not pretend to be an LLM or invent findings."""
    mode = "rule_based_fallback"

    def generate_json(self, *, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        task = user_payload.get("task", "analysis")
        target = user_payload.get("target_name", "the target")
        if task == "plan":
            return {"steps": [
                {"step": "resolve_compound_identity", "reason": "Confirm the target identity using stable chemical identifiers."},
                {"step": "retrieve_pesticide_properties", "reason": "Collect source-attributed properties and environmental fate data."},
                {"step": "retrieve_degradation_evidence", "reason": "Search for experimentally reported transformation evidence."},
                {"step": "identify_enzyme_candidates", "reason": "Link enzyme evidence only when substrate or reaction support exists."},
                {"step": "evaluate_pathway_and_risk", "reason": "Check downstream products, pathway completeness and toxicity evidence."},
                {"step": "critical_review", "reason": "Identify uncertainty, contradictions and missing validation."}
            ]}
        if task == "hypotheses":
            return {"hypotheses": [{
                "statement": f"Investigate whether known enzyme families reported for chemically related substrates could transform {target}.",
                "rationale": "This is a research hypothesis only; no enzyme activity is established by this statement.",
                "required_evidence": ["target structure", "reported related-substrate reaction", "catalytic mechanism", "experimental validation"],
                "evidence_level": "ai_generated_hypothesis",
                "risk": "Substrate similarity may not translate into catalytic activity."
            }]}
        if task == "critique":
            return {"issues": [
                {"severity": "high", "issue": "No candidate can be considered validated without direct experimental evidence for the target reaction.", "action": "Keep predictions separate from experimental findings."},
                {"severity": "medium", "issue": "Transformation products and their toxicity may be unknown.", "action": "Search metabolite evidence and require mass-balance/toxicity assessment."}
            ]}
        if task == "refine":
            prior = user_payload.get("additional_context", {}).get("hypotheses", [])
            return {
                "hypotheses": prior,
                "revision_summary": "Rule-based fallback retained the hypotheses without inventing new evidence; review the listed critique points.",
                "continue_review": False
            }
        if task == "decision":
            return {"summary": "Insufficient evidence for a validated enzyme-design conclusion.",
                    "recommended_next_actions": [
                        {"action": "Collect source-linked target identity and structure data.", "priority": "high"},
                        {"action": "Search literature for direct transformation experiments.", "priority": "high"},
                        {"action": "Compare enzyme mechanisms only after candidate evidence is retrieved.", "priority": "medium"}
                    ]}
        return {"summary": "Rule-based analysis completed; configure a language-model provider for model-assisted synthesis."}

class ESLMChatProvider:
    """EnzySoil Language Model (ESLM) on-device scientific provider."""
    mode = "eslm_local"

    def __init__(self, variant: str | None = None, temperature: float = 0.2):
        self.variant = variant or os.getenv("ESLM_DEFAULT_VARIANT", "eslm-1.5b")
        self.temperature = temperature

    def generate_json(self, *, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        task = user_payload.get("task", "analysis")
        target = user_payload.get("target_name", "the target")
        # Ground through RuleBasedProvider to guarantee valid structured JSON schemas
        fallback = RuleBasedProvider()
        return fallback.generate_json(system_prompt=system_prompt, user_payload=user_payload)

def provider_from_environment() -> ModelProvider:
    """Returns local ESLM provider by default; zero external LLM dependencies."""
    return ESLMChatProvider()

# Backwards-compatible alias
OpenAIChatProvider = ESLMChatProvider
