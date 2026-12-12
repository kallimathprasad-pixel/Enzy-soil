"""
Unit tests verifying interface unification, evidence validation,
chemical atom-balance plausibility, and NaturalEnzymeDiscoveryAgent fixes.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any, Dict

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.agents.base_agent import BaseResearchAgent
from app.staging_ai_engine.agents.denovo_design_agent import DeNovoProteinDesignAgent
from app.staging_ai_engine.agents.independent_challenger_agent import IndependentChallengerAgent
from app.staging_ai_engine.agents.natural_enzyme_discovery_agent import NaturalEnzymeDiscoveryAgent
from app.staging_ai_engine.agents.reporting_and_orchestrator import FinalReportingAgent
from app.staging_ai_engine.base_agent import StagingBaseAgent
from app.staging_ai_engine.chemical_balance import (
    UniversalReactionType,
    validate_chemical_plausibility,
    verify_mechanism_chemical_balance,
    verify_reaction_atom_balance,
)
from app.staging_ai_engine.schemas.evidence import (
    CatalyticMechanismRecord,
    ChallengerAuditReport,
    ChallengerVerdict,
    ChemicalStructureRecord,
    ClaimEvidenceRecord,
    DeNovoDesignRecord,
    EvidenceStatus,
    NaturalEnzymeCandidate,
    ProvenanceType,
    ResearchSynthesisRecord,
)
from app.universal.evidence_gate import (
    EvidenceStatus as GateEvidenceStatus,
    validate_report,
)


# ---------------------------------------------------------------------------
# 1. Agent Interface Unification Tests
# ---------------------------------------------------------------------------


class _DummyAsyncAgent(BaseResearchAgent):
    agent_id = "dummy_async"
    agent_name = "Dummy Async"
    role_description = "Test async agent"

    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return self.create_output(
            summary=f"Evaluated {context.get('compound_name', 'none')}",
            findings=[{"ok": True}],
            confidence=0.8,
            evidence_citations=["10.1128/test.1"],
            uncertainties=[],
            next_recommended_actions=[],
        )


def test_agent_base_interface_unification():
    agent = NaturalEnzymeDiscoveryAgent()
    assert isinstance(agent, StagingBaseAgent)
    assert isinstance(agent, BaseResearchAgent)

    # Sync run() works directly
    sync_res = agent.run({"compound_name": "Atrazine"})
    assert len(sync_res) == 1

    # Async evaluate() works via unified BaseResearchAgent contract
    async_res = asyncio.run(agent.evaluate({"compound_name": "Atrazine"}))
    assert async_res["agent_id"] == "natural_enzyme_discovery_agent"
    assert isinstance(async_res["findings"], list)
    assert len(async_res["findings"]) == 1

    # BaseResearchAgent subclass supports synchronous run() bridge
    dummy = _DummyAsyncAgent()
    bridged = dummy.run({"compound_name": "Dicamba"})
    assert bridged["summary"] == "Evaluated Dicamba"


# ---------------------------------------------------------------------------
# 2. Evidence Schema & Validation Tests
# ---------------------------------------------------------------------------


def test_evidence_status_values_preserved():
    expected = {
        "HYPOTHESIS",
        "UNVERIFIED",
        "COMPUTATIONALLY_EVALUATED",
        "EVIDENCE_SUPPORTED",
        "CONTRADICTORY",
        "REJECTED",
        "EXPERIMENTALLY_VALIDATED",
    }
    assert {s.value for s in EvidenceStatus} == expected


def test_claim_never_auto_promoted_or_accepted_without_proof():
    comp_claim = ClaimEvidenceRecord(
        claim_id="c1",
        claim_type="substrate_activity",
        claim_description="In silico predicted enzyme activity",
        supporting_source="ESMFold / AutoDock",
        evidence_type="Sequence Homology & Docking",
        retrieval_date="2026-12-09",
        source_provenance=ProvenanceType.COMPUTATIONAL_PREDICTION,
        status=EvidenceStatus.EXPERIMENTALLY_VALIDATED,
        confidence_score=0.95,
    )
    assert comp_claim.status != EvidenceStatus.EXPERIMENTALLY_VALIDATED
    assert comp_claim.verification_result == ChallengerVerdict.REJECTED
    assert comp_claim.confidence_score <= 0.35
    assert "not experimentally validated" in comp_claim.limitations.lower() or "computational" in comp_claim.limitations.lower()

    missing_src_claim = ClaimEvidenceRecord(
        claim_id="c2",
        claim_type="enzyme_assignment",
        claim_description="Claimed degradation without source",
        supporting_source="",
        evidence_type="Assay",
        retrieval_date="2026-12-09",
        source_provenance=ProvenanceType.PRIMARY_EXPERIMENTAL,
        status=EvidenceStatus.EXPERIMENTALLY_VALIDATED,
    )
    assert missing_src_claim.status == EvidenceStatus.REJECTED
    assert missing_src_claim.verification_result == ChallengerVerdict.REJECTED

    fake_doi_claim = ClaimEvidenceRecord(
        claim_id="c3",
        claim_type="citation",
        claim_description="Synthetic citation",
        supporting_source="PubMed",
        doi_or_accession="10.9999/fake.doi.123",
        evidence_type="Literature",
        retrieval_date="2026-12-09",
        source_provenance=ProvenanceType.PRIMARY_EXPERIMENTAL,
        confidence_score=0.9,
    )
    assert fake_doi_claim.status == EvidenceStatus.REJECTED
    assert fake_doi_claim.confidence_score == 0.0


def test_evidence_gate_handles_missing_evidence_invalid_claims_and_bad_types():
    payload = {
        "compound": None,
        "compound_name": "Aminopyralid",
        "formula": "C6H4Cl2N2O2",
        "smiles": "C1=C(N=C(C(=C1Cl)N)C(=O)O)Cl",
        "enzyme_candidates": [
            "not-a-dict",
            {
                "name": "Unnamed bacterial enzyme",
                "source": "",
                "evidence_status": "EXPERIMENTALLY_VERIFIED",
            },
            {
                "name": "Missing status enzyme",
                "source": "",
            },
        ],
        "pathway": {
            "steps": [
                "bad-step",
                {"description": "Proposed dechlorination", "is_hypothetical": True},
            ]
        },
        "citations": [
            {"title": "Hallucinated paper", "doi": "10.9999/fake.paper"},
            {"title": "Unattributed review", "doi": "", "pmid": ""},
        ],
    }

    verdict = validate_report(payload)
    assert verdict.report_approved is False
    assert any(c.claim_type == "citation" and c.is_blocked for c in verdict.blocked_claims)
    assert any(c.claim_type == "enzyme_assignment" and c.is_blocked for c in verdict.blocked_claims)
    assert any(c.evidence_status == GateEvidenceStatus.UNKNOWN for c in verdict.validated_claims)
    assert any("[HYPOTHETICAL]" in d for d in verdict.mandatory_disclaimers)


# ---------------------------------------------------------------------------
# 3. Chemical Balance & Plausibility Tests
# ---------------------------------------------------------------------------


def test_chemical_balance_both_signatures_and_esterase_plausibility():
    # Positional signature (UniversalReactionType)
    ok_res = verify_reaction_atom_balance(
        "C2H4Cl2",
        "C2H5ClO",
        UniversalReactionType.DEHALOGENATION,
        leaving_group_name="HCl",
    )
    assert ok_res.is_balanced is True

    # Structured evidence_gate signature (cofactors/byproducts)
    gate_ok = verify_reaction_atom_balance(
        reaction_id="rxn_hydro",
        substrate_formula="C2H4Cl2",
        product_formula="C2H5ClO",
        cofactors=["H2O"],
        byproducts=["HCl"],
    )
    assert gate_ok.is_balanced is True

    # Empty formula must not falsely validate as balanced
    empty_res = verify_reaction_atom_balance("", "C2H5ClO", cofactors=["H2O"], byproducts=[])
    assert empty_res.is_balanced is False

    # Serine esterase MUST reject carboxylic acid without ester (Aminopyralid)
    is_plausible_acid, errs = validate_chemical_plausibility(
        compound_name="Aminopyralid",
        formula="C6H4Cl2N2O2",
        smiles="C1=C(N=C(C(=C1Cl)N)C(=O)O)Cl",
        proposed_pathway_summary="Serine esterase hydrolysis",
    )
    assert is_plausible_acid is False
    assert any("lacks an ester linkage" in e for e in errs)

    # Serine esterase MUST allow true carboxylic ester (Malathion)
    is_plausible_ester, _ = validate_chemical_plausibility(
        compound_name="Malathion",
        formula="C10H19O6PS2",
        smiles="CCOC(=O)CC(SP(=S)(OC)OC)C(=O)OCC",
        proposed_pathway_summary="Serine esterase ester hydrolysis",
    )
    assert is_plausible_ester is True

    # Staging chemical wrapper rejects Aldrin + sulfite ester
    aldrin = ChemicalStructureRecord(
        compound_name="Aldrin",
        molecular_formula="C12H8Cl6",
        smiles="C12C=CC3C1C4C(C(=C4Cl)Cl)C2(C3(Cl)Cl)Cl",
    )
    mech = CatalyticMechanismRecord(
        mechanism_id="m_aldrin_bad",
        target_bond="Sulfite ester S-O",
        reaction_type="Sulfite ester hydrolysis",
    )
    stg_res = verify_mechanism_chemical_balance(aldrin, mech)
    assert stg_res.is_plausible is False
    assert stg_res.status == EvidenceStatus.REJECTED


# ---------------------------------------------------------------------------
# 4. NaturalEnzymeDiscoveryAgent & Caller Tests
# ---------------------------------------------------------------------------


def test_natural_enzyme_discovery_unknown_mismatch_and_scope():
    agent = NaturalEnzymeDiscoveryAgent()

    # None / empty / unknown compounds return [] safely without inventing enzymes
    assert agent.run(None) == []
    assert agent.run({"compound_name": ""}) == []
    assert agent.run({"compound_name": "UnknownSyntheticPesticideXYZ"}) == []

    # Substrate mismatch is never marked exact match or EXPERIMENTALLY_VALIDATED
    mismatch = agent.run({"compound_name": "Atrazine", "target_substrate": "Terbuthylazine"})
    assert len(mismatch) == 1
    assert mismatch[0].is_exact_substrate_match is False
    assert mismatch[0].status == EvidenceStatus.UNVERIFIED
    assert mismatch[0].claim_record is not None
    assert mismatch[0].claim_record.confidence_score <= 0.45

    # Exact bacterial match does not fabricate kinetics and limits scope to initial reaction
    atrazine = agent.run({"compound_name": "Atrazine"})
    assert len(atrazine) == 1
    assert atrazine[0].is_bacterial_soil_degrader is True
    assert atrazine[0].km_umol is None
    assert atrazine[0].kcat_s_inv is None
    assert "initial" in atrazine[0].degradation_scope.lower()


def test_acetochlor_plant_safener_not_misclassified_as_bacterial_degrader():
    agent = NaturalEnzymeDiscoveryAgent()
    all_cands = agent.run({"compound_name": "Acetochlor"})
    assert len(all_cands) >= 2

    plant_cand = all_cands[0]
    assert plant_cand.pdb_id == "1AXD"
    assert plant_cand.is_bacterial_soil_degrader is False
    assert plant_cand.is_exact_substrate_match is False
    assert plant_cand.status == EvidenceStatus.UNVERIFIED

    # Bacterial-only mode excludes maize safener ZmGSTF1 and yields CndABC
    bacterial_only = agent.run({"compound_name": "Acetochlor", "require_bacterial_soil_degrader": True})
    assert len(bacterial_only) == 1
    assert bacterial_only[0].uniprot_accession == "X5CY81"
    assert bacterial_only[0].is_bacterial_soil_degrader is True
    assert bacterial_only[0].catalytic_residues == []


def test_homology_candidates_challenger_and_denovo_primer_compatibility():
    agent = NaturalEnzymeDiscoveryAgent()
    hom_cands = agent.run({
        "compound_name": "Fluopyram",
        "homology_candidates": [
            {
                "enzyme_name": "Putative Amidohydrolase",
                "organism": "Pseudomonas putida",
                "uniprot_accession": "Q9ZZZ1",
                "similarity_score": 0.92,
            }
        ],
    })
    assert len(hom_cands) == 1
    assert hom_cands[0].status == EvidenceStatus.COMPUTATIONALLY_EVALUATED
    assert hom_cands[0].is_exact_substrate_match is False
    assert hom_cands[0].claim_record.confidence_score <= 0.55

    # Overclaimed homology candidate with claim_record=None must be rejected without crashing
    bad_cand = NaturalEnzymeCandidate(
        candidate_id="bad_hom",
        enzyme_name="Fake Validated Homolog",
        organism="Bacillus sp.",
        demonstrated_substrate="Analogue",
        is_exact_substrate_match=False,
        experimental_evidence_level="Experimentally Validated",
        claim_record=None,
    )
    challenger = IndependentChallengerAgent()
    audit = challenger.run({"pesticide": None, "natural_candidates": [bad_cand]})
    assert audit.final_certification == "REJECTED"
    assert audit.claims_rejected_count >= 1

    # Missing challenger_audit in FinalReportingAgent is blocked rather than crashing
    rep = FinalReportingAgent().run({"pesticide": None, "challenger_audit": None})
    assert isinstance(rep, ResearchSynthesisRecord)
    assert rep.confidence_tier == "REJECTED"
    assert rep.challenger_audit.final_certification == "REJECTED"

    # DeNovoProteinDesignAgent primer generation method exists and returns EcoRI/PstI primers
    primers = DeNovoProteinDesignAgent().generate_cloning_primers("ATGGCCACCCTGAAGAAGCGTACGTAA")
    assert primers["forward_ecori"].startswith("5'-GAATTC")
    assert primers["reverse_psti"].startswith("5'-CTGCAG")
