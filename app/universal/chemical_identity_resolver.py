"""
Universal Chemical Identity Resolver
Resolves any compound query to a verified ChemicalIdentity via PubChem REST API,
falling back to the local pesticide_catalog if the network is unavailable.
RDKit is used for SMILES validation and functional-group annotation when installed.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Optional RDKit
# ---------------------------------------------------------------------------
try:
    from rdkit import Chem  # type: ignore
    from rdkit.Chem import Descriptors, rdMolDescriptors  # type: ignore
    _RDKIT_AVAILABLE = True
except ImportError:
    _RDKIT_AVAILABLE = False

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class ChemicalIdentity:
    """Full chemical identity record for a pesticide or xenobiotic compound."""
    compound_name: str
    cas_number: Optional[str] = None
    pubchem_cid: Optional[int] = None
    formula: Optional[str] = None
    molecular_weight: Optional[float] = None
    smiles: Optional[str] = None
    inchi: Optional[str] = None
    inchikey: Optional[str] = None
    iupac_name: Optional[str] = None
    synonyms: List[str] = field(default_factory=list)
    functional_groups: List[str] = field(default_factory=list)
    reactive_bonds: List[str] = field(default_factory=list)
    chemically_plausible_transformations: List[str] = field(default_factory=list)
    ionisation: Optional[str] = None
    physicochemical_props: Dict[str, Any] = field(default_factory=dict)
    uncertainty_flags: List[str] = field(default_factory=list)
    evidence_sources: List[str] = field(default_factory=list)
    resolution_method: str = "NOT_RESOLVED"

    @property
    def molecular_formula(self) -> Optional[str]:
        return self.formula

    @molecular_formula.setter
    def molecular_formula(self, val: Optional[str]) -> None:
        self.formula = val


# ---------------------------------------------------------------------------
# SMARTS patterns for functional-group annotation
# ---------------------------------------------------------------------------
_FG_SMARTS: Dict[str, str] = {
    "Phosphate ester":        "[P](=O)(O)(O)",
    "Thiophosphate":          "[P](=S)(OC)(OC)",
    "Carbamate ester":        "OC(=O)N",
    "s-Triazine ring":        "c1ncncn1",
    "Triazole ring":          "c1cnn[nH]1",
    "Benzimidazole ring":     "c1ccc2[nH]cnc2c1",
    "Sulfonylurea bridge":    "S(=O)(=O)NC(=O)N",
    "Aryl ether":             "cOC",
    "Nitrile":                "C#N",
    "Nitro group":            "[N+](=O)[O-]",
    "Amide bond":             "C(=O)N",
    "Ester bond":             "C(=O)OC",
    "Halogen (C-Cl)":         "CCl",
    "Halogen (C-Br)":         "CBr",
    "Halogen (C-F)":          "CF",
    "Dithiocarbamate":        "SC(=S)N",
    "Macrolactone":           "C1OC(=O)",
    "Pyrethroid ester":       "CC1(C)C(C=C)C1C(=O)OC",
    "Carboxylic acid":        "C(=O)O",
    "Phenol":                 "c1ccccc1O",
    "Amino group":            "cN",
    "Methoxy acrylate":       "/C=C(/C(=O)OC)OC",
}

_REACTIVE_BOND_SMARTS: Dict[str, str] = {
    "P-O ester (organophosphate)":  "[P](=O)(OC)(OC)",
    "Aryl-Cl bond":                 "cCl",
    "Carbamate O-C(=O)-N":          "OC(=O)N",
    "Ester C(=O)-O":                "C(=O)OC",
    "C-Cl aliphatic":               "[CX4]Cl",
    "Nitrile C≡N":                  "C#N",
    "Thioether C-S-C":              "CSC",
    "Amide C(=O)-N":                "C(=O)N",
    "Triazine C-Cl":                "nCl",
    "Sulfonylurea S-N":             "S(=O)(=O)N",
}


def _annotate_functional_groups(smiles: str) -> tuple[List[str], List[str]]:
    """Return (functional_groups, reactive_bonds) lists from SMARTS matching."""
    if not _RDKIT_AVAILABLE or not smiles:
        return [], []
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return [], []

    fgs, rbs = [], []
    for label, smt in _FG_SMARTS.items():
        patt = Chem.MolFromSmarts(smt)
        if patt and mol.HasSubstructMatch(patt):
            fgs.append(label)

    for label, smt in _REACTIVE_BOND_SMARTS.items():
        patt = Chem.MolFromSmarts(smt)
        if patt and mol.HasSubstructMatch(patt):
            rbs.append(label)

    return fgs, rbs


def _text_functional_groups(name: str, smiles: str) -> tuple[List[str], List[str]]:
    """Keyword- and pattern-based functional group and reactive bond inference when RDKit is unavailable."""
    s_lower = smiles.lower()
    name_lower = name.lower()
    text = f"{name_lower} {s_lower}"
    fgs = []
    rbs = []

    # Functional groups
    if "p(=o)" in s_lower or "p(=s)" in s_lower or "organophosphate" in text or "phosphor" in text:
        fgs.append("Phosphate ester" if "p(=o)" in s_lower else "Thiophosphate")
        rbs.append("P-O ester (organophosphate)")
    if "nc(=o)o" in s_lower or "oc(=o)n" in s_lower or "carbamate" in text:
        fgs.append("Carbamate ester")
        rbs.append("Carbamate O-C(=O)-N")
    if "c1ncncn1" in s_lower or "triazine" in text or "atrazine" in text:
        fgs.append("s-Triazine ring")
        rbs.append("Triazine C-Cl")
    if "c#n" in s_lower or "nitrile" in text or "cyano" in text:
        fgs.append("Nitrile")
        rbs.append("Nitrile C≡N")
    if "[n+](=o)[o-]" in s_lower or "nitro" in text:
        fgs.append("Nitro group")
    if "s(=o)(=o)nc(=o)n" in s_lower or "sulfonylurea" in text:
        fgs.append("Sulfonylurea bridge")
        rbs.append("Sulfonylurea S-N")
    if "c(=s)[s-]" in s_lower or "c(=s)s" in s_lower or "dithiocarbamate" in text or "mancozeb" in text or "maneb" in text or "zineb" in text or "thiram" in text:
        fgs.append("Dithiocarbamate")
        rbs.append("Dithiocarbamate C=S / C-S")
    if "coc" in s_lower or "c-o-c" in s_lower or "methoxy" in text or "ether" in text or "dicamba" in text or "phenoxy" in text:
        fgs.append("Aryl ether")
        rbs.append("Ar-O-C ether bond")
    if "cl" in s_lower or "chloro" in text or "chlor" in text:
        fgs.append("Halogen (C-Cl)")
        rbs.append("Aryl-Cl bond")
    if "br" in s_lower or "bromo" in text:
        fgs.append("Halogen (C-Br)")
        rbs.append("C-Br bond")
    if "f" in s_lower or "fluoro" in text:
        fgs.append("Halogen (C-F)")
    if "c(=o)o" in s_lower or "carboxylic" in text or "benzoic" in text:
        fgs.append("Carboxylic acid")
        rbs.append("Carboxylic acid C(=O)-OH")
    if "c(=o)n" in s_lower or "amide" in text:
        fgs.append("Amide bond")
        rbs.append("Amide C(=O)-N")
    if "triazole" in text:
        fgs.append("Triazole ring")
    if "benzimidazole" in text:
        fgs.append("Benzimidazole ring")
    if "pyrethroid" in text:
        fgs.append("Pyrethroid ester")
        rbs.append("Ester C(=O)-O")
    if "pyridine" in text or "aminopyralid" in text or "picloram" in text or "clopyralid" in text:
        fgs.append("Pyridine ring")

    return list(dict.fromkeys(fgs)), list(dict.fromkeys(rbs))


# ---------------------------------------------------------------------------
# PubChem REST helper
# ---------------------------------------------------------------------------
_PUBCHEM_BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
_TIMEOUT = 10


def _pubchem_fetch(query: str) -> Optional[Dict[str, Any]]:
    """
    GET https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{query}/JSON
    Returns parsed JSON dict or None on failure.
    """
    encoded = urllib.request.quote(query.strip(), safe="")
    url = f"{_PUBCHEM_BASE}/compound/name/{encoded}/JSON"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "EnzySoil/3.0"})
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError, OSError) as exc:
        logger.debug("PubChem lookup failed for %r: %s", query, exc)
        return None


def _extract_property(props: List[Dict], urn_label: str, urn_name: str = "") -> Optional[str]:
    """Extract a single property value from PubChem PC_Properties list."""
    for p in props:
        urn = p.get("urn", {})
        if urn.get("label") == urn_label and (not urn_name or urn.get("name") == urn_name):
            val = p.get("value", {})
            return str(val.get("sval") or val.get("fval") or val.get("ival") or "")
    return None


def _parse_pubchem_response(data: Dict[str, Any], query: str) -> ChemicalIdentity:
    """Extract ChemicalIdentity from a full PubChem compound/name JSON response."""
    compounds = data.get("PC_Compounds", [])
    uncertainty_flags: List[str] = []
    evidence_sources = ["PubChem REST API"]

    if len(compounds) > 1:
        uncertainty_flags.append(
            f"Multiple PubChem CIDs matched query '{query}': {[c.get('id', {}).get('id', {}).get('cid') for c in compounds[:5]]}"
        )

    # Use the first (most relevant) compound
    compound = compounds[0]
    cid = compound.get("id", {}).get("id", {}).get("cid")
    props = compound.get("props", [])

    mol_formula = _extract_property(props, "Molecular Formula")
    mol_weight_str = _extract_property(props, "Molecular Weight")
    mol_weight = float(mol_weight_str) if mol_weight_str else None
    canonical_smiles = _extract_property(props, "SMILES", "Canonical")
    isomeric_smiles = _extract_property(props, "SMILES", "Isomeric")
    smiles = canonical_smiles or isomeric_smiles
    inchi = _extract_property(props, "InChI", "Standard")
    inchikey = _extract_property(props, "InChIKey", "Standard")
    iupac_name = _extract_property(props, "IUPAC Name", "Preferred") or \
                 _extract_property(props, "IUPAC Name", "Systematic") or \
                 _extract_property(props, "IUPAC Name", "CAS-like Style")

    # Synonyms from compound info synonyms section
    synonyms: List[str] = []
    for p in props:
        if p.get("urn", {}).get("label") == "Preferred":
            val = p.get("value", {}).get("sval")
            if val:
                synonyms.append(val)

    # Validate SMILES with RDKit
    if smiles and _RDKIT_AVAILABLE:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            uncertainty_flags.append(f"SMILES '{smiles}' failed RDKit validation")
            smiles = None

    # Annotate functional groups
    if _RDKIT_AVAILABLE:
        fgs, rbs = _annotate_functional_groups(smiles or "")
    else:
        fgs, rbs = _text_functional_groups(query, smiles or "")
        uncertainty_flags.append("RDKit not available — functional groups from text inference only")

    missing = [field for field, val in [
        ("formula", mol_formula), ("smiles", smiles), ("inchi", inchi),
        ("inchikey", inchikey), ("iupac_name", iupac_name),
    ] if not val]
    if missing:
        uncertainty_flags.append(f"Fields not found in PubChem response: {missing}")

    return ChemicalIdentity(
        compound_name=query,
        pubchem_cid=cid,
        formula=mol_formula,
        molecular_weight=mol_weight,
        smiles=smiles,
        inchi=inchi,
        inchikey=inchikey,
        iupac_name=iupac_name,
        synonyms=synonyms[:20],
        functional_groups=fgs,
        reactive_bonds=rbs,
        chemically_plausible_transformations=[],
        uncertainty_flags=uncertainty_flags,
        evidence_sources=evidence_sources,
        resolution_method="PUBCHEM_REST",
    )


# ---------------------------------------------------------------------------
# Catalog fallback
# ---------------------------------------------------------------------------

def _resolve_from_catalog(query: str) -> Optional[ChemicalIdentity]:
    """Attempt resolution from local pesticide_catalog.py."""
    try:
        from ..pesticide_catalog import CATALOG  # type: ignore
    except ImportError:
        return None

    key = query.lower().strip()
    entry = CATALOG.get(key)
    if entry is None:
        # Try exact CAS match first
        q_strip = query.strip()
        for k, v in CATALOG.items():
            if v.get("cas") and v.get("cas").strip() == q_strip:
                entry = v
                break

    if entry is None:
        # Try partial match on keys, names, synonyms
        for k, v in CATALOG.items():
            names = [k] + v.get("synonyms", []) + [v.get("name", "")]
            if any(query.lower() in n.lower() for n in names if n):
                entry = v
                break

    if entry is None:
        return None

    smiles = entry.get("canonical_smiles") or entry.get("smiles")
    if _RDKIT_AVAILABLE:
        fgs, rbs = _annotate_functional_groups(smiles or "")
    else:
        fgs, rbs = _text_functional_groups(entry.get("name", query), smiles or "")

    try:
        mw = float(entry.get("molecular_weight", 0)) or None
    except (ValueError, TypeError):
        mw = None

    return ChemicalIdentity(
        compound_name=entry.get("name", query),
        cas_number=entry.get("cas"),
        pubchem_cid=entry.get("cid"),
        formula=entry.get("formula"),
        molecular_weight=mw,
        smiles=smiles,
        iupac_name=entry.get("iupac_name"),
        synonyms=entry.get("synonyms", []),
        functional_groups=fgs,
        reactive_bonds=rbs,
        chemically_plausible_transformations=[],
        uncertainty_flags=(
            ["RDKit not available — functional groups from text inference only"]
            if not _RDKIT_AVAILABLE else []
        ),
        evidence_sources=["Local pesticide_catalog.py"],
        resolution_method="CATALOG_FALLBACK",
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def resolve_identity(query: str) -> ChemicalIdentity:
    """
    Resolve a compound name, CAS number, or SMILES to a full ChemicalIdentity.

    Resolution order:
    1. PubChem REST API
    2. Local pesticide_catalog.py
    3. Minimal stub with uncertainty flags

    Parameters
    ----------
    query : str
        Compound name, CAS number, synonym, or SMILES.

    Returns
    -------
    ChemicalIdentity
        Populated record. Fields that cannot be determined are None.
        uncertainty_flags lists any data gaps or conflicts.
    """
    if not query or not query.strip():
        return ChemicalIdentity(
            compound_name="UNKNOWN",
            uncertainty_flags=["Empty query provided"],
            resolution_method="FAILED",
        )

    query = query.strip()

    # 1. PubChem
    pubchem_data = _pubchem_fetch(query)
    if pubchem_data and pubchem_data.get("PC_Compounds"):
        try:
            identity = _parse_pubchem_response(pubchem_data, query)
            return identity
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning("PubChem parse error for %r: %s", query, exc)

    # 2. Local catalog
    catalog_hit = _resolve_from_catalog(query)
    if catalog_hit:
        return catalog_hit

    # 3. Minimal stub
    logger.warning("Could not resolve chemical identity for %r", query)
    uncertainty = [
        "PubChem lookup failed or returned no results",
        "Local catalog lookup found no match",
        "Manual verification required",
    ]
    # If query looks like SMILES, extract what we can
    if _RDKIT_AVAILABLE and re.search(r"[=#@\[\]()]", query):
        mol = Chem.MolFromSmiles(query)
        if mol:
            fgs, rbs = _annotate_functional_groups(query)
            return ChemicalIdentity(
                compound_name="NOT DETERMINED",
                smiles=query,
                functional_groups=fgs,
                reactive_bonds=rbs,
                uncertainty_flags=uncertainty,
                evidence_sources=["RDKit SMILES parse only"],
                resolution_method="SMILES_ONLY",
            )

    return ChemicalIdentity(
        compound_name=query,
        uncertainty_flags=uncertainty,
        resolution_method="FAILED",
    )


# Alias for backward compatibility
resolve_chemical_identity = resolve_identity

