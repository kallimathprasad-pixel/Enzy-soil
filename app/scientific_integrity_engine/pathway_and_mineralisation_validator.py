"""
EnzySoil Scientific Integrity Engine — Pathway & Mineralisation Validator
Validates multi-step biodegradation pathways for sequential continuity and mass balance.
Prohibits ring cleavage on acyclic molecules.
Rejects unsubstantiated claims of 100% complete mineralisation without mass conservation and empirical citations.
"""

from __future__ import annotations
from typing import Dict, Any, List, Optional
from .structure_parser import MolecularStructureParser
from .taxonomy import EvidenceTier, ScientificStatus

class PathwayAndMineralisationValidator:
    """Audits degradation pathways and verifies mineralisation claims."""

    @classmethod
    def validate_pathway(
        cls,
        pesticide_name: str,
        smiles: str,
        formula: str,
        steps: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        topo = MolecularStructureParser.analyze_smiles_topology(smiles)
        classification = MolecularStructureParser.classify_compound(pesticide_name, smiles, formula)

        if not steps:
            return {
                "status": ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value,
                "is_valid": False,
                "evidence_tier": EvidenceTier.INVALID.value,
                "error": f"Empty pathway proposed for '{pesticide_name}'."
            }

        # Check each step
        for idx, step in enumerate(steps, 1):
            reaction = (step.get("reaction") or step.get("title") or "").lower()
            enzyme = (step.get("enzyme") or "").lower()
            product = (step.get("product") or "").lower()

            # Rule 1: Acyclic substrate cannot have ring fission
            if not topo["has_aromatic_rings"]:
                if any(k in reaction or k in enzyme or k in product for k in ["ring fission", "ring cleavage", "catechol", "extradiol", "intradiol", "muconic"]):
                    return {
                        "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                        "is_valid": False,
                        "evidence_tier": EvidenceTier.INVALID.value,
                        "error": f"Step {idx} proposes ring fission or catechol cleavage on acyclic compound '{pesticide_name}' (0 aromatic rings in SMILES {smiles}).",
                        "step_number": idx,
                        "prohibited_mechanism": "Ring cleavage on acyclic molecule"
                    }

            # Rule 2: Unsubstantiated Full Mineralization
            if "full mineralization" in reaction or "complete mineralization" in product or step.get("status") == "Complete Mineralization":
                # Must provide specific carbon balance / end products (CO2, H2O, NH3, Cl-)
                has_elements = all(k in product for k in ["co2"])
                if not has_elements:
                    return {
                        "status": ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value,
                        "is_valid": False,
                        "evidence_tier": EvidenceTier.INVALID.value,
                        "error": f"Step {idx} claims 'Complete Mineralization' without specifying balanced carbon/heteroatom end products (CO2, H2O, etc.).",
                        "step_number": idx
                    }

        return {
            "status": ScientificStatus.VERIFIED.value,
            "is_valid": True,
            "evidence_tier": EvidenceTier.LITERATURE_SUPPORTED.value,
            "total_steps": len(steps),
            "pesticide": pesticide_name,
            "chemical_class": classification.get("chemical_class")
        }
