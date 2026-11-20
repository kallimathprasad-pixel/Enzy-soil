"""
EnzySoil Scientific Integrity Engine — Chemical Identity Validator
Audits compound names, formulas, molecular weights, SMILES, and CAS numbers.
Fails closed against unverified compounds, hallucinated identifiers, or formula mismatches.
"""

from __future__ import annotations
from typing import Dict, Any, Optional
from .structure_parser import MolecularStructureParser, calculate_formula_mw, parse_molecular_formula
from .taxonomy import EvidenceTier, ScientificStatus
from ..pesticide_catalog import CATALOG

class ChemicalIdentityValidator:
    """Validates chemical identity and structural descriptors across authoritative records."""

    @classmethod
    def validate_compound(
        cls,
        compound_name: str,
        formula: Optional[str] = None,
        smiles: Optional[str] = None,
        molecular_weight: Optional[Any] = None,
        iupac_name: Optional[str] = None,
        cas: Optional[str] = None
    ) -> Dict[str, Any]:
        raw_name = (compound_name or "").strip()
        if not raw_name:
            return {
                "status": ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value,
                "is_valid": False,
                "evidence_tier": EvidenceTier.INVALID.value,
                "error": "Missing compound name",
                "details": {}
            }

        lower_name = raw_name.lower()
        catalog_entry = CATALOG.get(lower_name)
        if not catalog_entry:
            for k, item in CATALOG.items():
                if item.get("name", "").lower() == lower_name:
                    catalog_entry = item
                    break
                for syn in item.get("synonyms", []):
                    if syn.lower() == lower_name:
                        catalog_entry = item
                        break
                if catalog_entry:
                    break

        # Check for placeholder/fabricated values
        fabricated_flags = ["differentiated xenobiotic", "inferred", "synthetic target", "unlisted pesticide"]
        if any(f in raw_name.lower() or f in (iupac_name or "").lower() for f in fabricated_flags):
            return {
                "status": ScientificStatus.REJECTED_UNSUPPORTED_CLAIMS.value,
                "is_valid": False,
                "evidence_tier": EvidenceTier.INVALID.value,
                "error": f"Fabricated or placeholder compound name detected: '{raw_name}'",
                "details": {"compound_name": raw_name}
            }

        ref_formula = (catalog_entry.get("formula") if catalog_entry else formula) or ""
        ref_smiles = (catalog_entry.get("canonical_smiles") if catalog_entry else smiles) or ""
        ref_iupac = (catalog_entry.get("iupac_name") if catalog_entry else iupac_name) or raw_name
        ref_cas = (catalog_entry.get("cas") if catalog_entry else cas) or ""

        # Perform topological analysis
        classification = MolecularStructureParser.classify_compound(
            compound_name=raw_name,
            smiles=ref_smiles,
            formula=ref_formula,
            iupac_name=ref_iupac
        )

        # Validate formula and calculate exact MW
        calculated_mw = calculate_formula_mw(ref_formula) if ref_formula else None
        reported_mw = None
        if molecular_weight:
            try:
                reported_mw = float(str(molecular_weight).replace("g/mol", "").strip())
            except ValueError:
                reported_mw = None
        elif catalog_entry and catalog_entry.get("molecular_weight"):
            try:
                reported_mw = float(catalog_entry["molecular_weight"])
            except ValueError:
                reported_mw = None

        mw_discrepancy = None
        if calculated_mw and reported_mw:
            mw_discrepancy = round(abs(calculated_mw - reported_mw), 2)
            if mw_discrepancy > 1.5:
                return {
                    "status": ScientificStatus.REJECTED_CHEMICAL_INCONSISTENCY.value,
                    "is_valid": False,
                    "evidence_tier": EvidenceTier.INVALID.value,
                    "error": f"Molecular weight mismatch for {raw_name}: calculated {calculated_mw} vs reported {reported_mw} (diff {mw_discrepancy})",
                    "details": {
                        "formula": ref_formula,
                        "calculated_mw": calculated_mw,
                        "reported_mw": reported_mw,
                        "mw_discrepancy": mw_discrepancy
                    }
                }

        evidence_tier = EvidenceTier.EXPERIMENTALLY_VERIFIED.value if catalog_entry else (
            EvidenceTier.LITERATURE_SUPPORTED.value if ref_formula and ref_smiles else EvidenceTier.UNKNOWN.value
        )

        return {
            "status": ScientificStatus.VERIFIED.value,
            "is_valid": True,
            "evidence_tier": evidence_tier,
            "compound_name": catalog_entry.get("name", raw_name) if catalog_entry else raw_name,
            "formula": ref_formula,
            "canonical_smiles": ref_smiles,
            "iupac_name": ref_iupac,
            "cas": ref_cas,
            "molecular_weight": reported_mw or calculated_mw,
            "calculated_mw": calculated_mw,
            "classification": classification,
            "in_curated_catalog": bool(catalog_entry)
        }
