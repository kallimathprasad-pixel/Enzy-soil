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
    reaction_id: Optional[str] = None


def _species_to_elements(token: str) -> ElementCount:
    """Maps a co-reactant or byproduct name/formula token to elemental counts."""
    clean = (token or "").strip()
    if not clean:
        return ElementCount()
    low = clean.lower()
    alias_map: Dict[str, ElementCount] = {
        "h2o": ElementCount(H=2, O=1),
        "water": ElementCount(H=2, O=1),
        "o2": ElementCount(O=2),
        "[o]": ElementCount(O=1),
        "2[h]": ElementCount(H=2),
        "[h]": ElementCount(H=1),
        "h+": ElementCount(H=1),
        "gsh": ElementCount(C=10, H=17, N=3, O=6, S=1),
        "glutathione": ElementCount(C=10, H=17, N=3, O=6, S=1),
        "nadh": ElementCount(H=2),
        "nadph": ElementCount(H=2),
        "nad+": ElementCount(),
        "nadp+": ElementCount(),
        "fad": ElementCount(),
        "fadh2": ElementCount(H=2),
        "fe2+": ElementCount(),
        "zn2+": ElementCount(),
        "mn2+": ElementCount(),
        "atp": ElementCount(),
    }
    if low in alias_map:
        return alias_map[low]
    if clean in COMMON_LEAVING_GROUPS:
        return COMMON_LEAVING_GROUPS[clean]
    return parse_formula(clean)


def _resolve_reaction_type(reaction_type: Optional[UniversalReactionType | str]) -> UniversalReactionType:
    if isinstance(reaction_type, UniversalReactionType):
        return reaction_type
    if isinstance(reaction_type, str):
        for r in UniversalReactionType:
            if r.value.lower() == reaction_type.lower() or r.name.lower() == reaction_type.lower():
                return r
    return UniversalReactionType.ABIOTIC_TRANSFORMATION


def verify_reaction_atom_balance(
    substrate_formula: str,
    product_formula: str,
    reaction_type: Optional[UniversalReactionType | str] = None,
    leaving_group_name: Optional[str] = None,
    *,
    reaction_id: Optional[str] = None,
    cofactors: Optional[List[str]] = None,
    byproducts: Optional[List[str]] = None,
) -> AtomBalanceResult:
    """
    Verifies that elements are strictly conserved in a biochemical transformation.
    Supports both typed ``UniversalReactionType`` calls and structured
    ``cofactors`` / ``byproducts`` calls from ``evidence_gate.py``.
    """
    resolved_type = _resolve_reaction_type(reaction_type)
    sub_elem = parse_formula(substrate_formula)
    prod_elem = parse_formula(product_formula)

    if not sub_elem.to_dict() or not prod_elem.to_dict():
        return AtomBalanceResult(
            is_balanced=False,
            substrate_formula=substrate_formula or "",
            product_formula=product_formula or "",
            reaction_type=resolved_type,
            co_reactants_added={},
            leaving_groups_subtracted={},
            element_delta={},
            error_message="Substrate or product molecular formula is empty or unparseable.",
            reaction_id=reaction_id,
        )

    co_elem = CO_REACTANTS.get(resolved_type, ElementCount()) if cofactors is None else ElementCount()
    if cofactors:
        for cof in cofactors:
            co_elem = co_elem + _species_to_elements(str(cof))

    leave_elem = COMMON_LEAVING_GROUPS.get(leaving_group_name, ElementCount()) if leaving_group_name else ElementCount()
    if byproducts:
        for bp in byproducts:
            leave_elem = leave_elem + _species_to_elements(str(bp))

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
        reaction_type=resolved_type,
        co_reactants_added=co_elem.to_dict(),
        leaving_groups_subtracted=leave_elem.to_dict(),
        element_delta=delta,
        error_message=err,
        reaction_id=reaction_id,
    )


_ESTER_SMILES_RE = re.compile(
    r"(?:C\(=O\)O[Cc\[a-zA-Z]|O[Cc]\(=O\)|C\(=O\)S[Cc\[a-zA-Z]|S[Cc]\(=O\)|(?:[Cc1-9\]\)])OC\(=O\))"
)
_CARBOXYLIC_ACID_ONLY_RE = re.compile(r"C\(=O\)O(?:\)|$)|^OC\(=O\)")


def _parse_smiles_graph(smiles_str: str) -> Tuple[List[Tuple[str, bool]], Dict[int, Dict[int, int]]]:
    """
    Lightweight SMILES topology parser extracting heavy atoms and bond orders.
    Returns ``(atoms, adjacency)`` where each atom is ``(symbol, is_aromatic)``
    and ``adjacency[u][v]`` is bond order (1, 2, 3, or 4 for aromatic bonds).
    """
    atoms: List[Tuple[str, bool]] = []
    adj: Dict[int, Dict[int, int]] = {}
    ring_opens: Dict[str, Tuple[int, Optional[int]]] = {}
    stack: List[int] = []
    prev_atom: Optional[int] = None
    pending_bond: Optional[int] = None
    two_char_elems = {"Cl", "Br", "Si", "Se", "As", "Mn", "Zn", "Fe", "Cu", "Ca", "Na", "Mg"}

    def _add_edge(u: int, v: int, order: int) -> None:
        adj.setdefault(u, {})[v] = order
        adj.setdefault(v, {})[u] = order

    i = 0
    n = len(smiles_str)
    while i < n:
        ch = smiles_str[i]
        if ch in " \t\r\n":
            i += 1
            continue
        if ch == "(":
            if prev_atom is not None:
                stack.append(prev_atom)
            i += 1
            continue
        if ch == ")":
            if stack:
                prev_atom = stack.pop()
            pending_bond = None
            i += 1
            continue
        if ch in "-=#:/\\.~":
            if ch == "-":
                pending_bond = 1
            elif ch == "=":
                pending_bond = 2
            elif ch == "#":
                pending_bond = 3
            elif ch == ":":
                pending_bond = 4
            elif ch == ".":
                prev_atom = None
                pending_bond = None
            i += 1
            continue
        if ch == "%" and i + 2 < n and smiles_str[i + 1:i + 3].isdigit():
            rkey = smiles_str[i + 1:i + 3]
            i += 3
            if prev_atom is not None:
                if rkey in ring_opens:
                    open_atom, open_bond = ring_opens.pop(rkey)
                    if open_atom != prev_atom:
                        order = pending_bond or open_bond or (
                            4 if (atoms[open_atom][1] and atoms[prev_atom][1]) else 1
                        )
                        _add_edge(open_atom, prev_atom, order)
                else:
                    ring_opens[rkey] = (prev_atom, pending_bond)
                pending_bond = None
            continue
        if ch.isdigit():
            rkey = ch
            i += 1
            if prev_atom is not None:
                if rkey in ring_opens:
                    open_atom, open_bond = ring_opens.pop(rkey)
                    if open_atom != prev_atom:
                        order = pending_bond or open_bond or (
                            4 if (atoms[open_atom][1] and atoms[prev_atom][1]) else 1
                        )
                        _add_edge(open_atom, prev_atom, order)
                else:
                    ring_opens[rkey] = (prev_atom, pending_bond)
                pending_bond = None
            continue

        sym = ""
        is_arom = False
        if ch == "[":
            end = smiles_str.find("]", i + 1)
            if end == -1:
                break
            inner = smiles_str[i + 1:end]
            m = re.match(r"^\d*([A-Za-z][a-z]?)", inner)
            sym = m.group(1) if m else "C"
            is_arom = sym.islower()
            i = end + 1
        elif ch.isalpha():
            if i + 1 < n and smiles_str[i:i + 2] in two_char_elems:
                sym = smiles_str[i:i + 2]
                i += 2
            else:
                sym = ch
                is_arom = ch in "cnosp"
                i += 1
        else:
            i += 1
            continue

        idx = len(atoms)
        atoms.append((sym, is_arom))
        adj.setdefault(idx, {})
        if prev_atom is not None:
            order = pending_bond if pending_bond is not None else (
                4 if (is_arom and atoms[prev_atom][1]) else 1
            )
            _add_edge(prev_atom, idx, order)
        prev_atom = idx
        pending_bond = None

    return atoms, adj


def _has_aromatic_ring(smiles_str: str) -> bool:
    """
    Returns True when SMILES encodes a lowercase aromatic ring or a valid
    conjugated Kekule aromatic ring (e.g. 6-membered alternating double/single bonds).
    """
    if not smiles_str:
        return False

    try:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(smiles_str)
        if mol is not None:
            return any(atom.GetIsAromatic() for atom in mol.GetAtoms())
    except ImportError:
        pass

    atoms, adj = _parse_smiles_graph(smiles_str)
    if not atoms:
        return False

    arom_nodes = {idx for idx, (_, is_arom) in enumerate(atoms) if is_arom}
    if len(arom_nodes) >= 5:
        for start in arom_nodes:
            stack: List[Tuple[int, int]] = [(start, -1)]
            visited = set()
            while stack:
                node, parent = stack.pop()
                if node in visited:
                    return True
                visited.add(node)
                for nbr in adj.get(node, {}):
                    if nbr in arom_nodes and nbr != parent:
                        stack.append((nbr, node))

    # Kekule 6-membered conjugated ring detection (3 alternating double bonds)
    ring_eligible = {
        idx for idx, (sym, _) in enumerate(atoms)
        if sym.upper() in {"C", "N", "O", "S"} and len(adj.get(idx, {})) >= 2
    }
    for start in ring_eligible:
        path = [start]
        visited = {start}

        def _dfs(curr: int, prev_order: Optional[int]) -> bool:
            if len(path) == 6:
                closing = adj.get(curr, {}).get(start)
                if closing in (1, 2) and (prev_order is None or closing != prev_order):
                    orders = [adj[path[k]][path[k + 1]] for k in range(5)] + [closing]
                    return (
                        orders == [2, 1, 2, 1, 2, 1]
                        or orders == [1, 2, 1, 2, 1, 2]
                    )
                return False

            for nbr, order in adj.get(curr, {}).items():
                if nbr in ring_eligible and nbr not in visited and order in (1, 2):
                    if prev_order is not None and order == prev_order:
                        continue
                    visited.add(nbr)
                    path.append(nbr)
                    if _dfs(nbr, order):
                        return True
                    path.pop()
                    visited.remove(nbr)
            return False

        if _dfs(start, None):
            return True

    return False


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
    p_lower = (proposed_pathway_summary or "").lower()
    smiles_str = (smiles or "").strip()
    elem = parse_formula(formula)

    # 1. Catechol / Beta-ketoadipate ring cleavage requirement
    if "catechol" in p_lower or "beta-ketoadipate" in p_lower or "ring cleavage" in p_lower:
        if not _has_aromatic_ring(smiles_str):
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
    if ("serine esterase" in p_lower or "ester hydrolysis" in p_lower) and smiles_str:
        has_ester = bool(_ESTER_SMILES_RE.search(smiles_str))
        is_acid_without_ester = bool(_CARBOXYLIC_ACID_ONLY_RE.search(smiles_str)) and not has_ester
        if not has_ester or is_acid_without_ester:
            errors.append(
                f"Chemical Impossibility: '{compound_name}' lacks an ester linkage in SMILES '{smiles_str}'. "
                "Serine esterase / ester hydrolysis is chemically unsupported."
            )

    return len(errors) == 0, errors
