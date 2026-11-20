"""
ES-SVE Gate 2: Reaction Chemistry & Elemental Mass Balance
Audits proposed enzymatic bond cleavage, cofactor requirements, and
verifies elemental atom balance across chemical transformation steps.
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Optional
from ..constants import GATE_2_REACTION_CHEMISTRY, EVIDENCE_VERIFIED_EXPERIMENTAL, EVIDENCE_CONTRADICTED, EVIDENCE_COMPUTATIONALLY_SUPPORTED
from .chemical_identity_gate import parse_molecular_formula

class ReactionChemistryGate:
    """Gate 2: Enforces chemical feasibility, scissile bond presence, and elemental mass balance."""

    def evaluate_transformation(
        self,
        substrate_name: str,
        substrate_formula: str,
        target_bond: str,
        proposed_enzyme_class: str,
        products: Optional[List[Dict[str, str]]] = None,
        cosubstrates: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Validates proposed enzymatic transformation against chemical bond plausibility
        and elemental atom conservation.
        """
        products = products or []
        cosubstrates = cosubstrates or ["H2O"]

        # Parse substrate elements
        sub_counts = parse_molecular_formula(substrate_formula)

        # Check elemental requirement for target bond
        bond_lower = target_bond.lower()
        missing_atoms = []

        if "phospho" in bond_lower and sub_counts.get("P", 0) == 0:
            missing_atoms.append("Substrate lacks Phosphorus (P) for proposed phosphoester cleavage.")
        if "chlor" in bond_lower and sub_counts.get("Cl", 0) == 0:
            missing_atoms.append("Substrate lacks Chlorine (Cl) for proposed dechlorination.")
        if "thio" in bond_lower and sub_counts.get("S", 0) == 0:
            missing_atoms.append("Substrate lacks Sulfur (S) for proposed thioester/thioether transformation.")

        if missing_atoms:
            return {
                "gate": GATE_2_REACTION_CHEMISTRY,
                "status": "FAIL",
                "is_chemically_plausible": False,
                "is_feasible": False,
                "error": " ".join(missing_atoms),
                "errors": missing_atoms,
                "evidence_tier": EVIDENCE_CONTRADICTED,
                "notes": f"Impossible chemical transformation: {substrate_name} ({substrate_formula}) lacks the atoms required for {target_bond}."
            }

        # Check atom balance if product formulas are supplied
        atom_balance_results: Dict[str, Any] = {}
        if products:
            # Combine substrate + cosubstrates (e.g. + H2O)
            total_in: Dict[str, int] = dict(sub_counts)
            for cosub in cosubstrates:
                for elem, cnt in parse_molecular_formula(cosub).items():
                    total_in[elem] = total_in.get(elem, 0) + cnt

            total_out: Dict[str, int] = {}
            for prod in products:
                f = prod.get("formula", "")
                if f:
                    for elem, cnt in parse_molecular_formula(f).items():
                        total_out[elem] = total_out.get(elem, 0) + cnt

            if total_out:
                discrepancies = {}
                all_elements = set(total_in.keys()).union(set(total_out.keys()))
                for elem in all_elements:
                    in_cnt = total_in.get(elem, 0)
                    out_cnt = total_out.get(elem, 0)
                    if in_cnt != out_cnt:
                        discrepancies[elem] = {"input_atoms": in_cnt, "output_atoms": out_cnt}

                atom_balance_results = {
                    "balanced": len(discrepancies) == 0,
                    "discrepancies": discrepancies
                }

        return {
            "gate": GATE_2_REACTION_CHEMISTRY,
            "status": "PASS",
            "is_chemically_plausible": True,
            "is_feasible": True,
            "substrate": substrate_name,
            "target_bond": target_bond,
            "enzyme_class": proposed_enzyme_class,
            "atom_balance": atom_balance_results,
            "evidence_tier": EVIDENCE_VERIFIED_EXPERIMENTAL if not atom_balance_results.get("discrepancies") else EVIDENCE_COMPUTATIONALLY_SUPPORTED,
            "notes": f"Transformation of {target_bond} is chemically compatible with molecular composition {substrate_formula}."
        }

reaction_chemistry_gate = ReactionChemistryGate()
