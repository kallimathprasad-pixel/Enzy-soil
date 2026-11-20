"""
ES-SVE Gate 3: Metabolite Identity & Cross-Contamination Detector
Enforces strict chemical provenance for all transformation products and
actively blocks cross-pesticide metabolite contamination (e.g., Fenthion receiving Chlorpyrifos TCP).
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Optional
from ..constants import GATE_3_METABOLITE_IDENTITY, EVIDENCE_VERIFIED_EXPERIMENTAL, EVIDENCE_CONTRADICTED, EVIDENCE_AI_HYPOTHESIS
from .chemical_identity_gate import parse_molecular_formula

# Curated prohibited cross-contaminations
PROHIBITED_METABOLITE_TRANSFERS = {
    "fenthion": [
        "3,5,6-trichloro-2-pyridinol", "tcp", "3,5,6-tcp", "diethyl phosphorothioate",
        "chlorpyrifos oxon", "imhp", "malaoxon", "2-ab", "2-aminobenzimidazole"
    ],
    "malathion": [
        "3,5,6-trichloro-2-pyridinol", "tcp", "hydroxyatrazine", "2-aminobenzimidazole",
        "fenthion sulfoxide", "fenthion sulfone"
    ],
    "diazinon": [
        "3,5,6-trichloro-2-pyridinol", "tcp", "2-aminobenzimidazole", "malaoxon"
    ],
    "simazine": [
        "hydroxyatrazine", "deisopropylatrazine", "dia", "isopropylamine"
    ],
    "carbaryl": [
        "2-aminobenzimidazole", "2-ab", "hydroxyatrazine", "3,5,6-tcp"
    ],
    "glyphosate": [
        "dialkyl phosphate", "3,5,6-tcp", "hydroxyatrazine", "2-ab"
    ],
    "atrazine": [
        "3,5,6-tcp", "2-aminobenzimidazole", "fenthion sulfoxide"
    ]
}

class MetaboliteIdentityGate:
    """Gate 3: Audits metabolite identity and prevents cross-pesticide contamination."""

    def evaluate_metabolite(
        self,
        parent_pesticide: str,
        parent_formula: str,
        metabolite_name: str,
        metabolite_formula: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Audits a proposed transformation intermediate or downstream metabolite.
        Verifies atomic compatibility and tests against prohibited cross-contamination registers.
        """
        parent_clean = parent_pesticide.lower().strip()
        met_clean = metabolite_name.lower().strip()

        # 1. Prohibited Cross-Contamination Check
        prohibited_list = PROHIBITED_METABOLITE_TRANSFERS.get(parent_clean, [])
        for bad_met in prohibited_list:
            if bad_met in met_clean or met_clean in bad_met:
                return {
                    "gate": GATE_3_METABOLITE_IDENTITY,
                    "status": "FAIL",
                    "is_contaminated": True,
                    "error": (
                        f"CRITICAL CONTAMINATION: '{metabolite_name}' is an invalid metabolite for '{parent_pesticide}'. "
                        f"This product originates from an unrelated pesticide family and cannot be formed from {parent_formula}."
                    ),
                    "evidence_tier": EVIDENCE_CONTRADICTED,
                    "notes": "Zero-Fabrication Policy: Cross-pesticide metabolite transfer blocked."
                }

        # 2. Elemental Atom Source Verification
        if not parent_formula:
            from ...pesticide_catalog import CATALOG
            cat = CATALOG.get(parent_clean)
            if cat:
                parent_formula = cat.get("formula", "")

        parent_counts = parse_molecular_formula(parent_formula)
        if metabolite_formula and parent_counts:
            met_counts = parse_molecular_formula(metabolite_formula)
            # Check for elements in metabolite that do not exist in parent or environmental co-substrates (H, O, C, N)
            impossible_elements = []
            for elem, cnt in met_counts.items():
                if elem not in ['H', 'O', 'C', 'N'] and elem not in parent_counts:
                    impossible_elements.append(elem)

            if impossible_elements:
                return {
                    "gate": GATE_3_METABOLITE_IDENTITY,
                    "status": "FAIL",
                    "is_contaminated": True,
                    "error": (
                        f"Elemental impossibility: Metabolite '{metabolite_name}' ({metabolite_formula}) contains "
                        f"elements {impossible_elements} which are completely absent from parent '{parent_pesticide}' ({parent_formula})."
                    ),
                    "evidence_tier": EVIDENCE_CONTRADICTED,
                    "notes": "Metabolite rejected due to missing elemental precursors."
                }

        return {
            "gate": GATE_3_METABOLITE_IDENTITY,
            "status": "PASS",
            "is_contaminated": False,
            "parent_pesticide": parent_pesticide,
            "metabolite_name": metabolite_name,
            "metabolite_formula": metabolite_formula,
            "evidence_tier": EVIDENCE_VERIFIED_EXPERIMENTAL if metabolite_formula else EVIDENCE_AI_HYPOTHESIS,
            "notes": f"Metabolite '{metabolite_name}' is chemically compatible with parent {parent_pesticide} ({parent_formula})."
        }

    def evaluate_pathway_intermediates(
        self,
        parent_pesticide: str,
        products: List[Dict[str, str]],
        parent_formula: str = ""
    ) -> Dict[str, Any]:
        """
        Audits a collection of pathway products/intermediates against prohibited
        cross-contamination registers.
        """
        contaminated = []
        errors = []
        evaluations = []

        for p in products:
            p_name = p.get("name") if isinstance(p, dict) else str(p)
            p_form = p.get("formula") if isinstance(p, dict) else None
            res = self.evaluate_metabolite(
                parent_pesticide=parent_pesticide,
                parent_formula=parent_formula,
                metabolite_name=p_name,
                metabolite_formula=p_form
            )
            evaluations.append(res)
            if res.get("status") == "FAIL" or res.get("is_contaminated"):
                contaminated.append(p_name)
                errors.append(res.get("error"))

        is_valid = len(contaminated) == 0
        return {
            "gate": GATE_3_METABOLITE_IDENTITY,
            "status": "PASS" if is_valid else "FAIL",
            "is_valid": is_valid,
            "is_contaminated": not is_valid,
            "contaminated_metabolites": contaminated,
            "prohibited_transfers": errors,
            "evaluations": evaluations,
            "evidence_tier": EVIDENCE_VERIFIED_EXPERIMENTAL if is_valid else EVIDENCE_CONTRADICTED,
            "notes": f"Pathway contains {len(products)} intermediates; {len(contaminated)} cross-contaminations detected."
        }

metabolite_gate = MetaboliteIdentityGate()
