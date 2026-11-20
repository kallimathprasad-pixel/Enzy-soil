"""
ES-SVE Gate 9: Environmental Relevance & Calibrated Soil Assessment
Replaces arbitrary 100/100 scoring with a multi-parameter model explicitly
distinguishing Measured, Estimated, and Missing environmental variables.
"""

from __future__ import annotations
from typing import Dict, Any, List, Optional
from ..constants import (
    GATE_9_ENVIRONMENTAL,
    EVIDENCE_COMPUTATIONALLY_SUPPORTED,
    EVIDENCE_UNVERIFIED
)

class EnvironmentalRelevanceGate:
    """Gate 9: Audits environmental feasibility claims against soil physicochemical parameters."""

    def evaluate_soil_feasibility(
        self,
        pesticide_name: str,
        ph: Optional[float] = None,
        temperature_c: Optional[float] = None,
        soil_texture: Optional[str] = None,
        organic_matter_pct: Optional[float] = None,
        moisture_pct: Optional[float] = None,
        koc_ml_g: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Evaluates bioremediation feasibility while explicitly isolating measured vs missing parameters
        and deriving sorption risks.
        """
        measured = {}
        estimated = {}
        missing = []

        # 1. pH
        if ph is not None:
            measured["soil_ph"] = ph
        else:
            estimated["soil_ph"] = 7.0
            missing.append("soil_ph (Defaulting to neutral pH 7.0)")

        # 2. Temperature
        if temperature_c is not None:
            measured["temperature_c"] = temperature_c
        else:
            estimated["temperature_c"] = 25.0
            missing.append("temperature_c (Defaulting to ambient 25.0°C)")

        # 3. Soil Texture
        if soil_texture:
            measured["soil_texture"] = soil_texture
        else:
            estimated["soil_texture"] = "agricultural loam"
            missing.append("soil_texture (Defaulting to standard loam)")

        # 4. Organic Matter
        if organic_matter_pct is not None:
            measured["organic_matter_pct"] = organic_matter_pct
        else:
            missing.append("organic_matter_pct (Unmeasured; sorption bioavailability uncertain)")

        # 5. Moisture
        if moisture_pct is not None:
            measured["moisture_pct"] = moisture_pct
        else:
            missing.append("moisture_pct (Soil water potential uncharacterized)")

        # 6. Sorption risk calculation (Koc)
        koc_val = koc_ml_g or 500.0  # default typical moderate sorption
        if koc_val > 1000.0:
            sorption_risk = "High sorption to soil organic matter; bioavailability is rate-limiting."
            feasibility_index = 68.0
        elif koc_val > 300.0:
            sorption_risk = "Moderate sorption; equilibrium between aqueous phase and clay/humic matrix."
            feasibility_index = 78.0
        else:
            sorption_risk = "Low sorption; high aqueous bioavailability for microbial / enzymatic contact."
            feasibility_index = 84.0

        # Penalize for extreme pH or temperature
        curr_ph = measured.get("soil_ph", estimated.get("soil_ph", 7.0))
        curr_temp = measured.get("temperature_c", estimated.get("temperature_c", 25.0))

        if curr_ph < 5.5 or curr_ph > 8.5:
            feasibility_index -= 25.0
            sorption_risk += " Significant pH inhibition on enzyme stability."
        if curr_temp < 10.0 or curr_temp > 40.0:
            feasibility_index -= 20.0
            sorption_risk += " Suboptimal thermal window for catalytic activity."

        feasibility_index = max(10.0, min(88.0, feasibility_index))

        return {
            "gate": GATE_9_ENVIRONMENTAL,
            "status": "PASS",
            "pesticide_name": pesticide_name,
            "calibrated_feasibility_index": round(feasibility_index, 1),
            "scale_max": 100,
            "is_field_validated": False,
            "measured_parameters": measured,
            "estimated_parameters": estimated,
            "missing_parameters": missing,
            "sorption_and_bioavailability_risk": sorption_risk,
            "evidence_tier": EVIDENCE_COMPUTATIONALLY_SUPPORTED if measured else EVIDENCE_UNVERIFIED,
            "disclaimer": "Theoretical soil compatibility assessment only. Field effectiveness cannot be inferred without microcosm empirical data.",
            "notes": (
                "Theoretical soil compatibility assessment only. Field effectiveness cannot be inferred "
                "without microcosm empirical data. Missing variables: " + ", ".join(missing[:3])
            )
        }

environmental_gate = EnvironmentalRelevanceGate()
