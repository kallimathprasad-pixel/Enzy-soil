"""
EnzySoil AI — Multi-Criteria Candidate Scoring Framework (v3.0)
Calculates transparent, evidence-based prioritization scores across 10 separate scientific dimensions.
Strictly disclaims that scores represent computational rank, not validated field success probabilities.
"""

from __future__ import annotations
from typing import Dict, Any, List

class CandidateScoringEngine:
    """Evaluates enzyme candidates against 10 orthogonal scientific criteria."""

    WEIGHTS = {
        "substrate_compatibility": 0.15,
        "catalytic_mechanism_compatibility": 0.15,
        "active_site_suitability": 0.15,
        "protein_structural_confidence": 0.10,
        "sequence_integrity": 0.10,
        "predicted_stability": 0.10,
        "experimental_literature_support": 0.10,
        "pathway_compatibility": 0.05,
        "evidence_completeness": 0.10
    }

    def score_candidate(self, criteria_scores: Dict[str, float], ecotoxicity_bottleneck: bool = False) -> Dict[str, Any]:
        """
        Calculates composite score from 0 to 100 with individual component breakdowns.
        Applies negative penalty for toxic transformation intermediates.
        """
        breakdown = {}
        weighted_sum = 0.0

        for key, weight in self.WEIGHTS.items():
            raw_score = max(0.0, min(100.0, float(criteria_scores.get(key, 75.0))))
            contribution = round(raw_score * weight, 2)
            weighted_sum += contribution
            breakdown[key] = {
                "score": raw_score,
                "weight": weight,
                "contribution": contribution
            }

        # Ecotoxicity penalty if persistent/antibacterial intermediates accumulate
        toxicity_penalty = 12.0 if ecotoxicity_bottleneck else 0.0
        final_composite = max(0.0, min(100.0, round(weighted_sum - toxicity_penalty, 1)))

        return {
            "composite_score": final_composite,
            "toxicity_penalty_applied": toxicity_penalty,
            "ecotoxicity_bottleneck_flagged": ecotoxicity_bottleneck,
            "criteria_breakdown": breakdown,
            "priority_tier": "HIGH PRIORITY (Lead Engineering Candidate)" if final_composite >= 80 else ("MODERATE PRIORITY" if final_composite >= 65 else "LOW PRIORITY"),
            "scientific_disclaimer": "This composite score is a computational prioritization metric for laboratory triage. It does NOT constitute an experimentally calibrated probability of biodegradation in uncharacterized field soils."
        }

scoring_engine = CandidateScoringEngine()

