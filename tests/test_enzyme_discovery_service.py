"""
Focused unit tests for app/universal/enzyme_discovery_service.py (Phase 2).

All tests are fully deterministic / mocked (zero live network dependence) and verify:
  1. Unconditional merge of local curated records (Dicamba Q5S3I3, Chlorpyrifos
     P0A434, Atrazine P72156) even when external APIs return unrelated results.
  2. Candidate deduplication by accession with provenance merging.
  3. Atrazine candidate validation: unreviewed Clostridium tetani SUY57262.1
     is never promoted to EXPERIMENTALLY_VERIFIED on title substring alone and
     ranks strictly below verified Pseudomonas P72156 (AtzA).
  4. Strict anti-substring evidence classification across all categories.
  5. KEGG complete EC (/get/ec:) vs partial EC (/find/enzyme/ or skipped) routing.
  6. NCBI HTTP 429 retry/cooldown safety, batched eSummary, and duplicate-EC
     request deduplication without losing curated records.
"""
from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

import pytest

from app.universal import enzyme_discovery_service as eds
from app.universal.chemical_identity_resolver import ChemicalIdentity
from app.universal.decision_engine import DecisionOption, evaluate_scientific_strategy
from app.universal.enzyme_discovery_service import (
    EnzymeCandidate,
    EvidenceCategory,
    _assign_evidence_category,
    _search_kegg,
    _search_local_curated,
    discover_enzymes,
)


def _rxn(ec: str, rtype: str = "Hydrolysis") -> SimpleNamespace:
    return SimpleNamespace(ec_number=ec, reaction_type=rtype)


# ---------------------------------------------------------------------------
# 1. Curated Enzyme Fallback & Unconditional Merge
# ---------------------------------------------------------------------------

def test_curated_merge_not_suppressed_by_unrelated_external_hits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    When UniProt returns unrelated human/mammalian reviewed proteins (e.g. FMO1, PON1),
    curated enzymes for Dicamba (Q5S3I3) and Chlorpyrifos (P0A434) must still be merged
    and ranked first.
    """
    uniprot_human_fmo = {
        "results": [
            {
                "primaryAccession": "Q01740",
                "organism": {"scientificName": "Homo sapiens"},
                "proteinDescription": {
                    "recommendedName": {"fullName": {"value": "Flavin-containing monooxygenase 1"}}
                },
                "sequence": {"value": "MAKRVAIVGAGV"},
                "comments": [
                    {
                        "commentType": "FUNCTION",
                        "texts": [{"value": "Involved in the oxidative metabolism of xenobiotics."}],
                    }
                ],
            }
        ]
    }
    uniprot_human_pon = {
        "results": [
            {
                "primaryAccession": "P27169",
                "organism": {"scientificName": "Homo sapiens"},
                "proteinDescription": {
                    "recommendedName": {"fullName": {"value": "Serum paraoxonase/arylesterase 1"}}
                },
                "sequence": {"value": "MAKLIALTLLGM"},
                "comments": [
                    {
                        "commentType": "FUNCTION",
                        "texts": [{"value": "Hydrolyzes toxic oxon metabolites of organophosphates."}],
                    }
                ],
            }
        ]
    }

    def fake_fetch_json(url: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
        if "uniprot" in url and "1.14.13" in url:
            return uniprot_human_fmo
        if "uniprot" in url and "3.1.8.1" in url:
            return uniprot_human_pon
        return None

    monkeypatch.setattr(eds, "_fetch_url_sync", fake_fetch_json)
    monkeypatch.setattr(eds, "_fetch_text_sync", lambda url, timeout=10: "")

    # Dicamba -> Q5S3I3 preserved and ranked #1
    dicamba_id = ChemicalIdentity(
        compound_name="Dicamba",
        formula="C8H6Cl2O3",
        smiles="COC1=C(C=CC(=C1Cl)Cl)C(=O)O",
        functional_groups=["Aryl ether", "Carboxylic acid", "Halogen (C-Cl)"],
    )
    dicamba_enz = discover_enzymes([_rxn("1.14.13.-", "Oxidation")], dicamba_id)
    assert dicamba_enz[0].protein_accession == "Q5S3I3"
    assert dicamba_enz[0].evidence_category == EvidenceCategory.EXPERIMENTALLY_VERIFIED
    assert "DMO" in dicamba_enz[0].enzyme_family or "Dicamba" in dicamba_enz[0].enzyme_family
    assert any(c.protein_accession == "Q01740" for c in dicamba_enz)

    # Chlorpyrifos -> P0A434 preserved and ranked #1
    chlor_id = ChemicalIdentity(
        compound_name="Chlorpyrifos",
        formula="C9H11Cl3NO3PS",
        smiles="CCOP(=S)(OCC)OC1=NC(=C(C(=C1Cl)Cl)Cl)Cl",
        functional_groups=["Thiophosphate", "Halogen (C-Cl)"],
    )
    chlor_enz = discover_enzymes([_rxn("3.1.8.1", "Hydrolysis")], chlor_id)
    assert chlor_enz[0].protein_accession == "P0A434"
    assert chlor_enz[0].evidence_category == EvidenceCategory.EXPERIMENTALLY_VERIFIED
    assert "Phosphotriesterase" in chlor_enz[0].enzyme_family
    assert any(c.protein_accession == "P27169" for c in chlor_enz)


def test_external_api_failures_do_not_erase_curated_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom_json(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("Simulated outage")

    monkeypatch.setattr(eds, "_fetch_url_sync", boom_json)
    monkeypatch.setattr(eds, "_fetch_text_sync", lambda *a, **kw: None)

    dicamba_enz = discover_enzymes(
        [_rxn("1.14.13.-", "Oxidation")],
        ChemicalIdentity(compound_name="Dicamba", formula="C8H6Cl2O3"),
    )
    assert any(e.protein_accession == "Q5S3I3" for e in dicamba_enz)

    chlor_enz = discover_enzymes(
        [_rxn("3.1.8.1", "Hydrolysis")],
        ChemicalIdentity(compound_name="Chlorpyrifos", formula="C9H11Cl3NO3PS"),
    )
    assert any(e.protein_accession == "P0A434" for e in chlor_enz)


def test_duplicate_accession_deduplicated_and_provenance_merged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    If live UniProt and local curated repository both return P72156,
    discover_enzymes must merge them into ONE entry keeping both sequence
    (from UniProt) and catalytic residues / provenance (from both sources).
    """
    live_p72156 = {
        "results": [
            {
                "primaryAccession": "P72156",
                "organism": {"scientificName": "Pseudomonas sp. (strain ADP)"},
                "proteinDescription": {
                    "recommendedName": {"fullName": {"value": "Atrazine chlorohydrolase"}}
                },
                "sequence": {"value": "MQTLSIQHGTLVTMDQYRRVL"},
                "uniProtKBCrossReferences": [{"database": "PDB", "id": "4V1X"}],
                "references": [
                    {
                        "citation": {
                            "title": "Structure of Atrazine chlorohydrolase AtzA",
                            "citationCrossReferences": [{"database": "PubMed", "id": "25760618"}],
                        }
                    }
                ],
                "comments": [
                    {
                        "commentType": "CATALYTIC ACTIVITY",
                        "reaction": {"name": "atrazine + H2O = hydroxyatrazine + chloride"},
                    }
                ],
            }
        ]
    }
    monkeypatch.setattr(eds, "_fetch_url_sync", lambda url, timeout=10: live_p72156 if "uniprot" in url else None)
    monkeypatch.setattr(eds, "_fetch_text_sync", lambda *a, **kw: "")

    atr_id = ChemicalIdentity(
        compound_name="Atrazine",
        formula="C8H14ClN5",
        smiles="CCNC1=NC(=NC(=N1)Cl)NC(C)C",
        functional_groups=["s-Triazine ring"],
    )
    enz = discover_enzymes([_rxn("3.8.1.5", "Hydrolysis"), _rxn("3.8.1.-", "Hydrolysis")], atr_id)
    p72156_hits = [e for e in enz if e.protein_accession == "P72156"]
    assert len(p72156_hits) == 1
    hit = p72156_hits[0]
    assert hit.protein_sequence == "MQTLSIQHGTLVTMDQYRRVL"
    assert len(hit.catalytic_residues) >= 4
    assert any("UniProtKB" in src for src in hit.provenance_sources)
    assert any("Curated" in src or "Catalog" in src for src in hit.provenance_sources)


# ---------------------------------------------------------------------------
# 2. Atrazine Candidate Validation (SUY57262.1 vs P72156)
# ---------------------------------------------------------------------------

def test_atrazine_clostridium_suy57262_not_promoted_and_ranks_below_p72156(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Reproduce the exact NCBI failure mode: eSummary returns SUY57262.1 from
    Clostridium tetani titled 'atrazine chlorohydrolase [Clostridium tetani]'.
    Without experimental assays/PMIDs/PDB, it MUST NOT become EXPERIMENTALLY_VERIFIED,
    and P72156 (Pseudomonas AtzA) must rank first and drive Option A.
    """
    esearch_payload = {"esearchresult": {"idlist": ["900001", "900002"]}}
    esummary_payload = {
        "result": {
            "uids": ["900001", "900002"],
            "900001": {
                "accessionversion": "SUY57262.1",
                "title": "atrazine chlorohydrolase [Clostridium tetani]",
                "organism": "Clostridium tetani",
            },
            "900002": {
                "accessionversion": "SQC02494.1",
                "title": "atrazine chlorohydrolase [Clostridium tetanomorphum]",
                "organism": "Clostridium tetanomorphum",
            },
        }
    }

    def fake_fetch_json(url: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
        if "esearch.fcgi" in url:
            return esearch_payload
        if "esummary.fcgi" in url:
            return esummary_payload
        if "uniprot" in url:
            return {"results": []}
        return None

    monkeypatch.setattr(eds, "_fetch_url_sync", fake_fetch_json)
    monkeypatch.setattr(eds, "_fetch_text_sync", lambda *a, **kw: "")
    monkeypatch.setattr(eds, "_ncbi_throttle", lambda *a, **kw: None)

    atr_id = ChemicalIdentity(
        compound_name="Atrazine",
        formula="C8H14ClN5",
        smiles="CCNC1=NC(=NC(=N1)Cl)NC(C)C",
        functional_groups=["s-Triazine ring"],
    )
    enz = discover_enzymes([_rxn("3.8.1.5", "Hydrolysis"), _rxn("3.8.1.-", "Reductive/Hydrolytic")], atr_id)

    assert len(enz) >= 3
    assert enz[0].protein_accession == "P72156"
    assert enz[0].evidence_category == EvidenceCategory.EXPERIMENTALLY_VERIFIED

    suy = next(e for e in enz if e.protein_accession == "SUY57262.1")
    assert suy.evidence_category == EvidenceCategory.COMPUTATIONALLY_PREDICTED
    assert suy.evidence_category != EvidenceCategory.EXPERIMENTALLY_VERIFIED
    assert suy.is_exact_substrate_match is False

    # Confirm Decision Engine receives P72156 as top candidate for Option A
    decision = evaluate_scientific_strategy(
        compound_name="Atrazine",
        identity=atr_id,
        classifications=[],
        natural_candidates=enz,
        literature_records=[],
        reactions=[_rxn("3.8.1.5", "Hydrolysis")],
    )
    assert decision.selected_option == DecisionOption.OPTION_A_EXPERIMENTALLY_VALIDATED
    assert "P72156" in decision.justification_summary
    assert "SUY57262.1" not in decision.justification_summary


# ---------------------------------------------------------------------------
# 3. Strict Evidence Classification (No Substring Promotion)
# ---------------------------------------------------------------------------

def test_no_substring_promotion_to_experimentally_verified() -> None:
    """
    Compound name or molecular formula in an unreviewed description MUST NOT
    promote to EXPERIMENTALLY_VERIFIED.
    """
    # Name substring only, no literature/PDB/assay
    assert (
        _assign_evidence_category(
            "Putative Atrazine chlorohydrolase domain protein",
            "Atrazine",
            "C8H14ClN5",
            ["s-Triazine ring"],
            None,
        )
        == EvidenceCategory.COMPUTATIONALLY_PREDICTED
    )

    # Formula substring only, no literature/PDB/assay
    assert (
        _assign_evidence_category(
            "Enzyme associated with C8H6Cl2O3 degradation cluster hydrolase",
            "Dicamba",
            "C8H6Cl2O3",
            ["Benzoic acid"],
            None,
        )
        == EvidenceCategory.COMPUTATIONALLY_PREDICTED
    )

    # Hypothetical annotation
    assert (
        _assign_evidence_category(
            "Hypothetical protein similar to atrazine hydrolase",
            "Atrazine",
            "C8H14ClN5",
            [],
            None,
        )
        == EvidenceCategory.HYPOTHETICAL
    )

    # Empty / unknown annotation
    assert (
        _assign_evidence_category("", "Atrazine", "C8H14ClN5", [], None)
        == EvidenceCategory.UNKNOWN
    )

    # Homologous sequence (>40% identity, no direct experimental evidence)
    assert (
        _assign_evidence_category(
            "Conserved amidohydrolase family protein",
            "Atrazine",
            "C8H14ClN5",
            [],
            62.5,
        )
        == EvidenceCategory.HOMOLOGOUS
    )

    # Related compound-class enzyme with reviewed literature support
    assert (
        _assign_evidence_category(
            "Chlorotriazine hydrolase acting on s-triazine ring substrates",
            "Prometryn",
            "",
            ["s-Triazine ring"],
            None,
            is_reviewed=True,
            experimentally_known_substrates=["Simazine"],
            published_evidence=[{"pmid": "12345678", "doi": "10.1000/test"}],
        )
        == EvidenceCategory.EXPERIMENTALLY_RELATED
    )

    # Full experimental verification requires traceable source + matching substrate + valid host
    assert (
        _assign_evidence_category(
            "Atrazine chlorohydrolase (AtzA)",
            "Atrazine",
            "C8H14ClN5",
            ["s-Triazine ring"],
            None,
            is_reviewed=True,
            experimentally_known_substrates=["Atrazine"],
            published_evidence=[{"pmid": "25760618", "pdb": "4V1X"}],
            organism="Pseudomonas sp. ADP",
            has_direct_catalytic_assay=True,
        )
        == EvidenceCategory.EXPERIMENTALLY_VERIFIED
    )


def test_unverified_pending_catalog_entry_not_promoted() -> None:
    """
    Catalog entries marked 'Pending primary DB verification' (e.g. Mancozeb)
    must not emit EXPERIMENTALLY_VERIFIED candidates.
    """
    hits = _search_local_curated("3.1.1.-", "Mancozeb", "C8H12MnN4S8Zn", ["Dithiocarbamate"])
    assert all(h.evidence_category != EvidenceCategory.EXPERIMENTALLY_VERIFIED for h in hits)
    assert all(h.protein_accession != "UNVERIFIED_CATALOG_REF" for h in hits)


# ---------------------------------------------------------------------------
# 4. KEGG Complete vs Partial EC Handling
# ---------------------------------------------------------------------------

def test_kegg_routing_avoids_invalid_partial_ec_lookups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested_urls: List[str] = []

    def fake_fetch_text(url: str, timeout: int = 10) -> Optional[str]:
        requested_urls.append(url)
        if "/get/ec:3.1.8.1" in url:
            return "ENTRY EC 3.1.8.1"
        if "/find/enzyme/Atrazine" in url:
            return "3.8.1.8\tatrazine chlorohydrolase\n"
        return ""

    monkeypatch.setattr(eds, "_fetch_text_sync", fake_fetch_text)

    # Complete 4-part EC uses /get/ec:<ec>
    res_complete = _search_kegg("3.1.8.1")
    assert "3.1.8.1" in res_complete
    assert requested_urls[-1] == "https://rest.kegg.jp/get/ec:3.1.8.1"

    # Partial 3-part EC NEVER calls /get/ec:3.8.1 (invalid 404 endpoint)
    requested_urls.clear()
    assert _search_kegg("3.8.1.-") == ""
    assert requested_urls == []

    # Partial EC with compound search_term calls valid /find/enzyme/ endpoint
    res_partial = _search_kegg("1.14.13.-", search_term="Atrazine")
    assert "3.8.1.8" in res_partial
    assert requested_urls == ["https://rest.kegg.jp/find/enzyme/Atrazine"]
    assert not any("/get/ec:1.14.13" in u for u in requested_urls)


# ---------------------------------------------------------------------------
# 5. NCBI HTTP 429 Safety, Batched eSummary & Request Deduplication
# ---------------------------------------------------------------------------

def test_http_429_retries_then_fails_cleanly_without_breaking_discovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep_calls: List[float] = []
    attempts = {"count": 0}

    class FakeResp:
        def __init__(self, status: int, data: Any, retry_after: Optional[str] = None) -> None:
            self.status_code = status
            self._data = data
            self.headers = {"Retry-After": retry_after} if retry_after is not None else {}

        def json(self) -> Any:
            return self._data

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

    class FakeClient:
        def __init__(self, *a: Any, **kw: Any) -> None:
            pass

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, *a: Any) -> None:
            pass

        def get(self, url: str, headers: Optional[Dict[str, str]] = None) -> FakeResp:
            attempts["count"] += 1
            if attempts["count"] == 1:
                return FakeResp(429, None, retry_after="0.25")
            return FakeResp(200, {"esearchresult": {"idlist": ["101"]}})

    monkeypatch.setattr(eds, "_try_import_http", lambda: (SimpleNamespace(Client=FakeClient), None))
    monkeypatch.setattr(eds, "_ncbi_rate_limited_until", 0.0)

    payload, status = eds._http_get_with_retry(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=protein&term=test",
        max_retries=2,
        sleep_fn=lambda s: sleep_calls.append(s),
    )
    assert status == 200
    assert payload == {"esearchresult": {"idlist": ["101"]}}
    assert sleep_calls == [0.25]

    # Persistent HTTP 429 must terminate safely and allow curated results to survive
    class Always429Client(FakeClient):
        def get(self, url: str, headers: Optional[Dict[str, str]] = None) -> FakeResp:
            return FakeResp(429, None, retry_after="1")

    monkeypatch.setattr(eds, "_try_import_http", lambda: (SimpleNamespace(Client=Always429Client), None))
    monkeypatch.setattr(eds, "_sleep_polite", lambda s: sleep_calls.append(s))
    monkeypatch.setattr(eds, "_ncbi_rate_limited_until", 0.0)

    dicamba_enz = discover_enzymes(
        [_rxn("1.14.13.-", "Oxidation")],
        ChemicalIdentity(compound_name="Dicamba", formula="C8H6Cl2O3"),
    )
    assert any(e.protein_accession == "Q5S3I3" for e in dicamba_enz)
    # Reset cooldown so subsequent tests are unaffected
    monkeypatch.setattr(eds, "_ncbi_rate_limited_until", 0.0)


def test_duplicate_ec_requests_deduped_and_ncbi_esummary_batched(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Multiple reactions sharing identical EC numbers in one discover_enzymes call
    must not trigger redundant UniProt, KEGG, or NCBI HTTP calls, and NCBI
    eSummary must batch multiple UIDs into a single HTTP request.
    """
    fetched_urls: List[str] = []

    def fake_fetch_json(url: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
        fetched_urls.append(url)
        if "esearch.fcgi" in url:
            return {"esearchresult": {"idlist": ["1001", "1002", "1003"]}}
        if "esummary.fcgi" in url:
            return {
                "result": {
                    "1001": {"accessionversion": "WP_001.1", "title": "dehalogenase [Pseudomonas]", "organism": "Pseudomonas"},
                    "1002": {"accessionversion": "WP_002.1", "title": "dehalogenase [Rhodococcus]", "organism": "Rhodococcus"},
                    "1003": {"accessionversion": "WP_003.1", "title": "dehalogenase [Cupriavidus]", "organism": "Cupriavidus"},
                }
            }
        return {"results": []}

    kegg_urls: List[str] = []

    def fake_fetch_text(url: str, timeout: int = 10) -> Optional[str]:
        kegg_urls.append(url)
        return ""

    monkeypatch.setattr(eds, "_fetch_url_sync", fake_fetch_json)
    monkeypatch.setattr(eds, "_fetch_text_sync", fake_fetch_text)
    monkeypatch.setattr(eds, "_ncbi_throttle", lambda *a, **kw: None)

    dup_reactions = [
        _rxn("3.8.1.-", "Dehalogenation A"),
        _rxn("3.8.1.-", "Dehalogenation B"),
    ]
    enz = discover_enzymes(dup_reactions, ChemicalIdentity(compound_name="TestHalide"))

    esearch_calls = [u for u in fetched_urls if "esearch.fcgi" in u]
    esummary_calls = [u for u in fetched_urls if "esummary.fcgi" in u]
    assert len(esearch_calls) == 1
    assert len(esummary_calls) == 1
    assert "id=1001,1002,1003" in esummary_calls[0]
    assert len(kegg_urls) == 1
    assert len({e.protein_accession for e in enz if e.protein_accession.startswith("WP_")}) == 3
