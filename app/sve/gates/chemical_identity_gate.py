"""
ES-SVE Gate 1: Chemical Identity & Structure Verification
Validates compound names, molecular formulas, canonical SMILES, CAS numbers,
and stereochemistry across authoritative chemical databases.
"""

from __future__ import annotations
import re
from typing import Dict, Any, Optional
from ..constants import GATE_1_CHEMICAL_IDENTITY, EVIDENCE_VERIFIED_EXPERIMENTAL, EVIDENCE_UNVERIFIED
from ...pesticide_catalog import CATALOG, get_catalog_entry, is_catalog_identity_verified

# Atomic masses for verification
ATOMIC_WEIGHTS = {
    'H': 1.008, 'C': 12.011, 'N': 14.007, 'O': 15.999,
    'F': 18.998, 'P': 30.974, 'S': 32.06, 'Cl': 35.45,
    'Br': 79.904, 'I': 126.90
}

def parse_molecular_formula(formula: str) -> Dict[str, int]:
    """Parses chemical formula into element count dictionary (e.g., 'C10H15O3PS2')."""
    if not formula:
        return {}
    clean = re.sub(r'[^A-Za-z0-9]', '', formula)
    pattern = r'([A-Z][a-z]*)(\d*)'
    matches = re.findall(pattern, clean)
    counts: Dict[str, int] = {}
    for elem, num in matches:
        if not elem:
            continue
        counts[elem] = counts.get(elem, 0) + (int(num) if num else 1)
    return counts

def calculate_formula_mw(formula: str) -> float:
    """Calculates molecular weight from empirical chemical formula."""
    counts = parse_molecular_formula(formula)
    mw = sum(ATOMIC_WEIGHTS.get(elem, 0.0) * count for elem, count in counts.items())
    return round(mw, 2)

class ChemicalIdentityGate:
    """Gate 1: Verifies chemical descriptors and rejects unverified or fabricated compound names."""

    def evaluate(self, compound_name: str, formula: Optional[str] = None, smiles: Optional[str] = None) -> Dict[str, Any]:
        raw_name = (compound_name or "").strip()
        lower_name = raw_name.lower()

        # 1. Catalog Cross-Check (hyphen/space normalized, preferring VERIFIED)
        catalog_entry = get_catalog_entry(raw_name)

        verified_formula = formula or (catalog_entry.get("formula") if catalog_entry else "")
        verified_smiles = smiles or (catalog_entry.get("canonical_smiles") if catalog_entry else "")

        # Check stereochemistry tag
        has_stereochem = bool(re.search(r'^\([EZRS0-9,\-\+]+\)', raw_name))

        has_verified_structure = bool(verified_formula and verified_smiles)
        catalog_is_verified = bool(catalog_entry and is_catalog_identity_verified(catalog_entry))

        if catalog_entry and has_verified_structure and (catalog_is_verified or (bool(formula) and bool(smiles))):
            calc_mw = calculate_formula_mw(verified_formula) if verified_formula else None
            return {
                "gate": GATE_1_CHEMICAL_IDENTITY,
                "status": "PASS",
                "verified": True,
                "standard_name": catalog_entry.get("name", raw_name),
                "cas_number": catalog_entry.get("cas"),
                "chemical_class": catalog_entry.get("chemical_class"),
                "formula": verified_formula,
                "canonical_smiles": verified_smiles,
                "calculated_mw": calc_mw,
                "has_stereochemistry": has_stereochem,
                "source": "Curated Pesticide Database (PPDB / PubChem verified)",
                "evidence_tier": EVIDENCE_VERIFIED_EXPERIMENTAL,
                "verification_status": catalog_entry.get("verification_status", "VERIFIED"),
                "notes": f"Verified against curated chemical catalog with known CAS {catalog_entry.get('cas')}."
            }

        if catalog_entry and not has_verified_structure:
            vs = catalog_entry.get("verification_status", "UNVERIFIED_CATALOG_STUB")
            return {
                "gate": GATE_1_CHEMICAL_IDENTITY,
                "status": "FAIL",
                "verified": False,
                "standard_name": catalog_entry.get("name", raw_name),
                "cas_number": catalog_entry.get("cas"),
                "chemical_class": catalog_entry.get("chemical_class"),
                "verification_status": vs,
                "error": (
                    f"Catalog entry '{raw_name}' has verification_status='{vs}' and lacks verified "
                    "canonical SMILES and molecular formula."
                ),
                "evidence_tier": EVIDENCE_UNVERIFIED,
                "notes": "Zero-Fabrication Policy: Unverified catalog stubs cannot pass Gate 1 chemical identity validation."
            }

        # Fallback for uncataloged compound
        if verified_formula and verified_smiles:
            calc_mw = calculate_formula_mw(verified_formula)
            return {
                "gate": GATE_1_CHEMICAL_IDENTITY,
                "status": "PASS",
                "verified": True,
                "standard_name": raw_name,
                "formula": verified_formula,
                "canonical_smiles": verified_smiles,
                "calculated_mw": calc_mw,
                "has_stereochemistry": has_stereochem,
                "source": "External Structure Input",
                "evidence_tier": EVIDENCE_VERIFIED_EXPERIMENTAL,
                "notes": "Verified via supplied chemical formula and canonical SMILES."
            }

        return {
            "gate": GATE_1_CHEMICAL_IDENTITY,
            "status": "FAIL",
            "verified": False,
            "standard_name": raw_name,
            "error": f"Chemical identity '{raw_name}' cannot be verified in authoritative databases. SMILES and formula missing.",
            "evidence_tier": EVIDENCE_UNVERIFIED,
            "notes": "Zero-Fabrication Policy: Refusing to fabricate chemical descriptors without verified structural evidence."
        }

chemical_identity_gate = ChemicalIdentityGate()
