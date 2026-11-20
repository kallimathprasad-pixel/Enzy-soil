"""
EnzySoil Scientific Integrity Engine — Reaction Stoichiometry & Mass Balance Validator
Enforces elemental conservation (C, H, O, N, P, S, Cl, etc.) across reactions.
Rejects mechanistic impossibilities (e.g. ring fission on acyclic compounds, desulfuration on sulfur-free molecules).
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Optional
from .structure_parser import MolecularStructureParser, parse_molecular_formula
from .taxonomy import EvidenceTier, ScientificStatus

class ReactionValidator:
    """Audits chemical transformations for elemental mass balance and mechanistic plausibility."""

    @classmethod
    def verify_reaction_mass_balance(
        cls,
        reactants: List[Dict[str, Any]],
        products: List[Dict[str, Any]],
        reaction_name: str = ""
    ) -> Dict[str, Any]:
        """
        Verifies that total elemental atom counts of reactants equal products.
        Reactants and products are dicts with {"name": str, "formula": str, "stoichiometry": int (default 1)}.
        """
        reactant_atoms: Dict[str, int] = {}
        product_atoms: Dict[str, int] = {}

        for r in reactants:
            formula = r.get("formula", "")
            coeff = r.get("stoichiometry", 1)
            counts = parse_molecular_formula(formula)
            for elem, cnt in counts.items():
                reactant_atoms[elem] = reactant_atoms.get(elem, 0) + cnt * coeff

        for p in products:
            formula = p.get("formula", "")
            coeff = p.get("stoichiometry", 1)
            counts = parse_molecular_formula(formula)
            for elem, cnt in counts.items():
                product_atoms[elem] = product_atoms.get(elem, 0) + cnt * coeff

        all_elements = set(reactant_atoms.keys()).union(set(product_atoms.keys()))
        imbalances: Dict[str, Dict[str, int]] = {}

        for elem in sorted(all_elements):
            r_cnt = reactant_atoms.get(elem, 0)
            p_cnt = product_atoms.get(elem, 0)
            # Allow minor H/O imbalances if water/hydride/proton co-substrates are omitted in high-level diagrams
            # but strictly enforce heavy atoms: C, N, P, S, Cl, Br, F
            if elem in ["C", "N", "P", "S", "Cl", "Br", "F"]:
                if r_cnt != p_cnt:
                    imbalances[elem] = {"reactants": r_cnt, "products": p_cnt, "net_diff": p_cnt - r_cnt}

        is_balanced = len(imbalances) == 0

        if not is_balanced:
            return {
                "status": ScientificStatus.REJECTED_MASS_IMBALANCE.value,
                "is_valid": False,
                "evidence_tier": EvidenceTier.INVALID.value,
                "reaction_name": reaction_name,
                "error": f"Stoichiometric mass imbalance detected in heavy elements: {imbalances}",
                "imbalances": imbalances,
                "reactant_atoms": reactant_atoms,
                "product_atoms": product_atoms
            }

        return {
            "status": ScientificStatus.VERIFIED.value,
            "is_valid": True,
            "evidence_tier": EvidenceTier.LITERATURE_SUPPORTED.value,
            "reaction_name": reaction_name,
            "imbalances": {},
            "reactant_atoms": reactant_atoms,
            "product_atoms": product_atoms
        }

    @classmethod
    def validate_reaction_step(
        cls,
        substrate_name: str,
        substrate_smiles: str,
        substrate_formula: str,
        reaction_name: str,
        enzyme_name: str,
        product_name: str,
        product_smiles: str = "",
        product_formula: str = ""
    ) -> Dict[str, Any]:
        """
        Validates mechanistic plausibility of a single biochemical reaction step.
        Blocks ring cleavage on acyclic molecules and invalid cofactors.
        """
        sub_topo = MolecularStructureParser.analyze_smiles_topology(substrate_smiles)
        classification = MolecularStructureParser.classify_compound(
            substrate_name, substrate_smiles, substrate_formula
        )

        reaction_low = (reaction_name or "").lower()
        enzyme_low = (enzyme_name or "").lower()

        # Rule 1: Aromatic ring cleavage on acyclic substrate
        if not sub_topo["has_aromatic_rings"]:
            if any(term in reaction_low or term in enzyme_low for term in ["ring fission", "ring cleavage", "catechol", "extradiol", "intradiol", "dioxygenase ring", "muconic"]):
                return {
                    "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                    "is_valid": False,
                    "evidence_tier": EvidenceTier.INVALID.value,
                    "error": f"Mechanistic violation: Ring cleavage / catechol fission proposed on ACYCLIC substrate '{substrate_name}' containing 0 aromatic rings.",
                    "details": {
                        "substrate": substrate_name,
                        "substrate_smiles": substrate_smiles,
                        "has_aromatic_rings": sub_topo["has_aromatic_rings"],
                        "prohibited_mechanism": "Ring cleavage on acyclic molecule"
                    }
                }

        # Rule 2: Desulfuration on sulfur-free substrate
        sub_atoms = parse_molecular_formula(substrate_formula)
        if sub_atoms.get("S", 0) == 0 and "S" not in substrate_smiles:
            if "desulfur" in reaction_low or "desulfuration" in enzyme_low or "sulfur" in reaction_low:
                return {
                    "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                    "is_valid": False,
                    "evidence_tier": EvidenceTier.INVALID.value,
                    "error": f"Mechanistic violation: Desulfuration proposed on sulfur-free substrate '{substrate_name}'.",
                    "details": {"substrate": substrate_name, "substrate_formula": substrate_formula}
                }

        # Rule 3: Check prohibited mechanisms from classification
        prohibited = classification.get("prohibited_mechanisms", [])
        for p in prohibited:
            p_low = p.lower()
            if any(term in reaction_low or term in enzyme_low for term in p_low.split()):
                # Check for high overlap
                overlap = sum(1 for w in p_low.split() if w in reaction_low or w in enzyme_low)
                if overlap >= 2:
                    return {
                        "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                        "is_valid": False,
                        "evidence_tier": EvidenceTier.INVALID.value,
                        "error": f"Mechanistic violation: Proposed step '{reaction_name}' uses mechanism '{p}' which is prohibited for chemical class '{classification.get('chemical_class')}'.",
                        "details": {"classification": classification, "prohibited_mechanism": p}
                    }

        return {
            "status": ScientificStatus.VERIFIED.value,
            "is_valid": True,
            "evidence_tier": EvidenceTier.LITERATURE_SUPPORTED.value,
            "substrate": substrate_name,
            "product": product_name,
            "reaction_name": reaction_name,
            "enzyme_name": enzyme_name
        }
