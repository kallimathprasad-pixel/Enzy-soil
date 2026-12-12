"""
EnzySoil AI v3 — Genuine 9-Stage De Novo & Computational Enzyme Design Subsystem
"""

from .verified_scaffolds import VERIFIED_SCAFFOLDS
from .nine_stage_engine import (
    DESIGN_CANDIDATE_LABEL,
    detect_installed_computational_tools,
    run_nine_stage_denovo_design,
)

__all__ = [
    "VERIFIED_SCAFFOLDS",
    "DESIGN_CANDIDATE_LABEL",
    "detect_installed_computational_tools",
    "run_nine_stage_denovo_design",
]
