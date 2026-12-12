"""
Phase 1 Regression & Unit Tests — Universal Chemical Identity Validator
=======================================================================

Tests:
  1. All 25 pilot records (offline conflict detection, quarantine, non-promotion)
  2. Duplicate PubChem CID collisions (91702, 91703) and CAS-anchored resolution
  3. SMILES/formula heavy-atom mismatches and non-promotion despite MW agreement
  4. CAS number format & check-digit checksum verification
  5. Extended formula, salt/hydrate stoichiometry, & MW checks
  6. Canonical vs isomeric SMILES syntax, InChI, & InChIKey layer validation
  7. Stereochemistry cue vs descriptor consistency
  8. Multicomponent complexes (Mancozeb, Diquat) vs salt/free-base mismatch (Emamectin benzoate)
  9. UVCB substances (Paraffin oil) & mixtures (Abamectin)
 10. Missing chemical identifiers & fabricated names
 11. Explicit optional RDKit strategy & limitations honesty (both backends tested)
 12. External lookup failure, HTTP 404, & HTTP 429 rate-limit handling
 13. Resolver integration (resolve_identity & validate_identity_record)
 14. Isolated temporary SQLite schema migration & historical row preservation
"""
from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Tuple
from unittest.mock import patch

import pytest

from app.pesticide_catalog import CATALOG
from app.universal import chemical_identity_resolver as cir
from app.universal import chemical_identity_validator as civ
from app.universal.chemical_identity_validator import (
    ChemicalIdentityStatus,
    ChemicalIdentityValidator,
    ConflictResolutionStatus,
    ExternalSourceVerificationStatus,
    PubChemVerificationClient,
    StructureValidationStatus,
    build_catalog_uniqueness_index,
    calculate_formula_mw_extended,
    ensure_phase1_validation_schema,
    normalize_hill_formula,
    parse_molecular_formula_extended,
    validate_batch,
    validate_cas_number,
    validate_inchi_and_inchikey,
)

PILOT_25_KEYS = [
    "clethodim",
    "teflubenzuron",
    "dimethomorph",
    "haloxyfop-p-methyl",
    "chlorpyrifos",
    "chlorpyrifos-methyl",
    "aldrin",
    "dieldrin",
    "heptachlor",
    "endosulfan",
    "emamectin-benzoate",
    "abamectin",
    "aldicarb",
    "triadimefon",
    "profenofos",
    "thiodicarb",
    "phorate",
    "carboxin",
    "tebuconazole",
    "thiacloprid",
    "thiamethoxam",
    "lufenuron",
    "indoxacarb",
    "fluoxastrobin",
    "flumioxazin",
]


# ---------------------------------------------------------------------------
# 1. CAS Checksum, Formula Parsing, & InChI/InChIKey Helpers
# ---------------------------------------------------------------------------

def test_cas_checksum_validation() -> None:
    assert validate_cas_number("2921-88-2")["is_valid"] is True  # Chlorpyrifos
    assert validate_cas_number("64741-88-4")["is_valid"] is True  # Paraffin oil UVCB
    assert validate_cas_number("8018-01-7")["is_valid"] is True  # Mancozeb

    bad_check = validate_cas_number("2921-88-9")
    assert bad_check["format_valid"] is True
    assert bad_check["checksum_valid"] is False
    assert bad_check["is_valid"] is False

    bad_placeholder = validate_cas_number("99999-99-9")
    assert bad_placeholder["checksum_valid"] is False
    assert bad_placeholder["is_valid"] is False

    bad_fmt = validate_cas_number("ABC-12-3")
    assert bad_fmt["format_valid"] is False
    assert bad_fmt["is_valid"] is False

    # Indoxacarb curated CAS 173724-41-4 fails CAS check-digit checksum
    assert validate_cas_number("173724-41-4")["is_valid"] is False
    assert validate_cas_number("173584-44-6")["is_valid"] is True


def test_extended_formula_and_hill_normalization() -> None:
    counts, errs, comps = parse_molecular_formula_extended("C49H75NO13.C7H6O2")
    assert errs == []
    assert len(comps) == 2
    assert counts["C"] == 56 and counts["H"] == 81 and counts["N"] == 1 and counts["O"] == 15
    assert normalize_hill_formula(counts) == "C56H81NO15"

    counts_paren, errs_paren, _ = parse_molecular_formula_extended("(NH4)2SO4")
    assert errs_paren == []
    assert counts_paren == {"N": 2, "H": 8, "S": 1, "O": 4}

    mw_mancozeb = calculate_formula_mw_extended("C8H12MnN4S8Zn")
    assert mw_mancozeb == pytest.approx(541.01, abs=0.2)


def test_inchi_and_inchikey_validation() -> None:
    counts, _, _ = parse_molecular_formula_extended("C8H14ClN5")
    ok = validate_inchi_and_inchikey(
        "InChI=1S/C8H14ClN5/c1-4-10-7-12-6(9)13-8(14-7)11-5(2)3/h5H,4H2,1-3H3,(H2,10,11,12,13,14)",
        "MXWJVTOOROXGIU-UHFFFAOYSA-N",
        expected_formula_counts=counts,
    )
    assert ok["is_valid"] is True
    assert ok["heavy_matches_formula"] is True
    assert ok["inchikey_connectivity_block"] == "MXWJVTOOROXGIU"

    bad = validate_inchi_and_inchikey(
        "InChI=1S/C9H10Cl4N5/c1-2",
        "NOT-A-VALID-KEY",
        expected_formula_counts=counts,
    )
    assert bad["is_valid"] is False
    assert bad["heavy_matches_formula"] is False
    assert bad["inchikey_format_valid"] is False


# ---------------------------------------------------------------------------
# 2. All 25 Pilot Records & Quarantine Rules
# ---------------------------------------------------------------------------

def test_all_25_pilot_records_quarantined_offline_and_original_preserved() -> None:
    """Every one of the 25 pilot records must trigger conflict quarantine offline without overwriting CATALOG."""
    before_snapshots = {k: dict(CATALOG[k]) for k in PILOT_25_KEYS}
    reports = validate_batch(PILOT_25_KEYS, CATALOG, allow_external=False)
    assert len(reports) == 25

    for r in reports:
        assert r.chemical_identity_status == ChemicalIdentityStatus.CONFLICTING, (
            f"Expected CONFLICTING for pilot record {r.record_key}, got {r.chemical_identity_status}"
        )
        assert r.quarantined is True, f"Pilot record {r.record_key} must be quarantined"
        assert r.conflict_resolution_status == ConflictResolutionStatus.QUARANTINED_PENDING_REVIEW
        assert r.chemical_identity_status != ChemicalIdentityStatus.VERIFIED
        assert len(r.conflicts) >= 1
        # Original values untouched in catalog
        assert CATALOG[r.record_key]["canonical_smiles"] == before_snapshots[r.record_key]["canonical_smiles"]
        assert CATALOG[r.record_key]["cid"] == before_snapshots[r.record_key]["cid"]
        assert CATALOG[r.record_key]["formula"] == before_snapshots[r.record_key]["formula"]


def test_duplicate_cids_detected_and_resolved_by_cas_with_mocked_pubchem() -> None:
    """Duplicate CIDs 91702 & 91703 are detected offline and resolved independently by CAS + Name."""
    idx = build_catalog_uniqueness_index(CATALOG)
    assert sorted(idx["cid_to_keys"][91702]) == ["clethodim", "teflubenzuron"]
    assert sorted(idx["cid_to_keys"][91703]) == ["dimethomorph", "haloxyfop-p-methyl"]

    mock_responses: Dict[str, Tuple[int, Any]] = {
        "compound/name/99129-21-2/property": (
            200,
            {"PropertyTable": {"Properties": [{
                "CID": 11005166,
                "MolecularFormula": "C17H26ClNO3S",
                "MolecularWeight": 359.9,
                "ConnectivitySMILES": "CCSCC(C)CC1CC(=O)C(=C(C1)O)C(=NOCC=CCl)CC",
                "SMILES": "CCSCC(C)CC1CC(=O)C(=C(C1)O)C(=NOC/C=C/Cl)CC",
                "InChI": "InChI=1S/C17H26ClNO3S/c1-4-14(19-22-9-6-8-18)16-15(20)10-13(11-17(16)21)12-23-5-2/h6,8,13H,4-5,7,9-12,20H2,1-3H3",
                "InChIKey": "SILSDTWXNBZOGF-UHFFFAOYSA-N",
                "IUPACName": "2-[1-[(E)-3-chloroprop-2-enoxy]iminopropyl]-5-(2-ethylsulfanylpropyl)-3-hydroxycyclohex-2-en-1-one",
                "Title": "Clethodim",
            }]}},
        ),
        "compound/name/Clethodim/property": (
            200,
            {"PropertyTable": {"Properties": [{
                "CID": 11005166,
                "MolecularFormula": "C17H26ClNO3S",
                "MolecularWeight": 359.9,
                "ConnectivitySMILES": "CCSCC(C)CC1CC(=O)C(=C(C1)O)C(=NOCC=CCl)CC",
                "SMILES": "CCSCC(C)CC1CC(=O)C(=C(C1)O)C(=NOC/C=C/Cl)CC",
                "InChIKey": "SILSDTWXNBZOGF-UHFFFAOYSA-N",
                "Title": "Clethodim",
            }]}},
        ),
        "compound/cid/91702/property": (
            200,
            {"PropertyTable": {"Properties": [{
                "CID": 91702,
                "MolecularFormula": "C28H22Cl2FNO3",
                "MolecularWeight": 510.4,
                "ConnectivitySMILES": "CC1(C(C1C(=O)OC(C#N)C2=CC(=C(C=C2)F)OC3=CC=CC=C3)C=C(C4=CC=C(C=C4)Cl)Cl)C",
                "Title": "Flumethrin",
            }]}},
        ),
        "compound/cid/11005166/synonyms": (
            200,
            {"InformationList": {"Information": [{"CID": 11005166, "Synonym": ["Clethodim", "99129-21-2", "Select"]}]}},
        ),
        "compound/cid/91702/synonyms": (
            200,
            {"InformationList": {"Information": [{"CID": 91702, "Synonym": ["Flumethrin", "69770-45-2"]}]}},
        ),
    }

    def fake_get(url: str, _timeout: float) -> Tuple[int, Any]:
        for frag, payload in mock_responses.items():
            if frag in url:
                return payload
        return 404, {}

    client = PubChemVerificationClient(min_interval_seconds=0.0, http_get=fake_get)
    report = ChemicalIdentityValidator.validate_record(
        CATALOG["clethodim"],
        record_key="clethodim",
        catalog_index=idx,
        client=client,
        allow_external=True,
    )
    assert report.quarantined is True
    assert report.external_source_verification_status == ExternalSourceVerificationStatus.SOURCE_CONFLICT
    assert report.conflict_resolution_status == ConflictResolutionStatus.PROPOSED_CORRECTION_PENDING_APPROVAL
    assert report.proposed_corrections["cid"]["current"] == 91702
    assert report.proposed_corrections["cid"]["proposed"] == 11005166
    assert any("Flumethrin" in c for c in report.conflicts)
    # Catalog remains unmodified
    assert CATALOG["clethodim"]["cid"] == 91702


def test_populated_fields_and_mw_agreement_never_auto_verify_mismatch() -> None:
    """A record with matching reported-vs-calculated MW and populated fields must FAIL if SMILES mismatches formula."""
    rec = {
        "name": "Chlorpyrifos",
        "cas": "2921-88-2",
        "cid": 2730,
        "formula": "C9H11Cl3NO3PS",
        "molecular_weight": 350.59,
        "canonical_smiles": "CCOP(=S)(OCC)OC1=NC(=C(C(=C1Cl)Cl)Cl)Cl",  # 4 Cl vs 3 Cl
    }
    r = ChemicalIdentityValidator.validate_record(rec, record_key="chlorpyrifos", allow_external=False)
    assert r.mw_validation["is_valid"] is True
    assert r.cas_validation["is_valid"] is True
    assert r.structure_validation_status == StructureValidationStatus.SMILES_FORMULA_MISMATCH
    assert r.chemical_identity_status == ChemicalIdentityStatus.CONFLICTING
    assert r.quarantined is True


# ---------------------------------------------------------------------------
# 3. Multicomponent Complexes, Salts, Stereochemistry, & UVCB
# ---------------------------------------------------------------------------

def test_multicomponent_complexes_and_salt_stoichiometry() -> None:
    idx = build_catalog_uniqueness_index(CATALOG)

    man = ChemicalIdentityValidator.validate_record(
        CATALOG["mancozeb"], record_key="mancozeb", catalog_index=idx, allow_external=False
    )
    assert man.salt_mixture_validation["is_salt_or_complex"] is True
    assert man.salt_mixture_validation["net_formal_charge"] == 0
    assert man.conflicts == []
    assert man.structure_validation_status == StructureValidationStatus.PARTIAL_HEAVY_ATOM_MATCH_ONLY
    assert man.chemical_identity_status == ChemicalIdentityStatus.PARTIALLY_VERIFIED

    diq = ChemicalIdentityValidator.validate_record(
        CATALOG["diquat"], record_key="diquat", catalog_index=idx, allow_external=False
    )
    assert diq.salt_mixture_validation["net_formal_charge"] == 0
    assert diq.conflicts == []

    ema = ChemicalIdentityValidator.validate_record(
        CATALOG["emamectin-benzoate"], record_key="emamectin-benzoate", catalog_index=idx, allow_external=False
    )
    assert ema.quarantined is True
    assert ema.structure_validation_status == StructureValidationStatus.SMILES_FORMULA_MISMATCH
    assert ema.salt_mixture_validation["is_salt_or_complex"] is True
    assert ema.salt_mixture_validation["fragment_count"] == 2

    charged_salt = {
        "name": "BadChargedSalt",
        "cas": "85-00-7",
        "formula": "C12H12BrN2",
        "molecular_weight": 264.14,
        "canonical_smiles": "[Br-].[N+]12=CC=CC=C1C3=CC=CC=[N+]3CC2",
    }
    cs = ChemicalIdentityValidator.validate_record(charged_salt, allow_external=False)
    assert cs.quarantined is True
    assert any("non-zero net formal charge" in c for c in cs.conflicts)


def test_stereochemistry_syntax_and_uvcb_handling() -> None:
    # Syntactically invalid / truncated SMILES & unclosed ring closures
    bad_smiles = ChemicalIdentityValidator.validate_record(
        {
            "name": "BrokenPyrethroid",
            "cas": "91465-08-6",
            "formula": "C23H19ClF3NO3",
            "molecular_weight": 449.85,
            "canonical_smiles": "CC1(C(C1C(=O)OC(C#N)C2=CC(=CC=C2)OC3=CC=CC=C3",
        },
        allow_external=False,
    )
    assert bad_smiles.structure_validation_status == StructureValidationStatus.SMILES_SYNTAX_INVALID
    assert bad_smiles.quarantined is True

    # Lambda-cyhalothrin in CATALOG omits stereodescriptors (@/@@, /, \) despite (1S,3S)-(Z) IUPAC name
    lam = ChemicalIdentityValidator.validate_record(
        CATALOG["lambda-cyhalothrin"], record_key="lambda-cyhalothrin", allow_external=False
    )
    assert lam.structure_validation_status == StructureValidationStatus.STEREOCHEMISTRY_UNSPECIFIED
    assert lam.stereochemistry_validation["defined_stereo_cue_in_name"] is True
    assert any("stereochemical descriptors" in w for w in lam.warnings)

    named_chiral = {
        "name": "Haloxyfop-P-methyl",
        "iupac_name": "methyl (2R)-2-[4-[3-chloro-5-(trifluoromethyl)pyridin-2-yl]oxyphenoxy]propanoate",
        "cas": "72619-32-0",
        "formula": "C16H13ClF3NO4",
        "molecular_weight": 375.73,
        "canonical_smiles": "CC(C(=O)OC)OC1=CC=C(C=C1)OC2=NC=C(C=C2Cl)C(F)(F)F",
    }
    st = ChemicalIdentityValidator.validate_record(named_chiral, allow_external=False)
    assert st.structure_validation_status == StructureValidationStatus.STEREOCHEMISTRY_UNSPECIFIED
    assert st.stereochemistry_validation["defined_stereo_cue_in_name"] is True
    assert any("stereochemical descriptors" in w for w in st.warnings)

    uvcb = ChemicalIdentityValidator.validate_record(
        CATALOG["paraffin oil (cas no. 64741-88-4)"],
        record_key="paraffin oil (cas no. 64741-88-4)",
        allow_external=False,
    )
    assert uvcb.chemical_identity_status == ChemicalIdentityStatus.UVCB_OR_MIXTURE
    assert uvcb.structure_validation_status == StructureValidationStatus.NOT_APPLICABLE_UVCB
    assert uvcb.uvcb_classification["is_uvcb"] is True
    assert uvcb.quarantined is False


# ---------------------------------------------------------------------------
# 4. Missing Identity, RDKit Optional Strategy, & HTTP 429 / Failures
# ---------------------------------------------------------------------------

def test_missing_identifiers_and_explicit_rdkit_limitation_notice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stub = CATALOG["zeta-cypermethrin"]
    rep = ChemicalIdentityValidator.validate_record(stub, record_key="zeta-cypermethrin", allow_external=False)
    assert rep.chemical_identity_status == ChemicalIdentityStatus.UNVERIFIED_STUB
    assert rep.structure_validation_status == StructureValidationStatus.MISSING_STRUCTURE
    assert rep.rdkit_available is False
    assert rep.structure_validation_backend == "pure_python_partial_heavy_atom_only"
    assert any("RDKit is not installed" in lim for lim in rep.limitations)

    fake_name = ChemicalIdentityValidator.validate_record(
        {"name": "Synthetic Target Placeholder"}, allow_external=False
    )
    assert fake_name.chemical_identity_status == ChemicalIdentityStatus.INVALID
    assert fake_name.conflict_resolution_status == ConflictResolutionStatus.REJECTED_INVALID

    # Also test optional RDKit-available code path explicitly
    fake_chem = SimpleNamespace(
        MolFromSmiles=lambda s: object() if s else None,
        MolToSmiles=lambda _m, isomericSmiles=False: "CCNC1=NC(=NC(=N1)Cl)NC(C)C",
        FindMolChiralCenters=lambda _m, includeUnassigned=True: [],
    )
    fake_rd_mol_desc = SimpleNamespace(CalcMolFormula=lambda _m: "C8H14ClN5")
    fake_desc = SimpleNamespace(MolWt=lambda _m: 215.69)

    monkeypatch.setattr(civ, "_RDKIT_AVAILABLE", True)
    monkeypatch.setattr(civ, "_RDKIT_VERSION", "mock-2025.09")
    monkeypatch.setattr(civ, "Chem", fake_chem)
    monkeypatch.setattr(civ, "rdMolDescriptors", fake_rd_mol_desc)
    monkeypatch.setattr(civ, "Descriptors", fake_desc)
    monkeypatch.setattr(civ, "MolToInchiKey", lambda _m: "MXWJVTOOROXGIU-UHFFFAOYSA-N")

    atr = ChemicalIdentityValidator.validate_record(
        {
            "name": "Atrazine",
            "cas": "1912-24-9",
            "cid": 2256,
            "formula": "C8H14ClN5",
            "molecular_weight": 215.68,
            "canonical_smiles": "CCNC1=NC(=NC(=N1)Cl)NC(C)C",
        },
        allow_external=False,
    )
    assert atr.rdkit_available is True
    assert atr.structure_validation_backend == "rdkit"
    assert atr.structure_validation_status == StructureValidationStatus.RDKIT_VERIFIED


def test_external_http_429_and_network_failures_safe() -> None:
    calls = {"count": 0}

    def always_429(_url: str, _timeout: float) -> Tuple[int, Any]:
        calls["count"] += 1
        return 429, {"Fault": "Too many requests"}

    client_429 = PubChemVerificationClient(min_interval_seconds=0.0, max_retries=2, http_get=always_429)
    with patch("app.universal.chemical_identity_validator.time.sleep", return_value=None):
        rep_429 = ChemicalIdentityValidator.validate_record(
            {
                "name": "Atrazine",
                "cas": "1912-24-9",
                "formula": "C8H14ClN5",
                "molecular_weight": 215.68,
                "canonical_smiles": "CCNC1=NC(=NC(=N1)Cl)NC(C)C",
            },
            client=client_429,
            allow_external=True,
        )
    assert calls["count"] >= 2
    assert rep_429.external_source_verification_status == ExternalSourceVerificationStatus.EXTERNAL_RATE_LIMITED
    assert rep_429.chemical_identity_status != ChemicalIdentityStatus.VERIFIED

    def raise_err(_url: str, _timeout: float) -> Tuple[int, Any]:
        raise TimeoutError("simulated timeout")

    client_err = PubChemVerificationClient(min_interval_seconds=0.0, max_retries=1, http_get=raise_err)
    rep_err = ChemicalIdentityValidator.validate_record(
        {
            "name": "Atrazine",
            "cas": "1912-24-9",
            "formula": "C8H14ClN5",
            "molecular_weight": 215.68,
            "canonical_smiles": "CCNC1=NC(=NC(=N1)Cl)NC(C)C",
        },
        client=client_err,
        allow_external=True,
    )
    assert rep_err.external_source_verification_status == ExternalSourceVerificationStatus.EXTERNAL_LOOKUP_FAILED
    assert rep_err.chemical_identity_status == ChemicalIdentityStatus.PARTIALLY_VERIFIED


# ---------------------------------------------------------------------------
# 5. Resolver Integration & Isolated Temp SQLite Preservation
# ---------------------------------------------------------------------------

def test_resolver_integration_exposes_statuses_and_quarantine_offline() -> None:
    with patch.object(cir, "_pubchem_fetch", return_value=None):
        ident = cir.resolve_identity("Chlorpyrifos")

    assert ident.chemical_identity_status == "CONFLICTING"
    assert ident.structure_validation_status == "SMILES_FORMULA_MISMATCH"
    assert ident.conflict_resolution_status == "QUARANTINED_PENDING_REVIEW"
    assert ident.quarantined is True
    assert ident.rdkit_available is False
    assert any("[QUARANTINED CONFLICT]" in f for f in ident.uncertainty_flags)
    assert ident.validation_report is not None

    direct = cir.validate_identity_record("teflubenzuron", allow_external=False)
    assert direct.quarantined is True
    assert 91702 == direct.cid_uniqueness["cid"]
    assert "clethodim" in direct.cid_uniqueness["colliding_catalog_keys"]


def test_isolated_sqlite_migration_preserves_historical_records(tmp_path: Path) -> None:
    source_db = Path(__file__).resolve().parent.parent / "data" / "enzysoil.db"
    isolated_db = tmp_path / "enzysoil_isolated_phase1_test.db"

    if source_db.exists():
        shutil.copy2(source_db, isolated_db)
        conn = sqlite3.connect(isolated_db)
        before_runs = conn.execute("SELECT count(*) FROM research_runs").fetchone()[0]
        before_lib = conn.execute("SELECT count(*) FROM submitted_pesticide_library").fetchone()[0]
    else:
        conn = sqlite3.connect(isolated_db)
        conn.execute(
            "CREATE TABLE research_runs (id INTEGER PRIMARY KEY, created_at TEXT, pesticide TEXT, request_json TEXT, result_json TEXT)"
        )
        conn.execute(
            "INSERT INTO research_runs (created_at, pesticide, request_json, result_json) VALUES ('2026-01-01', 'Dicamba', '{}', '{}')"
        )
        conn.commit()
        before_runs = 1
        before_lib = None

    ensure_phase1_validation_schema(conn)
    reports = validate_batch(["clethodim", "chlorpyrifos"], CATALOG, allow_external=False, sqlite_conn=conn)
    assert len(reports) == 2

    after_runs = conn.execute("SELECT count(*) FROM research_runs").fetchone()[0]
    assert after_runs == before_runs
    if before_lib is not None:
        after_lib = conn.execute("SELECT count(*) FROM submitted_pesticide_library").fetchone()[0]
        assert after_lib == before_lib

    res_count = conn.execute("SELECT count(*) FROM chemical_validation_results").fetchone()[0]
    quar_count = conn.execute("SELECT count(*) FROM chemical_quarantine_records").fetchone()[0]
    audit_rows = conn.execute("SELECT before_json, proposed_after_json FROM chemical_validation_audit_log").fetchall()
    assert res_count == 2
    assert quar_count == 2
    assert len(audit_rows) == 2
    assert json.loads(audit_rows[0][0])["cid"] == 91702
    conn.close()
