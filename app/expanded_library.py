"""
EnzySoil AI — Expanded Submitted Pesticide Library (v4.0)
Contains all 783 user-submitted entries from the master catalog across 'Numbers' and 'A' through 'Z'.
Preserves:
- Original submitted name
- Original alphabetical section
- Original spelling & stereochemical notation ((E)-, (Z)-, (R)-)
- Strain designation
- CAS numbers
- 11 Standardized scientific categories:
  1. Pesticide active ingredient
  2. Biopesticide microorganism
  3. Natural biopesticide substance
  4. Pheromone or semiochemical
  5. Adjuvant or formulation-related substance
  6. Metabolite or transformation product
  7. Industrial or environmental chemical
  8. Biological agent
  9. Other related substance
  10. Ambiguous identity
  11. No verified match
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Dict, Any, List, Optional

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "submitted_pesticides_784.json"
if not DATA_PATH.exists():
    DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "submitted_pesticides_783.json"

_CACHED_RECORDS: Optional[List[Dict[str, Any]]] = None

def _normalize_submitted_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Preserve raw imported PPDB archive fields while replacing unsafe auto-verified
    claims and generic class-template enzyme lists with quarantined provenance states.
    """
    rec = dict(raw)
    cas_val = str(rec.get("cas") or "").strip()
    smiles_val = str(rec.get("canonical_smiles") or "").strip()
    formula_val = str(rec.get("formula") or "").strip()
    mw_val = str(rec.get("molecular_weight") or "").strip()
    try:
        cid_val = int(rec.get("cid") or 0)
    except Exception:
        cid_val = 0

    if smiles_val and formula_val and mw_val and cas_val and cid_val > 0:
        vs_state = "VERIFIED"
    elif cas_val or cid_val > 0:
        vs_state = "PARTIALLY_VERIFIED"
    else:
        vs_state = "UNVERIFIED_CATALOG_STUB"

    legacy_vs = rec.get("legacy_verification_status") or rec.get("verification_status", "")
    rec["legacy_verification_status"] = legacy_vs or "VERIFIED_PPDB"
    rec["legacy_primary_enzymes"] = list(rec.get("legacy_primary_enzymes") or rec.get("primary_enzymes") or [])
    rec["legacy_secondary_enzymes"] = list(rec.get("legacy_secondary_enzymes") or rec.get("secondary_enzymes") or [])
    rec["legacy_known_organisms"] = list(rec.get("legacy_known_organisms") or rec.get("known_organisms") or [])

    rec["verification_status"] = vs_state
    rec["identity_verification_status"] = vs_state
    rec["structure_verified"] = bool(vs_state == "VERIFIED")
    if vs_state != "VERIFIED":
        rec["primary_enzymes"] = []
        rec["secondary_enzymes"] = []
        rec["known_organisms"] = []
        rec["enzyme_verification_status"] = "QUARANTINED_GENERIC_TEMPLATE"

    rec["source_provenance"] = {
        "origin": "submitted_pesticides_784.json",
        "catalog_id": rec.get("catalog_id"),
        "ppdb_id": rec.get("ppdb_id"),
        "ppdb_url": rec.get("ppdb_url"),
        "legacy_verification_status": rec["legacy_verification_status"],
        "audit_phase": "P0-A",
    }
    return rec


def _load_records() -> List[Dict[str, Any]]:
    global _CACHED_RECORDS
    if _CACHED_RECORDS is not None:
        return _CACHED_RECORDS
    if DATA_PATH.exists():
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            raw_items = json.load(f)
        _CACHED_RECORDS = [_normalize_submitted_record(item) for item in raw_items]
    else:
        _CACHED_RECORDS = []
    return _CACHED_RECORDS

SUBMITTED_PESTICIDE_LIBRARY = _load_records()

def get_all_submitted_pesticides() -> List[Dict[str, Any]]:
    return list(_load_records())

def get_submitted_by_section(section: str) -> List[Dict[str, Any]]:
    sec = section.strip().upper()
    return [r for r in _load_records() if r.get("section", "").upper() == sec]

def get_submitted_by_category(category: str) -> List[Dict[str, Any]]:
    cat_lower = category.strip().lower()
    return [r for r in _load_records() if r.get("category", "").lower() == cat_lower]

def get_submitted_by_id(ppdb_id: str) -> Optional[Dict[str, Any]]:
    clean_id = ppdb_id.strip().upper()
    for r in _load_records():
        if r.get("ppdb_id", "").upper() == clean_id:
            return r
    return None

def search_submitted_library(
    query: Optional[str] = None,
    section: Optional[str] = None,
    category: Optional[str] = None
) -> List[Dict[str, Any]]:
    records = _load_records()
    results = []
    q = (query or "").strip().lower()
    sec = (section or "").strip().upper()
    cat = (category or "").strip().lower()

    for r in records:
        if sec and r.get("section", "").upper() != sec:
            continue
        if cat and r.get("category", "").lower() != cat:
            continue
        if q:
            match_name = q in r.get("submitted_name", "").lower()
            match_std = q in r.get("standard_name", "").lower()
            match_cas = q in r.get("cas", "").lower()
            match_class = q in r.get("chemical_class", "").lower()
            match_ppdb = q in r.get("ppdb_id", "").lower()
            match_enz = any(q in e.lower() for e in r.get("primary_enzymes", []))
            match_org = any(q in o.lower() for o in r.get("known_organisms", []))
            if not (match_name or match_std or match_cas or match_class or match_ppdb or match_enz or match_org):
                continue
        results.append(r)
    return results

def get_library_statistics() -> Dict[str, Any]:
    records = _load_records()
    sections: Dict[str, int] = {}
    categories: Dict[str, int] = {}

    for r in records:
        s = r.get("section", "Unknown")
        sections[s] = sections.get(s, 0) + 1

        c = r.get("category", "Pesticide active ingredient")
        categories[c] = categories.get(c, 0) + 1

    return {
        "total_records": len(records),
        "total_entries": len(records),
        "sections_count": len(sections),
        "sections": dict(sorted(sections.items())),
        "by_section": dict(sorted(sections.items())),
        "categories_count": len(categories),
        "categories": categories,
        "by_category": categories
    }
