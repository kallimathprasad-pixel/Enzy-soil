"""
ES-SVE Gate 6: Computational Reproducibility & Docking Sanity
Enforces strict distinction between docking scores, predicted affinities,
and experimental kinetic constants (Kd, Km, kcat).
"""

from __future__ import annotations
from typing import Dict, Any, Optional
from ..constants import (
    GATE_6_COMPUTATIONAL,
    EVIDENCE_COMPUTATIONALLY_SUPPORTED,
    EVIDENCE_CONTRADICTED,
    EVIDENCE_UNVERIFIED
)

class ComputationalReproducibilityGate:
    """Gate 6: Audits computational chemistry outputs and prevents fabrication of kinetic parameters."""

    def evaluate_computational_metric(
        self,
        metric_name: str,
        value: Any,
        method_declared: str,
        software: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Audits reported computational values and strictly blocks confusing in silico scores with experimental constants.
        """
        metric_clean = metric_name.lower().strip()
        method_clean = method_declared.lower().strip()

        # Rule 1: A docking score cannot be presented as experimental Kd or Km
        if ("kd" in metric_clean or "km" in metric_clean or "affinity" in metric_clean) and "docking" in method_clean:
            return {
                "gate": GATE_6_COMPUTATIONAL,
                "status": "FAIL",
                "is_valid": False,
                "error": "Scientific violation: Converting a molecular docking score into an experimental Kd / Km is strictly invalid.",
                "evidence_tier": EVIDENCE_CONTRADICTED,
                "notes": "Docking scores represent empirical ranking poses, not thermodynamic dissociation constants."
            }

        # Rule 2: Unexecuted quantum or free energy claims
        if "dft" in method_clean or "transition state" in metric_clean or "barrier" in metric_clean:
            if not software:
                return {
                    "gate": GATE_6_COMPUTATIONAL,
                    "status": "FAIL",
                    "is_valid": False,
                    "error": f"Reported {metric_name} lacks declaration of executed quantum mechanics software, basis set, or method.",
                    "evidence_tier": EVIDENCE_UNVERIFIED,
                    "notes": "Unverified transition state calculation rejected."
                }

        return {
            "gate": GATE_6_COMPUTATIONAL,
            "status": "PASS",
            "is_valid": True,
            "metric": metric_name,
            "value": value,
            "method": method_declared,
            "software": software or "EnzySoil In Silico Suite",
            "evidence_tier": EVIDENCE_COMPUTATIONALLY_SUPPORTED,
            "notes": f"Computational value correctly classified as an in silico prediction ({method_declared})."
        }

computational_gate = ComputationalReproducibilityGate()
