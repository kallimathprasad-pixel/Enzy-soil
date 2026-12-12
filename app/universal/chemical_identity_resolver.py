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
    isomeric_smiles: Optional[str] = None
    canonical_smiles: Optional[str] = None
    chemical_identity_status: str = "UNVALIDATED"
    structure_validation_status: str = "UNVALIDATED"
    external_source_verification_status: str = "NOT_CHECKED_OFFLINE"
    conflict_resolution_status: str = "NO_CONFLICT"
    quarantined: bool = False
    rdkit_available: bool = _RDKIT_AVAILABLE
    structure_validation_backend: str = (
        "rdkit" if _RDKIT_AVAILABLE else "pure_python_partial_heavy_atom_only"
    )
    validation_conflicts: List[str] = field(default_factory=list)
    validation_limitations: List[str] = field(default_factory=list)
    validation_report: Optional[Dict[str, Any]] = None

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


_CAS_RE = re.compile(r"^\d{2,7}-\d{2}-\d$")
_INCHIKEY_RE = re.compile(r"^[A-Z]{14}-[A-Z]{10}-[A-Z]$")
_METAL_SYMBOL_RE = re.compile(r"(?:Mn|Zn|Fe|Cu|Mg|Ca|Na|K|Hg|Pb|Sn|As|Cd|Al|Ni|Co)")


def _extract_property(props: List[Dict[str, Any]], urn_label: str, urn_name: str = "") -> Optional[str]:
    """Extract the first non-empty property value matching urn_label (and optional urn_name)."""
    if not isinstance(props, list):
        return None
    target_label = urn_label.strip().lower()
    target_name = urn_name.strip().lower() if urn_name else ""

    for p in props:
        if not isinstance(p, dict):
            continue
        urn = p.get("urn")
        if not isinstance(urn, dict):
            continue
        label = str(urn.get("label") or "").strip().lower()
        name = str(urn.get("name") or "").strip().lower()
        if label != target_label:
            continue
        if target_name and name != target_name:
            continue
        val = p.get("value")
        if not isinstance(val, dict):
            continue
        for key in ("sval", "fval", "ival"):
            raw = val.get(key)
            if raw is not None:
                text = str(raw).strip()
                if text:
                    return text
    return None


def _extract_pubchem_smiles_pair(
    props: List[Dict[str, Any]],
) -> tuple[Optional[str], Optional[str], Optional[str], List[str]]:
    """
    Extract both Canonical/Connectivity and Absolute/Isomeric SMILES across
    PubChem schema generations.
    Returns (selected_smiles, canonical_smiles, isomeric_smiles, validation_notes).
    """
    notes: List[str] = []

    def _valid_cand(cand: Optional[str]) -> Optional[str]:
        if not cand:
            return None
        if _RDKIT_AVAILABLE:
            mol = Chem.MolFromSmiles(cand)
            if mol is None:
                notes.append(f"SMILES '{cand}' failed RDKit validation")
                return None
        return cand

    abs_smi = _valid_cand(_extract_property(props, "SMILES", "Absolute"))
    iso_smi = _valid_cand(_extract_property(props, "SMILES", "Isomeric"))
    conn_smi = _valid_cand(_extract_property(props, "SMILES", "Connectivity"))
    can_smi = _valid_cand(_extract_property(props, "SMILES", "Canonical"))
    gen_smi = _valid_cand(_extract_property(props, "SMILES", ""))

    isomeric_smiles = abs_smi or iso_smi
    canonical_smiles = conn_smi or can_smi or gen_smi or isomeric_smiles
    selected = isomeric_smiles or canonical_smiles
    return selected, canonical_smiles, isomeric_smiles, notes


def _extract_pubchem_smiles(
    props: List[Dict[str, Any]],
) -> tuple[Optional[str], List[str]]:
    """
    Extract SMILES from PubChem PC_Compounds props across both schema generations:
      - Current PubChem schema: URN 'SMILES' with name 'Absolute' / 'Connectivity'
      - Legacy PubChem schema:  URN 'SMILES' with name 'Isomeric' / 'Canonical'
      - Fallback:               any non-empty URN label 'SMILES' entry

    Never fabricates a SMILES string if absent or invalid.
    Returns (selected_smiles, validation_notes).
    """
    selected, _can, _iso, notes = _extract_pubchem_smiles_pair(props)
    return selected, notes


def _parse_pubchem_property_table(prop_row: Dict[str, Any], query: str) -> ChemicalIdentity:
    """Parse fallback PubChem PropertyTable.Properties row when provided instead of PC_Compounds."""
    uncertainty_flags: List[str] = []
    evidence_sources = ["PubChem REST API"]

    raw_cid = prop_row.get("CID")
    cid: Optional[int] = int(raw_cid) if raw_cid is not None else None
    mol_formula = prop_row.get("MolecularFormula") or None
    mw_raw = prop_row.get("MolecularWeight")
    mol_weight: Optional[float] = None
    if mw_raw is not None and str(mw_raw).strip():
        try:
            mol_weight = float(mw_raw)
        except (ValueError, TypeError):
            uncertainty_flags.append(f"Non-numeric Molecular Weight in PubChem response: {mw_raw!r}")

    smiles: Optional[str] = None
    canonical_smiles: Optional[str] = None
    isomeric_smiles: Optional[str] = None
    for iso_key in ("AbsoluteSMILES", "IsomericSMILES"):
        cand = prop_row.get(iso_key)
        if isinstance(cand, str) and cand.strip():
            cand = cand.strip()
            if _RDKIT_AVAILABLE and Chem.MolFromSmiles(cand) is None:
                uncertainty_flags.append(f"SMILES '{cand}' failed RDKit validation")
                continue
            isomeric_smiles = cand
            break
    for can_key in ("ConnectivitySMILES", "CanonicalSMILES", "SMILES"):
        cand = prop_row.get(can_key)
        if isinstance(cand, str) and cand.strip():
            cand = cand.strip()
            if _RDKIT_AVAILABLE and Chem.MolFromSmiles(cand) is None:
                uncertainty_flags.append(f"SMILES '{cand}' failed RDKit validation")
                continue
            canonical_smiles = cand
            break
    smiles = isomeric_smiles or canonical_smiles

    inchi = prop_row.get("InChI") or None
    inchikey = prop_row.get("InChIKey") or None
    iupac_name = prop_row.get("IUPACName") or None

    q_clean = query.strip()
    cas_number: Optional[str] = q_clean if _CAS_RE.match(q_clean) else None
    compound_name = q_clean
    if cas_number and iupac_name:
        compound_name = iupac_name
        uncertainty_flags.append(
            "CAS query resolved via PubChem PropertyTable without curated common name; using IUPAC name"
        )

    if _RDKIT_AVAILABLE:
        fgs, rbs = _annotate_functional_groups(smiles or "")
    else:
        fgs, rbs = _text_functional_groups(compound_name, smiles or "")
        uncertainty_flags.append("RDKit not available — functional groups from text inference only")

    missing = [
        field_name
        for field_name, val in [
            ("formula", mol_formula),
            ("smiles", smiles),
            ("inchi", inchi),
            ("inchikey", inchikey),
            ("iupac_name", iupac_name),
        ]
        if not val
    ]
    if missing:
        uncertainty_flags.append(f"Fields not found in PubChem response: {missing}")

    return _apply_phase1_validation(ChemicalIdentity(
        compound_name=compound_name,
        cas_number=cas_number,
        pubchem_cid=cid,
        formula=mol_formula,
        molecular_weight=mol_weight,
        smiles=smiles,
        canonical_smiles=canonical_smiles or smiles,
        isomeric_smiles=isomeric_smiles,
        inchi=inchi,
        inchikey=inchikey,
        iupac_name=iupac_name,
        synonyms=[],
        functional_groups=fgs,
        reactive_bonds=rbs,
        chemically_plausible_transformations=[],
        uncertainty_flags=uncertainty_flags,
        evidence_sources=evidence_sources,
        resolution_method="PUBCHEM_REST",
    ), is_live_single_lookup=True)


def _parse_pubchem_response(data: Dict[str, Any], query: str) -> ChemicalIdentity:
    """Extract ChemicalIdentity from a PubChem compound/name JSON response."""
    if not isinstance(data, dict):
        raise TypeError("PubChem response payload must be a dict")

    compounds = data.get("PC_Compounds") or []
    if not compounds:
        prop_rows = (data.get("PropertyTable") or {}).get("Properties") or []
        if prop_rows and isinstance(prop_rows[0], dict):
            return _parse_pubchem_property_table(prop_rows[0], query)
        raise ValueError("PubChem JSON response contained no compound entries")

    uncertainty_flags: List[str] = []
    evidence_sources = ["PubChem REST API"]

    if len(compounds) > 1:
        cids = [
            ((c.get("id") or {}).get("id") or {}).get("cid")
            for c in compounds[:5]
            if isinstance(c, dict)
        ]
        uncertainty_flags.append(f"Multiple PubChem CIDs matched query '{query}': {cids}")

    # Use the first (most relevant) compound
    compound = compounds[0] if isinstance(compounds[0], dict) else {}
    cid_raw = ((compound.get("id") or {}).get("id") or {}).get("cid")
    cid: Optional[int] = int(cid_raw) if cid_raw is not None else None
    props = compound.get("props") or []

    mol_formula = _extract_property(props, "Molecular Formula")
    mol_weight_str = _extract_property(props, "Molecular Weight")
    mol_weight: Optional[float] = None
    if mol_weight_str is not None:
        try:
            mol_weight = float(mol_weight_str)
        except (ValueError, TypeError):
            uncertainty_flags.append(f"Non-numeric Molecular Weight in PubChem response: {mol_weight_str!r}")

    smiles, canonical_smiles, isomeric_smiles, smi_notes = _extract_pubchem_smiles_pair(props)
    uncertainty_flags.extend(smi_notes)

    inchi = _extract_property(props, "InChI", "Standard") or _extract_property(props, "InChI")
    inchikey = _extract_property(props, "InChIKey", "Standard") or _extract_property(props, "InChIKey")
    iupac_name = (
        _extract_property(props, "IUPAC Name", "Preferred")
        or _extract_property(props, "IUPAC Name", "Systematic")
        or _extract_property(props, "IUPAC Name", "Traditional")
        or _extract_property(props, "IUPAC Name", "CAS-like Style")
        or _extract_property(props, "IUPAC Name")
    )
    traditional_name = _extract_property(props, "IUPAC Name", "Traditional")

    # Extract synonyms / preferred names from props
    synonyms: List[str] = []
    for p in props:
        if not isinstance(p, dict):
            continue
        urn = p.get("urn") or {}
        val = p.get("value") or {}
        if isinstance(urn, dict) and isinstance(val, dict):
            if urn.get("label") in ("Preferred", "Synonym", "Title"):
                sval = val.get("sval")
                if isinstance(sval, str) and sval.strip():
                    synonyms.append(sval.strip())
    synonyms = list(dict.fromkeys(synonyms))

    q_clean = query.strip()
    cas_number: Optional[str] = q_clean if _CAS_RE.match(q_clean) else None
    compound_name = q_clean
    if cas_number:
        # Never treat a bare CAS number as a preferred chemical name when a real name is available
        non_cas_synonyms = [s for s in synonyms if not _CAS_RE.match(s)]
        resolved_label = non_cas_synonyms[0] if non_cas_synonyms else (traditional_name or iupac_name)
        if resolved_label:
            compound_name = resolved_label
        else:
            uncertainty_flags.append(
                f"CAS query '{q_clean}' resolved in PubChem without a common or IUPAC name"
            )

    # Annotate functional groups
    if _RDKIT_AVAILABLE:
        fgs, rbs = _annotate_functional_groups(smiles or "")
    else:
        fgs, rbs = _text_functional_groups(compound_name, smiles or "")
        uncertainty_flags.append("RDKit not available — functional groups from text inference only")

    missing = [
        field_name
        for field_name, val in [
            ("formula", mol_formula),
            ("smiles", smiles),
            ("inchi", inchi),
            ("inchikey", inchikey),
            ("iupac_name", iupac_name),
        ]
        if not val
    ]
    if missing:
        uncertainty_flags.append(f"Fields not found in PubChem response: {missing}")

    return _apply_phase1_validation(ChemicalIdentity(
        compound_name=compound_name,
        cas_number=cas_number,
        pubchem_cid=cid,
        formula=mol_formula,
        molecular_weight=mol_weight,
        smiles=smiles,
        canonical_smiles=canonical_smiles or smiles,
        isomeric_smiles=isomeric_smiles,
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
    ), is_live_single_lookup=True)


# ---------------------------------------------------------------------------
# Catalog lookup & field-level metadata merge
# ---------------------------------------------------------------------------

def _resolve_from_catalog(
    query: str,
    cid: Optional[int] = None,
    allow_partial: bool = True,
) -> Optional[ChemicalIdentity]:
    """
    Attempt resolution from local pesticide_catalog.py.

    Match priority:
      1. Exact catalog key (case-insensitive)
      2. Exact CAS registry number
      3. Exact canonical name or exact synonym (case-insensitive)
      4. Exact curated PubChem CID match (when `cid` is supplied)
      5. Partial substring match on key/name/synonyms (only when `allow_partial=True`
         and query is at least 4 characters and not CAS-formatted)
    """
    try:
        from ..pesticide_catalog import (  # type: ignore
            CATALOG,
            is_catalog_identity_verified,
            normalize_catalog_key,
        )
    except ImportError:
        return None

    q_strip = query.strip()
    key = q_strip.lower()
    norm_key = normalize_catalog_key(q_strip)
    if not key:
        return None

    def _pick_best(cands: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not cands:
            return None
        verified = [c for c in cands if is_catalog_identity_verified(c)]
        return verified[0] if verified else cands[0]

    entry = CATALOG.get(key)
    if entry is not None and not is_catalog_identity_verified(entry):
        norm_matches = [
            v for k, v in CATALOG.items()
            if normalize_catalog_key(k) == norm_key or normalize_catalog_key(str(v.get("name") or "")) == norm_key
        ]
        better = _pick_best(norm_matches)
        if better is not None:
            entry = better

    if entry is None:
        cas_matches = [
            v for v in CATALOG.values()
            if (v.get("cas") or "").strip() and (v.get("cas") or "").strip() == q_strip
        ]
        entry = _pick_best(cas_matches)

    if entry is None:
        exact_matches = []
        for k, v in CATALOG.items():
            names = [k, v.get("name", "")] + list(v.get("synonyms") or [])
            if any(
                isinstance(n, str) and (n.strip().lower() == key or normalize_catalog_key(n) == norm_key)
                for n in names if n
            ):
                exact_matches.append(v)
        entry = _pick_best(exact_matches)

    if entry is None and cid is not None:
        cid_matches = [v for v in CATALOG.values() if v.get("cid") == cid and int(v.get("cid") or 0) > 0]
        entry = _pick_best(cid_matches)

    if entry is None and allow_partial and len(key) >= 4 and not _CAS_RE.match(q_strip):
        partial_matches = []
        for k, v in CATALOG.items():
            names = [k] + list(v.get("synonyms") or []) + [v.get("name", "")]
            if any(isinstance(n, str) and key in n.lower() for n in names if n):
                partial_matches.append(v)
        entry = _pick_best(partial_matches)

    if entry is None:
        return None

    smiles = (entry.get("canonical_smiles") or entry.get("smiles") or "").strip() or None
    formula = (entry.get("formula") or "").strip() or None
    cas_num = (entry.get("cas") or "").strip() or None
    try:
        cid_int = int(entry.get("cid") or 0)
    except (ValueError, TypeError):
        cid_int = 0
    pubchem_cid = cid_int if cid_int > 0 else None

    vs = str(entry.get("verification_status") or "UNVERIFIED_CATALOG_STUB").strip().upper()
    is_verified = is_catalog_identity_verified(entry) and bool(smiles and formula)

    if smiles:
        if _RDKIT_AVAILABLE:
            fgs, rbs = _annotate_functional_groups(smiles)
        else:
            fgs, rbs = _text_functional_groups(entry.get("name", q_strip), smiles)
    elif formula:
        fgs, rbs = _text_functional_groups(entry.get("name", q_strip), "")
    else:
        fgs, rbs = [], []

    try:
        mw = float(entry.get("molecular_weight", 0)) or None
    except (ValueError, TypeError):
        mw = None

    uncertainty_flags: List[str] = []
    if not _RDKIT_AVAILABLE:
        uncertainty_flags.append("RDKit not available — functional groups from text inference only")
    if not is_verified:
        uncertainty_flags.append(
            f"Catalog record verification_status='{vs}' lacks verified canonical SMILES/formula; "
            "cannot establish chemical identity from catalog stub alone."
        )

    matched_key = key
    for ck, cv in CATALOG.items():
        if cv is entry:
            matched_key = ck
            break

    return _apply_phase1_validation(ChemicalIdentity(
        compound_name=entry.get("name", q_strip),
        cas_number=cas_num,
        pubchem_cid=pubchem_cid,
        formula=formula,
        molecular_weight=mw,
        smiles=smiles,
        canonical_smiles=smiles,
        isomeric_smiles=(entry.get("isomeric_smiles") or "").strip() or None,
        inchi=entry.get("inchi"),
        inchikey=entry.get("inchikey"),
        iupac_name=entry.get("iupac_name"),
        synonyms=list(entry.get("synonyms") or []),
        functional_groups=fgs,
        reactive_bonds=rbs,
        chemically_plausible_transformations=[],
        uncertainty_flags=uncertainty_flags,
        evidence_sources=[
            "Local pesticide_catalog.py"
            if is_verified
            else f"Local pesticide_catalog.py ({vs}; unverified structure)"
        ],
        resolution_method="CATALOG_FALLBACK" if is_verified else vs,
    ), record_key=matched_key, catalog_index=_get_catalog_uniqueness_index())


def _is_multicomponent_or_complex(ident: ChemicalIdentity) -> bool:
    """Return True if identity describes a multicomponent mixture, salt, or coordination complex."""
    if ident.smiles and "." in ident.smiles:
        return True
    if ident.formula and _METAL_SYMBOL_RE.search(ident.formula):
        return True
    return False


def _merge_live_and_curated(
    live: ChemicalIdentity,
    curated: ChemicalIdentity,
    query: str,
) -> ChemicalIdentity:
    """
    Merge a live PubChem identity with an exact curated catalog record using
    documented field-level precedence so incomplete or name-ambiguous live API
    responses never silently erase curated metadata, while valid live values are
    preserved rather than blindly overwritten.

    Field-level precedence:
      - `pubchem_cid`: Curated CID wins when `curated` represents a verified
        multicomponent / coordination dimer (e.g., Mancozeb CID 135408438) and
        PubChem's `/name/` lookup returned an alternative monomer/variant CID.
        Otherwise valid live CID wins (and any CID mismatch is flagged).
      - `compound_name`: Curated canonical name wins when querying by key, CAS
        number, InChIKey, name, or curated synonym so CAS queries do not echo
        the CAS string back as `compound_name`.
      - `cas_number`: Live CAS if present, else curated CAS (PubChem compound
        JSON omits CAS numbers, so curated CAS is preserved).
      - `formula`: Curated formula wins when curated complex CID overrides a
        formula-mismatched live hit; otherwise live formula with curated backfill.
      - `smiles`: Valid live SMILES wins; curated SMILES backfills ONLY when
        live SMILES is absent/invalid (or when curated complex CID overrode a
        formula-mismatched monomer hit). Never fabricates SMILES.
      - `molecular_weight`: Live MW when curated is missing; curated 2-decimal
        calibrated MW only when formula agrees and delta <= 0.5 Da (correcting
        rounded 1-decimal or isotopic-table drift such as 541.1 -> 541.01),
        or when curated complex CID overrode a mismatched live hit. Genuine
        larger divergences preserve live MW and append an uncertainty flag.
      - `inchi`, `inchikey`, `iupac_name`: Live value wins unless curated complex
        CID overrode a formula-mismatched live monomer hit.
      - `synonyms`: Deduplicated union preserving live and curated synonyms.
    """
    flags = [f for f in live.uncertainty_flags if not f.startswith("Fields not found in PubChem response:")]
    sources = list(dict.fromkeys(list(live.evidence_sources) + list(curated.evidence_sources)))

    # 1. CID and formula correspondence
    curated_complex_override = (
        curated.pubchem_cid is not None
        and live.pubchem_cid is not None
        and live.pubchem_cid != curated.pubchem_cid
        and _is_multicomponent_or_complex(curated)
    )
    if curated_complex_override:
        pubchem_cid = curated.pubchem_cid
        flags.append(
            f"Preserved curated multicomponent/coordination CID {curated.pubchem_cid} "
            f"over PubChem name-lookup CID {live.pubchem_cid}"
        )
    else:
        pubchem_cid = live.pubchem_cid if live.pubchem_cid is not None else curated.pubchem_cid
        if (
            live.pubchem_cid is not None
            and curated.pubchem_cid is not None
            and live.pubchem_cid != curated.pubchem_cid
        ):
            flags.append(
                f"PubChem CID ({live.pubchem_cid}) differs from curated catalog CID ({curated.pubchem_cid})"
            )

    formulas_differ = bool(
        live.formula and curated.formula and live.formula.strip() != curated.formula.strip()
    )
    if curated_complex_override and formulas_differ:
        formula = curated.formula
        flags.append(
            f"Preserved curated complex formula '{curated.formula}' over mismatched live formula '{live.formula}'"
        )
    else:
        formula = live.formula or curated.formula
        if formulas_differ:
            flags.append(
                f"Formula discrepancy between PubChem ('{live.formula}') and catalog ('{curated.formula}')"
            )

    # 2. Compound name and CAS number
    q_clean = query.strip()
    cas_number = live.cas_number or curated.cas_number or (q_clean if _CAS_RE.match(q_clean) else None)
    compound_name = curated.compound_name or live.compound_name

    # 3. SMILES (valid live takes precedence unless overriding a mismatched monomer)
    if curated_complex_override and formulas_differ and curated.smiles:
        smiles = curated.smiles
        canonical_smiles = curated.canonical_smiles or curated.smiles
        isomeric_smiles = curated.isomeric_smiles
        flags.append("Used curated SMILES corresponding to multicomponent complex CID")
    elif live.smiles:
        smiles = live.smiles
        canonical_smiles = live.canonical_smiles or live.smiles
        isomeric_smiles = live.isomeric_smiles
    elif curated.smiles:
        smiles = curated.smiles
        canonical_smiles = curated.canonical_smiles or curated.smiles
        isomeric_smiles = curated.isomeric_smiles
        flags.append("PubChem SMILES missing; supplemented from local curated catalog")
    else:
        smiles = None
        canonical_smiles = None
        isomeric_smiles = None

    # 4. Molecular weight
    if live.molecular_weight is None:
        molecular_weight = curated.molecular_weight
    elif curated.molecular_weight is None:
        molecular_weight = live.molecular_weight
    elif curated_complex_override and formulas_differ:
        molecular_weight = curated.molecular_weight
    else:
        delta = abs(live.molecular_weight - curated.molecular_weight)
        same_formula = not formulas_differ
        if same_formula and delta <= 0.5:
            molecular_weight = curated.molecular_weight
        else:
            molecular_weight = live.molecular_weight
            flags.append(
                f"Molecular weight discrepancy: PubChem={live.molecular_weight} vs catalog={curated.molecular_weight}"
            )

    # 5. Structural descriptors & IUPAC
    if curated_complex_override and formulas_differ:
        inchi = curated.inchi
        inchikey = curated.inchikey
        iupac_name = live.iupac_name or curated.iupac_name
    else:
        inchi = live.inchi or curated.inchi
        inchikey = live.inchikey or curated.inchikey
        iupac_name = live.iupac_name or curated.iupac_name

    # Re-report any remaining missing core fields after merge
    remaining_missing = [
        field_name
        for field_name, val in [
            ("formula", formula),
            ("smiles", smiles),
            ("inchi", inchi),
            ("inchikey", inchikey),
            ("iupac_name", iupac_name),
        ]
        if not val
    ]
    if remaining_missing:
        flags.append(f"Fields not found after PubChem+catalog merge: {remaining_missing}")

    # 6. Synonyms & final functional group annotation from merged record
    synonyms = list(dict.fromkeys(list(live.synonyms or []) + list(curated.synonyms or [])))
    if _RDKIT_AVAILABLE:
        fgs, rbs = _annotate_functional_groups(smiles or "")
    else:
        fgs, rbs = _text_functional_groups(compound_name, smiles or "")

    return _apply_phase1_validation(ChemicalIdentity(
        compound_name=compound_name,
        cas_number=cas_number,
        pubchem_cid=pubchem_cid,
        formula=formula,
        molecular_weight=molecular_weight,
        smiles=smiles,
        canonical_smiles=canonical_smiles,
        isomeric_smiles=isomeric_smiles,
        inchi=inchi,
        inchikey=inchikey,
        iupac_name=iupac_name,
        synonyms=synonyms[:25],
        functional_groups=fgs,
        reactive_bonds=rbs,
        chemically_plausible_transformations=[],
        uncertainty_flags=list(dict.fromkeys(flags)),
        evidence_sources=sources,
        resolution_method="PUBCHEM_REST",
    ), catalog_index=_get_catalog_uniqueness_index(), external_match_confirmed=True)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def resolve_identity(query: str) -> ChemicalIdentity:
    """
    Resolve a compound name, CAS number, or SMILES to a full ChemicalIdentity.

    Resolution order:
    1. PubChem REST API, merged with an exact local catalog record (if present)
       using explicit field-level precedence
    2. Local pesticide_catalog.py fallback (exact + partial matching)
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
    if pubchem_data and (
        pubchem_data.get("PC_Compounds")
        or ((pubchem_data.get("PropertyTable") or {}).get("Properties"))
    ):
        try:
            live_identity = _parse_pubchem_response(pubchem_data, query)
            curated_exact = _resolve_from_catalog(
                query,
                cid=live_identity.pubchem_cid,
                allow_partial=False,
            )
            if curated_exact is not None:
                return _merge_live_and_curated(live_identity, curated_exact, query)
            return live_identity
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning("PubChem parse error for %r: %s", query, exc)

    # 2. Local catalog
    catalog_hit = _resolve_from_catalog(query, allow_partial=True)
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
            return _apply_phase1_validation(ChemicalIdentity(
                compound_name="NOT DETERMINED",
                smiles=query,
                canonical_smiles=query,
                functional_groups=fgs,
                reactive_bonds=rbs,
                uncertainty_flags=uncertainty,
                evidence_sources=["RDKit SMILES parse only"],
                resolution_method="SMILES_ONLY",
            ))

    return _apply_phase1_validation(ChemicalIdentity(
        compound_name=query,
        uncertainty_flags=uncertainty,
        resolution_method="FAILED",
    ))


_CATALOG_INDEX_CACHE: Optional[Dict[str, Dict[Any, List[str]]]] = None


def _get_catalog_uniqueness_index() -> Optional[Dict[str, Dict[Any, List[str]]]]:
    """Build and cache the catalog CID/CAS uniqueness index cleanly."""
    global _CATALOG_INDEX_CACHE
    if _CATALOG_INDEX_CACHE is None:
        try:
            from ..pesticide_catalog import CATALOG  # type: ignore
            from .chemical_identity_validator import build_catalog_uniqueness_index
            _CATALOG_INDEX_CACHE = build_catalog_uniqueness_index(CATALOG)
        except Exception:
            return None
    return _CATALOG_INDEX_CACHE


def _apply_phase1_validation(
    ident: ChemicalIdentity,
    *,
    record_key: Optional[str] = None,
    catalog_index: Optional[Dict[str, Dict[Any, List[str]]]] = None,
    is_live_single_lookup: bool = False,
    external_match_confirmed: bool = False,
) -> ChemicalIdentity:
    """Attach Phase 1 4-axis validation statuses and quarantine flags to ChemicalIdentity."""
    from .chemical_identity_validator import (
        ChemicalIdentityStatus,
        ChemicalIdentityValidator,
        ExternalSourceVerificationStatus,
        StructureValidationStatus,
    )

    rec_payload = {
        "name": ident.compound_name,
        "cas": ident.cas_number,
        "cid": ident.pubchem_cid,
        "formula": ident.formula,
        "molecular_weight": ident.molecular_weight,
        "canonical_smiles": ident.canonical_smiles or ident.smiles,
        "isomeric_smiles": ident.isomeric_smiles,
        "inchi": ident.inchi,
        "inchikey": ident.inchikey,
        "iupac_name": ident.iupac_name,
        "synonyms": ident.synonyms,
        "verification_status": ident.resolution_method,
    }
    report = ChemicalIdentityValidator.validate_record(
        rec_payload,
        record_key=record_key or (ident.compound_name or "").strip().lower(),
        catalog_index=catalog_index,
        allow_external=False,
    )

    ext_status = report.external_source_verification_status
    id_status = report.chemical_identity_status

    if is_live_single_lookup:
        ext_status = (
            ExternalSourceVerificationStatus.SOURCE_CONFLICT
            if report.conflicts
            else ExternalSourceVerificationStatus.PUBCHEM_PARTIAL_MATCH
        )
    elif external_match_confirmed:
        has_pubchem_discrepancy = any(
            "discrepancy" in f.lower() or "differs" in f.lower()
            for f in ident.uncertainty_flags
        )
        if report.conflicts or has_pubchem_discrepancy:
            ext_status = ExternalSourceVerificationStatus.SOURCE_CONFLICT
        else:
            ext_status = ExternalSourceVerificationStatus.PUBCHEM_VERIFIED
            if (
                id_status == ChemicalIdentityStatus.PARTIALLY_VERIFIED
                and report.structure_validation_status
                in (
                    StructureValidationStatus.RDKIT_VERIFIED,
                    StructureValidationStatus.PARTIAL_HEAVY_ATOM_MATCH_ONLY,
                )
                and report.cas_validation.get("is_valid")
            ):
                id_status = ChemicalIdentityStatus.VERIFIED

    ident.chemical_identity_status = id_status.value
    ident.structure_validation_status = report.structure_validation_status.value
    ident.external_source_verification_status = ext_status.value
    ident.conflict_resolution_status = report.conflict_resolution_status.value
    ident.quarantined = report.quarantined
    ident.rdkit_available = report.rdkit_available
    ident.structure_validation_backend = report.structure_validation_backend
    ident.validation_conflicts = list(report.conflicts)
    ident.validation_limitations = list(report.limitations)

    for c_msg in report.conflicts:
        tagged = f"[QUARANTINED CONFLICT] {c_msg}"
        if c_msg not in ident.uncertainty_flags and tagged not in ident.uncertainty_flags:
            ident.uncertainty_flags.append(tagged)

    report_dict = report.to_dict()
    report_dict["chemical_identity_status"] = ident.chemical_identity_status
    report_dict["external_source_verification_status"] = ident.external_source_verification_status
    ident.validation_report = report_dict
    return ident


def validate_identity_record(
    query_or_record: Any,
    *,
    allow_external: bool = True,
    client: Any = None,
):
    """
    Validate a compound name/catalog key or record dictionary using the
    reusable Phase 1 Universal Chemical Identity Validator.
    """
    from ..pesticide_catalog import CATALOG, get_catalog_entry  # type: ignore
    from .chemical_identity_validator import ChemicalIdentityValidator

    idx = _get_catalog_uniqueness_index()
    if isinstance(query_or_record, dict):
        return ChemicalIdentityValidator.validate_record(
            query_or_record,
            record_key=query_or_record.get("key") or str(query_or_record.get("name") or "").lower(),
            catalog_index=idx,
            client=client,
            allow_external=allow_external,
        )
    q = str(query_or_record or "").strip()
    entry = get_catalog_entry(q)
    if entry is not None:
        matched_key = next((k for k, v in CATALOG.items() if v is entry), q.lower())
        return ChemicalIdentityValidator.validate_record(
            entry,
            record_key=matched_key,
            catalog_index=idx,
            client=client,
            allow_external=allow_external,
        )
    ident = resolve_identity(q)
    return ChemicalIdentityValidator.validate_record(
        {
            "name": ident.compound_name,
            "cas": ident.cas_number,
            "cid": ident.pubchem_cid,
            "formula": ident.formula,
            "molecular_weight": ident.molecular_weight,
            "canonical_smiles": ident.canonical_smiles or ident.smiles,
            "isomeric_smiles": ident.isomeric_smiles,
            "inchi": ident.inchi,
            "inchikey": ident.inchikey,
            "iupac_name": ident.iupac_name,
            "synonyms": ident.synonyms,
        },
        record_key=q.lower(),
        catalog_index=idx,
        client=client,
        allow_external=allow_external,
    )


# Alias for backward compatibility
resolve_chemical_identity = resolve_identity

