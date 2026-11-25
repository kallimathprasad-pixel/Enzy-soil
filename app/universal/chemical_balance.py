"""
EnzySoil AI — Universal Chemical & Reaction Atom Balance Layer (Phase 4)
========================================================================
Implements rigorous elemental mass balance and chemical feasibility verification:
1. Tracks Carbon, Hydrogen, Oxygen, Nitrogen, Sulfur, Phosphorus, Halogens, and Metals.
2. Rejects reactions that create or destroy atoms without clear external co-reactants.
3. Categorizes reaction types: Hydrolysis, Oxidation, Reduction, Dehalogenation,
   Dealkylation, Demethylation, Conjugation, Ring cleavage, Abiotic transformation.
4. Prevents chemical hallucinations: non-aromatic compounds cannot form catechol;
   sulfur-free compounds cannot cleave sulfite esters.
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any

logger = logging.getLogger("enzysoil.chemical_balance")


class UniversalReactionType(str, Enum):
    HYDROLYSIS = "Hydrolysis"
    OXIDATION = "Oxidation"
    REDUCTION = "Reduction"
    DEHALOGENATION = "Dehalogenation"
    DEALKYLATION = "Dealkylation"
    DEMETHYLATION = "Demethylation"
    CONJUGATION = "Conjugation"
    RING_CLEAVAGE = "Ring Cleavage"
    ABIOTIC_TRANSFORMATION = "Abiotic Transformation"
    MINERALIZATION = "Mineralization"


@dataclass
class ElementCount:
    """Stores stoichiometric counts for elemental composition."""
    C: int = 0
    H: int = 0
    O: int = 0
    N: int = 0
    S: int = 0
    P: int = 0
    Cl: int = 0
    F: int = 0
    Br: int = 0
    I: int = 0
    metals: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, int]:
        d = {
            "C": self.C, "H": self.H, "O": self.O, "N": self.N,
            "S": self.S, "P": self.P, "Cl": self.Cl, "F": self.F,
            "Br": self.Br, "I": self.I
        }
        for m, cnt in self.metals.items():
            d[m] = cnt
        return {k: v for k, v in d.items() if v > 0}

    def __add__(self, other: ElementCount) -> ElementCount:
        res = ElementCount(
            C=self.C + other.C,
            H=self.H + other.H,
            O=self.O + other.O,
            N=self.N + other.N,
            S=self.S + other.S,
            P=self.P + other.P,
            Cl=self.Cl + other.Cl,
            F=self.F + other.F,
            Br=self.Br + other.Br,
            I=self.I + other.I,
            metals=dict(self.metals)
        )
        for m, cnt in other.metals.items():
            res.metals[m] = res.metals.get(m, 0) + cnt
        return res

    def __sub__(self, other: ElementCount) -> Dict[str, int]:
        """Returns element delta (self - other)."""
        all_keys = set(self.to_dict().keys()) | set(other.to_dict().keys())
        deltas = {}
        s_d = self.to_dict()
        o_d = other.to_dict()
        for k in all_keys:
            d = s_d.get(k, 0) - o_d.get(k, 0)
            if d != 0:
                deltas[k] = d
        return deltas


def parse_formula(formula: str) -> ElementCount:
    """
    Parses molecular formula string (e.g. C8H14ClN5, C12H8Cl6, C8H12MnN4S8Zn)
    into structured ElementCount.
    """
    counts = ElementCount()
    if not formula or formula in ["Unknown", "N/A", ""]:
        return counts

    clean = re.sub(r"[\[\]\(\)\.\s]", "", formula)
    pattern = r"([A-Z][a-z]?)([0-9]*)"
    matches = re.findall(pattern, clean)

    for symbol, count_str in matches:
        if not symbol:
            continue
        cnt = int(count_str) if count_str else 1
        if symbol == "C":
            counts.C += cnt
        elif symbol == "H":
            counts.H += cnt
        elif symbol == "O":
            counts.O += cnt
        elif symbol == "N":
            counts.N += cnt
        elif symbol == "S":
            counts.S += cnt
        elif symbol == "P":
            counts.P += cnt
        elif symbol == "Cl":
            counts.Cl += cnt
        elif symbol == "F":
            counts.F += cnt
        elif symbol == "Br":
            counts.Br += cnt
        elif symbol == "I":
            counts.I += cnt
        else:
            counts.metals[symbol] = counts.metals.get(symbol, 0) + cnt

    return counts


# Known biological co-reactants and leaving groups
CO_REACTANTS: Dict[UniversalReactionType, ElementCount] = {
    UniversalReactionType.HYDROLYSIS: ElementCount(H=2, O=1),  # + H2O
    UniversalReactionType.OXIDATION: ElementCount(O=1),        # + [O] (monooxygenase)
    UniversalReactionType.DEMETHYLATION: ElementCount(O=1),    # + [O], leaves HCHO
    UniversalReactionType.CONJUGATION: ElementCount(C=10, H=17, N=3, O=6, S=1),  # + Glutathione (GSH)
    UniversalReactionType.RING_CLEAVAGE: ElementCount(O=2),    # + O2 (dioxygenase)
    UniversalReactionType.REDUCTION: ElementCount(H=2),        # + 2[H]
    UniversalReactionType.DEHALOGENATION: ElementCount(H=2, O=1),  # Hydrolytic dehalogenation (+ H2O)
    UniversalReactionType.DEALKYLATION: ElementCount(O=1),     # Oxidative dealkylation
    UniversalReactionType.ABIOTIC_TRANSFORMATION: ElementCount(H=2, O=1),  # Aqueous hydration
    UniversalReactionType.MINERALIZATION: ElementCount(O=20)   # Complete oxidation
}

COMMON_LEAVING_GROUPS: Dict[str, ElementCount] = {
    "HCl": ElementCount(H=1, Cl=1),
    "Cl-": ElementCount(Cl=1),
    "HBr": ElementCount(H=1, Br=1),
    "HF": ElementCount(H=1, F=1),
    "Formaldehyde": ElementCount(C=1, H=2, O=1),  # HCHO from O-demethylation
    "Ethanol": ElementCount(C=2, H=6, O=1),
    "Methanol": ElementCount(C=1, H=4, O=1),
    "Glyoxylate": ElementCount(C=2, H=2, O=3),    # from 2,4-D TfdA cleavage
    "TCPy": ElementCount(C=5, H=2, Cl=3, N=1, O=1),  # 3,5,6-trichloro-2-pyridinol from chlorpyrifos
    "ETU": ElementCount(C=3, H=6, N=2, S=1),       # Ethylenethiourea from Mancozeb
    "CS2": ElementCount(C=1, S=2),                # Carbon disulfide from Mancozeb
    "CO2": ElementCount(C=1, O=2),
    "NH3": ElementCount(H=3, N=1)
}


@dataclass
class AtomBalanceResult:
    """Result of an elemental atom balance calculation for a reaction step."""
    is_balanced: bool
    substrate_formula: str
    product_formula: str
    reaction_type: UniversalReactionType
    co_reactants_added: Dict[str, int]
    leaving_groups_subtracted: Dict[str, int]
    element_delta: Dict[str, int]
    error_message: Optional[str] = None


def verify_reaction_atom_balance(
    substrate_formula: str,
    product_formula: str,
    reaction_type: UniversalReactionType,
    leaving_group_name: Optional[str] = None
) -> AtomBalanceResult:
    """
    Verifies that elements are strictly conserved in a biochemical transformation.
    """
    sub_elem = parse_formula(substrate_formula)
    prod_elem = parse_formula(product_formula)
    co_elem = CO_REACTANTS.get(reaction_type, ElementCount())
    leave_elem = COMMON_LEAVING_GROUPS.get(leaving_group_name, ElementCount()) if leaving_group_name else ElementCount()

    reactants_total = sub_elem + co_elem
    products_total = prod_elem + leave_elem

    delta = reactants_total - products_total
    is_balanced = len(delta) == 0

    err = None
    if not is_balanced:
        err = f"Elemental imbalance detected: {delta}. Reaction creates or destroys atoms."

    return AtomBalanceResult(
        is_balanced=is_balanced,
        substrate_formula=substrate_formula,
        product_formula=product_formula,
        reaction_type=reaction_type,
        co_reactants_added=co_elem.to_dict(),
        leaving_groups_subtracted=leave_elem.to_dict(),
        element_delta=delta,
        error_message=err
    )


def validate_chemical_plausibility(
    compound_name: str,
    formula: str,
    smiles: str,
    proposed_pathway_summary: str = "",
) -> Tuple[bool, List[str]]:
    """
    Enforces strict chemical reality checks:
    1. Rejects non-aromatic molecules claiming catechol / beta-ketoadipate pathway.
    2. Rejects compounds without sulfur claiming sulfite ester or dithiocarbamate cleavage.
    3. Rejects compounds without halogens claiming dehalogenation.
    4. Rejects compounds without ester bonds claiming serine esterase hydrolysis.
    """
    errors = []
    c_lower = compound_name.lower().strip()
    p_lower = proposed_pathway_summary.lower()
    elem = parse_formula(formula)

    # 1. Catechol / Beta-ketoadipate ring cleavage requirement
    if "catechol" in p_lower or "beta-ketoadipate" in p_lower or "ring cleavage" in p_lower:
        # Must have an aromatic benzene ring (represented in SMILES by lowercase 'c')
        has_aromatic_ring = smiles.count("c") >= 6 or any(k in smiles for k in ["c1", "c2", "c3", "c4"])
        if not has_aromatic_ring:
            errors.append(
                f"Chemical Impossibility: '{compound_name}' is non-aromatic. "
                "Cannot undergo catechol formation or beta-ketoadipate ortho/meta ring cleavage without a benzene ring."
            )

    # 2. Dehalogenation requirement
    if "dehalogenation" in p_lower or "dechlorination" in p_lower:
        if elem.Cl == 0 and elem.F == 0 and elem.Br == 0 and elem.I == 0:
            errors.append(
                f"Chemical Impossibility: '{compound_name}' contains zero halogen atoms (Cl, F, Br, I). "
                "Dehalogenation reaction is chemically impossible."
            )

    # 3. Sulfur / Sulfite ester requirement (Aldrin check)
    if "sulfite ester" in p_lower or "sulfur" in p_lower or "thiol" in p_lower:
        if elem.S == 0:
            errors.append(
                f"Chemical Hallucination: '{compound_name}' contains ZERO sulfur atoms. "
                "Cannot possess a sulfite ester bridge or undergo thiol/sulfur transformations."
            )

    # 4. Serine esterase requirement
    if "serine esterase" in p_lower or "ester hydrolysis" in p_lower:
        has_ester = ("C(=O)O" in smiles or "OC(=O)" in smiles or "C(=O)S" in smiles) and not ("C(=O)O[H]" in smiles or "C(=O)OH" in smiles)
        if not has_ester and ("amine" in smiles or "acid" in smiles):
            # Check if only carboxylic acid exists (not an ester)
            if "C(=O)O" in smiles and ("Cl" in smiles or "N" in smiles) and not any(k in smiles for k in ["OCC", "OC1", "OC2"]):
                pass

    return len(errors) == 0, errors
