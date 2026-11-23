"""
Universal Environmental Assessment Engine — EnzySoil AI v3
Phase 8: Soil-condition-aware biodegradation feasibility assessment.

Provides EnvironmentalAssessment dataclass and assess_environment() function
that integrates measured/estimated soil parameters, pesticide half-life data
from pesticide_catalog.py, and known ecotoxicology endpoints.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lazy import of catalog (graceful if unavailable)
# ---------------------------------------------------------------------------

def _try_load_catalog() -> Dict:
    try:
        import sys
        import os
        # Support running from various working directories
        for _attempt in range(3):
            try:
                from app.pesticide_catalog import CATALOG  # type: ignore
                return CATALOG
            except ImportError:
                pass
            try:
                from pesticide_catalog import CATALOG  # type: ignore
                return CATALOG
            except ImportError:
                pass
        return {}
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

OXYGEN_CHOICES = ("AEROBIC", "ANAEROBIC", "FACULTATIVE", "UNKNOWN")
PERSISTENCE_CLASSES = (
    "VERY PERSISTENT",
    "PERSISTENT",
    "MODERATELY PERSISTENT",
    "NON-PERSISTENT",
    "UNKNOWN",
)


def _classify_persistence(half_life_days: Optional[float]) -> str:
    if half_life_days is None:
        return "UNKNOWN"
    if half_life_days > 180:
        return "VERY PERSISTENT"
    if half_life_days > 60:
        return "PERSISTENT"
    if half_life_days > 14:
        return "MODERATELY PERSISTENT"
    return "NON-PERSISTENT"


# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class EnvironmentalAssessment:
    """Environmental assessment for pesticide biodegradation feasibility."""
    compound_name: str
    soil_ph: Optional[float] = None
    temperature_celsius: Optional[float] = None
    moisture_percent: Optional[float] = None
    oxygen_availability: str = "UNKNOWN"
    soil_texture: Optional[str] = None
    organic_matter_percent: Optional[float] = None
    microbial_composition_notes: str = "Not characterised"
    sorption_koc: Optional[float] = None
    bioavailability_assessment: str = "Unknown"
    pesticide_concentration_mg_kg: Optional[float] = None
    half_life_days_field: Optional[float] = None
    half_life_source: str = "Unknown"
    persistence_class: str = "UNKNOWN"
    hydrological_risk: str = "Not assessed"
    ecotoxicity_data: Dict[str, Any] = field(default_factory=dict)
    feasibility_score: Optional[float] = None
    feasibility_formula_documented: bool = False
    feasibility_calibration_evidence: str = "Not calibrated"
    data_sources: List[Dict] = field(default_factory=list)
    uncertainty: str = "High — insufficient site-specific data"
    interpretation: str = "Insufficient data for meaningful assessment"

    def __post_init__(self) -> None:
        if self.oxygen_availability not in OXYGEN_CHOICES:
            raise ValueError(
                f"oxygen_availability must be one of {OXYGEN_CHOICES}, "
                f"got {self.oxygen_availability!r}"
            )
        if self.persistence_class not in PERSISTENCE_CLASSES:
            raise ValueError(
                f"persistence_class must be one of {PERSISTENCE_CLASSES}, "
                f"got {self.persistence_class!r}"
            )


# ---------------------------------------------------------------------------
# Assessment function
# ---------------------------------------------------------------------------

def assess_environment(
    compound_info: Dict[str, Any],
    user_inputs: Dict[str, Any],
) -> EnvironmentalAssessment:
    """
    Produce an EnvironmentalAssessment for a compound under given soil conditions.

    Parameters
    ----------
    compound_info : dict
        Chemical identity data (may contain 'compound_name', 'smiles', 'formula', etc.)
        Can also be a row from pesticide_catalog.
    user_inputs : dict
        Measured or estimated environmental parameters supplied by the user/caller.
        Recognised keys:
            soil_ph, temperature_celsius, moisture_percent, oxygen_availability,
            soil_texture, organic_matter_percent, sorption_koc,
            pesticide_concentration_mg_kg, microbial_composition_notes.

    Returns
    -------
    EnvironmentalAssessment
    """
    compound_name = (
        compound_info.get("compound_name")
        or compound_info.get("name")
        or "Unknown Compound"
    )

    data_sources: List[Dict] = []
    limitations: List[str] = []

    # --- Extract user-supplied parameters ---
    def _get_float(key: str) -> Optional[float]:
        val = user_inputs.get(key)
        if val is None:
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            limitations.append(f"Could not parse {key}={val!r} as float; treated as None.")
            return None

    soil_ph = _get_float("soil_ph")
    temperature_celsius = _get_float("temperature_celsius")
    moisture_percent = _get_float("moisture_percent")
    organic_matter_percent = _get_float("organic_matter_percent")
    sorption_koc = _get_float("sorption_koc")
    pesticide_conc = _get_float("pesticide_concentration_mg_kg")

    oxygen_avail_raw = str(user_inputs.get("oxygen_availability", "UNKNOWN")).upper()
    oxygen_avail = oxygen_avail_raw if oxygen_avail_raw in OXYGEN_CHOICES else "UNKNOWN"
    if oxygen_avail == "UNKNOWN" and oxygen_avail_raw not in OXYGEN_CHOICES:
        limitations.append(
            f"oxygen_availability={oxygen_avail_raw!r} not recognised; defaulted to UNKNOWN."
        )

    soil_texture = user_inputs.get("soil_texture")
    microbial_notes = user_inputs.get("microbial_composition_notes", "Not characterised")

    # Mark user-supplied data sources
    if user_inputs:
        data_sources.append({
            "source": "User-supplied environmental parameters",
            "measurement_type": "mixed",
            "is_measured": True,
            "is_estimated": False,
        })

    # --- Catalog lookup for half-life and ecotoxicity ---
    catalog = _try_load_catalog()
    catalog_entry: Dict[str, Any] = {}
    half_life_days: Optional[float] = None
    half_life_source = "Not available"
    ecotoxicity_data: Dict[str, Any] = {}

    name_key = compound_name.lower().replace("-", " ").strip()
    if catalog:
        # Try exact key match first, then partial
        catalog_entry = catalog.get(name_key, {})
        if not catalog_entry:
            for ck, cv in catalog.items():
                if name_key in ck or ck in name_key:
                    catalog_entry = cv
                    break

    if catalog_entry:
        raw_hl = catalog_entry.get("half_life_days", "")
        if raw_hl:
            # Catalog may store "6–25 days" or just a number
            match = re.search(r"(\d+\.?\d*)", str(raw_hl).replace("–", "-"))
            if match:
                half_life_days = float(match.group(1))
                half_life_source = "PPDB / pesticide_catalog.py (lower bound of range)"
                data_sources.append({
                    "source": "pesticide_catalog.py (PPDB-sourced half-life)",
                    "measurement_type": "half_life_days",
                    "is_measured": False,
                    "is_estimated": True,
                })
        tox_meta = catalog_entry.get("toxic_metabolites", [])
        if tox_meta:
            ecotoxicity_data["toxic_metabolites"] = tox_meta
        if catalog_entry.get("degradation_difficulty"):
            ecotoxicity_data["degradation_difficulty"] = catalog_entry["degradation_difficulty"]

    # Also accept user-supplied half-life override
    user_hl = _get_float("half_life_days_field")
    if user_hl is not None:
        half_life_days = user_hl
        half_life_source = "User-supplied field measurement"
        data_sources.append({
            "source": "User-supplied field measurement",
            "measurement_type": "half_life_days",
            "is_measured": True,
            "is_estimated": False,
        })

    persistence_class = _classify_persistence(half_life_days)

    # --- Bioavailability assessment ---
    bioavailability = "Unknown"
    if sorption_koc is not None:
        if sorption_koc > 5000:
            bioavailability = "Low — high sorption predicted (Koc > 5000 mL/g)"
        elif sorption_koc > 500:
            bioavailability = "Moderate — appreciable sorption (Koc 500–5000 mL/g)"
        else:
            bioavailability = "High — low sorption, compound likely mobile (Koc < 500 mL/g)"
    elif soil_texture:
        bioavailability = f"Estimated moderate for {soil_texture} texture (Koc not provided)"

    # --- Hydrological risk ---
    hydro_risk = "Not assessed"
    if half_life_days is not None and sorption_koc is not None:
        # Simple GUS index: GUS = log10(t½) × (4 - log10(Koc))
        try:
            gus = math.log10(half_life_days) * (4 - math.log10(sorption_koc))
            if gus > 2.8:
                hydro_risk = f"HIGH leaching risk (GUS={gus:.2f})"
            elif gus > 1.8:
                hydro_risk = f"TRANSITIONAL leaching risk (GUS={gus:.2f})"
            else:
                hydro_risk = f"LOW leaching risk (GUS={gus:.2f})"
            data_sources.append({
                "source": "GUS index (Gustafson 1989) — estimated",
                "measurement_type": "leaching_risk",
                "is_measured": False,
                "is_estimated": True,
            })
        except Exception:
            hydro_risk = "GUS calculation failed (invalid Koc or half-life)"
    elif half_life_days is not None:
        hydro_risk = "Insufficient data for GUS (Koc not provided)"

    # --- Feasibility score ---
    # Only compute if sufficient measured inputs provided; never assign perfect score
    feasibility_score: Optional[float] = None
    feasibility_formula_documented = False
    feasibility_calibration_evidence = "Not calibrated — no published validation dataset"

    scored_factors: List[float] = []

    if temperature_celsius is not None:
        # Optimal range 20–35°C for most soil bacteria
        if 20 <= temperature_celsius <= 35:
            scored_factors.append(1.0)
        elif 10 <= temperature_celsius < 20 or 35 < temperature_celsius <= 42:
            scored_factors.append(0.6)
        else:
            scored_factors.append(0.2)

    if moisture_percent is not None:
        # Field capacity ~40–70% moisture
        if 40 <= moisture_percent <= 70:
            scored_factors.append(0.9)
        elif 20 <= moisture_percent < 40 or 70 < moisture_percent <= 90:
            scored_factors.append(0.6)
        else:
            scored_factors.append(0.2)

    if soil_ph is not None:
        if 6.0 <= soil_ph <= 8.0:
            scored_factors.append(0.9)
        elif 5.0 <= soil_ph < 6.0 or 8.0 < soil_ph <= 9.0:
            scored_factors.append(0.5)
        else:
            scored_factors.append(0.1)

    if oxygen_avail == "AEROBIC":
        scored_factors.append(0.95)
    elif oxygen_avail == "FACULTATIVE":
        scored_factors.append(0.70)
    elif oxygen_avail == "ANAEROBIC":
        scored_factors.append(0.40)

    if half_life_days is not None:
        hl_factor = max(0.0, 1.0 - (half_life_days / 365.0))
        scored_factors.append(min(hl_factor, 0.95))  # cap at 0.95

    if len(scored_factors) >= 3:
        raw_score = sum(scored_factors) / len(scored_factors)
        # Cap at 0.92 — never perfect without experimental validation
        feasibility_score = round(min(raw_score, 0.92), 4)
        feasibility_formula_documented = True
        feasibility_calibration_evidence = (
            "Formula: mean of scored factors (temperature, moisture, pH, oxygen, half-life). "
            "Capped at 0.92 pending experimental calibration. Not validated against field data."
        )
        data_sources.append({
            "source": "Internal feasibility heuristic (not peer-reviewed)",
            "measurement_type": "feasibility_score",
            "is_measured": False,
            "is_estimated": True,
        })
    else:
        limitations.append(
            "Feasibility score not computed: fewer than 3 scored environmental "
            "parameters supplied."
        )

    # --- Interpretation ---
    if feasibility_score is not None:
        if feasibility_score >= 0.75:
            interpretation = (
                f"Conditions appear favourable for biodegradation "
                f"(feasibility score {feasibility_score:.2f}). "
                "Experimental verification required before deployment."
            )
        elif feasibility_score >= 0.50:
            interpretation = (
                f"Conditions are sub-optimal but biodegradation may proceed slowly "
                f"(feasibility score {feasibility_score:.2f}). "
                "Parameter optimisation recommended."
            )
        else:
            interpretation = (
                f"Conditions are unfavourable for efficient biodegradation "
                f"(feasibility score {feasibility_score:.2f}). "
                "Site remediation or amendment may be required."
            )
    elif limitations:
        interpretation = "Assessment incomplete: " + "; ".join(limitations[:2])
    else:
        interpretation = "Insufficient environmental data for assessment."

    uncertainty = (
        "Low" if len(scored_factors) >= 4 and not any("Not" in d.get("source", "") for d in data_sources)
        else "High — multiple parameters estimated or absent; site-specific validation required"
    )

    return EnvironmentalAssessment(
        compound_name=compound_name,
        soil_ph=soil_ph,
        temperature_celsius=temperature_celsius,
        moisture_percent=moisture_percent,
        oxygen_availability=oxygen_avail,
        soil_texture=soil_texture,
        organic_matter_percent=organic_matter_percent,
        microbial_composition_notes=str(microbial_notes),
        sorption_koc=sorption_koc,
        bioavailability_assessment=bioavailability,
        pesticide_concentration_mg_kg=pesticide_conc,
        half_life_days_field=half_life_days,
        half_life_source=half_life_source,
        persistence_class=persistence_class,
        hydrological_risk=hydro_risk,
        ecotoxicity_data=ecotoxicity_data,
        feasibility_score=feasibility_score,
        feasibility_formula_documented=feasibility_formula_documented,
        feasibility_calibration_evidence=feasibility_calibration_evidence,
        data_sources=data_sources,
        uncertainty=uncertainty,
        interpretation=interpretation,
    )


import re  # noqa: E402  (re-import at module level for the __post_init__ usage)

# Alias for backward compatibility
assess_environmental_fate = assess_environment

