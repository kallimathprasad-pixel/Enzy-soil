from __future__ import annotations
from dataclasses import dataclass

@dataclass
class CandidateScore:
    candidate_name: str
    component_scores: dict[str, float]
    weighted_score: float
    interpretation: str
    warnings: list[str]

DEFAULT_WEIGHTS = {
    "direct_substrate_evidence": 0.25,
    "mechanism_support": 0.15,
    "structure_support": 0.10,
    "sequence_quality": 0.10,
    "pathway_context": 0.10,
    "experimental_reproducibility": 0.15,
    "data_completeness": 0.15,
}

def score_candidate(candidate_name: str, components: dict[str, float],
                    weights: dict[str, float] | None = None) -> CandidateScore:
    """Score evidence readiness, not probability of enzyme activity."""
    chosen = weights or DEFAULT_WEIGHTS
    if set(components) - set(chosen):
        raise ValueError("Unknown scoring component supplied.")
    if not components:
        return CandidateScore(candidate_name, {}, 0.0, "insufficient evidence", ["No scoring evidence supplied."])
    total_weight = sum(chosen[k] for k in components)
    if total_weight <= 0:
        raise ValueError("Scoring weights must sum to a positive value.")
    for key, value in components.items():
        if not 0 <= value <= 100:
            raise ValueError(f"{key} must be between 0 and 100.")
    score = sum(components[k] * chosen[k] for k in components) / total_weight
    warnings = ["This is an evidence-prioritisation score, not a probability of biodegradation or catalytic success."]
    if components.get("direct_substrate_evidence", 0) < 50:
        warnings.append("Direct evidence for the target substrate is weak or absent.")
    interpretation = "higher evidence readiness" if score >= 70 else "moderate evidence readiness" if score >= 40 else "low evidence readiness"
    return CandidateScore(candidate_name, components, round(score, 2), interpretation, warnings)
