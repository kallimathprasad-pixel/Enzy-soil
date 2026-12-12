"""
Universal Chemical Identity Validator (Phase 1)
=============================================

Scientifically rigorous, reusable chemical-identity validation layer for all
pesticide and xenobiotic records across EnzySoil AI.

Validates:
  1. Canonical chemical name & synonyms
  2. CAS Registry Number format & check-digit checksum
  3. PubChem CID uniqueness across the active catalogue
  4. Molecular formula (extended Hill / salt / hydrate / coordination parsing)
  5. Molecular weight against IUPAC standard atomic weights
  6. Canonical and isomeric SMILES (RDKit when available, honest partial lexer otherwise)
  7. InChI & InChIKey format, connectivity, and formula-layer alignment
  8. Stereochemistry presence and consistency with stereoisomer cues
  9. Salts, counterions, and multicomponent coordination complexes
 10. UVCB substances and undefined mixtures

Outputs four independent status dimensions:
  - chemical_identity_status
  - structure_validation_status
  - external_source_verification_status
  - conflict_resolution_status

Never fabricates SMILES, formulas, CIDs, or CAS numbers. Never marks a record
VERIFIED solely from populated fields or molecular-weight arithmetic agreement.
"""
from __future__ import annotations

import datetime
import json
import logging
import re
import sqlite3
import threading
import time
import urllib.parse
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import httpx

logger = logging.getLogger("enzysoil.chemical_identity_validator")

# ---------------------------------------------------------------------------
# Optional RDKit strategy (explicitly declared in all validation outputs)
# ---------------------------------------------------------------------------
try:
    from rdkit import Chem  # type: ignore
    from rdkit.Chem import Descriptors, rdMolDescriptors  # type: ignore
    from rdkit.Chem.inchi import MolToInchiKey  # type: ignore

    _RDKIT_AVAILABLE = True
    try:
        from rdkit import __version__ as _RDKIT_VERSION  # type: ignore
    except Exception:
        _RDKIT_VERSION = "unknown"
except ImportError:
    Chem = None  # type: ignore
    Descriptors = None  # type: ignore
    rdMolDescriptors = None  # type: ignore
    MolToInchiKey = None  # type: ignore
    _RDKIT_AVAILABLE = False
    _RDKIT_VERSION = None


def get_rdkit_capability() -> Dict[str, Any]:
    """Return explicit metadata about optional RDKit availability and limitations."""
    return {
        "rdkit_available": _RDKIT_AVAILABLE,
        "rdkit_version": _RDKIT_VERSION,
        "validation_backend": (
            "rdkit"
            if _RDKIT_AVAILABLE
            else "pure_python_partial_heavy_atom_only"
        ),
        "limitations": [] if _RDKIT_AVAILABLE else [
            "RDKit is not installed in the runtime environment. Pure-Python SMILES parsing checks syntax balance, fragment separation, formal charge sum, stereochemical tokens, and explicit heavy-atom element counts only; it does NOT verify complete Hückel aromaticity/kekulization, implicit hydrogen counts, graph canonicalization, unassigned stereocenters, or standalone InChIKey calculation."
        ],
    }


# ---------------------------------------------------------------------------
# Expanded IUPAC Standard Atomic Weights (g/mol)
# ---------------------------------------------------------------------------
ATOMIC_WEIGHTS: Dict[str, float] = {
    "H": 1.008,
    "He": 4.0026,
    "Li": 6.94,
    "Be": 9.0122,
    "B": 10.81,
    "C": 12.011,
    "N": 14.007,
    "O": 15.999,
    "F": 18.998,
    "Na": 22.990,
    "Mg": 24.305,
    "Al": 26.982,
    "Si": 28.085,
    "P": 30.974,
    "S": 32.06,
    "Cl": 35.45,
    "K": 39.098,
    "Ca": 40.078,
    "Ti": 47.867,
    "Cr": 51.996,
    "Mn": 54.938,
    "Fe": 55.845,
    "Co": 58.933,
    "Ni": 58.693,
    "Cu": 63.546,
    "Zn": 65.38,
    "As": 74.922,
    "Se": 78.971,
    "Br": 79.904,
    "Cd": 112.414,
    "Sn": 118.71,
    "I": 126.904,
    "Ba": 137.327,
    "Hg": 200.592,
    "Pb": 207.2,
}

_ORGANIC_SUBSET_ONE = {"B", "C", "N", "O", "P", "S", "F", "I", "b", "c", "n", "o", "p", "s"}
_ORGANIC_SUBSET_TWO = {"Cl", "Br"}
_METAL_ELEMENTS = {
    "Li", "Be", "Na", "Mg", "Al", "K", "Ca", "Ti", "Cr", "Mn",
    "Fe", "Co", "Ni", "Cu", "Zn", "As", "Cd", "Sn", "Ba", "Hg", "Pb",
}

_CAS_FORMAT_RE = re.compile(r"^\d{2,7}-\d{2}-\d$")
_INCHIKEY_FORMAT_RE = re.compile(r"^[A-Z]{14}-[A-Z]{10}-[A-Z]$")
_PLACEHOLDER_NAME_RE = re.compile(
    r"(differentiated\s+xenobiotic|synthetic\s+target|unlisted\s+pesticide|"
    r"\binferred\b|placeholder|unknown\s+compound|\btbd\b|\bn/a\b)",
    re.IGNORECASE,
)

# Stereochemical cue patterns in common or IUPAC pesticide names
_DEFINED_STEREO_NAME_RE = re.compile(
    r"(?:\((?:(?:\d+[a-z]{0,2})?[RS]|\d*[EZ])(?:,(?:(?:\d+[a-z]{0,2})?[RS]|\d*[EZ]))*\)"
    r"|(?:^|[\s-])(?i:lambda|tau|zeta|gamma|alpha|beta|cis|trans)-(?=[A-Za-z]))"
)
_RACEMIC_OR_MIX_STEREO_RE = re.compile(
    r"(?:\((?:\d*[a-z]{0,2}RS|E,Z|1EZ|EZ)\)|racemic|isomer\s+mixture)",
    re.IGNORECASE,
)

# UVCB and undefined mixture heuristics
_UVCB_NAME_RE = re.compile(
    r"(paraffin\s+oil|petroleum\s+(?:oil|distillate)|mineral\s+oil|distillates?\b|"
    r"white\s+mineral\s+oil|extract\b|essential\s+oil|vegetable\s+oil|soap|"
    r"fatty\s+acids|complex\s+mixture|uvcb|undefined\s+mixture)",
    re.IGNORECASE,
)
_DEFINED_MIXTURE_NAME_RE = re.compile(
    r"(complex\s+mixture|mixture\s*\(|B1a\s+and\s+B1b|homolog)",
    re.IGNORECASE,
)
_SALT_NAME_RE = re.compile(
    r"(benzoate|bromide|dibromide|chloride|hydrochloride|sulfate|sulphate|"
    r"phosphate|sodium|potassium|calcium|ammonium|dimethylamine|isopropylamine|"
    r"olamine|diethylamine|potassium\s+salt|salt\b|complex)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Four Independent Status Enumerations
# ---------------------------------------------------------------------------

class ChemicalIdentityStatus(str, Enum):
    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    CONFLICTING = "CONFLICTING"
    UVCB_OR_MIXTURE = "UVCB_OR_MIXTURE"
    UNVERIFIED_STUB = "UNVERIFIED_STUB"
    MISSING_IDENTITY = "MISSING_IDENTITY"
    INVALID = "INVALID"


class StructureValidationStatus(str, Enum):
    RDKIT_VERIFIED = "RDKIT_VERIFIED"
    PARTIAL_HEAVY_ATOM_MATCH_ONLY = "PARTIAL_HEAVY_ATOM_MATCH_ONLY"
    SMILES_FORMULA_MISMATCH = "SMILES_FORMULA_MISMATCH"
    SMILES_SYNTAX_INVALID = "SMILES_SYNTAX_INVALID"
    MISSING_STRUCTURE = "MISSING_STRUCTURE"
    SALT_OR_MIXTURE_INCOMPLETE = "SALT_OR_MIXTURE_INCOMPLETE"
    STEREOCHEMISTRY_UNSPECIFIED = "STEREOCHEMISTRY_UNSPECIFIED"
    NOT_APPLICABLE_UVCB = "NOT_APPLICABLE_UVCB"


class ExternalSourceVerificationStatus(str, Enum):
    PUBCHEM_MULTI_KEY_CORROBORATED = "PUBCHEM_MULTI_KEY_CORROBORATED"
    PUBCHEM_VERIFIED = "PUBCHEM_VERIFIED"
    PUBCHEM_PARTIAL_MATCH = "PUBCHEM_PARTIAL_MATCH"
    SOURCE_CONFLICT = "SOURCE_CONFLICT"
    NOT_FOUND_IN_EXTERNAL_SOURCE = "NOT_FOUND_IN_EXTERNAL_SOURCE"
    EXTERNAL_LOOKUP_FAILED = "EXTERNAL_LOOKUP_FAILED"
    EXTERNAL_RATE_LIMITED = "EXTERNAL_RATE_LIMITED"
    NOT_CHECKED_OFFLINE = "NOT_CHECKED_OFFLINE"


class ConflictResolutionStatus(str, Enum):
    NO_CONFLICT = "NO_CONFLICT"
    QUARANTINED_PENDING_REVIEW = "QUARANTINED_PENDING_REVIEW"
    PROPOSED_CORRECTION_PENDING_APPROVAL = "PROPOSED_CORRECTION_PENDING_APPROVAL"
    RESOLVED_APPROVED = "RESOLVED_APPROVED"
    REJECTED_INVALID = "REJECTED_INVALID"


# ---------------------------------------------------------------------------
# Structured Data Models
# ---------------------------------------------------------------------------

@dataclass
class ExternalLookupEvidence:
    """Traceable external database query and payload summary."""
    source: str
    query_type: str  # name | cas | cid | synonyms
    query_value: str
    url: str
    http_status: Optional[int]
    retrieved_at: str
    cid: Optional[int] = None
    title: Optional[str] = None
    iupac_name: Optional[str] = None
    formula: Optional[str] = None
    molecular_weight: Optional[float] = None
    canonical_smiles: Optional[str] = None
    isomeric_smiles: Optional[str] = None
    inchi: Optional[str] = None
    inchikey: Optional[str] = None
    cas_xrefs: List[str] = field(default_factory=list)
    synonyms: List[str] = field(default_factory=list)
    candidate_cids: List[int] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class ChemicalValidationReport:
    """Complete Phase 1 chemical-identity, structure, provenance, and quarantine report."""
    record_key: str
    compound_name: str
    chemical_identity_status: ChemicalIdentityStatus
    structure_validation_status: StructureValidationStatus
    external_source_verification_status: ExternalSourceVerificationStatus
    conflict_resolution_status: ConflictResolutionStatus
    quarantined: bool
    rdkit_available: bool
    structure_validation_backend: str
    cas_validation: Dict[str, Any]
    cid_uniqueness: Dict[str, Any]
    formula_validation: Dict[str, Any]
    mw_validation: Dict[str, Any]
    smiles_validation: Dict[str, Any]
    inchi_validation: Dict[str, Any]
    stereochemistry_validation: Dict[str, Any]
    salt_mixture_validation: Dict[str, Any]
    uvcb_classification: Dict[str, Any]
    original_values: Dict[str, Any]
    proposed_corrections: Dict[str, Any] = field(default_factory=dict)
    conflicts: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    evidence_sources: List[str] = field(default_factory=list)
    external_evidence: List[ExternalLookupEvidence] = field(default_factory=list)
    audit_timestamp: str = field(
        default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["chemical_identity_status"] = self.chemical_identity_status.value
        payload["structure_validation_status"] = self.structure_validation_status.value
        payload["external_source_verification_status"] = self.external_source_verification_status.value
        payload["conflict_resolution_status"] = self.conflict_resolution_status.value
        return payload


# ---------------------------------------------------------------------------
# 1. CAS Number Format & Check-Digit Checksum Validator
# ---------------------------------------------------------------------------

def validate_cas_number(cas: Optional[str]) -> Dict[str, Any]:
    """
    Validate CAS Registry Number format (2-7 digits - 2 digits - 1 check digit)
    and compute official check-digit verification.
    """
    raw = (cas or "").strip()
    if not raw:
        return {
            "provided": False,
            "cas": None,
            "format_valid": False,
            "checksum_valid": False,
            "is_valid": False,
            "reason": "CAS number is missing",
        }
    if not _CAS_FORMAT_RE.match(raw):
        return {
            "provided": True,
            "cas": raw,
            "format_valid": False,
            "checksum_valid": False,
            "is_valid": False,
            "reason": f"Invalid CAS format '{raw}' (expected N{{2,7}}-NN-N)",
        }

    digits_only = raw.replace("-", "")
    check_digit = int(digits_only[-1])
    body_digits = digits_only[:-1]
    checksum_total = sum(
        weight * int(ch)
        for weight, ch in enumerate(reversed(body_digits), start=1)
    )
    expected_check = checksum_total % 10
    checksum_valid = check_digit == expected_check
    reason = None if checksum_valid else (
        f"CAS '{raw}' failed check-digit checksum (expected final digit {expected_check}, got {check_digit})"
    )
    return {
        "provided": True,
        "cas": raw,
        "format_valid": True,
        "checksum_valid": checksum_valid,
        "expected_check_digit": expected_check,
        "is_valid": checksum_valid,
        "reason": reason,
    }


# ---------------------------------------------------------------------------
# 2. Formula Parser, Hill Normalizer & Molecular Weight Validator
# ---------------------------------------------------------------------------

def _parse_single_formula_unit(unit: str) -> Tuple[Dict[str, int], List[str]]:
    """Parse a single chemical formula component, supporting nested parentheses and integer multipliers."""
    errors: List[str] = []
    # Strip trailing net ionic charge like +, -, +2, 2+, -4 at end of unit
    clean = re.sub(r"\s+", "", unit)
    clean = re.sub(r"(?:\d*[+-]+|[+-]\d+)$", "", clean)
    if not clean:
        return {}, [f"Empty formula component '{unit}'"]

    lead_match = re.match(r"^(\d+)(.+)$", clean)
    unit_mult = 1
    if lead_match:
        unit_mult = int(lead_match.group(1))
        clean = lead_match.group(2)

    stack: List[Dict[str, int]] = [{}]
    i = 0
    n = len(clean)
    while i < n:
        ch = clean[i]
        if ch in "([":
            stack.append({})
            i += 1
        elif ch in ")]":
            if len(stack) <= 1:
                errors.append(f"Unmatched closing bracket in formula '{unit}'")
                break
            top = stack.pop()
            i += 1
            num_start = i
            while i < n and clean[i].isdigit():
                i += 1
            mult = int(clean[num_start:i]) if i > num_start else 1
            for sym, cnt in top.items():
                stack[-1][sym] = stack[-1].get(sym, 0) + cnt * mult
        elif ch.isupper():
            sym_end = i + 1
            if sym_end < n and clean[sym_end].islower():
                sym = clean[i:sym_end + 1]
                # Reject unknown two-letter pairs by checking ATOMIC_WEIGHTS; fall back to 1-char if 1st known
                if sym in ATOMIC_WEIGHTS:
                    i = sym_end + 1
                else:
                    sym = ch
                    i += 1
            else:
                sym = ch
                i += 1
            if sym not in ATOMIC_WEIGHTS:
                errors.append(f"Unknown chemical element symbol '{sym}' in formula '{unit}'")
            num_start = i
            while i < n and clean[i].isdigit():
                i += 1
            cnt = int(clean[num_start:i]) if i > num_start else 1
            stack[-1][sym] = stack[-1].get(sym, 0) + cnt
        else:
            errors.append(f"Unexpected character '{ch}' in formula '{unit}'")
            i += 1

    if len(stack) != 1:
        errors.append(f"Unclosed parenthesis in formula '{unit}'")

    total = {sym: cnt * unit_mult for sym, cnt in stack[0].items() if cnt > 0}
    return total, errors


def parse_molecular_formula_extended(formula: Optional[str]) -> Tuple[Dict[str, int], List[str], List[Dict[str, int]]]:
    """
    Parse molecular formula including dot-separated salt/hydrate/coordination components.
    Returns (combined_element_counts, errors, component_counts_list).
    """
    raw = (formula or "").strip()
    if not raw or raw.lower() in ("unknown", "n/a", "none"):
        return {}, ["Molecular formula missing or unknown"], []

    # Split multi-component formulas on '.' or middot
    parts = [p for p in re.split(r"[.\u00b7]+", raw) if p.strip()]
    combined: Dict[str, int] = {}
    all_errors: List[str] = []
    component_counts: List[Dict[str, int]] = []

    for part in parts:
        c, errs = _parse_single_formula_unit(part)
        all_errors.extend(errs)
        if c:
            component_counts.append(c)
            for sym, cnt in c.items():
                combined[sym] = combined.get(sym, 0) + cnt

    return combined, all_errors, component_counts


def normalize_hill_formula(counts: Dict[str, int]) -> str:
    """Format element counts dictionary into canonical Hill system notation."""
    if not counts:
        return ""
    parts: List[str] = []
    if "C" in counts and counts["C"] > 0:
        parts.append(f"C{'' if counts['C'] == 1 else counts['C']}")
        if counts.get("H", 0) > 0:
            parts.append(f"H{'' if counts['H'] == 1 else counts['H']}")
        rest = sorted(k for k in counts if k not in ("C", "H") and counts[k] > 0)
    else:
        rest = sorted(k for k in counts if counts[k] > 0)
    for sym in rest:
        parts.append(f"{sym}{'' if counts[sym] == 1 else counts[sym]}")
    return "".join(parts)


def calculate_formula_mw_extended(formula: Optional[str]) -> Optional[float]:
    """Compute IUPAC average molecular weight from an extended formula."""
    counts, errs, _ = parse_molecular_formula_extended(formula)
    if not counts or any("Unknown chemical element" in e for e in errs):
        return None
    mw = sum(ATOMIC_WEIGHTS.get(sym, 0.0) * cnt for sym, cnt in counts.items())
    return round(mw, 2)


def validate_formula_and_mw(
    formula: Optional[str],
    reported_mw: Any,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Validate formula syntax/Hill normalization and reported-vs-calculated MW agreement."""
    counts, errors, comp_counts = parse_molecular_formula_extended(formula)
    hill = normalize_hill_formula(counts)
    calc_mw = calculate_formula_mw_extended(formula) if counts and not errors else None

    formula_info = {
        "provided": bool(formula and str(formula).strip()),
        "raw_formula": (formula or "").strip() or None,
        "hill_formula": hill or None,
        "element_counts": counts,
        "heavy_atom_counts": {k: v for k, v in counts.items() if k != "H"},
        "component_count": len(comp_counts),
        "component_counts": comp_counts,
        "is_valid": bool(counts) and len(errors) == 0,
        "errors": errors,
    }

    parsed_mw: Optional[float] = None
    mw_errors: List[str] = []
    if reported_mw is not None and str(reported_mw).strip():
        try:
            parsed_mw = float(str(reported_mw).replace("g/mol", "").strip())
            if parsed_mw <= 0:
                mw_errors.append(f"Non-positive molecular weight: {parsed_mw}")
        except (ValueError, TypeError):
            mw_errors.append(f"Non-numeric molecular weight: {reported_mw!r}")
    else:
        mw_errors.append("Molecular weight is missing")

    delta: Optional[float] = None
    mw_agrees: Optional[bool] = None
    if parsed_mw is not None and calc_mw is not None:
        delta = round(abs(parsed_mw - calc_mw), 2)
        mw_agrees = delta <= 1.5
        if delta > 1.5:
            mw_errors.append(
                f"Molecular weight discrepancy: reported={parsed_mw} vs calculated={calc_mw} from '{formula}' (delta={delta} Da)"
            )

    mw_info = {
        "provided": parsed_mw is not None,
        "reported_mw": parsed_mw,
        "calculated_mw": calc_mw,
        "delta_da": delta,
        "within_tolerance": mw_agrees,
        "is_valid": parsed_mw is not None and len(mw_errors) == 0 and (mw_agrees is not False),
        "errors": mw_errors,
    }
    return formula_info, mw_info


# ---------------------------------------------------------------------------
# 3. SMILES Inspector (RDKit Optional + Pure-Python Explicit Partial Lexer)
# ---------------------------------------------------------------------------

def _split_smiles_fragments(smiles: str) -> List[str]:
    """Split SMILES on top-level '.' separators (never inside brackets)."""
    frags: List[str] = []
    buf: List[str] = []
    in_bracket = False
    for ch in smiles:
        if ch == "[" and not in_bracket:
            in_bracket = True
            buf.append(ch)
        elif ch == "]" and in_bracket:
            in_bracket = False
            buf.append(ch)
        elif ch == "." and not in_bracket:
            frag = "".join(buf).strip()
            if frag:
                frags.append(frag)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        frags.append(tail)
    return frags


def _parse_bracket_atom(inner: str) -> Tuple[Optional[str], bool, int, int, bool, Optional[str]]:
    """
    Parse content inside SMILES '[...]'.
    Returns (element_symbol, is_aromatic, explicit_h, formal_charge, has_chiral, error).
    """
    if not inner:
        return None, False, 0, 0, False, "Empty bracket atom '[]'"

    m = re.match(
        r"^(\d+)?([A-Z][a-z]?|[bcnops]|se|as)(@{1,2})?(H\d*)?([+-]+\d*|\+\d*|-\d*)?(?::\d+)?$",
        inner,
    )
    if not m:
        return None, False, 0, 0, False, f"Malformed bracket atom '[{inner}]'"

    _iso, raw_sym, chiral, h_part, charge_part = m.groups()
    is_arom = raw_sym.islower()
    sym = raw_sym.capitalize() if raw_sym in ("b", "c", "n", "o", "p", "s", "se", "as") else raw_sym
    if sym not in ATOMIC_WEIGHTS and sym != "*":
        return None, is_arom, 0, 0, bool(chiral), f"Unknown element '{raw_sym}' in bracket '[{inner}]'"

    explicit_h = 0
    if h_part:
        explicit_h = int(h_part[1:]) if len(h_part) > 1 else 1

    formal_charge = 0
    if charge_part:
        if charge_part.startswith("+"):
            rest = charge_part[1:]
            if rest == "" or set(rest) == {"+"}:
                formal_charge = len(charge_part)
            elif rest.isdigit():
                formal_charge = int(rest)
            else:
                return None, is_arom, explicit_h, 0, bool(chiral), f"Invalid charge token '{charge_part}' in '[{inner}]'"
        elif charge_part.startswith("-"):
            rest = charge_part[1:]
            if rest == "" or set(rest) == {"-"}:
                formal_charge = -len(charge_part)
            elif rest.isdigit():
                formal_charge = -int(rest)
            else:
                return None, is_arom, explicit_h, 0, bool(chiral), f"Invalid charge token '{charge_part}' in '[{inner}]'"

    return sym, is_arom, explicit_h, formal_charge, bool(chiral), None


def _pure_python_lex_smiles_fragment(frag: str) -> Dict[str, Any]:
    """
    Lex a single contiguous SMILES fragment without RDKit.
    Checks bracket/paren balance, ring closures, organic subset tokens,
    basic hypervalent organic anomalies, heavy-atom tally, formal charge, and stereo markers.
    """
    syntax_errors: List[str] = []
    heavy_atoms: Dict[str, int] = {}
    explicit_h = 0
    net_charge = 0
    has_stereo = False
    has_chiral_center = False
    has_ez_markers = False

    paren_depth = 0
    branch_stack: List[Optional[int]] = []
    atom_count = 0
    prev_atom_idx: Optional[int] = None
    atom_bond_orders: List[int] = []
    atom_symbols: List[str] = []
    ring_opens: Dict[str, Tuple[int, Optional[int]]] = {}
    pending_bond: Optional[int] = None

    n = len(frag)
    i = 0
    while i < n:
        ch = frag[i]
        if ch.isspace():
            syntax_errors.append("Whitespace inside SMILES fragment")
            i += 1
            continue
        if ch == "(":
            if prev_atom_idx is None:
                syntax_errors.append("Branch '(' cannot appear before any atom")
            branch_stack.append(prev_atom_idx)
            paren_depth += 1
            i += 1
            continue
        if ch == ")":
            paren_depth -= 1
            if paren_depth < 0:
                syntax_errors.append("Unmatched closing parenthesis ')' in SMILES")
                break
            if branch_stack:
                prev_atom_idx = branch_stack.pop()
            pending_bond = None
            i += 1
            continue
        if ch in "-=#:/\\$":
            if prev_atom_idx is None:
                syntax_errors.append(f"Leading bond symbol '{ch}' without preceding atom")
            if pending_bond is not None:
                syntax_errors.append(f"Adjacent bond symbols before atom at index {i}")
            if ch in ("/", "\\"):
                has_stereo = True
                has_ez_markers = True
                pending_bond = 1
            elif ch == "-":
                pending_bond = 1
            elif ch == "=":
                pending_bond = 2
            elif ch == "#":
                pending_bond = 3
            elif ch == "$":
                pending_bond = 4
            elif ch == ":":
                pending_bond = 1
            i += 1
            continue
        if ch == "%":
            if i + 2 >= n or not frag[i + 1:i + 3].isdigit():
                syntax_errors.append(f"Malformed '%' ring closure at index {i}")
                i += 1
                continue
            rkey = frag[i + 1:i + 3]
            i += 3
            if prev_atom_idx is None:
                syntax_errors.append(f"Ring closure '%{rkey}' without preceding atom")
            else:
                if rkey in ring_opens:
                    open_idx, open_bond = ring_opens.pop(rkey)
                    if open_idx == prev_atom_idx:
                        syntax_errors.append(f"Self-loop ring closure '%{rkey}' on single atom")
                    else:
                        order = pending_bond or open_bond or 1
                        atom_bond_orders[open_idx] += order
                        atom_bond_orders[prev_atom_idx] += order
                else:
                    ring_opens[rkey] = (prev_atom_idx, pending_bond)
                pending_bond = None
            continue
        if ch.isdigit():
            rkey = ch
            i += 1
            if prev_atom_idx is None:
                syntax_errors.append(f"Ring closure '{rkey}' without preceding atom")
            else:
                if rkey in ring_opens:
                    open_idx, open_bond = ring_opens.pop(rkey)
                    if open_idx == prev_atom_idx:
                        syntax_errors.append(f"Self-loop ring closure '{rkey}' on single atom")
                    else:
                        order = pending_bond or open_bond or 1
                        atom_bond_orders[open_idx] += order
                        atom_bond_orders[prev_atom_idx] += order
                else:
                    ring_opens[rkey] = (prev_atom_idx, pending_bond)
                pending_bond = None
            continue
        if ch == "[":
            end = frag.find("]", i + 1)
            if end == -1:
                syntax_errors.append("Unclosed bracket '[' in SMILES")
                break
            inner = frag[i + 1:end]
            sym, _is_arom, exp_h, charge, is_chiral, err = _parse_bracket_atom(inner)
            if err:
                syntax_errors.append(err)
            if sym:
                if sym == "H":
                    explicit_h += 1 + exp_h
                else:
                    heavy_atoms[sym] = heavy_atoms.get(sym, 0) + 1
                    explicit_h += exp_h
                net_charge += charge
                if is_chiral:
                    has_stereo = True
                    has_chiral_center = True
                idx = atom_count
                atom_count += 1
                atom_symbols.append(f"[{inner}]")
                atom_bond_orders.append(0)
                if prev_atom_idx is not None:
                    order = pending_bond if pending_bond is not None else 1
                    atom_bond_orders[prev_atom_idx] += order
                    atom_bond_orders[idx] += order
                prev_atom_idx = idx
            pending_bond = None
            i = end + 1
            continue
        if ch == "@":
            syntax_errors.append("Stereochemical '@' token must appear inside bracket atom '[...]'")
            i += 1
            continue
        if ch.isalpha():
            if i + 1 < n and frag[i:i + 2] in _ORGANIC_SUBSET_TWO:
                sym = frag[i:i + 2]
                i += 2
            elif ch in _ORGANIC_SUBSET_ONE:
                sym = ch.upper()
                i += 1
            else:
                syntax_errors.append(f"Invalid unbracketed SMILES atom token starting with '{ch}' at index {i}")
                i += 1
                continue
            heavy_atoms[sym] = heavy_atoms.get(sym, 0) + 1
            idx = atom_count
            atom_count += 1
            atom_symbols.append(sym)
            atom_bond_orders.append(0)
            if prev_atom_idx is not None:
                order = pending_bond if pending_bond is not None else 1
                atom_bond_orders[prev_atom_idx] += order
                atom_bond_orders[idx] += order
            prev_atom_idx = idx
            pending_bond = None
            continue

        syntax_errors.append(f"Unsupported SMILES character '{ch}' at index {i}")
        i += 1

    if paren_depth != 0:
        syntax_errors.append(f"Unclosed parenthesis in SMILES (remaining depth {paren_depth})")
    if pending_bond is not None:
        syntax_errors.append("Trailing bond character at end of SMILES fragment")
    if ring_opens:
        syntax_errors.append(f"Unclosed SMILES ring closure(s): {sorted(ring_opens.keys())}")

    # Flag obvious unbracketed hypervalent anomalies (e.g., =N#N on neutral unbracketed nitrogen)
    for idx, (asym, bo) in enumerate(zip(atom_symbols, atom_bond_orders)):
        if asym == "N" and bo > 4:
            syntax_errors.append(
                f"Impossible unbracketed neutral nitrogen bond-order sum ({bo}) near atom index {idx}"
            )
        elif asym == "C" and bo > 4:
            syntax_errors.append(
                f"Impossible carbon bond-order sum ({bo}) near atom index {idx}"
            )
        elif asym in ("F", "Cl", "Br", "I") and bo > 1:
            syntax_errors.append(
                f"Impossible neutral halogen bond-order sum ({bo}) for '{asym}' near atom index {idx}"
            )

    return {
        "fragment": frag,
        "syntax_valid": len(syntax_errors) == 0,
        "syntax_errors": syntax_errors,
        "heavy_atoms": heavy_atoms,
        "explicit_h": explicit_h,
        "net_charge": net_charge,
        "has_stereo": has_stereo,
        "has_chiral_center": has_chiral_center,
        "has_ez_markers": has_ez_markers,
        "atom_count": atom_count,
    }


def inspect_smiles_structure(
    canonical_smiles: Optional[str],
    isomeric_smiles: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validate SMILES syntax, composition, heavy atoms, components, and stereochemistry.
    Uses RDKit when installed; explicitly marks partial capability when RDKit is absent.
    """
    cap = get_rdkit_capability()
    can_s = (canonical_smiles or "").strip() or None
    iso_s = (isomeric_smiles or "").strip() or None
    primary_smiles = iso_s or can_s

    if not primary_smiles:
        return {
            **cap,
            "provided": False,
            "canonical_smiles": None,
            "isomeric_smiles": None,
            "syntax_valid": False,
            "syntax_errors": ["No SMILES structure provided"],
            "heavy_atoms": {},
            "is_multicomponent": False,
            "fragment_count": 0,
            "fragments": [],
            "net_formal_charge": 0,
            "has_stereo_markers": False,
            "has_chiral_markers": False,
            "has_ez_markers": False,
            "rdkit_formula": None,
            "rdkit_mw": None,
            "rdkit_canonical_smiles": None,
            "rdkit_isomeric_smiles": None,
            "rdkit_inchikey": None,
            "rdkit_unassigned_chiral_centers": [],
        }

    frags = _split_smiles_fragments(primary_smiles)
    parsed_frags = [_pure_python_lex_smiles_fragment(f) for f in frags]
    all_syntax_errors: List[str] = []
    combined_heavy: Dict[str, int] = {}
    net_charge = 0
    has_stereo = False
    has_chiral = False
    has_ez = False

    for pf in parsed_frags:
        all_syntax_errors.extend(pf["syntax_errors"])
        net_charge += pf["net_charge"]
        has_stereo = has_stereo or pf["has_stereo"]
        has_chiral = has_chiral or pf["has_chiral_center"]
        has_ez = has_ez or pf["has_ez_markers"]
        for sym, cnt in pf["heavy_atoms"].items():
            combined_heavy[sym] = combined_heavy.get(sym, 0) + cnt

    if can_s and iso_s and can_s != iso_s:
        # Also sanity check canonical string separately if different from isomeric
        for cf in _split_smiles_fragments(can_s):
            c_pf = _pure_python_lex_smiles_fragment(cf)
            if not c_pf["syntax_valid"]:
                all_syntax_errors.extend([f"Canonical SMILES: {e}" for e in c_pf["syntax_errors"]])

    syntax_valid = len(all_syntax_errors) == 0 and len(parsed_frags) > 0

    rdkit_formula = None
    rdkit_mw = None
    rdkit_can = None
    rdkit_iso = None
    rdkit_ik = None
    unassigned_chiral: List[Any] = []

    if _RDKIT_AVAILABLE:
        mol = Chem.MolFromSmiles(primary_smiles)
        if mol is None:
            syntax_valid = False
            all_syntax_errors.append("RDKit Chem.MolFromSmiles failed to parse/sanitize SMILES")
        else:
            rdkit_formula = rdMolDescriptors.CalcMolFormula(mol)
            rdkit_mw = round(float(Descriptors.MolWt(mol)), 2)
            rdkit_can = Chem.MolToSmiles(mol, isomericSmiles=False)
            rdkit_iso = Chem.MolToSmiles(mol, isomericSmiles=True)
            try:
                rdkit_ik = MolToInchiKey(mol)
            except Exception:
                rdkit_ik = None
            try:
                centers = Chem.FindMolChiralCenters(mol, includeUnassigned=True)
                unassigned_chiral = [c for c in centers if c[1] == "?"]
            except Exception:
                unassigned_chiral = []

            if can_s and iso_s:
                mol_can = Chem.MolFromSmiles(can_s)
                if mol_can is None:
                    syntax_valid = False
                    all_syntax_errors.append("Canonical SMILES failed RDKit parsing")
                else:
                    if Chem.MolToSmiles(mol_can, isomericSmiles=False) != rdkit_can:
                        all_syntax_errors.append(
                            "Canonical SMILES and Isomeric SMILES do not represent the same molecular connectivity graph"
                        )
                        syntax_valid = False

    return {
        **cap,
        "provided": True,
        "canonical_smiles": can_s or primary_smiles,
        "isomeric_smiles": iso_s,
        "syntax_valid": syntax_valid,
        "syntax_errors": list(dict.fromkeys(all_syntax_errors)),
        "heavy_atoms": combined_heavy,
        "is_multicomponent": len(parsed_frags) > 1,
        "fragment_count": len(parsed_frags),
        "fragments": parsed_frags,
        "net_formal_charge": net_charge,
        "has_stereo_markers": has_stereo,
        "has_chiral_markers": has_chiral,
        "has_ez_markers": has_ez,
        "rdkit_formula": rdkit_formula,
        "rdkit_mw": rdkit_mw,
        "rdkit_canonical_smiles": rdkit_can,
        "rdkit_isomeric_smiles": rdkit_iso,
        "rdkit_inchikey": rdkit_ik,
        "rdkit_unassigned_chiral_centers": unassigned_chiral,
    }


# ---------------------------------------------------------------------------
# 4. InChI & InChIKey Validation
# ---------------------------------------------------------------------------

def validate_inchi_and_inchikey(
    inchi: Optional[str],
    inchikey: Optional[str],
    expected_formula_counts: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Validate InChI / InChIKey syntax, layers, and formula heavy-atom match."""
    raw_inchi = (inchi or "").strip() or None
    raw_ik = (inchikey or "").strip() or None
    errors: List[str] = []
    inchi_formula_layer: Optional[str] = None
    inchi_formula_counts: Dict[str, int] = {}
    has_stereo_layers = False

    if raw_inchi:
        if not re.match(r"^InChI=1S?/", raw_inchi):
            errors.append(f"Invalid InChI prefix: '{raw_inchi[:30]}'")
        else:
            layers = raw_inchi.split("/")
            if len(layers) >= 2 and layers[1]:
                inchi_formula_layer = layers[1]
                fc, f_errs, _ = parse_molecular_formula_extended(inchi_formula_layer)
                if f_errs:
                    errors.extend([f"InChI formula layer: {e}" for e in f_errs])
                inchi_formula_counts = fc
            for layer in layers[2:]:
                if layer.startswith(("t", "b", "m", "s")):
                    has_stereo_layers = True

    ik_valid = False
    ik_connectivity = None
    ik_stereo = None
    ik_protonation = None
    if raw_ik:
        if _INCHIKEY_FORMAT_RE.match(raw_ik):
            ik_valid = True
            ik_connectivity, ik_stereo, ik_protonation = raw_ik.split("-")
        else:
            errors.append(f"Invalid InChIKey format: '{raw_ik}'")

    heavy_matches_formula: Optional[bool] = None
    if inchi_formula_counts and expected_formula_counts:
        inf_h = {k: v for k, v in inchi_formula_counts.items() if k != "H"}
        exp_h = {k: v for k, v in expected_formula_counts.items() if k != "H"}
        heavy_matches_formula = (inf_h == exp_h)
        if not heavy_matches_formula:
            errors.append(
                f"InChI formula heavy atoms ({inf_h}) mismatch stored formula heavy atoms ({exp_h})"
            )

    return {
        "inchi_provided": raw_inchi is not None,
        "inchikey_provided": raw_ik is not None,
        "inchi": raw_inchi,
        "inchikey": raw_ik,
        "inchi_formula_layer": inchi_formula_layer,
        "inchi_has_stereo_layers": has_stereo_layers,
        "inchikey_format_valid": ik_valid if raw_ik else None,
        "inchikey_connectivity_block": ik_connectivity,
        "inchikey_stereo_block": ik_stereo,
        "inchikey_protonation_flag": ik_protonation,
        "heavy_matches_formula": heavy_matches_formula,
        "is_valid": len(errors) == 0,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# 5. Stereochemistry, Salt/Multicomponent & UVCB Inspectors
# ---------------------------------------------------------------------------

def evaluate_stereochemistry(
    name: str,
    iupac_name: Optional[str],
    smiles_info: Dict[str, Any],
    inchi_info: Dict[str, Any],
) -> Dict[str, Any]:
    """Check whether stereoisomer name/IUPAC cues match SMILES/InChI stereochemistry."""
    combined_names = f"{name or ''} {iupac_name or ''}".strip()
    defined_stereo_in_name = bool(_DEFINED_STEREO_NAME_RE.search(combined_names))
    racemic_or_ez_mix_in_name = bool(_RACEMIC_OR_MIX_STEREO_RE.search(combined_names))

    has_smiles_stereo = bool(smiles_info.get("has_stereo_markers"))
    has_inchi_stereo = bool(inchi_info.get("inchi_has_stereo_layers"))
    ik_stereo_block = inchi_info.get("inchikey_stereo_block")
    has_ik_stereo = bool(ik_stereo_block and ik_stereo_block != "UHFFFAOYSA")
    unassigned_chiral = smiles_info.get("rdkit_unassigned_chiral_centers") or []

    warnings: List[str] = []
    status_note = "NO_STEREO_CUES_DETECTED"
    specified = has_smiles_stereo or has_inchi_stereo or has_ik_stereo

    if defined_stereo_in_name and not racemic_or_ez_mix_in_name:
        if not specified and smiles_info.get("provided"):
            status_note = "DEFINED_STEREOISOMER_MISSING_STEREO_DESCRIPTORS"
            warnings.append(
                f"Name/IUPAC '{combined_names}' specifies defined stereochemistry, but SMILES/InChI lacks stereochemical descriptors (@/@@ or E/Z /\\)"
            )
        elif specified:
            status_note = "STEREOCHEMISTRY_EXPLICITLY_ANNOTATED"
    elif racemic_or_ez_mix_in_name:
        status_note = "RACEMIC_OR_ISOMER_MIXTURE"
        if not has_smiles_stereo:
            warnings.append(
                "Compound is described as racemic or (E,Z) isomer mixture; connectivity-only SMILES does not encode individual stereoisomer configuration"
            )
    elif specified:
        status_note = "STEREOCHEMISTRY_EXPLICITLY_ANNOTATED"

    if unassigned_chiral:
        warnings.append(f"RDKit detected {len(unassigned_chiral)} unassigned chiral center(s)")

    return {
        "defined_stereo_cue_in_name": defined_stereo_in_name,
        "racemic_or_mixture_cue_in_name": racemic_or_ez_mix_in_name,
        "smiles_has_stereo_tokens": has_smiles_stereo,
        "inchi_has_stereo_layers": has_inchi_stereo,
        "inchikey_non_flat_stereo_block": has_ik_stereo,
        "rdkit_unassigned_chiral_count": len(unassigned_chiral),
        "stereochemistry_status": status_note,
        "warnings": warnings,
    }


def classify_uvcb_or_mixture(
    name: str,
    iupac_name: Optional[str],
    chemical_class: Optional[str],
    smiles: Optional[str],
    formula: Optional[str],
    verification_status_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """Identify UVCB substances (unknown/variable composition) vs discrete mixtures."""
    text = f"{name or ''} {iupac_name or ''} {chemical_class or ''}"
    is_uvcb_name = bool(_UVCB_NAME_RE.search(text))
    is_defined_mix = bool(_DEFINED_MIXTURE_NAME_RE.search(text))
    no_discrete_struct = not (smiles or "").strip() and not (formula or "").strip()

    is_uvcb = is_uvcb_name and (no_discrete_struct or "uvcb" in text.lower() or "paraffin oil" in text.lower())
    reason = None
    if is_uvcb:
        reason = "Substance is a UVCB / petroleum distillate or variable composition mixture without a single discrete SMILES"
    elif is_defined_mix:
        reason = "Compound represents a defined multi-component mixture (e.g., B1a/B1b homologs); single-component SMILES captures primary constituent only"

    return {
        "is_uvcb": is_uvcb,
        "is_mixture": is_uvcb or is_defined_mix,
        "has_discrete_structure": not no_discrete_struct,
        "catalog_status_hint": verification_status_hint,
        "reason": reason,
    }


def analyze_salt_or_complex(
    name: str,
    iupac_name: Optional[str],
    smiles_info: Dict[str, Any],
    formula_info: Dict[str, Any],
    mw_info: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Analyze salts, counterions, and metal coordination complexes without confusing
    free base/acid formula vs full multicomponent salt composition.
    """
    text = f"{name or ''} {iupac_name or ''}"
    name_implies_salt = bool(_SALT_NAME_RE.search(text))
    smiles_multi = bool(smiles_info.get("is_multicomponent"))
    counts = formula_info.get("element_counts") or {}
    has_metal = any(sym in _METAL_ELEMENTS for sym in counts) or any(
        sym in _METAL_ELEMENTS for sym in (smiles_info.get("heavy_atoms") or {})
    )

    fragments = smiles_info.get("fragments") or []
    frag_summaries = [
        {
            "smiles": f["fragment"],
            "heavy_atoms": f["heavy_atoms"],
            "net_charge": f["net_charge"],
        }
        for f in fragments
    ]
    net_charge = smiles_info.get("net_formal_charge", 0)
    is_salt_or_complex = name_implies_salt or smiles_multi or has_metal

    issues: List[str] = []
    if name_implies_salt and smiles_info.get("provided") and not smiles_multi and not has_metal:
        issues.append(
            f"Name '{name}' indicates a salt or complex, but SMILES contains only 1 contiguous component"
        )

    if smiles_multi:
        frag_heavy_list = [f["heavy_atoms"] for f in fragments]
        stored_heavy = formula_info.get("heavy_atom_counts") or {}
        if len(fragments) >= 2 and stored_heavy:
            # Check if stored formula matches ONLY the largest parent fragment rather than the full multicomponent SMILES
            largest_frag = max(frag_heavy_list, key=lambda d: sum(d.values()))
            if largest_frag == stored_heavy and (smiles_info.get("heavy_atoms") or {}) != stored_heavy:
                issues.append(
                    "Stored formula matches only the parent organic fragment while SMILES includes counterion/salt fragment(s)"
                )
            elif "benzoate" in text.lower() and sum(frag_heavy_list[0].values()) != sum(stored_heavy.values()):
                # e.g. Emamectin benzoate free-base formula vs incomplete macrocycle + benzoate SMILES
                benzoate_present = any(d == {"C": 7, "O": 2} for d in frag_heavy_list)
                if benzoate_present and not any("benzoic acid" in msg for msg in issues):
                    issues.append(
                        "SMILES includes benzoic acid counterion fragment (C7H6O2), whereas stored formula/MW reflects free base only (and avermectin fragment heavy atoms mismatch parent)"
                    )

    if smiles_multi and net_charge != 0:
        issues.append(f"Multicomponent salt/complex SMILES has non-zero net formal charge ({net_charge:+d})")

    return {
        "is_salt_or_complex": is_salt_or_complex,
        "name_implies_salt_or_complex": name_implies_salt,
        "smiles_is_multicomponent": smiles_multi,
        "has_metal_ions": has_metal,
        "fragment_count": len(fragments),
        "fragments": frag_summaries,
        "net_formal_charge": net_charge,
        "composition_issues": issues,
    }


# ---------------------------------------------------------------------------
# 6. Catalog Uniqueness Index (Duplicate CID / CAS / InChIKey Detection)
# ---------------------------------------------------------------------------

def build_catalog_uniqueness_index(catalog: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[Any, List[str]]]:
    """Scan a pesticide catalog mapping to build uniqueness indices for CID, CAS, and InChIKey."""
    cid_to_keys: Dict[int, List[str]] = {}
    cas_to_keys: Dict[str, List[str]] = {}
    ik_to_keys: Dict[str, List[str]] = {}

    for key, rec in catalog.items():
        try:
            cid_int = int(rec.get("cid") or 0)
        except (ValueError, TypeError):
            cid_int = 0
        if cid_int > 0:
            cid_to_keys.setdefault(cid_int, []).append(key)

        cas_clean = (rec.get("cas") or "").strip()
        if cas_clean:
            cas_to_keys.setdefault(cas_clean, []).append(key)

        ik_clean = (rec.get("inchikey") or "").strip()
        if ik_clean:
            ik_to_keys.setdefault(ik_clean, []).append(key)

    return {
        "cid_to_keys": cid_to_keys,
        "cas_to_keys": cas_to_keys,
        "ik_to_keys": ik_to_keys,
    }


# ---------------------------------------------------------------------------
# 7. Authoritative PubChem Cross-Verification Client (Rate-Limited & Cached)
# ---------------------------------------------------------------------------

class PubChemVerificationClient:
    """
    Rate-limited, cached PubChem PUG-REST verification client with retry/backoff
    on HTTP 429/503 and independent lookup across Name, CAS, and stored CID.
    """

    BASE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
    PROP_FIELDS = (
        "MolecularFormula,MolecularWeight,ConnectivitySMILES,CanonicalSMILES,"
        "IsomericSMILES,SMILES,InChI,InChIKey,IUPACName,Title"
    )

    def __init__(
        self,
        *,
        min_interval_seconds: float = 0.25,
        timeout_seconds: float = 12.0,
        max_retries: int = 3,
        http_get: Optional[Callable[[str, float], Tuple[int, Any]]] = None,
    ) -> None:
        self.min_interval_seconds = max(0.0, min_interval_seconds)
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(1, max_retries)
        self._http_get = http_get
        self._cache: Dict[str, Tuple[int, Any, str]] = {}
        self._lock = threading.Lock()
        self._last_request_ts: float = 0.0

    def _default_http_get(self, url: str, timeout: float) -> Tuple[int, Any]:
        headers = {"User-Agent": "EnzySoil-AI-Validator/3.1 (scientific-curation)"}
        with httpx.Client(timeout=timeout, headers=headers) as client:
            resp = client.get(url)
            status = resp.status_code
            payload = None
            if status == 200:
                try:
                    payload = resp.json()
                except Exception:
                    payload = None
            else:
                try:
                    payload = resp.json()
                except Exception:
                    payload = {"raw_text": resp.text[:300]}
            return status, payload

    def _get_json(self, url: str) -> Tuple[int, Any, str, Optional[str]]:
        """Execute cached, rate-limited GET request returning (status, json, retrieved_at, error)."""
        with self._lock:
            if url in self._cache:
                st, pl, ts = self._cache[url]
                return st, pl, ts, None

        getter = self._http_get or self._default_http_get
        last_status: Optional[int] = None
        last_err: Optional[str] = None

        for attempt in range(self.max_retries):
            with self._lock:
                elapsed = time.monotonic() - self._last_request_ts
                if elapsed < self.min_interval_seconds:
                    time.sleep(self.min_interval_seconds - elapsed)
                self._last_request_ts = time.monotonic()

            try:
                status, payload = getter(url, self.timeout_seconds)
                retrieved_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
                last_status = status
                if status == 200:
                    with self._lock:
                        self._cache[url] = (status, payload, retrieved_at)
                    return status, payload, retrieved_at, None
                if status in (429, 503):
                    last_err = f"PubChem HTTP {status} rate-limited/busy (attempt {attempt + 1}/{self.max_retries})"
                    time.sleep(min(2.0, 0.4 * (2 ** attempt)))
                    continue
                if status == 404:
                    with self._lock:
                        self._cache[url] = (status, payload, retrieved_at)
                    return status, payload, retrieved_at, "Not found in PubChem (HTTP 404)"
                return status, payload, retrieved_at, f"PubChem HTTP {status}"
            except Exception as exc:
                retrieved_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
                last_err = f"PubChem transport failure: {exc}"
                if attempt + 1 < self.max_retries:
                    time.sleep(min(1.5, 0.3 * (2 ** attempt)))

        retrieved_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return last_status or 0, None, retrieved_at, last_err or "PubChem lookup failed"

    def fetch_synonyms_and_cas(self, cid: int) -> Tuple[List[str], List[str], str, Optional[int], Optional[str]]:
        """Retrieve PubChem synonyms and extract CAS Registry Numbers for a CID."""
        url = f"{self.BASE_URL}/compound/cid/{int(cid)}/synonyms/JSON"
        status, payload, ts, err = self._get_json(url)
        if status != 200 or not isinstance(payload, dict):
            return [], [], ts, status, err
        info_list = ((payload.get("InformationList") or {}).get("Information") or [])
        if not info_list or not isinstance(info_list[0], dict):
            return [], [], ts, status, "No synonym info returned"
        syns = [str(s).strip() for s in (info_list[0].get("Synonym") or []) if str(s).strip()]
        cas_list = list(dict.fromkeys(
            s for s in syns
            if _CAS_FORMAT_RE.match(s) and validate_cas_number(s)["checksum_valid"]
        ))
        return syns[:40], cas_list, ts, status, None

    def fetch_by_key(self, query_type: str, query_value: str) -> ExternalLookupEvidence:
        """Query PubChem by 'name', 'cas', or 'cid' and parse PropertyTable + CAS synonyms."""
        val_clean = str(query_value).strip()
        if query_type == "cid":
            url = f"{self.BASE_URL}/compound/cid/{int(val_clean)}/property/{self.PROP_FIELDS}/JSON"
        else:
            encoded = urllib.parse.quote(val_clean, safe="")
            url = f"{self.BASE_URL}/compound/name/{encoded}/property/{self.PROP_FIELDS}/JSON"

        status, payload, ts, err = self._get_json(url)
        if status != 200 or not isinstance(payload, dict):
            return ExternalLookupEvidence(
                source="PubChem PUG-REST",
                query_type=query_type,
                query_value=val_clean,
                url=url,
                http_status=status,
                retrieved_at=ts,
                error=err,
            )

        rows = ((payload.get("PropertyTable") or {}).get("Properties") or [])
        if not rows or not isinstance(rows[0], dict):
            return ExternalLookupEvidence(
                source="PubChem PUG-REST",
                query_type=query_type,
                query_value=val_clean,
                url=url,
                http_status=status,
                retrieved_at=ts,
                error="Empty PubChem PropertyTable",
            )

        row = rows[0]
        candidate_cids = [
            int(r["CID"]) for r in rows[:10]
            if isinstance(r, dict) and r.get("CID") is not None
        ]
        cid_val = int(row["CID"]) if row.get("CID") is not None else None
        mw_val = None
        if row.get("MolecularWeight") is not None:
            try:
                mw_val = float(row["MolecularWeight"])
            except (ValueError, TypeError):
                mw_val = None

        can_smiles = (
            row.get("ConnectivitySMILES")
            or row.get("CanonicalSMILES")
            or row.get("SMILES")
            or None
        )
        iso_smiles = (
            row.get("SMILES")
            or row.get("IsomericSMILES")
            or can_smiles
        )

        syns: List[str] = []
        cas_xrefs: List[str] = []
        if cid_val:
            syns, cas_xrefs, _syn_ts, _syn_st, _syn_err = self.fetch_synonyms_and_cas(cid_val)

        return ExternalLookupEvidence(
            source="PubChem PUG-REST",
            query_type=query_type,
            query_value=val_clean,
            url=url,
            http_status=status,
            retrieved_at=ts,
            cid=cid_val,
            title=row.get("Title"),
            iupac_name=row.get("IUPACName"),
            formula=row.get("MolecularFormula"),
            molecular_weight=mw_val,
            canonical_smiles=can_smiles,
            isomeric_smiles=iso_smiles,
            inchi=row.get("InChI"),
            inchikey=row.get("InChIKey"),
            cas_xrefs=cas_xrefs,
            synonyms=syns,
            candidate_cids=candidate_cids,
        )


# ---------------------------------------------------------------------------
# 8. Master Universal Chemical Identity Validator
# ---------------------------------------------------------------------------

class ChemicalIdentityValidator:
    """
    Reusable validator implementing Phase 1 checks across any pesticide record
    (curated, expanded stub, UVCB, salt/complex, or live API payload).
    """

    @classmethod
    def validate_record(
        cls,
        record: Dict[str, Any],
        *,
        record_key: Optional[str] = None,
        catalog_index: Optional[Dict[str, Dict[Any, List[str]]]] = None,
        client: Optional[PubChemVerificationClient] = None,
        allow_external: bool = False,
    ) -> ChemicalValidationReport:
        name = str(record.get("name") or record.get("compound_name") or "").strip()
        key = (record_key or name).strip().lower()
        cas_raw = (record.get("cas") or record.get("cas_number") or "").strip() or None
        raw_cid = record.get("cid") if record.get("cid") is not None else record.get("pubchem_cid")
        try:
            cid_int: Optional[int] = int(raw_cid) if raw_cid is not None and int(raw_cid) > 0 else None
        except (ValueError, TypeError):
            cid_int = None

        formula_raw = (record.get("formula") or record.get("molecular_formula") or "").strip() or None
        mw_raw = record.get("molecular_weight")
        can_smiles = (record.get("canonical_smiles") or record.get("smiles") or "").strip() or None
        iso_smiles = (record.get("isomeric_smiles") or "").strip() or None
        inchi_raw = (record.get("inchi") or "").strip() or None
        inchikey_raw = (record.get("inchikey") or "").strip() or None
        iupac_raw = (record.get("iupac_name") or "").strip() or None
        chem_class = (record.get("chemical_class") or record.get("category") or "").strip() or None
        synonyms = list(record.get("synonyms") or [])
        verif_hint = (record.get("verification_status") or "").strip().upper() or None

        original_values = {
            "key": key,
            "name": name,
            "cas": cas_raw,
            "cid": cid_int,
            "formula": formula_raw,
            "molecular_weight": mw_raw,
            "canonical_smiles": can_smiles,
            "isomeric_smiles": iso_smiles,
            "inchi": inchi_raw,
            "inchikey": inchikey_raw,
            "iupac_name": iupac_raw,
            "synonyms": synonyms,
            "verification_status": verif_hint,
        }

        conflicts: List[str] = []
        warnings: List[str] = []
        limitations: List[str] = list(get_rdkit_capability()["limitations"])
        evidence_sources: List[str] = []

        # A. Name check
        if not name:
            conflicts.append("Missing canonical compound name")
        elif _PLACEHOLDER_NAME_RE.search(name):
            conflicts.append(f"Fabricated or placeholder compound name detected: '{name}'")
        elif _CAS_FORMAT_RE.match(name):
            conflicts.append(f"CAS number '{name}' stored directly as compound name")

        # B. CAS check
        cas_info = validate_cas_number(cas_raw)
        if cas_info["provided"] and not cas_info["is_valid"]:
            conflicts.append(str(cas_info["reason"]))

        # C. Catalog uniqueness checks (CID & CAS collisions)
        cid_collisions: List[str] = []
        cas_collisions: List[str] = []
        if catalog_index:
            if cid_int is not None:
                owners = [k for k in catalog_index.get("cid_to_keys", {}).get(cid_int, []) if k != key]
                if owners:
                    cid_collisions = owners
                    conflicts.append(
                        f"Duplicate PubChem CID {cid_int}: also assigned to {owners}"
                    )
            if cas_raw:
                cas_owners = [k for k in catalog_index.get("cas_to_keys", {}).get(cas_raw, []) if k != key]
                if cas_owners:
                    cas_collisions = cas_owners
                    conflicts.append(
                        f"Duplicate CAS '{cas_raw}': also assigned to {cas_owners}"
                    )
        cid_info = {
            "provided": cid_int is not None,
            "cid": cid_int,
            "is_unique_in_catalog": len(cid_collisions) == 0,
            "colliding_catalog_keys": cid_collisions,
            "cas_colliding_catalog_keys": cas_collisions,
        }

        # D. Formula & MW checks
        formula_info, mw_info = validate_formula_and_mw(formula_raw, mw_raw)
        if formula_info["provided"] and not formula_info["is_valid"]:
            conflicts.extend(formula_info["errors"])
        if mw_info["provided"] and mw_info["delta_da"] is not None and mw_info["delta_da"] > 1.5:
            conflicts.extend(mw_info["errors"])
        elif mw_info["provided"] and mw_info["delta_da"] is not None and mw_info["delta_da"] > 0.5:
            warnings.append(
                f"Minor formula-vs-MW drift ({mw_info['delta_da']} Da) within isotopic rounding bounds"
            )

        # E. SMILES structure checks (optional RDKit + pure-Python explicit heavy-atom lexer)
        smiles_info = inspect_smiles_structure(can_smiles, iso_smiles)
        if smiles_info["provided"] and not smiles_info["syntax_valid"]:
            conflicts.extend(smiles_info["syntax_errors"])

        # F. Compare SMILES heavy atoms against stored molecular formula
        heavy_mismatch_details: Dict[str, Any] = {}
        if smiles_info["provided"] and formula_info["provided"] and formula_info["element_counts"]:
            smiles_heavy = smiles_info["heavy_atoms"]
            formula_heavy = formula_info["heavy_atom_counts"]
            all_elems = sorted(set(smiles_heavy) | set(formula_heavy))
            diffs = {}
            for el in all_elems:
                sc = smiles_heavy.get(el, 0)
                fc = formula_heavy.get(el, 0)
                if sc != fc:
                    diffs[el] = {"smiles": sc, "formula": fc}
            if diffs:
                heavy_mismatch_details = diffs
                diff_str = ", ".join(f"{el}(SMILES={v['smiles']} vs formula={v['formula']})" for el, v in diffs.items())
                conflicts.append(f"SMILES vs molecular formula heavy-atom mismatch: {diff_str}")
        smiles_info["heavy_atom_formula_diffs"] = heavy_mismatch_details

        # RDKit exact formula / MW check when RDKit IS available
        if _RDKIT_AVAILABLE and smiles_info.get("rdkit_formula") and formula_raw:
            rdk_counts, _, _ = parse_molecular_formula_extended(smiles_info["rdkit_formula"])
            if rdk_counts != formula_info["element_counts"]:
                conflicts.append(
                    f"RDKit SMILES formula '{smiles_info['rdkit_formula']}' contradicts stored formula '{formula_raw}'"
                )

        # G. InChI & InChIKey checks
        inchi_info = validate_inchi_and_inchikey(
            inchi_raw,
            inchikey_raw,
            expected_formula_counts=formula_info.get("element_counts") or None,
        )
        if inchi_info["errors"]:
            conflicts.extend(inchi_info["errors"])

        # H. UVCB, mixture, salt/complex, stereochemistry classification
        uvcb_info = classify_uvcb_or_mixture(
            name=name,
            iupac_name=iupac_raw,
            chemical_class=chem_class,
            smiles=can_smiles or iso_smiles,
            formula=formula_raw,
            verification_status_hint=verif_hint,
        )
        if uvcb_info["reason"] and uvcb_info["is_mixture"] and not uvcb_info["is_uvcb"]:
            warnings.append(uvcb_info["reason"])

        salt_info = analyze_salt_or_complex(
            name=name,
            iupac_name=iupac_raw,
            smiles_info=smiles_info,
            formula_info=formula_info,
            mw_info=mw_info,
        )
        for comp_issue in salt_info["composition_issues"]:
            if comp_issue not in conflicts:
                conflicts.append(comp_issue)

        stereo_info = evaluate_stereochemistry(
            name=name,
            iupac_name=iupac_raw,
            smiles_info=smiles_info,
            inchi_info=inchi_info,
        )
        warnings.extend(stereo_info["warnings"])

        # Determine internal structure validation status
        if uvcb_info["is_uvcb"]:
            struct_status = StructureValidationStatus.NOT_APPLICABLE_UVCB
        elif not smiles_info["provided"]:
            struct_status = StructureValidationStatus.MISSING_STRUCTURE
        elif not smiles_info["syntax_valid"]:
            struct_status = StructureValidationStatus.SMILES_SYNTAX_INVALID
        elif heavy_mismatch_details or (
            _RDKIT_AVAILABLE and smiles_info.get("rdkit_formula") and inchi_info.get("heavy_matches_formula") is False
        ):
            struct_status = StructureValidationStatus.SMILES_FORMULA_MISMATCH
        elif salt_info["composition_issues"]:
            struct_status = StructureValidationStatus.SALT_OR_MIXTURE_INCOMPLETE
        elif stereo_info["stereochemistry_status"] == "DEFINED_STEREOISOMER_MISSING_STEREO_DESCRIPTORS":
            struct_status = StructureValidationStatus.STEREOCHEMISTRY_UNSPECIFIED
            warnings.append("Structure lacks required stereochemical descriptors for named stereoisomer")
        elif _RDKIT_AVAILABLE:
            struct_status = StructureValidationStatus.RDKIT_VERIFIED
        else:
            struct_status = StructureValidationStatus.PARTIAL_HEAVY_ATOM_MATCH_ONLY

        # I. Optional external authoritative PubChem verification & CID-collision resolution
        ext_status = ExternalSourceVerificationStatus.NOT_CHECKED_OFFLINE
        external_evidence: List[ExternalLookupEvidence] = []
        proposed_corrections: Dict[str, Any] = {}

        if allow_external:
            pb_client = client or PubChemVerificationClient()
            cas_hit: Optional[ExternalLookupEvidence] = None
            name_hit: Optional[ExternalLookupEvidence] = None
            cid_hit: Optional[ExternalLookupEvidence] = None

            if cas_info["is_valid"] and cas_raw and not uvcb_info["is_uvcb"]:
                cas_hit = pb_client.fetch_by_key("cas", cas_raw)
                external_evidence.append(cas_hit)
                if cas_hit.url and cas_hit.cid:
                    evidence_sources.append(f"PubChem CAS:{cas_raw} -> CID:{cas_hit.cid} ({cas_hit.retrieved_at})")

            if name and not _CAS_FORMAT_RE.match(name) and not _PLACEHOLDER_NAME_RE.search(name):
                name_hit = pb_client.fetch_by_key("name", name)
                external_evidence.append(name_hit)
                if name_hit.url and name_hit.cid:
                    evidence_sources.append(f"PubChem Name:{name} -> CID:{name_hit.cid} ({name_hit.retrieved_at})")

            if cid_int is not None:
                cid_hit = pb_client.fetch_by_key("cid", str(cid_int))
                external_evidence.append(cid_hit)
                if cid_hit.url and cid_hit.cid:
                    evidence_sources.append(f"PubChem Stored CID:{cid_int} ({cid_hit.retrieved_at})")

            ext_status, ext_conflicts, ext_warnings, proposed_corrections = cls._reconcile_external_evidence(
                name=name,
                cas_raw=cas_raw,
                cas_valid=cas_info["is_valid"],
                stored_cid=cid_int,
                stored_formula=formula_raw,
                stored_can_smiles=can_smiles,
                stored_iso_smiles=iso_smiles,
                stored_mw=mw_info.get("reported_mw"),
                stored_inchi=inchi_raw,
                stored_inchikey=inchikey_raw,
                is_salt_or_complex=salt_info["is_salt_or_complex"],
                is_uvcb=uvcb_info["is_uvcb"],
                cas_hit=cas_hit,
                name_hit=name_hit,
                cid_hit=cid_hit,
            )
            conflicts.extend(ext_conflicts)
            warnings.extend(ext_warnings)

        # J. Final 4-axis classification (never promote solely on populated fields or MW)
        conflicts = list(dict.fromkeys(conflicts))
        warnings = list(dict.fromkeys(warnings))

        quarantined = False
        if _PLACEHOLDER_NAME_RE.search(name) or not name:
            id_status = ChemicalIdentityStatus.INVALID
            conflict_status = ConflictResolutionStatus.REJECTED_INVALID
            quarantined = True
        elif uvcb_info["is_uvcb"]:
            id_status = ChemicalIdentityStatus.UVCB_OR_MIXTURE
            conflict_status = (
                ConflictResolutionStatus.QUARANTINED_PENDING_REVIEW if conflicts else ConflictResolutionStatus.NO_CONFLICT
            )
            quarantined = bool(conflicts)
        elif not formula_info["provided"] and not smiles_info["provided"] and not cas_info["provided"] and cid_int is None:
            id_status = ChemicalIdentityStatus.UNVERIFIED_STUB if verif_hint == "UNVERIFIED_CATALOG_STUB" else ChemicalIdentityStatus.MISSING_IDENTITY
            conflict_status = ConflictResolutionStatus.NO_CONFLICT
        elif not formula_info["provided"] and not smiles_info["provided"] and cas_info["provided"]:
            if not cas_info["is_valid"]:
                id_status = ChemicalIdentityStatus.INVALID
                conflict_status = ConflictResolutionStatus.REJECTED_INVALID
                quarantined = True
            else:
                id_status = ChemicalIdentityStatus.PARTIALLY_VERIFIED
                conflict_status = (
                    ConflictResolutionStatus.QUARANTINED_PENDING_REVIEW if conflicts else ConflictResolutionStatus.NO_CONFLICT
                )
                quarantined = bool(conflicts)
        elif conflicts:
            id_status = ChemicalIdentityStatus.CONFLICTING
            quarantined = True
            conflict_status = (
                ConflictResolutionStatus.PROPOSED_CORRECTION_PENDING_APPROVAL
                if proposed_corrections
                else ConflictResolutionStatus.QUARANTINED_PENDING_REVIEW
            )
        elif not formula_info["provided"] or not smiles_info["provided"] or not cas_info["is_valid"]:
            id_status = ChemicalIdentityStatus.PARTIALLY_VERIFIED
            conflict_status = ConflictResolutionStatus.NO_CONFLICT
        elif ext_status in (
            ExternalSourceVerificationStatus.PUBCHEM_MULTI_KEY_CORROBORATED,
            ExternalSourceVerificationStatus.PUBCHEM_VERIFIED,
        ) and struct_status in (
            StructureValidationStatus.RDKIT_VERIFIED,
            StructureValidationStatus.PARTIAL_HEAVY_ATOM_MATCH_ONLY,
        ):
            id_status = ChemicalIdentityStatus.VERIFIED
            conflict_status = ConflictResolutionStatus.NO_CONFLICT
        elif allow_external and ext_status in (
            ExternalSourceVerificationStatus.EXTERNAL_LOOKUP_FAILED,
            ExternalSourceVerificationStatus.EXTERNAL_RATE_LIMITED,
            ExternalSourceVerificationStatus.NOT_FOUND_IN_EXTERNAL_SOURCE,
            ExternalSourceVerificationStatus.PUBCHEM_PARTIAL_MATCH,
        ):
            id_status = ChemicalIdentityStatus.PARTIALLY_VERIFIED
            conflict_status = ConflictResolutionStatus.NO_CONFLICT
            warnings.append(
                f"External authoritative verification incomplete ({ext_status.value}); cannot mark VERIFIED"
            )
        else:
            # Offline consistency checks without external verification cannot be marked VERIFIED
            id_status = ChemicalIdentityStatus.PARTIALLY_VERIFIED
            conflict_status = ConflictResolutionStatus.NO_CONFLICT
            if not allow_external:
                limitations.append(
                    "External authoritative source verification was not executed offline; local consistency alone never grants VERIFIED."
                )

        if not _RDKIT_AVAILABLE and struct_status == StructureValidationStatus.PARTIAL_HEAVY_ATOM_MATCH_ONLY:
            warnings.append(
                "Structure consistency checked with partial pure-Python parser only (RDKit not installed)"
            )

        return ChemicalValidationReport(
            record_key=key,
            compound_name=name or record_key or "UNKNOWN",
            chemical_identity_status=id_status,
            structure_validation_status=struct_status,
            external_source_verification_status=ext_status,
            conflict_resolution_status=conflict_status,
            quarantined=quarantined,
            rdkit_available=_RDKIT_AVAILABLE,
            structure_validation_backend=str(smiles_info["validation_backend"]),
            cas_validation=cas_info,
            cid_uniqueness=cid_info,
            formula_validation=formula_info,
            mw_validation=mw_info,
            smiles_validation=smiles_info,
            inchi_validation=inchi_info,
            stereochemistry_validation=stereo_info,
            salt_mixture_validation=salt_info,
            uvcb_classification=uvcb_info,
            original_values=original_values,
            proposed_corrections=proposed_corrections,
            conflicts=conflicts,
            warnings=warnings,
            limitations=list(dict.fromkeys(limitations)),
            evidence_sources=list(dict.fromkeys(evidence_sources)),
            external_evidence=external_evidence,
        )

    @staticmethod
    def _reconcile_external_evidence(
        *,
        name: str,
        cas_raw: Optional[str],
        cas_valid: bool,
        stored_cid: Optional[int],
        stored_formula: Optional[str],
        stored_can_smiles: Optional[str],
        stored_iso_smiles: Optional[str],
        stored_mw: Optional[float],
        stored_inchi: Optional[str],
        stored_inchikey: Optional[str],
        is_salt_or_complex: bool,
        is_uvcb: bool,
        cas_hit: Optional[ExternalLookupEvidence],
        name_hit: Optional[ExternalLookupEvidence],
        cid_hit: Optional[ExternalLookupEvidence],
    ) -> Tuple[ExternalSourceVerificationStatus, List[str], List[str], Dict[str, Any]]:
        """
        Cross-verify independent Name, CAS, and CID PubChem responses without blind overwrites.
        Resolves CID collisions via exact chemical identity + CAS synonym corroboration.
        """
        ext_conflicts: List[str] = []
        ext_warnings: List[str] = []
        proposed: Dict[str, Any] = {}

        hits = [h for h in (cas_hit, name_hit, cid_hit) if h is not None]
        if not hits:
            return ExternalSourceVerificationStatus.EXTERNAL_LOOKUP_FAILED, [], ["No external queries attempted"], {}

        if any(h.http_status == 429 or (h.error and "429" in h.error) for h in hits) and not any(h.cid for h in hits):
            return (
                ExternalSourceVerificationStatus.EXTERNAL_RATE_LIMITED,
                [],
                ["PubChem API rate-limited (HTTP 429); validation deferred"],
                {},
            )

        if not any(h.cid for h in hits):
            if any(h.http_status == 404 for h in hits) and not any(h.http_status in (0, 500, 502, 503) for h in hits):
                return (
                    ExternalSourceVerificationStatus.NOT_FOUND_IN_EXTERNAL_SOURCE,
                    [],
                    ["Compound not found in PubChem across queried identifiers"],
                    {},
                )
            return (
                ExternalSourceVerificationStatus.EXTERNAL_LOOKUP_FAILED,
                [],
                ["External PubChem lookup failed for all queried identifiers"],
                {},
            )

        # Select authoritative reference candidate prioritizing CAS + Name corroboration
        authoritative: Optional[ExternalLookupEvidence] = None
        corroborated = False

        if cas_hit and cas_hit.cid and name_hit and name_hit.cid:
            if cas_hit.cid == name_hit.cid:
                authoritative = cas_hit
                corroborated = True
            else:
                # Prefer hit whose PubChem CAS xrefs explicitly confirm stored CAS
                cas_matches_cas_hit = bool(cas_raw and cas_raw in cas_hit.cas_xrefs)
                cas_matches_name_hit = bool(cas_raw and cas_raw in name_hit.cas_xrefs)
                if cas_matches_cas_hit and not cas_matches_name_hit:
                    authoritative = cas_hit
                    ext_warnings.append(
                        f"PubChem CAS lookup CID ({cas_hit.cid}) differs from PubChem Name lookup CID ({name_hit.cid}); CAS xref confirms CID {cas_hit.cid}"
                    )
                elif cas_matches_name_hit and not cas_matches_cas_hit:
                    authoritative = name_hit
                    ext_warnings.append(
                        f"PubChem Name lookup CID ({name_hit.cid}) carries CAS xref {cas_raw}; preferred over CAS lookup CID {cas_hit.cid}"
                    )
                else:
                    # Prefer formula agreement with stored formula when safe, else record conflict without guessing
                    if is_salt_or_complex and name_hit.formula == stored_formula:
                        authoritative = name_hit
                    else:
                        authoritative = cas_hit
                    ext_conflicts.append(
                        f"PubChem CAS lookup CID ({cas_hit.cid}, title='{cas_hit.title}') differs from Name lookup CID ({name_hit.cid}, title='{name_hit.title}')"
                    )
        elif cas_hit and cas_hit.cid:
            authoritative = cas_hit
            if cid_hit and cid_hit.cid == cas_hit.cid:
                corroborated = True
        elif name_hit and name_hit.cid:
            authoritative = name_hit
            if cid_hit and cid_hit.cid == name_hit.cid:
                corroborated = True
        elif cid_hit and cid_hit.cid:
            authoritative = cid_hit

        if authoritative is None or not authoritative.cid:
            return ExternalSourceVerificationStatus.NOT_FOUND_IN_EXTERNAL_SOURCE, ext_conflicts, ext_warnings, {}

        # Compare stored CID against authoritative target (Name/CAS)
        if stored_cid and cid_hit and cid_hit.cid and authoritative.cid != stored_cid:
            cid_title = cid_hit.title or cid_hit.iupac_name or f"CID {stored_cid}"
            auth_title = authoritative.title or authoritative.iupac_name or f"CID {authoritative.cid}"
            ext_conflicts.append(
                f"Stored CID {stored_cid} resolves in PubChem to '{cid_title}' ({cid_hit.formula}), whereas CAS/Name identifies '{auth_title}' (CID {authoritative.cid}, {authoritative.formula})"
            )

        # Verify CAS in authoritative PubChem synonyms/CAS xrefs
        cas_confirmed_by_pubchem = False
        if cas_valid and cas_raw and authoritative.cas_xrefs:
            cas_confirmed_by_pubchem = cas_raw in authoritative.cas_xrefs
            if not cas_confirmed_by_pubchem and not is_uvcb:
                ext_warnings.append(
                    f"CAS '{cas_raw}' was not listed in first {len(authoritative.synonyms)} synonyms of PubChem CID {authoritative.cid} (PubChem CAS xrefs: {authoritative.cas_xrefs[:5]})"
                )

        # Compare formulas (comparing parsed Hill elements so atom order never misleads)
        stored_counts, _, _ = parse_molecular_formula_extended(stored_formula)
        auth_counts, _, _ = parse_molecular_formula_extended(authoritative.formula)
        if stored_counts and auth_counts and stored_counts != auth_counts:
            if is_salt_or_complex:
                ext_conflicts.append(
                    f"Formula salt/complex mismatch vs PubChem CID {authoritative.cid}: stored='{stored_formula}' vs PubChem='{authoritative.formula}'"
                )
            else:
                ext_conflicts.append(
                    f"Formula mismatch vs PubChem CID {authoritative.cid}: stored='{stored_formula}' vs PubChem='{authoritative.formula}'"
                )

        # Compare SMILES heavy atoms (when RDKit absent, heavy atoms + literal string note; with RDKit, canonical graph)
        auth_smiles_check = inspect_smiles_structure(authoritative.canonical_smiles, authoritative.isomeric_smiles)
        stored_smiles_check = inspect_smiles_structure(stored_can_smiles, stored_iso_smiles)
        if stored_smiles_check["provided"] and auth_smiles_check["provided"]:
            if stored_smiles_check["heavy_atoms"] != auth_smiles_check["heavy_atoms"]:
                ext_conflicts.append(
                    f"Stored SMILES heavy-atom composition mismatches authoritative PubChem CID {authoritative.cid}"
                )
            elif _RDKIT_AVAILABLE:
                if (
                    stored_smiles_check.get("rdkit_canonical_smiles")
                    and auth_smiles_check.get("rdkit_canonical_smiles")
                    and stored_smiles_check["rdkit_canonical_smiles"] != auth_smiles_check["rdkit_canonical_smiles"]
                ):
                    ext_conflicts.append(
                        f"Stored SMILES connectivity graph differs from PubChem CID {authoritative.cid}"
                    )

        if stored_inchikey and authoritative.inchikey and stored_inchikey != authoritative.inchikey:
            if stored_inchikey.split("-")[0] != authoritative.inchikey.split("-")[0]:
                ext_conflicts.append(
                    f"Stored InChIKey connectivity '{stored_inchikey}' differs from PubChem '{authoritative.inchikey}'"
                )
            else:
                ext_warnings.append(
                    f"InChIKey stereochemical/protonation layer differs: stored='{stored_inchikey}' vs PubChem='{authoritative.inchikey}'"
                )

        # Populate proposed corrections ONLY when authoritative external identity exists and differs
        # (Never auto-applied; staged strictly with source URL + timestamp for approval)
        if not is_uvcb:
            if not cas_valid and authoritative.cas_xrefs:
                proposed["cas"] = {
                    "current": cas_raw,
                    "proposed": authoritative.cas_xrefs[0],
                    "candidate_cas_xrefs": authoritative.cas_xrefs,
                    "manual_selection_required": len(authoritative.cas_xrefs) > 1,
                    "evidence": f"PubChem CID {authoritative.cid} CAS synonyms",
                    "retrieved_at": authoritative.retrieved_at,
                }
            if authoritative.cid and authoritative.cid != stored_cid:
                proposed["cid"] = {
                    "current": stored_cid,
                    "proposed": authoritative.cid,
                    "evidence": f"PubChem CID {authoritative.cid} ({authoritative.url})",
                    "retrieved_at": authoritative.retrieved_at,
                }
            if authoritative.formula and (
                not stored_counts or stored_counts != auth_counts
            ):
                proposed["formula"] = {
                    "current": stored_formula,
                    "proposed": authoritative.formula,
                    "evidence": f"PubChem CID {authoritative.cid}",
                    "retrieved_at": authoritative.retrieved_at,
                }
            if authoritative.molecular_weight and (
                stored_mw is None or (stored_counts != auth_counts) or abs(stored_mw - authoritative.molecular_weight) > 1.5
            ):
                proposed["molecular_weight"] = {
                    "current": stored_mw,
                    "proposed": authoritative.molecular_weight,
                    "evidence": f"PubChem CID {authoritative.cid}",
                    "retrieved_at": authoritative.retrieved_at,
                }
            if authoritative.canonical_smiles and (
                not stored_can_smiles
                or stored_smiles_check["heavy_atoms"] != auth_smiles_check["heavy_atoms"]
                or not stored_smiles_check["syntax_valid"]
            ):
                proposed["canonical_smiles"] = {
                    "current": stored_can_smiles,
                    "proposed": authoritative.canonical_smiles,
                    "evidence": f"PubChem CID {authoritative.cid} ConnectivitySMILES",
                    "retrieved_at": authoritative.retrieved_at,
                }
            if authoritative.isomeric_smiles and (
                not stored_iso_smiles
                or stored_iso_smiles != authoritative.isomeric_smiles
            ):
                proposed["isomeric_smiles"] = {
                    "current": stored_iso_smiles,
                    "proposed": authoritative.isomeric_smiles,
                    "evidence": f"PubChem CID {authoritative.cid} Isomeric/Absolute SMILES",
                    "retrieved_at": authoritative.retrieved_at,
                }
            if authoritative.inchi and authoritative.inchi != stored_inchi:
                proposed["inchi"] = {
                    "current": stored_inchi,
                    "proposed": authoritative.inchi,
                    "evidence": f"PubChem CID {authoritative.cid}",
                    "retrieved_at": authoritative.retrieved_at,
                }
            if authoritative.inchikey and authoritative.inchikey != stored_inchikey:
                proposed["inchikey"] = {
                    "current": stored_inchikey,
                    "proposed": authoritative.inchikey,
                    "evidence": f"PubChem CID {authoritative.cid}",
                    "retrieved_at": authoritative.retrieved_at,
                }

        if ext_conflicts:
            return (
                ExternalSourceVerificationStatus.SOURCE_CONFLICT,
                ext_conflicts,
                ext_warnings,
                proposed,
            )
        if corroborated and (cas_confirmed_by_pubchem or not cas_valid):
            return (
                ExternalSourceVerificationStatus.PUBCHEM_MULTI_KEY_CORROBORATED,
                ext_conflicts,
                ext_warnings,
                proposed,
            )
        if authoritative.cid and (cas_confirmed_by_pubchem or corroborated):
            return (
                ExternalSourceVerificationStatus.PUBCHEM_VERIFIED,
                ext_conflicts,
                ext_warnings,
                proposed,
            )
        return (
            ExternalSourceVerificationStatus.PUBCHEM_PARTIAL_MATCH,
            ext_conflicts,
            ext_warnings,
            proposed,
        )


# ---------------------------------------------------------------------------
# 9. Non-Destructive SQLite Pilot / Quarantine / Before-After Audit Storage
# ---------------------------------------------------------------------------

def ensure_phase1_validation_schema(conn: sqlite3.Connection) -> None:
    """
    Create additive, non-destructive SQLite validation tables (preserving all
    existing historical tables and rows untouched).
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chemical_validation_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_key TEXT NOT NULL,
            compound_name TEXT NOT NULL,
            chemical_identity_status TEXT NOT NULL,
            structure_validation_status TEXT NOT NULL,
            external_source_verification_status TEXT NOT NULL,
            conflict_resolution_status TEXT NOT NULL,
            quarantined INTEGER NOT NULL,
            rdkit_available INTEGER NOT NULL,
            structure_validation_backend TEXT NOT NULL,
            conflicts_json TEXT NOT NULL,
            warnings_json TEXT NOT NULL,
            limitations_json TEXT NOT NULL,
            evidence_sources_json TEXT NOT NULL,
            validated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chemical_scientific_conflicts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_key TEXT NOT NULL,
            conflict_message TEXT NOT NULL,
            resolution_status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chemical_quarantine_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_key TEXT NOT NULL,
            compound_name TEXT NOT NULL,
            quarantine_reason TEXT NOT NULL,
            original_values_json TEXT NOT NULL,
            proposed_corrections_json TEXT NOT NULL,
            status TEXT NOT NULL,
            quarantined_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chemical_validation_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_key TEXT NOT NULL,
            action TEXT NOT NULL,
            before_json TEXT NOT NULL,
            proposed_after_json TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def record_validation_audit_sqlite(
    conn: sqlite3.Connection,
    report: ChemicalValidationReport,
) -> None:
    """Persist validation outcome, conflicts, quarantine snapshot, and before/proposed audit entry."""
    ensure_phase1_validation_schema(conn)
    ts = report.audit_timestamp

    conn.execute(
        """
        INSERT INTO chemical_validation_results (
            record_key, compound_name, chemical_identity_status,
            structure_validation_status, external_source_verification_status,
            conflict_resolution_status, quarantined, rdkit_available,
            structure_validation_backend, conflicts_json, warnings_json,
            limitations_json, evidence_sources_json, validated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report.record_key,
            report.compound_name,
            report.chemical_identity_status.value,
            report.structure_validation_status.value,
            report.external_source_verification_status.value,
            report.conflict_resolution_status.value,
            1 if report.quarantined else 0,
            1 if report.rdkit_available else 0,
            report.structure_validation_backend,
            json.dumps(report.conflicts, ensure_ascii=False),
            json.dumps(report.warnings, ensure_ascii=False),
            json.dumps(report.limitations, ensure_ascii=False),
            json.dumps(report.evidence_sources, ensure_ascii=False),
            ts,
        ),
    )

    for conflict_msg in report.conflicts:
        conn.execute(
            """
            INSERT INTO chemical_scientific_conflicts (
                record_key, conflict_message, resolution_status, created_at
            ) VALUES (?, ?, ?, ?)
            """,
            (
                report.record_key,
                conflict_msg,
                report.conflict_resolution_status.value,
                ts,
            ),
        )

    if report.quarantined:
        conn.execute(
            """
            INSERT INTO chemical_quarantine_records (
                record_key, compound_name, quarantine_reason,
                original_values_json, proposed_corrections_json,
                status, quarantined_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report.record_key,
                report.compound_name,
                "; ".join(report.conflicts) or "Validation conflict",
                json.dumps(report.original_values, ensure_ascii=False),
                json.dumps(report.proposed_corrections, ensure_ascii=False),
                report.conflict_resolution_status.value,
                ts,
            ),
        )

    proposed_snapshot = dict(report.original_values)
    for field_name, diff_entry in report.proposed_corrections.items():
        if isinstance(diff_entry, dict) and "proposed" in diff_entry:
            proposed_snapshot[field_name] = diff_entry["proposed"]

    conn.execute(
        """
        INSERT INTO chemical_validation_audit_log (
            record_key, action, before_json, proposed_after_json,
            evidence_json, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report.record_key,
            "PHASE1_CHEMICAL_VALIDATION_AUDIT",
            json.dumps(report.original_values, ensure_ascii=False),
            json.dumps(proposed_snapshot, ensure_ascii=False),
            json.dumps([asdict(ev) for ev in report.external_evidence], ensure_ascii=False),
            report.conflict_resolution_status.value,
            ts,
        ),
    )
    conn.commit()


def validate_batch(
    keys: Iterable[str],
    catalog: Dict[str, Dict[str, Any]],
    *,
    client: Optional[PubChemVerificationClient] = None,
    allow_external: bool = False,
    sqlite_conn: Optional[sqlite3.Connection] = None,
) -> List[ChemicalValidationReport]:
    """
    Validate a specified list of catalog keys against the uniqueness index
    and optional external authoritative PubChem verification without mutating catalog entries.
    """
    idx = build_catalog_uniqueness_index(catalog)
    pb_client = client or (PubChemVerificationClient() if allow_external else None)
    reports: List[ChemicalValidationReport] = []

    for key in keys:
        rec = catalog.get(key)
        if rec is None:
            report = _missing_record_report(key)
        else:
            report = ChemicalIdentityValidator.validate_record(
                rec,
                record_key=key,
                catalog_index=idx,
                client=pb_client,
                allow_external=allow_external,
            )
        if sqlite_conn is not None:
            record_validation_audit_sqlite(sqlite_conn, report)
        reports.append(report)

    return reports


def _missing_record_report(key: str) -> ChemicalValidationReport:
    """Build explicit missing-record validation report when a key is not in catalog."""
    return ChemicalValidationReport(
        record_key=key,
        compound_name=key,
        chemical_identity_status=ChemicalIdentityStatus.MISSING_IDENTITY,
        structure_validation_status=StructureValidationStatus.MISSING_STRUCTURE,
        external_source_verification_status=ExternalSourceVerificationStatus.NOT_CHECKED_OFFLINE,
        conflict_resolution_status=ConflictResolutionStatus.QUARANTINED_PENDING_REVIEW,
        quarantined=True,
        rdkit_available=_RDKIT_AVAILABLE,
        structure_validation_backend=str(get_rdkit_capability()["validation_backend"]),
        cas_validation=validate_cas_number(None),
        cid_uniqueness={"provided": False, "cid": None, "is_unique_in_catalog": True, "colliding_catalog_keys": []},
        formula_validation={"provided": False, "is_valid": False, "errors": ["Catalog key not found"]},
        mw_validation={"provided": False, "is_valid": False, "errors": ["Catalog key not found"]},
        smiles_validation=inspect_smiles_structure(None),
        inchi_validation=validate_inchi_and_inchikey(None, None),
        stereochemistry_validation={"stereochemistry_status": "MISSING_RECORD", "warnings": []},
        salt_mixture_validation={"is_salt_or_complex": False, "composition_issues": []},
        uvcb_classification={"is_uvcb": False, "is_mixture": False},
        original_values={"key": key},
        conflicts=[f"Catalog key '{key}' does not exist"],
    )
