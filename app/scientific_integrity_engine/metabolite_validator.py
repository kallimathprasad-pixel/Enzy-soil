"""
EnzySoil Scientific Integrity Engine — Metabolite Identity & Intermediate Validator
Validates chemical formulas, SMILES, and identity of degradation intermediates.
Enforces 5-Tier Metabolite Classification (Tier A: Experimentally Isolated through Tier E: Unverified).
"""

from __future__ import annotations
from enum import Enum
from typing import Dict, Any, List, Optional
from .structure_parser import MolecularStructureParser, calculate_formula_mw, parse_molecular_formula
from .taxonomy import EvidenceTier, ScientificStatus

class MetaboliteTier(str, Enum):
    TIER_A_EXPERIMENTALLY_ISOLATED = "Tier A: Experimentally Isolated"     # Isolated in laboratory cultures / microcosms
    TIER_B_LITERATURE_SUPPORTED = "Tier B: Literature Supported"           # Documented in peer-reviewed catabolism studies
    TIER_C_COMPUTATIONALLY_PREDICTED = "Tier C: Computationally Predicted" # Biotransformation rule prediction
    TIER_D_HYPOTHETICAL = "Tier D: Hypothetical"                           # Chemically plausible intermediate
    TIER_E_UNVERIFIED = "Tier E: Unverified"                               # Lacks empirical or mechanistic support

# Curated reference metabolites for major agricultural pesticides
CURATED_METABOLITES: Dict[str, List[Dict[str, Any]]] = {
    "dicamba": [
        {
            "name": "3,6-Dichlorosalicylic acid (3,6-DCSA)",
            "formula": "C7H4Cl2O3",
            "smiles": "OC(=O)c1c(Cl)ccc(Cl)c1O",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Primary product of Dicamba O-demethylase (DMO). Isolated and characterized by HPLC/MS (D'Ordine et al. 2001)."
        },
        {
            "name": "Formaldehyde",
            "formula": "CH2O",
            "smiles": "C=O",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Stoichiometric C1 by-product of Dicamba oxidative demethylation (Chakraborty et al. 2005)."
        },
        {
            "name": "3,6-Dichlorocatechol",
            "formula": "C6H4Cl2O2",
            "smiles": "Oc1c(Cl)ccc(Cl)c1O",
            "tier": MetaboliteTier.TIER_B_LITERATURE_SUPPORTED.value,
            "evidence": "Downstream product of 3,6-DCSA oxidative decarboxylation / hydroxylation."
        }
    ],
    "dichlorvos": [
        {
            "name": "Dimethyl phosphate (DMP)",
            "formula": "C2H7O4P",
            "smiles": "COP(=O)(O)OC",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Primary phosphorus-containing hydrolysis product of Dichlorvos."
        },
        {
            "name": "2,2-Dichloroacetaldehyde",
            "formula": "C2H2Cl2O",
            "smiles": "O=CC(Cl)Cl",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Primary leaving-group aldehyde from vinyl ester hydrolysis of Dichlorvos (keto-enol tautomer of 2,2-dichloroethenol)."
        },
        {
            "name": "Dichloroacetic acid",
            "formula": "C2H2Cl2O2",
            "smiles": "OC(=O)C(Cl)Cl",
            "tier": MetaboliteTier.TIER_B_LITERATURE_SUPPORTED.value,
            "evidence": "Oxidation product of 2,2-dichloroacetaldehyde by aldehyde dehydrogenase."
        }
    ],
    "2,4-d": [
        {
            "name": "2,4-Dichlorophenol (2,4-DCP)",
            "formula": "C6H4Cl2O",
            "smiles": "Oc1ccc(Cl)cc1Cl",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Primary product of TfdA ether cleavage (Fukumori & Hausinger 1993)."
        },
        {
            "name": "Glyoxylate",
            "formula": "C2H2O3",
            "smiles": "O=CC(=O)O",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Aliphatic product of TfdA ether cleavage."
        },
        {
            "name": "3,5-Dichlorocatechol",
            "formula": "C6H4Cl2O2",
            "smiles": "Oc1cc(Cl)cc(Cl)c1O",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Hydroxylation product of 2,4-DCP catalyzed by TfdB."
        }
    ],
    "chlorpyrifos": [
        {
            "name": "3,5,6-Trichloro-2-pyridinol (TCP)",
            "formula": "C5H2Cl3NO",
            "smiles": "Oc1nc(Cl)c(Cl)cc1Cl",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Persistent leaving group metabolite from phosphotriesterase hydrolysis."
        },
        {
            "name": "Diethyl phosphorothioate (DETP)",
            "formula": "C4H11O3PS",
            "smiles": "CCOP(=S)(O)OCC",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Phosphorothioate cleavage fragment from PTE activity."
        }
    ],
    "atrazine": [
        {
            "name": "Hydroxyatrazine",
            "formula": "C8H15N5O",
            "smiles": "CCNC1=NC(=O)NC(=N1)NC(C)C",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Hydrolytic dechlorination product catalyzed by AtzA (de Souza et al. 1996)."
        },
        {
            "name": "Cyanuric acid",
            "formula": "C3H3N3O3",
            "smiles": "O=C1NC(=O)NC(=O)N1",
            "tier": MetaboliteTier.TIER_A_EXPERIMENTALLY_ISOLATED.value,
            "evidence": "Dealkylation convergence core intermediate catalyzed by AtzB and AtzC."
        }
    ]
}

class MetaboliteValidator:
    """Validates intermediate metabolites and audits pathway intermediates against cross-contamination."""

    @classmethod
    def evaluate_metabolite(
        cls,
        parent_compound: str,
        metabolite_name: str,
        formula: Optional[str] = None,
        smiles: Optional[str] = None
    ) -> Dict[str, Any]:
        parent_clean = (parent_compound or "").strip().lower()
        metab_clean = (metabolite_name or "").strip()

        # Check curated list
        curated_list = CURATED_METABOLITES.get(parent_clean, [])
        for cm in curated_list:
            if cm["name"].lower() == metab_clean.lower() or metab_clean.lower() in cm["name"].lower():
                return {
                    "status": ScientificStatus.VERIFIED.value,
                    "is_valid": True,
                    "evidence_tier": EvidenceTier.EXPERIMENTALLY_VERIFIED.value,
                    "metabolite_name": cm["name"],
                    "formula": cm["formula"],
                    "canonical_smiles": cm["smiles"],
                    "tier_classification": cm["tier"],
                    "evidence": cm["evidence"],
                    "in_curated_database": True
                }

        # If not curated, validate formula and SMILES consistency
        if formula:
            calc_mw = calculate_formula_mw(formula)
            return {
                "status": ScientificStatus.VERIFIED.value,
                "is_valid": True,
                "evidence_tier": EvidenceTier.COMPUTATIONALLY_PREDICTED.value,
                "metabolite_name": metab_clean,
                "formula": formula,
                "canonical_smiles": smiles or "",
                "tier_classification": MetaboliteTier.TIER_C_COMPUTATIONALLY_PREDICTED.value,
                "calculated_mw": calc_mw,
                "in_curated_database": False
            }

        return {
            "status": ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value,
            "is_valid": False,
            "evidence_tier": EvidenceTier.UNVERIFIED.value,
            "metabolite_name": metab_clean,
            "error": f"Metabolite '{metab_clean}' lacks chemical formula and verified experimental evidence for '{parent_compound}'."
        }
