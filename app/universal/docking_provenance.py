"""
Molecular Docking Provenance Module — EnzySoil AI v3
Phase 7: Evidence-grounded docking provenance recording and fabrication detection.

Provides DockingProvenance dataclass and factory/validation functions that
prevent fabricated docking scores from entering the research report.
"""

from __future__ import annotations

import re
import uuid
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SCORE_INTERPRETATION_REQUIRED = (
    "DOCKING SCORE ONLY — NOT EXPERIMENTAL BINDING AFFINITY"
)

_PDB_ID_RE = re.compile(r"^[A-Za-z0-9]{4}$")

# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------

@dataclass
class DockingProvenance:
    """
    Full provenance record for a molecular docking experiment (or its absence).

    Rules
    -----
    * best_docking_score MUST be None if no docking was performed.
    * score_interpretation MUST equal SCORE_INTERPRETATION_REQUIRED.
    * fabrication_check_passed=False if score appears without documented software/parameters.
    """
    run_id: str
    protein_structure_source: str            # PDB ID or "MODEL: <description>"
    protein_preparation_steps: List[str] = field(default_factory=list)
    ligand_smiles: str = ""
    ligand_preparation_steps: List[str] = field(default_factory=list)
    protonation_state_method: str = "NOT DOCUMENTED"
    missing_residues_handled: bool = False
    pocket_definition_method: str = "NOT DOCUMENTED"
    docking_software: str = "NOT PERFORMED"
    docking_parameters: Dict[str, Any] = field(default_factory=dict)
    output_poses_count: Optional[int] = None
    best_docking_score: Optional[float] = None
    score_units: str = "kcal/mol AutoDock Vina"
    predicted_interactions: List[Dict] = field(default_factory=list)
    score_interpretation: str = SCORE_INTERPRETATION_REQUIRED
    experimental_kd_available: bool = False
    experimental_kd_value: Optional[str] = None
    is_validated: bool = False
    validation_errors: List[str] = field(default_factory=list)
    fabrication_check_passed: bool = True

    def __post_init__(self) -> None:
        # Enforce mandatory interpretation label
        if self.score_interpretation != SCORE_INTERPRETATION_REQUIRED:
            self.score_interpretation = SCORE_INTERPRETATION_REQUIRED
            logger.warning(
                "score_interpretation overridden to required value for run %s", self.run_id
            )

        # Fabrication check: score without documented software → fail
        if self.best_docking_score is not None:
            if self.docking_software in ("NOT PERFORMED", "", None):
                self.fabrication_check_passed = False
                self.validation_errors.append(
                    "best_docking_score is set but docking_software is 'NOT PERFORMED'. "
                    "Score cannot be accepted without documented software."
                )
            elif not self.docking_parameters:
                self.fabrication_check_passed = False
                self.validation_errors.append(
                    "best_docking_score is set but docking_parameters dict is empty. "
                    "Score provenance is undocumented."
                )


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def create_docking_provenance(
    protein_source: str,
    ligand_smiles: str,
    **kwargs: Any,
) -> DockingProvenance:
    """
    Create a DockingProvenance record.

    Parameters
    ----------
    protein_source : str
        A 4-character PDB ID (e.g. "1DFJ") or a model description prefixed
        with "MODEL: " (e.g. "MODEL: AlphaFold2 prediction").
    ligand_smiles : str
        SMILES string of the ligand molecule.
    **kwargs
        Any additional DockingProvenance field values.

    Returns
    -------
    DockingProvenance
    """
    run_id = kwargs.pop("run_id", str(uuid.uuid4()))

    # Validate / normalise protein_source
    source_clean = protein_source.strip()
    validation_errors: List[str] = list(kwargs.pop("validation_errors", []))
    is_validated = True

    if _PDB_ID_RE.match(source_clean):
        # Looks like a PDB ID
        source_norm = source_clean.upper()
    elif source_clean.upper().startswith("MODEL:"):
        source_norm = source_clean
    else:
        is_validated = False
        validation_errors.append(
            f"protein_structure_source {source_clean!r} is not a valid 4-char PDB ID "
            "and not prefixed with 'MODEL: '. Provenance is unclear."
        )
        source_norm = source_clean

    # Score guard: never invent a score
    best_score = kwargs.pop("best_docking_score", None)
    if best_score is not None:
        try:
            best_score = float(best_score)
        except (TypeError, ValueError):
            validation_errors.append(
                f"best_docking_score {best_score!r} could not be cast to float; set to None."
            )
            best_score = None

    return DockingProvenance(
        run_id=run_id,
        protein_structure_source=source_norm,
        ligand_smiles=ligand_smiles,
        is_validated=is_validated,
        validation_errors=validation_errors,
        best_docking_score=best_score,
        **kwargs,
    )


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_docking_claim(
    provenance: DockingProvenance,
    claimed_score: Any,
) -> Dict[str, Any]:
    """
    Validate a claimed docking score against the provenance record.

    Parameters
    ----------
    provenance : DockingProvenance
        Existing provenance record.
    claimed_score : Any
        The score value being asserted (may be None).

    Returns
    -------
    dict with keys:
        is_valid (bool), issues (list of str)
    """
    issues: List[str] = []

    # Rule 1: score claimed but docking not performed
    if claimed_score is not None and provenance.docking_software in ("NOT PERFORMED", "", None):
        issues.append(
            f"Claimed score {claimed_score!r} is invalid: "
            "docking_software is 'NOT PERFORMED'."
        )

    # Rule 2: score claimed but fabrication check failed
    if claimed_score is not None and not provenance.fabrication_check_passed:
        issues.append(
            "Claimed score rejected: fabrication_check_passed is False on the provenance record."
        )

    # Rule 3: score claimed but no parameters
    if claimed_score is not None and not provenance.docking_parameters:
        issues.append(
            "Claimed score has no docking_parameters documented; provenance is insufficient."
        )

    # Rule 4: score value mismatch with stored score
    if (
        claimed_score is not None
        and provenance.best_docking_score is not None
    ):
        try:
            if abs(float(claimed_score) - provenance.best_docking_score) > 1e-6:
                issues.append(
                    f"Claimed score {claimed_score!r} does not match stored "
                    f"best_docking_score {provenance.best_docking_score!r}."
                )
        except (TypeError, ValueError):
            issues.append(f"Claimed score {claimed_score!r} is not numeric.")

    # Propagate existing validation errors
    issues.extend(provenance.validation_errors)

    return {
        "is_valid": len(issues) == 0,
        "issues": issues,
    }
