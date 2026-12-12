"""
Focused unit tests for app/universal/chemical_identity_resolver.py (Phase 1).

Covers:
  1. PubChem PC_Compounds parsing with modern 'Connectivity' and 'Absolute'
     SMILES URNs (plus legacy 'Canonical'/'Isomeric' and PropertyTable shapes).
  2. Curated catalog fallback when live PubChem is unavailable.
  3. Field-level metadata precedence during live PubChem + catalog merge:
     - preserving curated CAS numbers and Mancozeb multicomponent dimer CID 135408438
     - backfilling missing live fields without fabricating data
     - preserving valid live SMILES / InChI / IUPAC / divergent live MW without
       blindly overwriting live data
  4. CAS-number queries (both catalog-backed and unlisted PubChem-only).
  5. Safe handling of missing SMILES, empty/null props, and malformed fields.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from app.universal import chemical_identity_resolver as cir


def _make_pc_compounds_payload(
    *,
    cid: int,
    formula: Optional[str] = None,
    mw: Optional[str] = None,
    smiles_props: Optional[List[Dict[str, Any]]] = None,
    inchi: Optional[str] = None,
    inchikey: Optional[str] = None,
    iupac_preferred: Optional[str] = None,
    iupac_traditional: Optional[str] = None,
    preferred_name: Optional[str] = None,
    extra_props: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Construct a realistic PubChem /compound/name/.../JSON fixture."""
    props: List[Dict[str, Any]] = []
    if extra_props:
        props.extend(extra_props)
    if formula is not None:
        props.append(
            {"urn": {"label": "Molecular Formula"}, "value": {"sval": formula}}
        )
    if mw is not None:
        props.append(
            {"urn": {"label": "Molecular Weight"}, "value": {"sval": mw}}
        )
    if smiles_props:
        props.extend(smiles_props)
    if inchi is not None:
        props.append(
            {"urn": {"label": "InChI", "name": "Standard"}, "value": {"sval": inchi}}
        )
    if inchikey is not None:
        props.append(
            {"urn": {"label": "InChIKey", "name": "Standard"}, "value": {"sval": inchikey}}
        )
    if iupac_preferred is not None:
        props.append(
            {"urn": {"label": "IUPAC Name", "name": "Preferred"}, "value": {"sval": iupac_preferred}}
        )
    if iupac_traditional is not None:
        props.append(
            {"urn": {"label": "IUPAC Name", "name": "Traditional"}, "value": {"sval": iupac_traditional}}
        )
    if preferred_name is not None:
        props.append(
            {"urn": {"label": "Preferred"}, "value": {"sval": preferred_name}}
        )
    return {
        "PC_Compounds": [
            {
                "id": {"id": {"cid": cid}},
                "props": props,
            }
        ]
    }


FIXTURES: Dict[str, Dict[str, Any]] = {
    "2,4-d": _make_pc_compounds_payload(
        cid=1486,
        formula="C8H6Cl2O3",
        mw="221.03",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Absolute"}, "value": {"sval": "C1=CC(=C(C=C1Cl)Cl)OCC(=O)O"}},
            {"urn": {"label": "SMILES", "name": "Connectivity"}, "value": {"sval": "C1=CC(=C(C=C1Cl)Cl)OCC(=O)O"}},
        ],
        inchi="InChI=1S/C8H6Cl2O3/c9-5-1-2-7(6(10)3-5)13-4-8(11)12/h1-3H,4H2,(H,11,12)",
        inchikey="OVSKGHCKGKWZIX-UHFFFAOYSA-N",
        iupac_preferred="2-(2,4-dichlorophenoxy)acetic acid",
    ),
    "atrazine": _make_pc_compounds_payload(
        cid=2256,
        formula="C8H14ClN5",
        mw="215.68",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Absolute"}, "value": {"sval": "CCNC1=NC(=NC(=N1)Cl)NC(C)C"}},
            {"urn": {"label": "SMILES", "name": "Connectivity"}, "value": {"sval": "CCNC1=NC(=NC(=N1)Cl)NC(C)C"}},
        ],
        inchi="InChI=1S/C8H14ClN5/c1-4-10-7-12-6(9)13-8(14-7)11-5(2)3/h5H,4H2,1-3H3,(H2,10,11,12,13,14)",
        inchikey="MXWJVTOOROXGIU-UHFFFAOYSA-N",
        iupac_preferred="6-chloro-4-N-ethyl-2-N-propan-2-yl-1,3,5-triazine-2,4-diamine",
    ),
    "acetochlor": _make_pc_compounds_payload(
        cid=1988,
        formula="C14H20ClNO2",
        mw="269.77",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Absolute"}, "value": {"sval": "CCC1=CC=CC(=C1N(COCC)C(=O)CCl)C"}},
            {"urn": {"label": "SMILES", "name": "Connectivity"}, "value": {"sval": "CCC1=CC=CC(=C1N(COCC)C(=O)CCl)C"}},
        ],
        inchi="InChI=1S/C14H20ClNO2/c1-4-12-7-6-5-11(3)14(12)16(10-18-5-2)13(17)9-15/h5-7H,4,9-10H2,1-3H3",
        inchikey="MEJYXFHCRXAUIL-UHFFFAOYSA-N",
        iupac_preferred="2-chloro-N-(ethoxymethyl)-N-(2-ethyl-6-methylphenyl)acetamide",
    ),
    "mancozeb": _make_pc_compounds_payload(
        cid=3034368,
        formula="C8H12MnN4S8Zn",
        mw="541.1",
        smiles_props=[
            {
                "urn": {"label": "SMILES", "name": "Absolute"},
                "value": {"sval": "C(CNC(=S)[S-])NC(=S)[S-].C(CNC(=S)[S-])NC(=S)[S-].[Mn+2].[Zn+2]"},
            },
            {
                "urn": {"label": "SMILES", "name": "Connectivity"},
                "value": {"sval": "C(CNC(=S)[S-])NC(=S)[S-].C(CNC(=S)[S-])NC(=S)[S-].[Mn+2].[Zn+2]"},
            },
        ],
        inchi="InChI=1S/2C4H8N2S4.Mn.Zn/c2*7-3(8)5-1-2-6-4(9)10;;/h2*1-2H2,(H,5,7,8)(H,6,9,10);;/q;;2*+2/p-4",
        inchikey="OUGVVKQCOJLYKR-UHFFFAOYSA-J",
        iupac_preferred="manganese(2+);zinc(2+);N-[2-(sulfidocarbothioylamino)ethyl]carbamodithioate",
    ),
}


# ---------------------------------------------------------------------------
# 1. PubChem SMILES extraction tests
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "query,expected_cid,expected_formula,expected_smiles",
    [
        ("2,4-D", 1486, "C8H6Cl2O3", "C1=CC(=C(C=C1Cl)Cl)OCC(=O)O"),
        ("Atrazine", 2256, "C8H14ClN5", "CCNC1=NC(=NC(=N1)Cl)NC(C)C"),
        ("Acetochlor", 1988, "C14H20ClNO2", "CCC1=CC=CC(=C1N(COCC)C(=O)CCl)C"),
        (
            "Mancozeb",
            135408438,  # Curated coordination dimer CID preserved over live 3034368
            "C8H12MnN4S8Zn",
            "C(CNC(=S)[S-])NC(=S)[S-].C(CNC(=S)[S-])NC(=S)[S-].[Mn+2].[Zn+2]",
        ),
    ],
)
def test_pubchem_modern_urn_smiles_and_merge(
    monkeypatch: pytest.MonkeyPatch,
    query: str,
    expected_cid: int,
    expected_formula: str,
    expected_smiles: str,
) -> None:
    def fake_fetch(q: str) -> Optional[Dict[str, Any]]:
        return FIXTURES.get(q.strip().lower())

    monkeypatch.setattr(cir, "_pubchem_fetch", fake_fetch)
    ident = cir.resolve_identity(query)

    assert ident.resolution_method == "PUBCHEM_REST"
    assert ident.pubchem_cid == expected_cid
    assert ident.formula == expected_formula
    assert ident.smiles == expected_smiles
    assert ident.cas_number is not None
    assert ident.inchi is not None
    assert ident.inchikey is not None


@pytest.mark.parametrize(
    "smiles_urn_name",
    ["Connectivity", "Absolute", "Canonical", "Isomeric", ""],
)
def test_pubchem_smiles_urn_variants_supported(smiles_urn_name: str) -> None:
    urn: Dict[str, Any] = {"label": "SMILES"}
    if smiles_urn_name:
        urn["name"] = smiles_urn_name

    payload = _make_pc_compounds_payload(
        cid=2256,
        formula="C8H14ClN5",
        mw="215.68",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Invalid"}, "value": None},  # type: ignore[dict-item]
            {"urn": urn, "value": {"sval": "CCNC1=NC(=NC(=N1)Cl)NC(C)C"}},
        ],
    )
    ident = cir._parse_pubchem_response(payload, "Atrazine")
    assert ident.smiles == "CCNC1=NC(=NC(=N1)Cl)NC(C)C"


def test_pubchem_property_table_shape_supported() -> None:
    payload = {
        "PropertyTable": {
            "Properties": [
                {
                    "CID": 1988,
                    "MolecularFormula": "C14H20ClNO2",
                    "MolecularWeight": "269.77",
                    "ConnectivitySMILES": "CCC1=CC=CC(=C1N(COCC)C(=O)CCl)C",
                    "IUPACName": "2-chloro-N-(ethoxymethyl)-N-(2-ethyl-6-methylphenyl)acetamide",
                }
            ]
        }
    }
    ident = cir._parse_pubchem_response(payload, "Acetochlor")
    assert ident.pubchem_cid == 1988
    assert ident.smiles == "CCC1=CC=CC(=C1N(COCC)C(=O)CCl)C"
    assert ident.formula == "C14H20ClNO2"


# ---------------------------------------------------------------------------
# 2. Curated catalog fallback tests
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "query,expected_name,expected_cas,expected_cid",
    [
        ("Atrazine", "Atrazine", "1912-24-9", 2256),
        ("Acetochlor", "Acetochlor", "34256-82-3", 1988),
        ("Mancozeb", "Mancozeb", "8018-01-7", 135408438),
        ("2,4-D", "2,4-D", "94-75-7", 1486),
    ],
)
def test_catalog_fallback_when_pubchem_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    query: str,
    expected_name: str,
    expected_cas: str,
    expected_cid: int,
) -> None:
    monkeypatch.setattr(cir, "_pubchem_fetch", lambda _: None)
    ident = cir.resolve_identity(query)

    assert ident.resolution_method == "CATALOG_FALLBACK"
    assert ident.compound_name == expected_name
    assert ident.cas_number == expected_cas
    assert ident.pubchem_cid == expected_cid
    assert ident.smiles is not None and len(ident.smiles) > 0
    assert ident.molecular_weight is not None and ident.molecular_weight > 0


# ---------------------------------------------------------------------------
# 3. CAS-number lookup tests
# ---------------------------------------------------------------------------

def test_cas_query_does_not_return_cas_as_compound_name_live_merge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_fetch(q: str) -> Optional[Dict[str, Any]]:
        if q.strip() == "94-75-7":
            return FIXTURES["2,4-d"]
        return None

    monkeypatch.setattr(cir, "_pubchem_fetch", fake_fetch)
    ident = cir.resolve_identity("94-75-7")

    assert ident.compound_name == "2,4-D"
    assert ident.cas_number == "94-75-7"
    assert ident.pubchem_cid == 1486
    assert ident.smiles == "C1=CC(=C(C=C1Cl)Cl)OCC(=O)O"


def test_cas_query_unlisted_compound_uses_pubchem_name_not_cas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = _make_pc_compounds_payload(
        cid=9999999,
        formula="C10H12ClN3O",
        mw="225.68",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Connectivity"}, "value": {"sval": "CC1=CC(Cl)=NC(=N1)OCC(=O)N"}}
        ],
        iupac_preferred="2-(4-chloro-6-methylpyrimidin-2-yl)oxyacetamide",
        preferred_name="UnlistedTestHerbicide",
    )
    monkeypatch.setattr(cir, "_pubchem_fetch", lambda q: payload if q == "987654-32-1" else None)
    ident = cir.resolve_identity("987654-32-1")

    assert ident.cas_number == "987654-32-1"
    assert ident.compound_name == "UnlistedTestHerbicide"
    assert ident.compound_name != "987654-32-1"


def test_cas_query_offline_catalog_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cir, "_pubchem_fetch", lambda _: None)
    ident = cir.resolve_identity("94-75-7")

    assert ident.resolution_method == "CATALOG_FALLBACK"
    assert ident.compound_name == "2,4-D"
    assert ident.cas_number == "94-75-7"


# ---------------------------------------------------------------------------
# 4. Metadata precedence & incomplete/missing SMILES tests
# ---------------------------------------------------------------------------

def test_incomplete_live_pubchem_backfills_curated_smiles_and_cas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Live PubChem returns CID + formula + IUPAC only (SMILES missing)
    partial_atrazine = _make_pc_compounds_payload(
        cid=2256,
        formula="C8H14ClN5",
        mw="215.68",
        smiles_props=[],
        iupac_preferred="6-chloro-4-N-ethyl-2-N-propan-2-yl-1,3,5-triazine-2,4-diamine",
    )
    monkeypatch.setattr(cir, "_pubchem_fetch", lambda _: partial_atrazine)
    ident = cir.resolve_identity("Atrazine")

    assert ident.pubchem_cid == 2256
    assert ident.cas_number == "1912-24-9"
    assert ident.smiles == "CCNC1=NC(=NC(=N1)Cl)NC(C)C"
    assert ident.iupac_name == "6-chloro-4-N-ethyl-2-N-propan-2-yl-1,3,5-triazine-2,4-diamine"
    assert any("supplemented from local curated catalog" in f for f in ident.uncertainty_flags)


def test_valid_live_values_not_blindly_overwritten_by_catalog(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Valid alternative live SMILES (equivalent molecule in explicit Kekule/reordered notation)
    # plus a > 0.5 Da different live MW must NOT be blindly overwritten.
    alt_live_atrazine = _make_pc_compounds_payload(
        cid=2256,
        formula="C8H14ClN5",
        mw="217.50",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Absolute"}, "value": {"sval": "CC(C)NC1=NC(Cl)=NC(NCC)=N1"}},
        ],
        iupac_preferred="live-custom-iupac-label",
    )
    monkeypatch.setattr(cir, "_pubchem_fetch", lambda _: alt_live_atrazine)
    ident = cir.resolve_identity("Atrazine")

    assert ident.smiles == "CC(C)NC1=NC(Cl)=NC(NCC)=N1"
    assert ident.iupac_name == "live-custom-iupac-label"
    assert ident.molecular_weight == pytest.approx(217.50)
    assert any("Molecular weight discrepancy" in f for f in ident.uncertainty_flags)
    # Curated CAS is still preserved because PubChem lacks CAS
    assert ident.cas_number == "1912-24-9"


def test_mancozeb_complex_cid_overrides_monomer_live_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Simulate PubChem returning single-salt monomer fragment instead of full coordination dimer
    monomer_payload = _make_pc_compounds_payload(
        cid=3034368,
        formula="C4H6MnN2S4",
        mw="265.3",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Connectivity"}, "value": {"sval": "C(CNC(=S)[S-])NC(=S)[S-].[Mn+2]"}},
        ],
    )
    monkeypatch.setattr(cir, "_pubchem_fetch", lambda _: monomer_payload)
    ident = cir.resolve_identity("Mancozeb")

    assert ident.pubchem_cid == 135408438
    assert ident.formula == "C8H12MnN4S8Zn"
    assert ident.molecular_weight == pytest.approx(541.01)
    assert ident.cas_number == "8018-01-7"
    assert ident.smiles == "[Mn+2].[Zn+2].[S-]C(=S)NCCNC(=S)[S-].[S-]C(=S)NCCNC(=S)[S-]"
    assert any("135408438" in f for f in ident.uncertainty_flags)


def test_missing_smiles_unlisted_compound_does_not_fabricate_smiles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    no_smiles_payload = _make_pc_compounds_payload(
        cid=888888,
        formula="C10H15NO",
        mw="165.23",
        smiles_props=[
            {"urn": {"label": "SMILES", "name": "Connectivity"}, "value": {"sval": "   "}},
        ],
    )
    monkeypatch.setattr(cir, "_pubchem_fetch", lambda _: no_smiles_payload)
    ident = cir.resolve_identity("MysteryCompoundXYZ")

    assert ident.pubchem_cid == 888888
    assert ident.formula == "C10H15NO"
    assert ident.smiles is None
    assert any("smiles" in f for f in ident.uncertainty_flags)


def test_non_numeric_mw_and_empty_compounds_handled_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_mw_payload = _make_pc_compounds_payload(
        cid=777777,
        formula="C6H6",
        mw="not-a-number",
        smiles_props=[{"urn": {"label": "SMILES", "name": "Connectivity"}, "value": {"sval": "C1=CC=CC=C1"}}],
    )
    ident = cir._parse_pubchem_response(bad_mw_payload, "BenzeneTest")
    assert ident.molecular_weight is None
    assert ident.smiles == "C1=CC=CC=C1"
    assert any("Non-numeric Molecular Weight" in f for f in ident.uncertainty_flags)

    with pytest.raises(ValueError):
        cir._parse_pubchem_response({"PC_Compounds": []}, "EmptyTest")

    monkeypatch.setattr(cir, "_pubchem_fetch", lambda _: {"PC_Compounds": []})
    fallback = cir.resolve_identity("CompletelyUnknownCompound999")
    assert fallback.resolution_method == "FAILED"
    assert fallback.smiles is None
