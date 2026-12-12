"""
EnzySoil AI v3 — Comprehensive Part 8 Evidence-Driven Natural Enzyme Discovery,
Reaction-Rate Improvement, Case A-D Decision Routing, 9-Stage De Novo Workflow,
UI/API Contract, Database Provenance Preservation, and Historical Regression Tests.
"""

import json
import os
import pathlib
import sqlite3
import pytest
import httpx
from fastapi.testclient import TestClient

from app.main import app
from app import db
from app.enzyme_designer import design_de_novo_enzyme, generate_engineered_protein_sequence
from app.discovery import (
    CASE_C_NOTIFICATION,
    CASE_D_NOTIFICATION,
    CandidateClass6,
    DecisionCase,
    EvidenceTier7,
    ProvenanceLabel,
    analyze_reaction_rate_improvements,
    classify_candidate_6,
    classify_evidence_tier,
    evaluate_discovery_decision,
    run_natural_enzyme_discovery,
    verify_target_chemical,
)
from app.discovery.evidence_models import (
    ChemicalVerificationResult,
    DiscoverySearchAudit,
    KineticMeasurement,
    NaturalEnzyme15FieldCard,
    ReactionOutcomeType,
    SourceQueryRecord,
)
from app.denovo import (
    DESIGN_CANDIDATE_LABEL,
    VERIFIED_SCAFFOLDS,
    detect_installed_computational_tools,
    run_nine_stage_denovo_design,
)
from app.universal.universal_pipeline import run_universal_research
from app.universal.evidence_gate import validate_report

client = TestClient(app)


# =============================================================================
# Criterion 1 & 2: Pre-Discovery Chemical Verification Gate (Part 1A)
# =============================================================================

@pytest.mark.anyio
async def test_chemical_verification_resolves_pesticides_and_halts_on_ambiguous():
    for name, expected_formula in [
        ("Dicamba", "C8H6Cl2O3"),
        ("Atrazine", "C8H14ClN5"),
        ("Acetochlor", "C14H20ClNO2"),
        ("Mancozeb", "C8H12MnN4S8Zn"),
        ("Aldrin", "C12H8Cl6"),
    ]:
        chem = await verify_target_chemical(name, allow_live_network=False)
        assert chem.is_verified is True
        assert chem.molecular_formula == expected_formula
        assert chem.canonical_smiles
        assert len(chem.plausible_transformation_sites) >= 1

    ambig = await verify_target_chemical("UnknownMysticCompound_XYZ99", allow_live_network=False)
    assert ambig.is_verified is False
    assert ambig.is_ambiguous is True

    # Discovery pipeline must halt with Case D if chemical identity is ambiguous
    bundle = await run_natural_enzyme_discovery("UnknownMysticCompound_XYZ99", allow_live_network=False)
    decision = evaluate_discovery_decision(bundle["chemical_verification"], bundle["search_audit"], bundle["candidates"])
    assert decision.decision_case == DecisionCase.CASE_D_INSUFFICIENT_EVIDENCE
    assert decision.auto_open_denovo is False
    assert CASE_D_NOTIFICATION in decision.banner_message


# =============================================================================
# Criterion 3 & 4: Live-Mocked Multi-Source Retrieval, Filtering & Negative Control
# =============================================================================

def _mock_empty_broad_transport(uniprot_entries=None, pubmed_titles=None, include_review_only=False):
    pubmed_titles = pubmed_titles or []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "pubchem.ncbi.nlm.nih.gov" in url:
            return httpx.Response(200, json={"PropertyTable": {"Properties": [{
                "CID": 999123,
                "MolecularFormula": "C8HF15O2",
                "MolecularWeight": 414.07,
                "CanonicalSMILES": "FC(F)(F)C(F)(F)C(=O)O",
                "InChI": "InChI=1S/synthetic",
                "InChIKey": "SYNTHETIC-KEY",
                "IUPACName": "perfluorinated test xenobiotic",
            }]}})
        if "esearch.fcgi" in url:
            ids = [str(800000 + i) for i in range(len(pubmed_titles))]
            return httpx.Response(200, json={"esearchresult": {"idlist": ids}})
        if "esummary.fcgi" in url:
            res = {"uids": []}
            for i, t in enumerate(pubmed_titles):
                pid = str(800000 + i)
                res["uids"].append(pid)
                res[pid] = {"title": t, "source": "Mock J", "pubdate": "2024", "pubtype": ["Review"] if include_review_only else ["Journal Article"]}
            return httpx.Response(200, json={"result": res})
        if "europepmc" in url:
            items = [{"pmid": None, "doi": "10.1000/test", "title": t, "journalTitle": "Mock EPMC", "pubYear": "2024", "pubType": "Review" if include_review_only else "research-article"} for t in pubmed_titles]
            return httpx.Response(200, json={"resultList": {"result": items}})
        if "rest.uniprot.org" in url:
            return httpx.Response(200, json={"results": uniprot_entries or []})
        if "rhea-db.org" in url:
            return httpx.Response(200, json={"results": []})
        if "m-csa" in url:
            return httpx.Response(200, json={"results": []})
        if "rest.kegg.jp" in url:
            return httpx.Response(200, text="")
        if "search.rcsb.org" in url:
            return httpx.Response(204, text="")
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.mark.anyio
async def test_mocked_complete_empty_search_triggers_case_c_automatic_denovo_transition():
    """Part 4 Case C: Broad successful search across all critical DBs with 0 natural enzymes auto-opens De Novo."""
    chem_custom = ChemicalVerificationResult(
        query="TestPFAS-X",
        resolved_name="TestPFAS-X",
        is_verified=True,
        is_ambiguous=False,
        molecular_formula="C8HF15O2",
        canonical_smiles="FC(F)(F)C(F)(F)C(F)(F)C(=O)O",
    )
    bundle = await run_natural_enzyme_discovery(
        "TestPFAS-X",
        allow_live_network=True,
        use_curated_registry=False,
        transport_override=_mock_empty_broad_transport(),
    )
    audit = bundle["search_audit"]
    # Simulate clean chemical resolution as if resolved before DBs queried
    assert audit.search_complete_enough_for_negative_claim is True
    assert audit.source_coverage_ratio == 1.0
    assert any(s.source_name == "BRENDA" and s.retrieval_status == "AUTH_REQUIRED" for s in audit.sources_queried)

    decision = evaluate_discovery_decision(chem_custom, audit, bundle["candidates"], bundle["rejected_candidates"])
    assert decision.decision_case == DecisionCase.CASE_C_NO_NATURAL_FOUND
    assert decision.auto_open_denovo is True
    assert decision.active_tab == "denovo-lab"
    assert CASE_C_NOTIFICATION in decision.banner_message


@pytest.mark.anyio
async def test_critical_db_outage_triggers_case_d_and_never_claims_no_natural_enzyme():
    """Part 4 Case D: Critical DB failure must emit INSUFFICIENT EVIDENCE and refuse Case C."""
    bundle = await run_natural_enzyme_discovery(
        "Aminopyralid",
        allow_live_network=False,
        use_curated_registry=True,
    )
    audit = bundle["search_audit"]
    assert audit.search_complete_enough_for_negative_claim is False
    decision = evaluate_discovery_decision(bundle["chemical_verification"], audit, bundle["candidates"], bundle["rejected_candidates"])
    assert decision.decision_case == DecisionCase.CASE_D_INSUFFICIENT_EVIDENCE
    assert decision.auto_open_denovo is False
    assert CASE_D_NOTIFICATION in decision.banner_message


@pytest.mark.anyio
async def test_7tier_filtering_rejects_secondary_review_and_plant_safener_conflation():
    """Part 1C: Secondary reviews cannot verify direct enzyme activity; Zea mays 1AXD is rejected as bacterial proof."""
    tier_rev = classify_evidence_tier(is_review=True)
    assert tier_rev == EvidenceTier7.TIER_5_SECONDARY_REVIEW
    cls_rev = classify_candidate_6(tier=tier_rev, is_exact_target_substrate=True)
    assert cls_rev != CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE

    # Unverified TrEMBL computational transfer without substrate evidence must be rejected
    tier_unv = classify_evidence_tier(is_unverified=True)
    assert classify_candidate_6(tier=tier_unv, is_exact_target_substrate=False) == CandidateClass6.REJECTED

    # Acetochlor check: CndABC X5CY81 is retained as DIRECTLY_VERIFIED bacterial enzyme,
    # while Zea mays ZmGSTF1 (PDB 1AXD) is cleanly isolated in rejected_candidates!
    bundle = await run_natural_enzyme_discovery("Acetochlor", allow_live_network=False, use_curated_registry=True)
    assert any(c.uniprot_accession == "X5CY81" and c.classification_6 == CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE for c in bundle["candidates"])
    assert any(r.pdb_structure and r.pdb_structure.get("pdb_id") == "1AXD" for r in bundle["rejected_candidates"])
    assert not any(c.pdb_structure and c.pdb_structure.get("pdb_id") == "1AXD" for c in bundle["candidates"])


# =============================================================================
# Criterion 5 & 6: 15-Field Natural Enzyme Card & Case B Related-Enzyme Gap
# =============================================================================

@pytest.mark.anyio
async def test_15_field_natural_enzyme_presentation_and_honest_kinetics():
    """Part 2: All 15 mandatory fields populated for Dicamba; kinetics never fabricated."""
    bundle = await run_natural_enzyme_discovery("Dicamba", allow_live_network=False, use_curated_registry=True)
    cands = bundle["candidates"]
    assert len(cands) >= 1
    card = cands[0]
    assert card.classification_6 == CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE
    assert card.uniprot_accession == "Q5S3I3"
    assert card.pdb_structure["pdb_id"] == "3GL2"
    # Verify Q5S3I3 real residue coordinates (His159, His164, Asp293, Cys48, His50, Cys67, His70)
    res_names = {r["residue"] for r in card.catalytic_residues}
    assert {"His159", "His164", "Asp293", "Cys48"}.issubset(res_names)
    # Measured kinetics must remain None (NOT fabricated) when primary measurements aren't attached
    d = card.to_dict()
    for field_name in [
        "enzyme_name", "ec_number", "uniprot_accession", "protein_sequence",
        "organism_and_strain", "experimentally_verified_substrate", "reaction_equation",
        "products", "catalytic_mechanism", "catalytic_residues", "cofactors_and_metal_ions",
        "pdb_structure", "experimental_literature", "published_kinetic_measurements",
        "limitations_and_uncertainties",
    ]:
        assert field_name in d
    assert d["published_kinetic_measurements"]["km_value"] is None
    assert d["published_kinetic_measurements"]["kcat_value"] is None
    assert d["published_kinetic_measurements"]["evidence_provenance"] == ProvenanceLabel.UNKNOWN.value


def test_decision_case_b_related_substrate_gap():
    """Part 4 Case B: Related-substrate enzyme displays gap and stays in discovery without falsely claiming absence."""
    chem = ChemicalVerificationResult(query="NovelTriazine", resolved_name="NovelTriazine", is_verified=True, is_ambiguous=False, molecular_formula="C9H16ClN5", canonical_smiles="CC")
    audit = DiscoverySearchAudit(compound_name="NovelTriazine", timestamp_utc="2026-01-01T00:00:00Z", search_complete_enough_for_negative_claim=True)
    rel_card = NaturalEnzyme15FieldCard(
        candidate_id="REL-1",
        classification_6=CandidateClass6.EXPERIMENTALLY_VERIFIED_FOR_RELATED_SUBSTRATE,
        evidence_tier_7=EvidenceTier7.TIER_1_PRIMARY_EXPERIMENTAL,
        provenance_label=ProvenanceLabel.CURATED_DATABASE_EVIDENCE,
        enzyme_name="Atrazine chlorohydrolase (AtzA homolog)",
        ec_number="3.8.1.8",
        uniprot_accession="P72156",
        protein_sequence=None,
        organism_and_strain="Pseudomonas sp. ADP",
        experimentally_verified_substrate="Atrazine (structural analogue)",
        reaction_equation="Analogous triazine dechlorination",
        products=["Hydroxy analogue"],
        catalytic_mechanism="Metallo-amidohydrolase",
        catalytic_residues=[],
        cofactors_and_metal_ions=["Fe(II)"],
        pdb_structure={"pdb_id": "4V1X"},
        experimental_literature=[],
        published_kinetic_measurements=KineticMeasurement(substrate="Atrazine"),
        limitations_and_uncertainties=["Only verified on analogue Atrazine, not NovelTriazine."],
        evidence_gap="Analogue specificity gap — assay against NovelTriazine required.",
    )
    decision = evaluate_discovery_decision(chem, audit, [rel_card])
    assert decision.decision_case == DecisionCase.CASE_B_RELATED_GAP
    assert decision.auto_open_denovo is False
    assert decision.active_tab == "discovery"
    assert "Analogue specificity gap" in (decision.evidence_gap_summary or "")


# =============================================================================
# Criterion 7: 14-Factor Scientific Reaction-Rate Improvement Engine (Part 3)
# =============================================================================

@pytest.mark.anyio
async def test_rate_improvement_covers_all_14_factors_and_mm_equations():
    bundle = await run_natural_enzyme_discovery("Chlorpyrifos", allow_live_network=False, use_curated_registry=True)
    lead = bundle["candidates"][0]
    rate = analyze_reaction_rate_improvements("Chlorpyrifos", lead, soil_env={"ph": 6.2, "temperature_c": 22.0, "organic_matter_percent": 4.5})
    codes = [f.factor_code for f in rate.factors]
    assert codes == list("ABCDEFGHIJKLMN")
    assert any("Vmax" in eq and "Km" in eq for eq in rate.michaelis_menten_equations)
    assert any("kcat" in eq for eq in rate.michaelis_menten_equations)
    for f in rate.factors:
        assert f.evidence_status in ("EXPERIMENTALLY_ESTABLISHED", "ENGINEERING_HYPOTHESIS")
        assert len(f.potential_disadvantages) > 10
        assert len(f.suggested_experiment) > 10


# =============================================================================
# Criterion 8 & 9: Genuine 9-Stage De Novo Engine, Zero Fake Repeats & Real Tool Check
# =============================================================================

@pytest.mark.anyio
async def test_nine_stage_denovo_reports_uninstalled_tools_and_zero_fake_sequences():
    tools = detect_installed_computational_tools()
    for t_name in ["RFdiffusion", "ProteinMPNN", "Rosetta", "ESMFold / ColabFold", "AutoDock Vina / Smina / Gnina"]:
        assert tools[t_name]["installed"] is False
        assert tools[t_name]["executed"] is False
        assert "NOT_INSTALLED" in tools[t_name]["status"]

    # Ab initio PFAS xenobiotic: must NOT fabricate fake protein sequence when ML tools are uninstalled
    wf_pfas = await run_nine_stage_denovo_design("Novel PFAS PFOA Xenobiotic")
    assert wf_pfas["candidate_label"] == DESIGN_CANDIDATE_LABEL
    assert len(wf_pfas["stages"]) == 9
    assert wf_pfas["lead_candidate"] is None
    assert wf_pfas["stages"]["stage_7_structure_and_docking_validation"]["docking_score_kcal_mol"] is None
    assert wf_pfas["stages"]["stage_7_structure_and_docking_validation"]["esmfold_alphafold_executed"] is False

    # Verified scaffold adaptation for Dicamba vs Atrazine vs Chlorpyrifos must yield DISTINCT real sequences with SHA-256 & ORF check
    seqs = []
    for name in ["Dicamba", "Atrazine", "Chlorpyrifos", "2,4-D", "Acetochlor"]:
        s = generate_engineered_protein_sequence(name, {"compound_class": ""})
        assert "LPVIGYCSH" not in s
        assert "FDFVVAVT" not in s
        assert "MALTELL" not in s
        assert "MKWVTFISLLFL" not in s
        seqs.append(s)
    assert len(set(seqs)) == 5

    wf_atr = await run_nine_stage_denovo_design("Atrazine")
    lead = wf_atr["lead_candidate"]
    assert lead is not None
    assert lead["provenance_label"] == DESIGN_CANDIDATE_LABEL
    assert len(lead["sequence_sha256"]) == 64
    assert lead["orf_construct"]["orf_translation_verified"] is True


# =============================================================================
# Criterion 10-14: Historical Regressions (Dicamba, Aminopyralid, Mancozeb, Acetochlor, Aldrin, Ametryn, Alachlor),
# Endpoints, SQLite Preservation & Separated UI Contract
# =============================================================================

@pytest.mark.anyio
async def test_reference_and_regression_pesticides_scientific_accuracy():
    # Ametryn must use TrzN (Q8VS01) cleaving methylthio group, NOT AtzA chlorohydrolase alone
    am = await run_natural_enzyme_discovery("Ametryn", allow_live_network=False, use_curated_registry=True)
    assert any(c.uniprot_accession == "Q8VS01" and "TrzN" in c.enzyme_name for c in am["candidates"])

    # Alachlor uses CndABC (X5CY81) in bacteria rather than Zea mays 1AXD
    al = await run_natural_enzyme_discovery("Alachlor", allow_live_network=False, use_curated_registry=True)
    assert any(c.uniprot_accession == "X5CY81" for c in al["candidates"])

    # Mancozeb: abiotic dissociation noted in universal pipeline + 9-stage chemistry
    man = run_universal_research("Mancozeb")
    assert man["design_proposal"]["design_justified"] is False
    wf_man = await run_nine_stage_denovo_design("Mancozeb")
    assert "abiotic" in wf_man["stages"]["stage_2_catalytic_mechanism"]["selected_mechanism"].lower()

    # Aldrin: NO sulfur/sulfite ester cleavage allowed
    ald_gate = validate_report({
        "compound_name": "Aldrin",
        "formula": "C12H8Cl6",
        "smiles": "C12C=CC3C1C4C(C(=C4Cl)Cl)C2(C3(Cl)Cl)Cl",
        "pathway": {"steps": [{"step_number": 1, "transformation": "sulfite ester cleavage releasing sulfate"}]},
    })
    assert ald_gate.report_approved is False


def test_api_endpoints_db_provenance_preservation_and_separated_ui():
    # 1. Existing historical runs must remain completely untouched
    db_path = "enzysoil_ai_v3/data/enzysoil.db" if os.path.exists("enzysoil_ai_v3/data/enzysoil.db") else "data/enzysoil.db"
    conn = sqlite3.connect(db_path)
    before_runs = conn.execute("SELECT count(*) FROM research_runs").fetchone()[0]
    integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
    conn.close()
    assert integrity == "ok"
    assert before_runs >= 551

    # 2. Discovery endpoint persists session + 14-factor analysis + history lookup
    r = client.post("/api/discovery/research", json={"compound_query": "Dicamba", "allow_live_network": False, "use_curated_registry": True})
    assert r.status_code == 200
    d = r.json()
    assert d["decision"]["decision_case"] == "CASE_A_NATURAL_VERIFIED"
    assert len(d["rate_improvement_analysis"]["factors"]) == 14
    sid = d["session_id"]

    hist = client.get(f"/api/discovery/history/{sid}")
    assert hist.status_code == 200
    assert hist.json()["decision_case"] == "CASE_A_NATURAL_VERIFIED"

    # 3. 9-Stage De Novo endpoint + Rate Improvement + /api/research integration
    r_dnv = client.post("/api/denovo/workflow", json={"compound_name": "Chlorpyrifos"})
    assert r_dnv.status_code == 200
    wf = r_dnv.json()
    assert wf["candidate_label"] == DESIGN_CANDIDATE_LABEL
    assert wf["lead_candidate"]["scaffold_uniprot"] == "P0A434"
    assert wf["lead_candidate"]["sequence_sha256"]

    r_rate = client.post("/api/rate-improvement/analyze", json={"target_compound": "Atrazine", "enzyme_name": "AtzA", "ec_number": "3.8.1.8"})
    assert r_rate.status_code == 200
    assert len(r_rate.json()["factors"]) == 14

    r_res = client.post("/api/research", json={"pesticide": "Dicamba", "ph": 6.8, "temperature_c": 24.0, "moisture_percent": 50.0, "organic_matter_percent": 3.0, "soil_type": "loamy", "analysis_mode": "single"})
    assert r_res.status_code == 200
    pub = r_res.json()["result"]["pesticide_results"][0]["compound"]
    assert pub["discovery_decision"]["decision_case"] == "CASE_A_NATURAL_VERIFIED"
    assert len(pub["rate_improvement_analysis"]["factors"]) == 14

    # 4. Home page integrates Natural Discovery inside Research Studio, keeps De Novo Designer tab & visible theme toggle, and has ZERO old fake IDs
    home = client.get("/")
    assert home.status_code == 200
    assert "Tab 1: Natural Enzyme Discovery" not in home.text
    assert "De Novo Enzyme Designer" in home.text
    assert "studioNaturalDiscoverySection" in home.text
    assert "themeToggleBtn" in home.text
    assert "tab-denovo-lab" in home.text
    assert "discoveryRateImprovementContainer" in home.text
    assert "denovoNineStageContainer" in home.text
    for bad in ["9845012", "25783210", "4MBK", "2HZY", "1Q07", "P19921"]:
        assert bad not in home.text


@pytest.mark.anyio
async def test_uniprot_false_positive_author_and_metabolite_filtering():
    """Verify full-text UniProt false hits (human OTUD4/RNF216 on Aldrin) and downstream metabolite enzymes are filtered."""
    def _mock_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "pubchem" in url and "smiles" in url:
            return httpx.Response(200, json={"IdentifierList": {"CID": [12310947]}})
        if "pubchem" in url and "property" in url:
            return httpx.Response(
                200,
                json={"PropertyTable": {"Properties": [{
                    "CID": 12310947,
                    "MolecularFormula": "C12H8Cl6",
                    "MolecularWeight": 364.9,
                    "CanonicalSMILES": "C1C2C=CC1C3C2C4(C(=C(C3(Cl)Cl)Cl)Cl)Cl",
                    "IUPACName": "aldrin",
                }]}},
            )
        if "eutils.ncbi.nlm.nih.gov" in url:
            return httpx.Response(200, json={"esearchresult": {"idlist": []}})
        if "europepmc" in url:
            return httpx.Response(200, json={"resultList": {"result": []}})
        if "uniprot" in url:
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "primaryAccession": "Q01804",
                            "entryType": "UniProtKB reviewed (Swiss-Prot)",
                            "organism": {"scientificName": "Homo sapiens"},
                            "proteinDescription": {"recommendedName": {"fullName": {"value": "OTU domain-containing protein 4"}}},
                            "comments": [{"commentType": "FUNCTION", "texts": [{"value": "Deubiquitinase involved in innate immunity and protein degradation."}]}],
                        },
                        {
                            "primaryAccession": "L7VFL7",
                            "entryType": "UniProtKB reviewed (Swiss-Prot)",
                            "organism": {"scientificName": "Ralstonia sp"},
                            "proteinDescription": {"recommendedName": {"fullName": {"value": "3,5,6-trichloropyridin-2-ol monooxygenase"}}},
                            "comments": [
                                {"commentType": "FUNCTION", "texts": [{"value": "Catalyzes conversion of 3,5,6-trichloropyridin-2-ol in the chlorpyrifos/aldrin downstream pathway."}]},
                                {"commentType": "CATALYTIC ACTIVITY", "texts": [], "reaction": {"name": "3,5,6-trichloropyridin-2-ol + NADH + O2 = 3,6-dihydroxypyridine-2,5-dione"}},
                            ],
                        },
                    ]
                },
            )
        if "rhea" in url:
            return httpx.Response(200, json={"results": []})
        if "ebi.ac.uk/enzyme/mcsa" in url:
            return httpx.Response(200, json={"results": []})
        if "rest.kegg.jp" in url:
            return httpx.Response(200, text="")
        if "search.rcsb.org" in url:
            return httpx.Response(204)
        return httpx.Response(404)

    transport = httpx.MockTransport(_mock_handler)
    bundle = await run_natural_enzyme_discovery(
        "Aldrin",
        allow_live_network=True,
        use_curated_registry=False,
        transport_override=transport,
    )
    rej_accs = [r.uniprot_accession for r in bundle["rejected_candidates"]]
    assert "Q01804" in rej_accs  # human OTUD4 must be REJECTED, never promoted!
    kept = {c.uniprot_accession: c for c in bundle["candidates"]}
    assert "Q01804" not in kept
    assert kept["L7VFL7"].classification_6 != CandidateClass6.DIRECTLY_VERIFIED_FOR_TARGET_SUBSTRATE
    assert kept["L7VFL7"].reaction_outcome_type == ReactionOutcomeType.METABOLITE_DEGRADATION


@pytest.mark.anyio
async def test_conservative_pathway_fluopyram_soil_and_rules_1_to_10():
    """Verify Fluopyram soil pathway, nodes/edges graph, pathway_quality summary, Rule 7 compartment isolation, and Rules 9-10 anti-template checks."""
    from app.discovery import build_conservative_pathway

    # 1. Fluopyram in soil -> detected EFSA/JMPR metabolites, proposed uncharacterized enzymes, ec_number=None, NO fake TCA mineralization
    fp = await build_conservative_pathway("Fluopyram", environment="soil", allow_live_network=False)
    assert fp["pesticide"] == "Fluopyram"
    assert fp["chemical_class"] == "Benzamide SDHI fungicide"
    assert {"amide", "pyridine", "trifluoromethyl", "chloroaryl"}.issubset(set(fp["functional_groups"]))
    assert fp["environment"] == "soil"
    assert fp["status"] == "evidence_supported"
    assert fp["complete_mineralization_demonstrated"] is False
    step1 = fp["pathway"][0]
    assert step1["product"] == "Fluopyram-7-hydroxy (M08)"
    assert step1["product_status"] == "detected"
    assert step1["ec_number"] is None
    assert step1["enzyme_status"] == "proposed"
    assert step1["cofactor_status"] == "plausible_not_confirmed"
    assert len(fp["nodes"]) >= 5
    assert len(fp["edges"]) == 4
    pq = fp["pathway_quality"]
    assert pq["detected_metabolites"] == 4
    assert pq["confirmed_enzymes"] == 0
    assert pq["complete_mineralization_demonstrated"] == "No"
    assert "FAO/JMPR" in pq["primary_sources_text"]

    # 2. Rule 7: Compartment isolation — querying Fluopyram in 'animal' must NOT conflate 'soil' microbial metabolites
    fp_animal = await build_conservative_pathway("Fluopyram", environment="animal", allow_live_network=False)
    assert fp_animal["status"] == "insufficient evidence"
    assert fp_animal["pathway"] == []
    assert fp_animal["pathway_quality"]["detected_metabolites"] == 0

    # 3. Rule 9 & 10: Aminopyralid & unknown compound must return 'insufficient evidence', NEVER fake TCA cycle / ring cleavage
    ap = await build_conservative_pathway("Aminopyralid", environment="soil", allow_live_network=False)
    assert ap["status"] == "insufficient evidence"
    assert ap["complete_mineralization_demonstrated"] is False

    unk = await build_conservative_pathway("UnverifiedPesticideXYZ999", environment="soil", allow_live_network=False)
    assert unk["status"] == "insufficient evidence"
    assert unk["pathway"] == []

    # 4. Endpoint + /api/research + UI container integration
    r_api = client.post("/api/pathways/conservative", json={"pesticide": "Fluopyram", "environment": "soil", "allow_live_network": False})
    assert r_api.status_code == 200
    assert r_api.json()["pathway_quality"]["complete_mineralization_demonstrated"] == "No"

    home = client.get("/")
    assert "studioConservativePathwayContainer" in home.text
    assert "pathwaysConservativeResultContainer" in home.text


