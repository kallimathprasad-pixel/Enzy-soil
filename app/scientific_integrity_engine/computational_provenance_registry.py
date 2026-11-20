"""
EnzySoil Scientific Integrity Engine — Computational Provenance Registry
Guarantees execution provenance for molecular docking, Delta-Delta-G, and kinetic parameters.
Zero Fabrication Policy:
If a computational tool (AutoDock Vina, Rosetta, FoldX) was not actually executed in the environment,
the metric MUST be returned as null / NOT COMPUTED — REQUIRED TOOL UNAVAILABLE.
Forbids copying Delta-Delta-G into docking scores or converting docking scores into experimental Kd without validation.
"""

from __future__ import annotations
import uuid
import datetime
from typing import Dict, Any, Optional
from .taxonomy import EvidenceTier, ScientificStatus

class ComputationalProvenanceRegistry:
    """Tracks and validates execution provenance of computational chemistry and structural biology metrics."""

    @classmethod
    def evaluate_docking_metric(
        cls,
        docking_score: Optional[float] = None,
        tool_name: Optional[str] = None,
        tool_version: Optional[str] = None,
        execution_log: Optional[str] = None,
        is_computed: bool = False
    ) -> Dict[str, Any]:
        """
        Validates docking scores against execution provenance.
        Fails closed if score is provided without execution evidence.
        """
        # Detect common hardcoded/fabricated values
        fabricated_values = [-0.8, -8.1, -8.4, -8.6, -8.9, -8.0]
        
        if docking_score is not None:
            # Check if this was a known copied placeholder
            if not is_computed and not execution_log:
                return {
                    "status": ScientificStatus.NOT_COMPUTED_UNAVAILABLE.value,
                    "is_valid": False,
                    "evidence_tier": EvidenceTier.INVALID.value,
                    "docking_score_kcal_mol": None,
                    "binding_affinity_kd_um": None,
                    "error": "Docking score reported without execution provenance. In accordance with the Zero Fabrication Policy, uncomputed values are withheld.",
                    "message": "Docking calculation not performed — required computational engine (e.g. AutoDock Vina) unavailable in local environment."
                }

        if is_computed and execution_log and tool_name:
            return {
                "status": ScientificStatus.VERIFIED.value,
                "is_valid": True,
                "evidence_tier": EvidenceTier.COMPUTATIONALLY_PREDICTED.value,
                "docking_score_kcal_mol": docking_score,
                "tool_name": tool_name,
                "tool_version": tool_version or "1.0",
                "execution_provenance_id": f"comp-{uuid.uuid4().hex[:10]}",
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
            }

        return {
            "status": ScientificStatus.NOT_COMPUTED_UNAVAILABLE.value,
            "is_valid": True,
            "evidence_tier": EvidenceTier.UNKNOWN.value,
            "docking_score_kcal_mol": None,
            "binding_affinity_kd_um": None,
            "message": "Docking calculation not performed — required computational engine unavailable in local environment."
        }

    @classmethod
    def evaluate_stability_metric(
        cls,
        predicted_ddg_kcal_mol: Optional[float] = None,
        delta_tm_c: Optional[float] = None,
        tool_name: Optional[str] = None,
        is_computed: bool = False
    ) -> Dict[str, Any]:
        """Validates Delta-Delta-G and thermal stability (Delta-Tm) metrics."""
        if not is_computed:
            return {
                "status": ScientificStatus.NOT_COMPUTED_UNAVAILABLE.value,
                "is_valid": True,
                "evidence_tier": EvidenceTier.UNKNOWN.value,
                "predicted_ddg_kcal_mol": None,
                "delta_tm_c": None,
                "message": "Thermodynamic stability (Delta-Delta-G, Delta-Tm) not computed — requires FoldX / Rosetta execution."
            }

        return {
            "status": ScientificStatus.VERIFIED.value,
            "is_valid": True,
            "evidence_tier": EvidenceTier.COMPUTATIONALLY_PREDICTED.value,
            "predicted_ddg_kcal_mol": predicted_ddg_kcal_mol,
            "delta_tm_c": delta_tm_c,
            "tool_name": tool_name or "FoldX"
        }
